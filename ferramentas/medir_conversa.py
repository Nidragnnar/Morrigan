"""Mede quanto tempo a Morrigan leva, numa conversa, até ter a primeira frase pronta para falar.

"antes": espera o cérebro terminar a resposta inteira (jeito antigo).
"fluxo": fala a primeira frase assim que ela fica completa (jeito novo, se existir).
Não toca som: só mede até a primeira frase sintetizada."""

from __future__ import annotations

import sys
import time

from morrigan.cerebro import Cerebro
from morrigan.config import carregar
from morrigan.voz import Voz, dividir_frases

PERGUNTAS = [
    "me conta uma curiosidade curta sobre o espaço",
    "qual é a capital da França?",
    "me dá uma dica rápida para dormir melhor",
    "explica em duas frases o que é um buraco negro",
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = carregar()
    cfg.motor_voz = "piper"
    cerebro, voz = Cerebro(cfg), Voz(cfg)
    cerebro.aquecer()
    cerebro.pensar("oi")  # tira o aquecimento da conta
    voz.sintetizar("Teste.")
    modos = ["antes"] + (["fluxo"] if hasattr(cerebro, "pensar_em_fluxo") else [])
    for modo in modos:
        tempos, totais = [], []
        print(f"\n=== {modo}")
        for p in PERGUNTAS:
            cerebro.historico.clear()
            t0 = time.monotonic()
            primeira = {}
            if modo == "antes":
                _, resp = cerebro.pensar(p)
                frase = dividir_frases(resp)[0] if resp else ""
                voz.sintetizar(frase)
                primeira["t"] = time.monotonic() - t0
            else:
                def ao_falar(frase: str) -> None:
                    if "t" not in primeira:
                        voz.sintetizar(frase)
                        primeira["t"] = time.monotonic() - t0
                _, resp = cerebro.pensar_em_fluxo(p, ao_falar=ao_falar)
            total = time.monotonic() - t0
            tempos.append(primeira.get("t", total))
            totais.append(total)
            print(f"  primeira frase em {primeira.get('t', total):4.2f}s | resposta completa {total:4.2f}s | {resp[:70]}")
        print(f"  MÉDIA até a primeira frase: {sum(tempos) / len(tempos):.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
