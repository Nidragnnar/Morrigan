"""Gera a mesma frase em cada voz disponível (pasta amostras\\) e mede o tempo de síntese.

Ouça os arquivos e escolha a voz no config.toml ([voz] motor / kokoro_voz)."""

from __future__ import annotations

import sys
import time
import wave
from pathlib import Path

import numpy as np

from morrigan.config import RAIZ, carregar
from morrigan.voz import Voz

TEXTO = ("Oi, eu sou a Morrigan. São 20 horas e 15 minutos. "
         "Lembrete: tomar o remédio. Em Rondon, 24 graus e parcialmente nublado. "
         "Quer que eu abra o Chrome?")
PASTA = RAIZ / "amostras"


def salvar(nome: str, audio: np.ndarray, taxa: int) -> Path:
    arq = PASTA / f"{nome}.wav"
    with wave.open(str(arq), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(audio.astype(np.int16).tobytes())
    return arq


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    PASTA.mkdir(exist_ok=True)
    opcoes = [
        ("1_piper_faber_masculina", {"motor_voz": "piper"}),
        ("2_kokoro_dora_feminina_leve", {"motor_voz": "kokoro", "kokoro_voz": "pf_dora"}),
        ("3_kokoro_dora_feminina_completa", {"motor_voz": "kokoro", "kokoro_voz": "pf_dora",
                                             "kokoro_modelo": RAIZ / "vozes" / "kokoro-v1.0.onnx"}),
        ("4_kokoro_alex_masculina", {"motor_voz": "kokoro", "kokoro_voz": "pm_alex"}),
    ]
    for nome, ajustes in opcoes:
        cfg = carregar()
        for k, v in ajustes.items():
            setattr(cfg, k, v)
        voz = Voz(cfg)
        voz.sintetizar("Teste.")  # aquece
        t0 = time.monotonic()
        audio, taxa = voz.sintetizar(TEXTO)
        dt = time.monotonic() - t0
        dur = len(audio) / taxa
        print(f"{nome:35} síntese {dt:4.2f}s para {dur:4.1f}s de fala  -> {salvar(nome, audio, taxa).name}")
    # Voz Maria do Windows (SAPI grava direto em arquivo).
    import comtypes.client
    sapi = comtypes.client.CreateObject("SAPI.SpVoice")
    for v in sapi.GetVoices():
        if "maria" in v.GetDescription().lower():
            sapi.Voice = v
    stream = comtypes.client.CreateObject("SAPI.SpFileStream")
    arq = PASTA / "5_windows_maria_feminina.wav"
    stream.Open(str(arq), 3)  # SSFMCreateForWrite
    sapi.AudioOutputStream = stream
    sapi.Speak(TEXTO)
    stream.Close()
    print(f"{'5_windows_maria_feminina':35} -> {arq.name}")
    print(f"\nAmostras em: {PASTA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
