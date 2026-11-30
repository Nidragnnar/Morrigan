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


def vocabulario(cfg: Config, limite: int = 240) -> str:
    """Dica para o Whisper: nomes fixos + apelidos, rotinas, comandos e cidade do usuário.

    Curta de propósito: dica longa demais faz o Whisper inventar essas palavras."""
    extras: list[str] = []
    for nome in [*cfg.apelidos, *cfg.rotinas, *cfg.comandos, cfg.cidade]:
        nome = nome.strip()
        if nome and nome.lower() not in VOCABULARIO.lower() and nome not in extras:
            extras.append(nome)
    texto = VOCABULARIO
    for nome in extras:
        if len(texto) + len(nome) + 2 > limite:
            break
        texto = texto.rstrip(".") + f", {nome}."
    return texto


def escolher_microfone(dispositivos: list[dict], nome: str) -> int | None:
    """Índice do microfone cujo nome contém 'nome' (None = padrão do Windows)."""
    if not nome.strip():
        return None
    n = nome.lower()
    for i, d in enumerate(dispositivos):
        if d.get("max_input_channels", 0) > 0 and n in d.get("name", "").lower():
            return i
    return None


class Microfone:
    """Fonte de áudio ao vivo: quadros int16 de 30 ms.

    Se ficar 3 s sem áudio (fone desconectado, troca de dispositivo), reabre sozinho."""

    SEM_AUDIO = 3.0

    def __init__(self, nome: str = "") -> None:
        self.nome = nome
        self._fila: queue.Queue[np.ndarray] = queue.Queue(maxsize=2000)
        self._stream = None
        self._ultimo = time.monotonic()
        self._tentativa = 0.0
        self.dispositivo = ""
        self._abrir()

    def _abrir(self) -> bool:
        import sounddevice as sd
        self._tentativa = time.monotonic()
        try:
            if self._stream is not None:
                try:
                    self._stream.close()
                except Exception:
                    pass
                self._stream = None
                # O PortAudio guarda a lista de dispositivos: reinicia para ver o fone de volta.
                sd._terminate()
                sd._initialize()
            indice = escolher_microfone(list(sd.query_devices()), self.nome)
            self._stream = sd.InputStream(samplerate=TAXA, channels=1, dtype="int16", device=indice,
                                          blocksize=QUADRO, callback=self._cb)
            self._stream.start()
            self.dispositivo = sd.query_devices(indice if indice is not None else sd.default.device[0])["name"]
            self._ultimo = time.monotonic()
            log.info("microfone: %s", self.dispositivo)
            return True
        except Exception as e:
            log.warning("sem microfone (%s); tento de novo em %.0f s", e, self.SEM_AUDIO)
            self._stream = None
            return False

    def _cb(self, dados, _frames, _tempo, _status) -> None:
        self._ultimo = time.monotonic()
        try:
            self._fila.put_nowait(dados[:, 0].copy())
        except queue.Full:
            pass

    @property
    def funcionando(self) -> bool:
        return self._stream is not None and time.monotonic() - self._ultimo < self.SEM_AUDIO

    def ler(self, timeout: float = 0.1) -> np.ndarray | None:
        try:
            return self._fila.get(timeout=timeout)
        except queue.Empty:
            agora = time.monotonic()
            if agora - self._ultimo > self.SEM_AUDIO and agora - self._tentativa > self.SEM_AUDIO:
                log.warning("microfone parou de mandar áudio; reabrindo")
                self._abrir()
            return None

    def limpar(self) -> None:
        while not self._fila.empty():
            self._fila.get_nowait()

    def fechar(self) -> None:
        if self._stream is not None:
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
            if espera_max is not None and time.monotonic() - inicio > espera_max + 5 and not falando:
                return None  # microfone mudo: não fica preso esperando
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
        self.dica = vocabulario(cfg)
        self.modelo = WhisperModel(cfg.modelo_ouvido, device="cpu", compute_type="int8",
                                   download_root=str(RAIZ / ".cache" / "whisper"))

    def transcrever(self, audio: np.ndarray) -> str:
        segs, _ = self.modelo.transcribe(
            audio, language="pt", beam_size=3, condition_on_previous_text=False,
            initial_prompt=self.dica,
            vad_filter=False, without_timestamps=True,
        )
        return " ".join(s.text.strip() for s in segs).strip()
