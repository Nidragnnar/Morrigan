"""Testa ações reais e reversíveis no PC e o cérebro (Ollama). Restaura o volume no fim."""

from __future__ import annotations

import sys
import time

from morrigan import pc
from morrigan.app import Executor
from morrigan.cerebro import Cerebro
from morrigan.comandos import Comando
from morrigan.config import carregar


def checar(nome: str, ok: bool, detalhe: str = "") -> bool:
    print(f"[{'ok' if ok else 'FALHA'}] {nome} {detalhe}")
    return ok


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = carregar()
    resultados = []

    t0 = time.monotonic()
    apps = pc.listar_apps()
    resultados.append(checar("listar apps", len(apps) > 10, f"({len(apps)} apps em {time.monotonic() - t0:.1f}s)"))
    ex = Executor(cfg, apps, confirmar=lambda p: False)

    # Volume: guarda, mexe e restaura.
    vol0, mudo0 = pc.volume_atual(), pc.esta_mudo()
    try:
        ex.executar(Comando("volume_definir", valor=20))
        resultados.append(checar("volume em 20", pc.volume_atual() == 20))
        ex.executar(Comando("volume_subir", valor=10))
        resultados.append(checar("volume +10", pc.volume_atual() == 30))
        ex.executar(Comando("volume_descer", valor=5))
        resultados.append(checar("volume -5", pc.volume_atual() == 25))
        ex.executar(Comando("mudo"))
        resultados.append(checar("mudo", pc.esta_mudo()))
        ex.executar(Comando("som"))
        resultados.append(checar("som de volta", not pc.esta_mudo()))
    finally:
        pc.volume_definir(vol0)
        pc.volume_mudo(mudo0)
        print(f"     volume restaurado para {pc.volume_atual()}% (mudo={pc.esta_mudo()})")

    # Bloco de Notas: abre e fecha.
    antes = {h for h, _, p in pc.janelas() if p.lower() == "notepad.exe"}
    frase = ex.executar(Comando("abrir", "bloco de notas"))
    novas = set()
    for _ in range(40):
        time.sleep(0.25)
        novas = {h for h, _, p in pc.janelas() if p.lower() == "notepad.exe"} - antes
        if novas:
            break
    resultados.append(checar("abrir bloco de notas", bool(novas), f"-> {frase!r}"))
    if novas and not antes:  # só fecha se não havia Bloco de Notas seu aberto
        frase = ex.executar(Comando("fechar", "bloco de notas"))
        for _ in range(20):
            time.sleep(0.25)
            if not {h for h, _, p in pc.janelas() if p.lower() == "notepad.exe"}:
                break
        resta = {h for h, _, p in pc.janelas() if p.lower() == "notepad.exe"}
        resultados.append(checar("fechar bloco de notas", not resta, f"-> {frase!r}"))
    elif antes:
        print("     (havia um Bloco de Notas seu aberto; não testei fechar para não mexer nele)")

    # Desligar sem confirmação não faz nada.
    resultados.append(checar("desligar recusado", ex.executar(Comando("desligar")) == "Tudo bem, cancelei."))

    # Cérebro.
    c = Cerebro(cfg)
    if checar("ollama no ar", c.disponivel()):
        c.aquecer()
        for frase in ["qual é a capital da França?", "bota uma música animada no youtube",
                      "deixa o som mais baixinho", "me conta uma curiosidade curta"]:
            t0 = time.monotonic()
            cmd, resp = c.pensar(frase)
            print(f"     {time.monotonic() - t0:4.1f}s  {frase!r} -> {cmd} | {resp!r}")
    else:
        resultados.append(False)

    print(f"\n{sum(resultados)}/{len(resultados)} verificações ok")
    return 0 if all(resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
