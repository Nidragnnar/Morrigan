"""Fala da Morrigan (Piper local ou voz do Windows) e bipes."""

from __future__ import annotations

import logging
import threading

import numpy as np
import sounddevice as sd

from .config import Config

log = logging.getLogger(__name__)


class Voz:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._piper = None
        self._sapi = None
        self.falando = threading.Event()
        motor = cfg.motor_voz
        if motor == "piper":
            try:
                from piper import PiperVoice
                self._piper = PiperVoice.load(cfg.piper_modelo)
            except Exception as e:  # sem modelo: cai para a voz do Windows
                log.warning("Piper indisponível (%s); usando voz do Windows.", e)
                motor = "windows"
        if motor == "windows":
            self._iniciar_sapi()

    def _iniciar_sapi(self) -> None:
        import comtypes.client
        self._sapi = comtypes.client.CreateObject("SAPI.SpVoice")
        for v in self._sapi.GetVoices():
            if self.cfg.windows_voz.lower() in v.GetDescription().lower():
                self._sapi.Voice = v
                break

    def sintetizar(self, texto: str) -> tuple[np.ndarray, int]:
        """Áudio int16 mono da frase (só Piper)."""
        from piper.config import SynthesisConfig
        conf = SynthesisConfig(length_scale=self.cfg.piper_lentidao)
        partes, taxa = [], 22050
        for ch in self._piper.synthesize(texto, conf):
            partes.append(ch.audio_int16_array)
            taxa = ch.sample_rate
        return (np.concatenate(partes) if partes else np.zeros(0, np.int16)), taxa

    def falar(self, texto: str) -> None:
        texto = texto.strip()
        if not texto:
            return
        print(f"Morrigan: {texto}")
        self.falando.set()
        try:
            if self._piper:
                audio, taxa = self.sintetizar(texto)
                sd.play(audio, taxa)
                sd.wait()
            elif self._sapi:
                self._sapi.Speak(texto)
        finally:
            self.falando.clear()


def bipe(subindo: bool = True) -> None:
    """Bipe curto: subindo = estou ouvindo; descendo = entendi."""
    taxa = 22050
    t = np.linspace(0, 0.09, int(taxa * 0.09), endpoint=False)
    f1, f2 = (660, 990) if subindo else (990, 660)
    tom = np.concatenate([np.sin(2 * np.pi * f1 * t), np.sin(2 * np.pi * f2 * t)])
    env = np.minimum(1, np.minimum(np.arange(tom.size), np.arange(tom.size)[::-1]) / 200)
    sd.play((tom * env * 0.25).astype(np.float32), taxa)
    sd.wait()
