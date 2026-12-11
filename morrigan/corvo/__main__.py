"""Processo do corvo: `pythonw -m morrigan.corvo`, aberto pela Morrigan (corvo_ponte.py).

Lê eventos na entrada padrão; quando ela fecha, o corvo vai embora e o processo termina.
"""

from __future__ import annotations

import argparse
import io
import logging
import sys
from pathlib import Path

from ..config import RAIZ


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="morrigan.corvo")
    p.add_argument("--tamanho", type=int, default=2)
    p.add_argument("--velocidade", default="normal")
    p.add_argument("--frequencia", default="calmo")
    p.add_argument("--no-jogo", default="canto")
    p.add_argument("--tela", default="todas")
    p.add_argument("--olhar-cursor", default="sim", choices=("sim", "nao"))
    p.add_argument("--posicao", type=Path, default=RAIZ / "corvo.json")
    p.add_argument("--trava", default="Local\\MorriganCorvo")
    p.add_argument("--espera", type=float, default=3.0)
    a = p.parse_args(argv)
    # registro próprio, recomeçado a cada abertura (não disputa o morrigan.log)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(RAIZ / "corvo.log", mode="w", encoding="utf-8")])
    log = logging.getLogger("morrigan.corvo")

    from . import win
    win.per_monitor_dpi()
    if not win.trava_unica(a.trava, a.espera):
        log.info("já tem um corvo aberto")
        return 0
    entrada = (io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
               if sys.stdin else io.StringIO(""))
    saida = (io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)
             if sys.stdout else io.StringIO())
    import tkinter as tk

    from .janela import Corvo, Opcoes
    anterior = win.janela_da_frente()
    try:
        raiz = tk.Tk()
        raiz.withdraw()
        Corvo(raiz, entrada, saida,
              Opcoes(a.tamanho, a.velocidade, a.frequencia, a.no_jogo, tela=a.tela, posicao=a.posicao,
                     olhar_cursor=a.olhar_cursor == "sim"))
        raiz.update()
        win.devolver_foco(anterior)  # o corvo nunca fica com o foco
    except Exception:
        log.exception("o corvo não abriu")
        return 1
    log.info("corvo aberto")
    raiz.mainloop()
    log.info("corvo fechado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
