"""Fala da Morrigan (Piper local ou voz do Windows) e bipes."""

from __future__ import annotations

import logging
import re
import threading
import time

import numpy as np
import sounddevice as sd

from .config import Config

log = logging.getLogger(__name__)

# Fala frase a frase: a primeira começa a tocar antes de sintetizar o resto.
_FIM_FRASE = re.compile(r"(?<=[.!?…])\s+")


def dividir_frases(texto: str) -> list[str]:
    partes = [p.strip() for p in _FIM_FRASE.split(texto.strip()) if p.strip()]
    # Junta pedaços muito curtos ("Ok.") ao seguinte para não picotar.
    saida: list[str] = []
    for p in partes:
        if saida and len(saida[-1]) < 12:
            saida[-1] += " " + p
        else:
            saida.append(p)
    return saida


class Voz:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._piper = None
        self._kokoro = None
        self._sapi = None
        self.falando = threading.Event()
        self._parar = threading.Event()
        motor = cfg.motor_voz
        if motor == "kokoro":
            try:
                from kokoro_onnx import Kokoro
                self._kokoro = Kokoro(str(cfg.kokoro_modelo), str(cfg.kokoro_vozes))
            except Exception as e:  # sem modelo: cai para a Piper
                log.warning("Kokoro indisponível (%s); usando Piper.", e)
                motor = "piper"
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
        """Áudio int16 mono da frase (Piper ou Kokoro)."""
        if self._kokoro:
            audio, taxa = self._kokoro.create(texto, voice=self.cfg.kokoro_voz,
                                              speed=self.cfg.kokoro_velocidade, lang="pt-br")
            return (np.clip(audio, -1, 1) * 32767).astype(np.int16), taxa
        from piper.config import SynthesisConfig
        conf = SynthesisConfig(length_scale=self.cfg.piper_lentidao)
        partes, taxa = [], 22050
        for ch in self._piper.synthesize(texto, conf):
            partes.append(ch.audio_int16_array)
            taxa = ch.sample_rate
        return (np.concatenate(partes) if partes else np.zeros(0, np.int16)), taxa

    def parar(self) -> None:
        """Corta a fala no meio (atalho apertado enquanto ela fala)."""
        self._parar.set()

    def falar(self, texto: str) -> None:
        texto = texto.strip()
        if not texto:
            return
        print(f"Morrigan: {texto}")
        self._parar.clear()
        self.falando.set()
        try:
            for frase in dividir_frases(texto):
                if self._parar.is_set():
                    break
                if self._piper or self._kokoro:
                    audio, taxa = self.sintetizar(frase)
                    sd.play(audio, taxa)
                    fim = time.monotonic() + len(audio) / taxa + 0.5
                    while time.monotonic() < fim and sd.get_stream().active:
                        if self._parar.is_set():
                            sd.stop()
                            break
                        time.sleep(0.02)
                elif self._sapi:
                    self._sapi.Speak(frase, 1)  # assíncrono
                    while not self._sapi.WaitUntilDone(50):
                        if self._parar.is_set():
                            self._sapi.Speak("", 3)  # assíncrono + limpa a fila
                            break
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


def alarme() -> None:
    """Três bipes para timers e lembretes."""
    for _ in range(3):
        bipe(True)
        time.sleep(0.12)
