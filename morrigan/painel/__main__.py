"""Processo do painel: `pythonw -m morrigan.painel`, aberto pela Morrigan (painel_ponte.py).

Lê eventos e respostas na entrada padrão e escreve pedidos na saída. Quando a entrada fecha
(Morrigan fechou ou reiniciou), a janela fecha e o processo termina.
"""

from __future__ import annotations

import argparse
import io
import logging
import sys

from ..config import RAIZ
from .mensagens import CODIGO_SEM_WEBVIEW2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="morrigan.painel")
    p.add_argument("--secao", default=None)
    p.add_argument("--trava", default="Local\\MorriganPainel")
    p.add_argument("--espera", type=float, default=3.0)
    a = p.parse_args(argv)
    # registro próprio, recomeçado a cada abertura (não disputa o morrigan.log)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(RAIZ / "painel.log", mode="w", encoding="utf-8")])
    log = logging.getLogger("morrigan.painel")
    from ..corvo import win
    if not win.trava_unica(a.trava, a.espera):
        log.info("já tem um painel aberto")
        return 0
    entrada = (io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
               if sys.stdin else io.StringIO(""))
    saida = (io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)
             if sys.stdout else io.StringIO())
    from .janela import SemWebView2, abrir
    try:
        log.info("painel abrindo")
        abrir(entrada, saida, a.secao, RAIZ / "painel.json")
    except SemWebView2:
        log.warning("o painel não abriu: falta o WebView2 Runtime da Microsoft; "
                    "para instalar: https://go.microsoft.com/fwlink/p/?LinkId=2124703")
        return CODIGO_SEM_WEBVIEW2
    except Exception:
        log.exception("o painel não abriu. Ele precisa do WebView2 Runtime da Microsoft (já vem no Windows 11); "
                      "para instalar: https://go.microsoft.com/fwlink/p/?LinkId=2124703")
        return 1
    log.info("painel fechado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
