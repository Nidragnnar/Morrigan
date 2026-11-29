"""Testa trazer para a frente, maximizar, minimizar e fechar com o Bloco de Notas.

Só mexe num Bloco de Notas aberto pelo próprio teste e NÃO digita nada: o Bloco de Notas do
Windows 11 reabre as abas da sessão anterior, e texto digitado poderia cair num arquivo seu."""

from __future__ import annotations

import sys
import time

from morrigan import pc
from morrigan.config import carregar

user32 = pc.user32


def checar(nome: str, ok: bool) -> bool:
    print(f"[{'ok' if ok else 'FALHA'}] {nome}")
    return ok


def notepads() -> set[int]:
    return {h for h, _, p in pc.janelas() if p.lower() == "notepad.exe"}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if notepads():
        print("Há um Bloco de Notas seu aberto; feche-o para rodar este teste.")
        return 2
    cfg = carregar()
    apps = pc.listar_apps()
    pc.abrir_app(pc.achar_app("bloco de notas", apps, cfg.apelidos))
    for _ in range(40):
        time.sleep(0.25)
        if notepads():
            break
    hwnd = next(iter(notepads()), 0)
    r = [checar("abriu", bool(hwnd))]
    if not hwnd:
        return 1
    time.sleep(0.5)
    pc.janela_mostrar(hwnd, "minimizar")
    time.sleep(0.4)
    r.append(checar("minimizar", bool(user32.IsIconic(hwnd))))
    achadas = pc.janelas_do("bloco de notas", apps, cfg.apelidos)
    r.append(checar("achar a janela pelo nome falado", hwnd in achadas))
    pc.focar(hwnd)
    time.sleep(0.5)
    r.append(checar("trazer para a frente", pc.janela_atual() == hwnd and not user32.IsIconic(hwnd)))
    pc.janela_mostrar(pc.janela_atual(), "maximizar")
    time.sleep(0.4)
    r.append(checar("maximizar a janela em foco", bool(user32.IsZoomed(hwnd))))
    pc.janela_mostrar(hwnd, "fechar")
    for _ in range(20):
        time.sleep(0.25)
        if not notepads():
            break
    r.append(checar("fechar", not notepads()))
    print(f"\n{sum(r)}/{len(r)} verificações ok")
    return 0 if all(r) else 1


if __name__ == "__main__":
    raise SystemExit(main())
