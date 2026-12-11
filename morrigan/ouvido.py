"""Microfone, corte das falas e reconhecimento de voz (Whisper)."""

from __future__ import annotations

import collections
import logging
import queue
import re
import threading
import time
from collections.abc import Callable

import numpy as np

from .config import RAIZ, Config

log = logging.getLogger(__name__)

TAXA = 16000
QUADRO = 480  # 30 ms
# Numa pausa deste tamanho ela já começa a reconhecer; o fim da fala continua em silencio_fim.
ANTECIPAR = 0.3
# Só antecipa com voz suficiente: o nome sozinho ("Morrigan… abre o Chrome") ocuparia o processador
# e atrasaria o pedido (medido: +0,4 s).
VOZ_PARA_ANTECIPAR = 0.8
# Nem fala comprida (ditado): o reconhecimento à toa custaria mais do que ganha.
ANTECIPAR_ATE = 4.0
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
        self.esvaziar()

    def esvaziar(self) -> list[np.ndarray]:
        """Tira da fila tudo o que chegou até agora (e devolve)."""
        fora = []
        while True:
            try:
                fora.append(self._fila.get_nowait())
            except queue.Empty:
                return fora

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


# Fim da fala pelo Silero (E6): um quadro é silêncio se o volume é baixo OU se o Silero diz que não é voz
# (ventilador, música). Só termina mais cedo, nunca mais tarde. Roda só depois de o volume dizer "começou".
SILENCIO_SILERO = 0.15  # abaixo disto, não é voz
VOZ_SILERO = 0.5        # acima disto, é voz
VOZ_MINIMA = 0.25       # s de voz (pelo Silero) para valer como fala; menos é ruído: nem vai ao Whisper


_DETECTOR_FALHOU = False  # o Silero não carregou (ex.: sem onnxruntime): não tenta de novo a cada fala


def _novo_continuo() -> Callable[[np.ndarray], float] | None:
    global _DETECTOR_FALHOU
    if _DETECTOR_FALHOU:
        return None
    try:
        return DetectorContinuo().prob
    except Exception as e:
        _DETECTOR_FALHOU = True
        log.warning("detector de voz indisponível (%s): fim da fala só pelo volume", e)
        return None


def detector_da_config(cfg: Config) -> Callable[[], Callable[[np.ndarray], float] | None] | None:
    """Fábrica de detectores (um por fala, com o próprio estado) ou None (só volume)."""
    return _novo_continuo if cfg.fim_pela_voz else None


def aquecer_detector() -> bool:
    """Carrega o Silero (~0,2 s) na abertura, para não atrasar a primeira fala."""
    try:
        from faster_whisper.vad import get_vad_model
        get_vad_model()
        return True
    except Exception as e:
        log.warning("detector de voz não carregou (%s): fim da fala só pelo volume", e)
        return False


def _rms(q: np.ndarray) -> float:
    return float(np.sqrt(np.mean(q.astype(np.float32) ** 2))) if q.size else 0.0


class Cortador:
    """Separa as falas do ruído de fundo pelo volume."""

    def __init__(self, cfg: Config, ao_pausar: Callable[[np.ndarray], None] | None = None,
                 ao_retomar: Callable[[], None] | None = None,
                 detector: Callable[[], Callable[[np.ndarray], float]] | None = None) -> None:
        self.cfg = cfg
        self.detector = detector  # Silero (E6); None = só volume
        self._sem_voz = False  # a última "fala" era só barulho (descartada)
        self.ruido = 150.0  # estimativa do fundo, ajustada em tempo real
        self.ao_pausar = ao_pausar  # recebe o áudio até a pausa (float32)
        self.ao_retomar = ao_retomar  # você voltou a falar: o áudio da pausa não serve mais

    def _avisar(self, gancho, *args) -> None:
        if gancho is None:
            return
        try:
            gancho(*args)
        except Exception as e:
            log.warning("antecipar o reconhecimento falhou: %s", e)

    def _sem_fala(self, avisado: bool) -> None:
        if avisado:
            self._avisar(self.ao_retomar)  # o antecipado não vale mais
        return None

    def limiar(self) -> float:
        return float(self.cfg.limiar_fala) if self.cfg.limiar_fala > 0 else max(350.0, self.ruido * 3.0)

    def proxima_fala(self, fonte, *, espera_max: float | None = None,
                     pausar: threading.Event | None = None,
                     interromper: threading.Event | None = None) -> np.ndarray | None:
        """Espera alguém falar e devolve o áudio (float32) até o silêncio.

        None: estourou espera_max, acabou a fonte ou foi interrompido."""
        antes = collections.deque(maxlen=10)  # 300 ms antes do início
        altos = 0
        inicio = time.monotonic()
        vazios = 0
        while True:
            if interromper is not None and interromper.is_set():
                return None
            if espera_max is not None and time.monotonic() - inicio > espera_max + 5:
                return None  # microfone mudo: não fica preso esperando
            q = fonte.ler()
            if q is None:
                vazios += 1
                if isinstance(fonte, FonteArquivo) or vazios > 50:
                    return None
                continue
            vazios = 0
            if pausar is not None and pausar.is_set():
                antes.clear()
                continue
            r = _rms(q)
            if espera_max is not None and time.monotonic() - inicio > espera_max and not isinstance(fonte, FonteArquivo):
                return None
            antes.append(q)
            if r > self.limiar():
                altos += 1
                if altos >= 2:
                    audio = self.continuar_fala(fonte, list(antes), pausar=pausar, interromper=interromper)
                    if audio is None and self._sem_voz:  # era só barulho: continua esperando a voz
                        antes.clear()
                        altos = 0
                        continue
                    return audio
            else:
                altos = 0
                self.ruido = 0.95 * self.ruido + 0.05 * r

    def continuar_fala(self, fonte, inicio: list[np.ndarray], *,
                       pausar: threading.Event | None = None,
                       interromper: threading.Event | None = None) -> np.ndarray | None:
        """A fala já começou (quadros em 'inicio'): grava até o silêncio e devolve float32."""
        fala = list(inicio)
        silencio, vazios = 0, 0
        fim_silencio = int(self.cfg.silencio_fim * TAXA / QUADRO)
        antecipar = int(ANTECIPAR * TAXA / QUADRO)
        avisado = False
        # Quadros com voz; do pré-áudio só o fim (o da Vigia pode ter até 1 s, com o eco dela).
        voz = sum(1 for q in inicio[-10:] if _rms(q) >= self.limiar() * 0.7)
        maximo = int(15 * TAXA / QUADRO)
        prob = self._novo_detector()
        voz_silero = 0
        self._sem_voz = False
        for q in inicio:  # o pré-áudio aquece o contexto do Silero
            p, prob = self._prob(prob, q)
            voz_silero += p is not None and p >= VOZ_SILERO
        while True:
            if interromper is not None and interromper.is_set():
                return self._sem_fala(avisado)
            q = fonte.ler()
            if q is None:
                vazios += 1
                if isinstance(fonte, FonteArquivo) or vazios > 50:
                    if len(fala) > 10:
                        break
                    return self._sem_fala(avisado)
                continue
            vazios = 0
            if pausar is not None and pausar.is_set():
                continue
            fala.append(q)
            r = _rms(q)
            p, prob = self._prob(prob, q)
            voz_silero += p is not None and p >= VOZ_SILERO
            calado = r < self.limiar() * 0.7 or (p is not None and p < SILENCIO_SILERO)
            silencio = silencio + 1 if calado else 0
            voz += silencio == 0
            # Depois da pausa, até voz baixinha (acima do fundo) invalida o antecipado.
            # (Com o detector, barulho sem voz não conta como "voltou a falar".)
            if avisado and (silencio == 0 or (r >= max(self.ruido * 1.5, self.limiar() * 0.35)
                                              and (p is None or p >= SILENCIO_SILERO))):
                avisado = False
                self._avisar(self.ao_retomar)
            elif silencio == antecipar < fim_silencio and voz * QUADRO >= TAXA * VOZ_PARA_ANTECIPAR                     and len(fala) * QUADRO <= TAXA * ANTECIPAR_ATE:
                avisado = True
                self._avisar(self.ao_pausar, np.concatenate(fala).astype(np.float32) / 32768.0)
            if silencio >= fim_silencio or len(fala) >= maximo:
                break
        audio = np.concatenate(fala).astype(np.float32) / 32768.0
        if prob is not None and voz_silero * QUADRO < TAXA * VOZ_MINIMA:
            log.info("som sem voz (%.2fs pelo Silero): ignorado", voz_silero * QUADRO / TAXA)
            self._sem_voz = True
            return self._sem_fala(avisado)
        return audio if audio.size > TAXA * 0.3 else self._sem_fala(avisado)

    def _novo_detector(self) -> Callable[[np.ndarray], float] | None:
        if self.detector is None:
            return None
        try:
            return self.detector()  # pode ser None (detector indisponível)
        except Exception as e:
            log.warning("detector de voz indisponível (%s): fim da fala só pelo volume", e)
            return None

    @staticmethod
    def _prob(prob, q: np.ndarray) -> tuple[float | None, Callable | None]:
        """Probabilidade de voz do quadro; se o detector falhar, desliga-o nesta fala (só volume)."""
        if prob is None:
            return None, None
        try:
            return prob(q), prob
        except Exception as e:
            log.warning("detector de voz falhou (%s): esta fala termina só pelo volume", e)
            return None, None


class DetectorVoz:
    """Probabilidade de um quadro ser voz (Silero, que já vem com o faster-whisper)."""

    CONTEXTO = 4096  # ~0,25 s: com pouco contexto o Silero oscila entre as sílabas

    def __init__(self) -> None:
        self._modelo = None
        self._buf = np.zeros(self.CONTEXTO, np.float32)

    def prob(self, quadro: np.ndarray) -> float:
        if self._modelo is None:
            from faster_whisper.vad import get_vad_model
            self._modelo = get_vad_model()
        q = quadro.astype(np.float32) / 32768.0
        self._buf = np.concatenate([self._buf, q])[-self.CONTEXTO:]
        return float(np.ravel(self._modelo(self._buf))[-1])  # a janela mais recente


class DetectorContinuo:
    """Silero com memória entre quadros (para o fim da fala): cada janela de 512 amostras passa uma vez,
    e o estado (h, c) segue de uma para a outra. Medido na revisão: acha 3 a 5 vezes mais voz no meio do
    ruído que o DetectorVoz (que recomeça do zero a cada quadro) e custa ~0,1 ms por quadro."""

    JANELA, CONTEXTO = 512, 64

    def __init__(self) -> None:
        from faster_whisper.vad import get_vad_model
        self._sessao = get_vad_model().session
        self._h = np.zeros((1, 1, 128), np.float32)
        self._c = np.zeros((1, 1, 128), np.float32)
        self._ctx = np.zeros(self.CONTEXTO, np.float32)
        self._pend = np.zeros(0, np.float32)
        self._p = 0.0

    def prob(self, quadro: np.ndarray) -> float:
        self._pend = np.concatenate([self._pend, quadro.astype(np.float32) / 32768.0])
        while len(self._pend) >= self.JANELA:
            janela, self._pend = self._pend[:self.JANELA], self._pend[self.JANELA:]
            x = np.concatenate([self._ctx, janela])[None, :]
            saida, self._h, self._c = self._sessao.run(None, {"input": x, "h": self._h, "c": self._c})
            self._ctx = janela[-self.CONTEXTO:]
            self._p = float(np.ravel(saida)[-1])
        return self._p


class Disparo:
    """Decide quando você começou a falar por cima dela: voz + volume somando ~0,2 s.

    Tolera 2 quadros fracos seguidos (pausa entre sílabas); 3 seguidos zeram a contagem."""

    PROB = 0.5     # mínimo de "é voz" do detector (medido: ferramentas/teste_interromper.py)
    QUADROS = 7    # 7 × 30 ms ≈ 0,2 s de voz (+ o tempo do detector perceber: ~0,4 s no total)
    FALHAS = 2     # quadros fracos tolerados no meio

    def __init__(self, limiar_volume: Callable[[], float]) -> None:
        self.limiar_volume = limiar_volume
        # 1 s antes: guarda o "Espera," que vem antes de uma pausa.
        self._pre: collections.deque[np.ndarray] = collections.deque(maxlen=34)
        self._voz: list[np.ndarray] = []
        self._bons = self._falhas = 0
        self.antes: list[np.ndarray] = []  # pré-áudio + a voz que disparou

    def contexto(self, quadro: np.ndarray) -> None:
        """Áudio de antes de ela começar a falar: só pré-áudio, nunca conta para disparar."""
        self._pre.append(quadro)

    def zerar(self) -> None:
        self._pre.clear()
        self._voz, self.antes = [], []
        self._bons = self._falhas = 0

    def alimentar(self, quadro: np.ndarray, prob: float) -> bool:
        if prob >= self.PROB and _rms(quadro) > self.limiar_volume():
            self._voz.append(quadro)
            self._bons += 1
            self._falhas = 0
            if self._bons >= self.QUADROS:
                self.antes = list(self._pre) + self._voz
                return True
            return False
        if self._voz and self._falhas < self.FALHAS:
            self._voz.append(quadro)  # pausa curta no meio da fala
            self._falhas += 1
            return False
        self._pre.extend(self._voz)  # tosse curta / teclado: vira só pré-áudio
        self._pre.append(quadro)
        self._voz, self._bons, self._falhas = [], 0, 0
        return False


class Vigia:
    """Enquanto a Morrigan fala, ouve o microfone; se você falar por cima, cala e grava o pedido.

    Fora da fala não lê nada: o microfone é do laço principal."""

    PAUSA_ENTRE_FRASES = 0.5  # a fala em fluxo desliga 'falando' entre uma frase e outra

    def __init__(self, fonte, cortador: Cortador, falando: threading.Event, ligada: Callable[[], bool],
                 ao_disparar: Callable[[], None], prob_voz: Callable[[np.ndarray], float] | None = None,
                 trava: threading.Lock | None = None) -> None:
        self.fonte, self.cortador, self.falando = fonte, cortador, falando
        # A mesma trava com que a Voz desliga 'falando': disparar e acabar a fala não se cruzam.
        self.trava = trava or threading.Lock()
        self.ligada, self.ao_disparar = ligada, ao_disparar
        self.prob_voz = prob_voz or DetectorVoz().prob
        self._disparou = False
        self._pronto = threading.Event()
        self._audio: np.ndarray | None = None
        self._fim = False

    @property
    def disparou(self) -> bool:
        return self._disparou

    def vigiar_uma_vez(self) -> bool:
        """Vigia uma fala dela inteira. True se você interrompeu (o áudio sai em pegar())."""
        if self._disparou or not self.falando.is_set() or not self.ligada():
            return False
        d = Disparo(self.cortador.limiar)
        # O que ficou na fila antes de ela começar (você terminando o pedido, gente na sala) é velho:
        # vira só pré-áudio, senão ela se calaria logo na primeira palavra.
        esvaziar = getattr(self.fonte, "esvaziar", None)
        if esvaziar is not None:
            for q in esvaziar()[-34:]:
                d.contexto(q)
        while not self._fim:
            if not self.falando.is_set():
                # Fim de uma frase: espera a próxima sem ler o microfone (ele é do laço principal).
                if not self.falando.wait(self.PAUSA_ENTRE_FRASES):
                    return False
            if not self.ligada():  # ex.: modo jogo ligou no meio da fala
                return False
            q = self.fonte.ler()
            if q is None:
                continue
            if d.alimentar(q, self.prob_voz(q)):
                with self.trava:
                    if not self.falando.is_set():
                        continue  # ela já terminou: o que você diz agora é do laço principal
                    self._pronto.clear()
                    self._disparou = True
                    self.ao_disparar()
                log.info("você falou por cima: calando")
                try:
                    self._audio = self.cortador.continuar_fala(self.fonte, d.antes)
                finally:
                    self._pronto.set()
                return True
        return False

    def pegar(self, timeout: float = 20.0) -> np.ndarray | None:
        """Áudio do que você falou por cima (espera terminar de gravar). None se não houve."""
        if not self._disparou:
            return None
        self._pronto.wait(timeout)
        audio, self._audio = self._audio, None
        self._disparou = False
        return audio

    def _rodar(self) -> None:
        while not self._fim:
            if not self.falando.wait(0.1):
                continue
            try:
                if not self.vigiar_uma_vez():
                    time.sleep(0.05)  # desligada ou já disparou: não fica girando
            except Exception:
                log.exception("vigia")
                time.sleep(1)

    def iniciar(self) -> None:
        threading.Thread(target=self._rodar, daemon=True, name="vigia").start()

    def encerrar(self) -> None:
        self._fim = True


# Frases que o Whisper inventa em silêncio ou ruído (vêm das legendas de vídeos com que ele foi treinado),
# uma vez ou repetidas ("Obrigado. Obrigado.").
_FRASE = (r"(?:obrigad[oa]s?(?: (?:por|pela) (?:assistir|atencao|ver))?|tchau|ate a proxima|"
          r"inscrevase(?: no canal)?|legendas? (?:pela comunidade )?amara(?: org)?|legendado por .*|"
          r"amara org|morrigan com br)")
_ALUCINACAO = re.compile(rf"{_FRASE}(?: {_FRASE})*")
# O nome dela vem da dica de vocabulário: sozinho só é invenção se o áudio disser que não havia fala.
_SO_COM_AUDIO = re.compile(r"morrigan(?: morrigan)*")
# Chance de não haver fala (no_speech_prob do Whisper). Medido: silêncio e ruído que viraram texto
# deram 0,72 a 0,89; "obrigado" e "tchau" falados, 0,003 a 0,07.
SEM_FALA = 0.5


def alucinacao(texto: str, sem_fala: float | None = None) -> bool:
    """O texto inteiro é uma dessas frases inventadas (e não um pedido de verdade)?

    sem_fala: a chance de o áudio não ter fala; None (não sei) decide só pelo texto."""
    from .texto import normalizar
    t = normalizar(texto).replace("inscreva se", "inscrevase")
    if not t or (sem_fala is not None and sem_fala < SEM_FALA):
        return False  # vazio, ou o áudio tinha voz: foi você quem disse
    if _ALUCINACAO.fullmatch(t):
        return True
    return sem_fala is not None and _SO_COM_AUDIO.fullmatch(t) is not None


def nucleos_reais() -> int:
    """Núcleos reais do processador para o Whisper (o padrão dele usa só 4).

    Os lógicos (hyperthreading) quase não ajudam: medido 1,55 s com 6 e 1,54 s com 12."""
    import psutil
    n = psutil.cpu_count(logical=False) or (psutil.cpu_count() or 8) // 2
    return max(2, n)


class Transcritor:
    def __init__(self, cfg: Config) -> None:
        from faster_whisper import WhisperModel
        self.cfg = cfg
        self.dica = vocabulario(cfg)
        self.modelo = WhisperModel(cfg.modelo_ouvido, device="cpu", compute_type="int8",
                                   cpu_threads=nucleos_reais(),
                                   download_root=str(RAIZ / ".cache" / "whisper"))
        # Um reconhecimento por vez, na ordem; o antecipado na pausa fica em _antecipado.
        from concurrent.futures import ThreadPoolExecutor
        self._fila = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ouvido")
        self._trava = threading.Lock()
        self._antecipado: tuple[np.ndarray, object] | None = None
        self._ultimo = None  # o último antecipado mandado para a fila
        self.sem_fala: float | None = None  # chance de não haver fala no último reconhecido
        self.confianca: float | None = None  # média do avg_logprob do Whisper (0 = certeza; -1 ou menos = dúvida)

    def antecipar(self, audio: np.ndarray) -> None:
        """Começa a reconhecer na pausa: se a fala acabar ali, o texto já está (quase) pronto."""
        with self._trava:
            if self._ultimo is not None and not self._ultimo.done():
                return  # um por vez: em conversa com pausas não enfileira reconhecimentos à toa
            self._ultimo = self._fila.submit(self._reconhecer, audio)
            velho, self._antecipado = self._antecipado, (audio, self._ultimo)
        if velho is not None:
            velho[1].cancel()  # só cancela se ainda nem começou

    def descartar(self) -> None:
        """Você voltou a falar: o antecipado não vale mais."""
        with self._trava:
            velho, self._antecipado = self._antecipado, None
        if velho is not None:
            velho[1].cancel()

    def transcrever(self, audio: np.ndarray) -> str:
        texto, self.sem_fala, self.confianca = self._transcrever(audio)
        return texto

    def _transcrever(self, audio: np.ndarray) -> tuple[str, float | None, float | None]:
        with self._trava:
            antecipado, self._antecipado = self._antecipado, None
        if antecipado is not None:
            inicio, futuro = antecipado
            # Mesmo começo e só silêncio depois (o Cortador descarta se a voz voltar).
            if len(inicio) <= len(audio) and np.array_equal(audio[:len(inicio)], inicio):
                try:
                    return futuro.result()
                except Exception as e:
                    log.warning("reconhecimento antecipado falhou: %s", e)
            else:
                futuro.cancel()
        return self._fila.submit(self._reconhecer, audio).result()

    def _reconhecer(self, audio: np.ndarray) -> tuple[str, float | None, float | None]:
        segs, _ = self.modelo.transcribe(
            audio, language="pt", beam_size=3, condition_on_previous_text=False,
            initial_prompt=self.dica,
            vad_filter=False, without_timestamps=True,
        )
        segs = list(segs)
        chances = [p for s in segs if (p := getattr(s, "no_speech_prob", None)) is not None]
        logprobs = [p for s in segs if isinstance(p := getattr(s, "avg_logprob", None), (int, float))]
        # O trecho mais parecido com fala decide: um pedaço com voz basta para ser você.
        return (" ".join(s.text.strip() for s in segs).strip(), (min(chances) if chances else None),
                (sum(logprobs) / len(logprobs) if logprobs else None))
