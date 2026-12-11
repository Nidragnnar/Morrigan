"""Mede o fim da fala só por volume x volume + Silero (E6), com voz sintética (Piper) e ruídos gerados.

Para cada fundo (silêncio, ventilador, música) e cada frase: quanto tempo depois do fim da voz a fala
foi cortada, se o Whisper entendeu o comando, e quantas "falas" o barulho sozinho gerou em 60 s
(cada uma vira um reconhecimento de ~1,5 s de processador). Não usa microfone nem os seus arquivos.

Uso: .venv\\Scripts\\python.exe ferramentas\\teste_fim_da_fala.py
"""

from __future__ import annotations

import collections
import sys
import time

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

from morrigan.comandos import remover_ativacao  # noqa: E402
from morrigan.config import Config  # noqa: E402
from morrigan.ouvido import QUADRO, TAXA, Cortador, Transcritor, detector_da_config  # noqa: E402
from morrigan.roteador import interpretar  # noqa: E402

FRASES = [
    ("Morrigan, que horas são?", "hora"),
    ("Morrigan, abre o bloco de notas.", "abrir"),
    ("Morrigan, aumenta o volume em vinte.", "volume_subir"),
    ("Morrigan, me lembra amanhã às nove de pagar a conta.", "agendar"),
    ("Morrigan, timer do arroz de dez minutos.", "timer"),
    ("Morrigan, como está o tempo?", "clima"),
    ("Morrigan, pesquisa receita de bolo de cenoura.", "pesquisar"),
    ("Morrigan, quanto está o dólar?", "cotacao"),
]


class Fonte:
    """Toca um áudio int16 quadro a quadro, sem silêncio artificial, e conta o que foi lido."""

    def __init__(self, audio: np.ndarray) -> None:
        self._q = collections.deque(audio[i:i + QUADRO] for i in range(0, len(audio) - QUADRO + 1, QUADRO))
        self.lidos = 0

    def ler(self, timeout: float = 0.1):
        if not self._q:
            return None
        self.lidos += 1
        return self._q.popleft()

    def limpar(self) -> None:
        pass


def fundo(tipo: str, segundos: float, rng: np.random.Generator) -> np.ndarray:
    n = int(segundos * TAXA)
    t = np.arange(n) / TAXA
    if tipo == "silencio":
        x = rng.normal(0, 40, n)
    elif tipo == "ventilador":  # ruído grave e constante, ~acima do limiar mínimo
        b = rng.normal(0, 1, n)
        x = np.convolve(b, np.ones(40) / 40, mode="same")
        x = x / np.sqrt(np.mean(x ** 2)) * 700 * (1 + 0.3 * np.sin(2 * np.pi * 0.7 * t))
    elif tipo == "musica":  # acordes que mudam a cada 0,5 s, com batida
        notas = [220, 277, 330, 247, 311, 370, 196, 247, 294]
        x = np.zeros(n)
        for i in range(0, n, TAXA // 2):
            k = (i // (TAXA // 2)) % 3
            seg = t[i:i + TAXA // 2]
            x[i:i + len(seg)] = sum(np.sin(2 * np.pi * f * seg) for f in notas[3 * k:3 * k + 3])
        batida = (np.mod(t, 0.5) < 0.05) * rng.normal(0, 1.5, n)
        x = (x + batida) / 3 * 900 * (1 + 0.4 * np.sin(2 * np.pi * 0.3 * t))
    else:
        raise ValueError(tipo)
    return x


def cortador(com_silero: bool) -> Cortador:
    cfg = Config()
    cfg.fim_pela_voz = com_silero
    return Cortador(cfg, detector=detector_da_config(cfg))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from morrigan.voz import Voz
    cfg = Config()
    voz = Voz(cfg)
    ouvido = Transcritor(cfg)
    rng = np.random.default_rng(7)
    vozes = []
    for frase, _ in FRASES:
        a, taxa = voz.sintetizar(frase)
        n = int(len(a) * TAXA / taxa)
        vozes.append(np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a.astype(np.float64)))

    print(f"{'fundo':11} {'modo':12} {'fim após a voz':>15} {'comando certo':>14} {'falas só de ruído em 60 s':>27}")
    for tipo in ("silencio", "ventilador", "musica"):
        # o mesmo áudio para os dois modos (comparação justa)
        audios = []
        for v in vozes:
            antes = fundo(tipo, 2.0, rng)
            mistura = v + fundo(tipo, len(v) / TAXA + 0.1, rng)[:len(v)]
            audio = np.concatenate([antes, mistura, fundo(tipo, 16.0, rng)])
            audios.append((np.clip(audio, -32768, 32767).astype(np.int16), (len(antes) + len(v)) / TAXA))
        so_ruido = np.clip(fundo(tipo, 60.0, rng), -32768, 32767).astype(np.int16)
        for com in (False, True):
            atrasos, certos, longos = [], 0, 0
            for (_, esperada), (audio, fim_voz) in zip(FRASES, audios):
                fonte, c, fala = Fonte(audio), cortador(com), None
                while fala is None and fonte._q:  # como o laço da Morrigan: ruído descartado, escuta de novo
                    fala = c.proxima_fala(fonte)
                if fala is None:
                    continue
                atrasos.append(fonte.lidos * QUADRO / TAXA - fim_voz)
                longos += len(fala) / TAXA > 10
                texto = ouvido.transcrever(fala)
                chamou, resto = remover_ativacao(texto, ["morrigan"])
                cmd = interpretar(resto) if chamou and resto else None
                certos += bool(cmd and cmd.acao == esperada)
            so, c = Fonte(so_ruido), cortador(com)
            falas, t0 = 0, time.process_time()
            while so._q:
                falas += c.proxima_fala(so) is not None
            cpu = time.process_time() - t0
            med = float(np.median(atrasos)) if atrasos else float("nan")
            print(f"{tipo:11} {'+ Silero' if com else 'só volume':12} {med:>13.2f} s {certos:>9}/{len(FRASES)}"
                  f" {falas:>12} (cortes de 15 s: {longos}; processador do corte: {cpu:.2f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
