"""Microfone, corte das falas e reconhecimento de voz (Whisper)."""

from __future__ import annotations

import collections
import logging
import queue
import threading
import time

import numpy as np

from .config import RAIZ, Config

log = logging.getLogger(__name__)

TAXA = 16000
QUADRO = 480  # 30 ms
# Palavras que ajudam o Whisper a acertar a grafia de nomes.
VOCABULARIO = "Morrigan. Chrome, YouTube, Discord, Steam, Spotify, VS Code."


class Microfone:
    """Fonte de áudio ao vivo: quadros int16 de 30 ms."""

    def __init__(self) -> None:
        import sounddevice as sd
        self._fila: queue.Queue[np.ndarray] = queue.Queue(maxsize=2000)
        self._stream = sd.InputStream(samplerate=TAXA, channels=1, dtype="int16",
                                      blocksize=QUADRO, callback=self._cb)
        self._stream.start()

    def _cb(self, dados, _frames, _tempo, _status) -> None:
        try:
            self._fila.put_nowait(dados[:, 0].copy())
        except queue.Full:
            pass

    def ler(self, timeout: float = 0.1) -> np.ndarray | None:
        try:
            return self._fila.get(timeout=timeout)
        except queue.Empty:
            return None

    def limpar(self) -> None:
        while not self._fila.empty():
            self._fila.get_nowait()

    def fechar(self) -> None:
        self._stream.stop()
        self._stream.close()


class FonteArquivo:
    """Fonte de teste: toca um áudio (int16, 16 kHz) quadro a quadro, com silêncio em volta."""

    def __init__(self, audio: np.ndarray, silencio_s: float = 1.5) -> None:
        pad = np.zeros(int(TAXA * silencio_s), np.int16)
        tudo = np.concatenate([pad, audio.astype(np.int16), pad])
        self._quadros = collections.deque(tudo[i:i + QUADRO] for i in range(0, len(tudo), QUADRO))

    def ler(self, timeout: float = 0.1) -> np.ndarray | None:
        return self._quadros.popleft() if self._quadros else None

    def limpar(self) -> None:
        pass


def _rms(q: np.ndarray) -> float:
    return float(np.sqrt(np.mean(q.astype(np.float32) ** 2))) if q.size else 0.0


class Cortador:
    """Separa as falas do ruído de fundo pelo volume."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.ruido = 150.0  # estimativa do fundo, ajustada em tempo real

    def limiar(self) -> float:
        return float(self.cfg.limiar_fala) if self.cfg.limiar_fala > 0 else max(350.0, self.ruido * 3.0)

    def proxima_fala(self, fonte, *, espera_max: float | None = None,
                     pausar: threading.Event | None = None,
                     interromper: threading.Event | None = None) -> np.ndarray | None:
        """Espera alguém falar e devolve o áudio (float32) até o silêncio.

        None: estourou espera_max, acabou a fonte ou foi interrompido."""
        antes = collections.deque(maxlen=10)  # 300 ms antes do início
        fala: list[np.ndarray] = []
        falando, altos, silencio = False, 0, 0
        fim_silencio = int(self.cfg.silencio_fim * TAXA / QUADRO)
        maximo = int(15 * TAXA / QUADRO)
        inicio = time.monotonic()
        vazios = 0
        while True:
            if interromper is not None and interromper.is_set():
                return None
            q = fonte.ler()
            if q is None:
                vazios += 1
                if isinstance(fonte, FonteArquivo) or vazios > 50:
                    if falando and len(fala) > 10:
                        break
                    return None
                continue
            vazios = 0
            if pausar is not None and pausar.is_set():
                antes.clear()
                continue
            r = _rms(q)
            if not falando:
                if espera_max is not None and time.monotonic() - inicio > espera_max and not isinstance(fonte, FonteArquivo):
                    return None
                antes.append(q)
                if r > self.limiar():
                    altos += 1
                    if altos >= 2:
                        falando, fala = True, list(antes)
                else:
                    altos = 0
                    self.ruido = 0.95 * self.ruido + 0.05 * r
            else:
                fala.append(q)
                silencio = silencio + 1 if r < self.limiar() * 0.7 else 0
                if silencio >= fim_silencio or len(fala) >= maximo:
                    break
        audio = np.concatenate(fala).astype(np.float32) / 32768.0
        return audio if audio.size > TAXA * 0.3 else None


class Transcritor:
    def __init__(self, cfg: Config) -> None:
        from faster_whisper import WhisperModel
        self.cfg = cfg
        self.modelo = WhisperModel(cfg.modelo_ouvido, device="cpu", compute_type="int8",
                                   download_root=str(RAIZ / ".cache" / "whisper"))

    def transcrever(self, audio: np.ndarray) -> str:
        segs, _ = self.modelo.transcribe(
            audio, language="pt", beam_size=3, condition_on_previous_text=False,
            initial_prompt=VOCABULARIO,
            vad_filter=False, without_timestamps=True,
        )
        return " ".join(s.text.strip() for s in segs).strip()
