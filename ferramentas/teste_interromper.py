"""Mede a interrupção pela voz sem microfone (E4).

Frases sintetizadas pela Piper fazem o papel da sua voz; ruídos gerados fazem o resto (teclado,
chiado, tosse curta e a voz da própria Morrigan vazando do fone). Mostra quanto tempo ela leva
para calar, se algum ruído a cala por engano e se o Whisper entende a frase inteira.

Uso: uv run python ferramentas/teste_interromper.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from morrigan.config import carregar  # noqa: E402
from morrigan.ouvido import QUADRO, TAXA, Cortador, DetectorVoz, Disparo, Transcritor  # noqa: E402
from morrigan.texto import normalizar  # noqa: E402
from morrigan.voz import Voz  # noqa: E402

FRASES = ["Espera, me fala a previsão do tempo.", "Não, eu queria saber outra coisa.",
          "Para tudo e abre o Discord.", "Na verdade é sobre o meu projeto.",
          "Quanto está o dólar hoje?", "Me conta mais sobre isso."]
DELA = "Buracos negros são regiões do espaço tão densas que nem mesmo a luz consegue escapar delas."
RNG = np.random.default_rng(7)


def para_16k(audio: np.ndarray, taxa: int) -> np.ndarray:
    x = audio.astype(np.float32)
    n = int(len(x) * TAXA / taxa)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


def ajustar_rms(x: np.ndarray, rms: float) -> np.ndarray:
    atual = float(np.sqrt(np.mean(x ** 2))) or 1.0
    return x * (rms / atual)


def teclado(seg: float) -> np.ndarray:
    x = RNG.standard_normal(int(seg * TAXA)) * 60
    i = 0
    while i < len(x):
        clique = int(0.005 * TAXA)
        x[i:i + clique] += RNG.standard_normal(min(clique, len(x) - i)) * 9000 * np.exp(-np.arange(min(clique, len(x) - i)) / 20)
        i += int(RNG.uniform(0.08, 0.15) * TAXA)
    return x


def tosse() -> np.ndarray:
    pre = np.zeros(int(0.5 * TAXA))
    rajada = RNG.standard_normal(int(0.2 * TAXA)) * 6000 * np.hanning(int(0.2 * TAXA))
    return np.concatenate([pre, rajada, np.zeros(int(1.0 * TAXA))])


def quadros(x: np.ndarray) -> list[np.ndarray]:
    x = np.clip(x, -32768, 32767).astype(np.int16)
    return [x[i:i + QUADRO] for i in range(0, len(x) - QUADRO + 1, QUADRO)]


class Fonte:
    def __init__(self, qs):
        self.qs, self.i = qs, 0

    def ler(self, timeout=0.1):
        if self.i >= len(self.qs):
            return None
        self.i += 1
        return self.qs[self.i - 1]


def rodar(qs, cortador, det) -> tuple[int | None, Fonte, Disparo]:
    """Quadro em que disparou (ou None)."""
    d, f = Disparo(cortador.limiar), Fonte(qs)
    while (q := f.ler()) is not None:
        if d.alimentar(q, det.prob(q)):
            return f.i - 1, f, d
    return None, f, d


def main() -> None:
    cfg = carregar()
    voz, cortador = Voz(cfg), Cortador(cfg)
    det = DetectorVoz()
    print("Carregando o Whisper...")
    ouvido = Transcritor(cfg)
    dela, taxa = voz.sintetizar(DELA)
    dela = para_16k(dela, taxa)

    print("\n== Ruídos (nenhum pode calar a Morrigan) ==")
    ruidos = {
        "teclado (3 s)": teclado(3.0),
        "chiado baixo (3 s)": RNG.standard_normal(3 * TAXA) * 200,
        "tosse curta (0,2 s)": tosse(),
        "voz dela vazando do fone (-30 dB)": ajustar_rms(dela, 30),
        "voz dela vazando alto (-15 dB)": ajustar_rms(dela, 170),
    }
    falsos = 0
    for nome, x in ruidos.items():
        disparo, _, _ = rodar(quadros(x), cortador, det)
        falsos += disparo is not None
        print(f"  {nome:36} {'CALOU (falso)' if disparo is not None else 'ok'}")
    disparo, _, _ = rodar(quadros(ajustar_rms(dela, 400)), cortador, det)
    print(f"  {'voz dela alta (caixa de som, -8 dB)':36} {'calou: esperado (com caixa, desligue a opção)' if disparo is not None else 'ok'}")

    print("\n== Sua voz por cima (sobre teclado + voz dela a -30 dB) ==")
    atrasos, inteiras = [], 0
    for frase in FRASES:
        a, t = voz.sintetizar(frase)
        sua = ajustar_rms(para_16k(a, t), 2500)
        fundo = teclado(1.0 + len(sua) / TAXA + 1.5)
        fundo[: len(dela)] += ajustar_rms(dela, 30)[: len(fundo)]
        inicio = int(1.0 * TAXA)
        x = fundo.copy()
        x[inicio:inicio + len(sua)] += sua
        qs = quadros(x)
        onset = next(i for i in range(inicio // QUADRO, len(qs)) if np.sqrt(np.mean(qs[i].astype(np.float32) ** 2)) > 600)
        t0 = time.perf_counter()
        disparo, fonte, d = rodar(qs, cortador, det)
        if disparo is None:
            print(f"  {frase:42} NÃO CALOU")
            continue
        atraso = (disparo - onset + 1) * QUADRO / TAXA
        atrasos.append(atraso)
        audio = cortador.continuar_fala(fonte, d.antes)
        texto = ouvido.transcrever(audio) if audio is not None else ""
        ok = normalizar(frase).split()[0] in normalizar(texto).split()[:2]
        inteiras += ok
        print(f"  {frase:42} calou em {atraso:.2f} s | ouvi: {texto!r} {'(começo ok)' if ok else '(PERDEU O COMEÇO)'}"
              f" [{(time.perf_counter() - t0):.1f} s]")

    q = np.zeros(QUADRO, np.int16)
    t0 = time.perf_counter()
    for _ in range(300):
        det.prob(q)
    custo = (time.perf_counter() - t0) / 300 * 1000
    print("\n== Resumo ==")
    if atrasos:
        print(f"  atraso para calar: mediana {np.median(atrasos):.2f} s, máximo {max(atrasos):.2f} s ({len(atrasos)}/{len(FRASES)} calaram)")
    print(f"  disparos falsos com ruído: {falsos}/{len(ruidos)}")
    print(f"  começo da frase entendido: {inteiras}/{len(FRASES)}")
    print(f"  custo do detector: {custo:.2f} ms por quadro de 30 ms")


if __name__ == "__main__":
    main()
