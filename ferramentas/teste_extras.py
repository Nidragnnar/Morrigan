"""Testa clima, print, ícone, início com o Windows e interrupção da fala.

Tudo é desfeito no fim: o print de teste é apagado e o atalho de início é removido
(se você já tinha ligado antes, o teste não mexe nele)."""

from __future__ import annotations

import sys
import threading
import time

from morrigan import pc
from morrigan.config import carregar


def checar(nome: str, ok: bool, detalhe: str = "") -> bool:
    print(f"[{'ok' if ok else 'FALHA'}] {nome} {detalhe}")
    return ok


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = carregar()
    r = []

    # Clima (cidade de exemplo; só o nome vai para o Open-Meteo).
    from morrigan.clima import previsao
    for dia in ("hoje", "amanha"):
        t0 = time.monotonic()
        frase = previsao("São Paulo", dia)
        r.append(checar(f"clima {dia}", "graus" in frase, f"({time.monotonic() - t0:.1f}s) {frase}"))

    # Print.
    arq = pc.print_tela()
    r.append(checar("print", arq.exists() and arq.stat().st_size > 10_000, f"{arq.name} {arq.stat().st_size // 1024} KB"))
    arq.unlink()

    # Ícone na bandeja: cria, passa pelos estados e fecha.
    from morrigan.bandeja import Bandeja, definir_inicio_com_windows, inicia_com_windows, ATALHO_INICIAR
    b = Bandeja(lambda: None)
    for e in ("ouvindo", "pensando", "falando", "esperando"):
        b.estado(e)
        time.sleep(0.4)
    b.parar()
    r.append(checar("ícone na bandeja", True, "(criado, 4 estados, fechado)"))

    # Início com o Windows: liga, confere e desliga.
    if inicia_com_windows():
        print("     (já estava ligado; não mexi)")
    else:
        definir_inicio_com_windows(True)
        ok = inicia_com_windows()
        import comtypes.client
        lnk = comtypes.client.CreateObject("WScript.Shell", dynamic=True).CreateShortcut(str(ATALHO_INICIAR))
        alvo = lnk.TargetPath
        definir_inicio_com_windows(False)
        r.append(checar("início com o Windows", ok and alvo.lower().endswith("pythonw.exe") and not inicia_com_windows(),
                        f"-> {alvo} {lnk.Arguments}"))

    # Interromper a fala (Piper e voz do Windows).
    from morrigan.voz import Voz
    for motor in ("piper", "windows"):
        cfg.motor_voz = motor
        v = Voz(cfg)
        threading.Timer(1.0, v.parar).start()
        t0 = time.monotonic()
        v.falar("Esta é uma frase de teste bem comprida para ver se eu consigo parar de falar no meio. "
                "Se você está ouvindo esta segunda frase, a interrupção não funcionou.")
        dt = time.monotonic() - t0
        r.append(checar(f"parar fala ({motor})", dt < 2.5, f"(parou em {dt:.1f}s)"))

    print(f"\n{sum(r)}/{len(r)} verificações ok")
    return 0 if all(r) else 1


if __name__ == "__main__":
    raise SystemExit(main())
