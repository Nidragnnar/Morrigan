"""Fala da Morrigan (Piper local ou voz do Windows) e bipes."""

from __future__ import annotations

import logging
import os
import re
import shutil
import threading
import time
from pathlib import Path

import numpy as np
import sounddevice as sd

from .config import Config

log = logging.getLogger(__name__)

# Fala frase a frase: a primeira começa a tocar antes de sintetizar o resto.
_FIM_FRASE = re.compile(r"(?<=[.!?…])\s+")


def _pasta_ascii(pasta: Path, nome: str) -> str:
    """O espeak-ng (das vozes Piper e Kokoro) não abre pasta com acento no Windows: cai num caminho da
    máquina onde foi compilado e fecha a Morrigan. Com acento, usa uma cópia dos dados em
    ProgramData/Morrigan/espeak/<nome>/espeak-ng-data (o nome curto 8.3 não serve: o Kokoro o
    desfaz de volta para o nome longo). 'nome' leva a versão do pacote, para não usar dados velhos."""
    s = str(pasta)
    if s.isascii():
        return s
    base = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Morrigan" / "espeak"
    destino = base / nome / "espeak-ng-data"
    if not destino.is_dir():
        tmp = base / (nome + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(pasta, tmp / "espeak-ng-data")
        shutil.rmtree(base / nome, ignore_errors=True)
        tmp.rename(base / nome)  # inteira ou nada
    return str(destino)


def limpar_para_fala(texto: str) -> str:
    """Tira emojis e símbolos que a voz leria errado (o modelo às vezes põe 🌊 mesmo proibido)."""
    texto = "".join(c for c in texto if c.isalnum() or c.isspace() or c in ".,!?;:'\"%$°ºª()-–—…/@#&+=*")
    return re.sub(r"\s+", " ", texto).strip()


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
    ultimo_texto = ""  # o que ela falou por último (para reconhecer o próprio eco)
    trava = threading.Lock()  # a vigia só dispara com 'falando' ligado de verdade (ver Vigia)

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
                from importlib.metadata import version

                import espeakng_loader
                from kokoro_onnx import Kokoro
                from kokoro_onnx.config import EspeakConfig
                dados = EspeakConfig(data_path=_pasta_ascii(Path(espeakng_loader.get_data_path()),
                                                             "kokoro-" + version("espeakng-loader")))
                self._kokoro = Kokoro(str(cfg.kokoro_modelo), str(cfg.kokoro_vozes), espeak_config=dados)
            except Exception as e:  # sem modelo: cai para a Piper
                log.warning("Kokoro indisponível (%s); usando Piper.", e)
                motor = "piper"
        if motor == "piper":
            try:
                from importlib.metadata import version

                from piper import PiperVoice
                from piper.phonemize_espeak import ESPEAK_DATA_DIR
                self._piper = PiperVoice.load(cfg.piper_modelo,
                                              espeak_data_dir=_pasta_ascii(ESPEAK_DATA_DIR, "piper-" + version("piper-tts")))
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
        self._sapi.Rate = int(max(-10, min(10, round((self.cfg.voz_velocidade - 1) * 10))))
        self._sapi.Volume = int(max(0, min(100, 100 * self.cfg.voz_volume)))

    def sintetizar(self, texto: str) -> tuple[np.ndarray, int]:
        """Áudio int16 mono da frase (Piper ou Kokoro), já com velocidade e volume ajustados."""
        vel, vol = self.cfg.voz_velocidade, self.cfg.voz_volume
        if self._kokoro:
            audio, taxa = self._kokoro.create(texto, voice=self.cfg.kokoro_voz,
                                              speed=self.cfg.kokoro_velocidade * vel, lang="pt-br")
            return (np.clip(audio * vol, -1, 1) * 32767).astype(np.int16), taxa
        if self._piper is None:
            raise RuntimeError("nenhuma voz neural carregou (Piper/Kokoro); só a voz do Windows está disponível")
        from piper.config import SynthesisConfig
        conf = SynthesisConfig(length_scale=self.cfg.piper_lentidao / vel)
        partes, taxa = [], 22050
        for ch in self._piper.synthesize(texto, conf):
            partes.append(ch.audio_int16_array)
            taxa = ch.sample_rate
        audio = np.concatenate(partes) if partes else np.zeros(0, np.int16)
        if vol != 1.0:
            audio = np.clip(audio.astype(np.float32) * vol, -32768, 32767).astype(np.int16)
        return audio, taxa

    def ajustar(self, como: str) -> None:
        """'devagar', 'rapido', 'baixo' ou 'alto': muda e salva no config.toml."""
        from .config import salvar_valor
        c = self.cfg
        if como in ("devagar", "rapido"):
            c.voz_velocidade = round(min(1.6, max(0.6, c.voz_velocidade + (0.15 if como == "rapido" else -0.15))), 2)
            salvar_valor("voz", "velocidade", c.voz_velocidade)
        else:
            c.voz_volume = round(min(2.0, max(0.25, c.voz_volume + (0.25 if como == "alto" else -0.25))), 2)
            salvar_valor("voz", "volume", c.voz_volume)
        if self._sapi:  # voz do Windows: Rate -10..10, Volume 0..100
            self._sapi.Rate = int(max(-10, min(10, round((c.voz_velocidade - 1) * 10))))
            self._sapi.Volume = int(max(0, min(100, 100 * c.voz_volume)))

    def parar(self) -> None:
        """Corta a fala no meio (atalho apertado enquanto ela fala)."""
        self._parar.set()

    @property
    def pode_falar_de_outra_thread(self) -> bool:
        """A voz do Windows (COM) só funciona na thread que a criou; Piper/Kokoro em qualquer uma."""
        return self._sapi is None

    def foi_interrompida(self) -> bool:
        """True se a última fala foi cortada pelo atalho (vale até a próxima fala começar)."""
        return self._parar.is_set()

    def falar(self, texto: str) -> None:
        texto = limpar_para_fala(texto)
        if not re.search(r"\w", texto):
            return  # só símbolos (ex.: um emoji sozinho): nada a falar
        print(f"Morrigan: {texto}")
        self.ultimo_texto = texto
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
            with self.trava:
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
