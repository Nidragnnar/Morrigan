"""Teste ponta a ponta sem microfone: Piper fala a frase, o ouvido corta e transcreve,
e o interpretador entende. Mede o tempo de cada etapa."""

from __future__ import annotations

import sys
import time

import numpy as np

from morrigan.comandos import remover_ativacao
from morrigan.roteador import interpretar
from morrigan.config import carregar
from morrigan.ouvido import TAXA, Cortador, FonteArquivo, Transcritor
from morrigan.voz import Voz

FRASES = [
    "Morrigan, abre o bloco de notas.",
    "Morrigan, aumenta o volume em vinte.",
    "Morrigan, que horas são?",
    "Morrigan, pesquisa receita de bolo de cenoura.",
    "Morrigan, pausa a música.",
    "Morrigan, fecha o Chrome.",
    "Morrigan, toca lofi no YouTube.",
    "Morrigan, qual é a capital da França?",
    "Hoje eu fui ao mercado comprar pão.",
]


def para_16k(audio: np.ndarray, taxa: int) -> np.ndarray:
    n = int(len(audio) * TAXA / taxa)
    return np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.int16)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = carregar()
    cfg.motor_voz = "piper"
    voz = Voz(cfg)
    t0 = time.monotonic()
    ouvido = Transcritor(cfg)
    print(f"Whisper '{cfg.modelo_ouvido}' carregado em {time.monotonic() - t0:.1f}s\n")
    cortador = Cortador(cfg)
    falhas = 0
    for frase in FRASES:
        audio, taxa = voz.sintetizar(frase)
        fala = cortador.proxima_fala(FonteArquivo(para_16k(audio, taxa)))
        if fala is None:
            print(f"[FALHA] {frase!r}: o corte não achou fala")
            falhas += 1
            continue
        t0 = time.monotonic()
        texto = ouvido.transcrever(fala)
        dt = time.monotonic() - t0
        chamou, resto = remover_ativacao(texto, cfg.palavras_ativacao)
        cmd = interpretar(resto) if chamou else None
        esperado_chamar = frase.startswith("Morrigan")
        ok = chamou == esperado_chamar
        falhas += not ok
        print(f"[{'ok' if ok else 'FALHA'}] {dt:4.1f}s  falado: {frase}\n"
              f"          ouvido: {texto}\n          chamou={chamou}  comando={cmd}")
    print(f"\n{len(FRASES) - falhas}/{len(FRASES)} com ativação correta")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
