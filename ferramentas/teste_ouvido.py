"""Compara modelos do Whisper (tempo e acerto) usando frases faladas pela voz Piper.

Atenção: voz sintética não é a sua voz; serve para comparar velocidade e ter uma ideia do acerto.
Uso: python ferramentas/teste_ouvido.py"""

from __future__ import annotations

import difflib
import sys
import time

from faster_whisper import WhisperModel

from morrigan.comandos import normalizar
from morrigan.config import RAIZ, carregar
from morrigan.ouvido import VOCABULARIO
from morrigan.voz import Voz

sys.path.insert(0, str(RAIZ / "ferramentas"))
from teste_voz import para_16k  # noqa: E402

FRASES = [
    "Morrigan, abre o bloco de notas.",
    "Morrigan, aumenta o volume em vinte.",
    "Morrigan, que horas são?",
    "Morrigan, pesquisa receita de bolo de cenoura.",
    "Morrigan, me lembra amanhã às nove de pagar a conta.",
    "Morrigan, timer de cinco minutos.",
    "Morrigan, qual é a capital da França?",
    "Morrigan, digita: bom dia, pessoal.",
]


def acerto(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, normalizar(a).split(), normalizar(b).split()).ratio()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = carregar()
    cfg.motor_voz = "piper"
    voz = Voz(cfg)
    audios = []
    for f in FRASES:
        a, taxa = voz.sintetizar(f)
        audios.append(para_16k(a, taxa).astype("float32") / 32768.0)
    for nome in ("small", "base"):
        modelo = WhisperModel(nome, device="cpu", compute_type="int8",
                              download_root=str(RAIZ / ".cache" / "whisper"))
        for beam in (3, 1):
            tempos, notas = [], []
            erros = []
            for frase, audio in zip(FRASES, audios):
                t0 = time.monotonic()
                segs, _ = modelo.transcribe(audio, language="pt", beam_size=beam,
                                            condition_on_previous_text=False, initial_prompt=VOCABULARIO,
                                            vad_filter=False, without_timestamps=True)
                texto = " ".join(s.text.strip() for s in segs).strip()
                tempos.append(time.monotonic() - t0)
                n = acerto(frase, texto)
                notas.append(n)
                if n < 1:
                    erros.append(f"      '{frase}' -> '{texto}'")
            print(f"{nome:5} beam={beam}: {sum(tempos) / len(tempos):.2f}s/frase, "
                  f"acerto de palavras {100 * sum(notas) / len(notas):.0f}%")
            print("\n".join(erros))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
