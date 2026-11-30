"""Mede quanto cada parte da inicialização da Morrigan demora (sem abrir microfone nem falar)."""

from __future__ import annotations

import sys
import time

t_total = time.monotonic()


def medir(nome, fn):
    t0 = time.monotonic()
    r = fn()
    print(f"{nome:32} {time.monotonic() - t0:5.2f}s")
    return r


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = medir("importar e ler config", lambda: __import__("morrigan.config", fromlist=["x"]).carregar())
    from morrigan import pc
    from morrigan.cerebro import Cerebro
    from morrigan.ouvido import Transcritor
    from morrigan.voz import Voz
    medir("voz (Piper)", lambda: Voz(cfg))
    medir("reconhecimento (Whisper)", lambda: Transcritor(cfg))
    medir("programas do Menu Iniciar", pc.listar_apps)
    c = Cerebro(cfg)
    medir("cérebro disponível?", c.disponivel)
    medir("ícone na bandeja", lambda: __import__("morrigan.bandeja", fromlist=["x"]).Bandeja(lambda: None).parar())
    print(f"{'TOTAL (um depois do outro)':32} {time.monotonic() - t_total:5.2f}s")

    from concurrent.futures import ThreadPoolExecutor
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=2) as fila:
        a, b = fila.submit(Transcritor, cfg), fila.submit(pc.listar_apps)
        Voz(cfg)
        a.result(), b.result()
    print(f"{'voz+ouvido+programas em paralelo':32} {time.monotonic() - t0:5.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
