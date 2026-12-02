"""Vigia: ouve você enquanto a Morrigan fala e a interrompe (E4)."""

import collections
import threading
import time

import numpy as np

from morrigan.config import Config
from morrigan.ouvido import QUADRO, Cortador, DetectorVoz, Disparo, Vigia

ALTO = np.full(QUADRO, 2000, np.int16)
BAIXO = np.full(QUADRO, 100, np.int16)
SILENCIO = np.zeros(QUADRO, np.int16)


def voz_falsa(q):
    """'Detector' de teste: é voz se o quadro for alto."""
    return 0.9 if np.abs(q).mean() > 1000 else 0.0


class FonteLista:
    """Quadros em ordem; quando acabam, a fala dela também acaba (desliga 'falando')."""

    def __init__(self, quadros, falando=None, ao_ler=None):
        self.quadros = collections.deque(quadros)
        self.falando = falando
        self.ao_ler = ao_ler
        self.lidos = 0

    def ler(self, timeout=0.1):
        if self.ao_ler:
            self.ao_ler(self.lidos)
        if not self.quadros:
            if self.falando is not None:
                self.falando.clear()
            return None
        self.lidos += 1
        return self.quadros.popleft()

    def limpar(self):
        pass


def _vigia(fonte, falando, ligada=lambda: True):
    chamadas = []
    v = Vigia(fonte, Cortador(Config()), falando, ligada, lambda: chamadas.append(1), prob_voz=voz_falsa)
    return v, chamadas


def test_disparo_precisa_de_voz_seguida():
    d = Disparo(lambda: 350.0)
    assert not any(d.alimentar(ALTO, 0.9) for _ in range(Disparo.QUADROS - 1))
    assert d.alimentar(ALTO, 0.9)


def test_disparo_ignora_baixo_ou_nao_voz():
    d = Disparo(lambda: 350.0)
    assert not any(d.alimentar(ALTO, 0.2) for _ in range(30))   # teclado: alto, mas não é voz
    assert not any(d.alimentar(BAIXO, 0.9) for _ in range(30))  # voz longe: baixo
    seq = ([d.alimentar(ALTO, 0.9) for _ in range(6)] + [d.alimentar(ALTO, 0.1) for _ in range(3)]
           + [d.alimentar(ALTO, 0.9) for _ in range(5)])
    assert not any(seq)  # tosse curta (0,2 s) e depois silêncio: zera a contagem


def test_disparo_tolera_pausa_entre_silabas():
    d = Disparo(lambda: 350.0)
    seq = ([d.alimentar(ALTO, 0.9) for _ in range(4)] + [d.alimentar(BAIXO, 0.3) for _ in range(2)]
           + [d.alimentar(ALTO, 0.9) for _ in range(3)])
    assert seq[-1] and not any(seq[:-1])
    assert len(d.antes) == 9  # a pausa fica no áudio


def test_disparo_guarda_o_comeco():
    d = Disparo(lambda: 350.0)
    for _ in range(4):
        d.alimentar(BAIXO, 0.0)
    for _ in range(Disparo.QUADROS):
        d.alimentar(ALTO, 0.9)
    assert len(d.antes) == 4 + Disparo.QUADROS  # pré-áudio + a voz que disparou


def test_continuar_fala_inclui_inicio():
    cfg = Config()
    fim = int(cfg.silencio_fim * 16000 / QUADRO)
    inicio = [np.full(QUADRO, 1000, np.int16)] * 10
    fonte = FonteLista([ALTO] * 20 + [SILENCIO] * (fim + 30))
    audio = Cortador(cfg).continuar_fala(fonte, inicio)
    assert audio is not None and audio.size == (10 + 20 + fim) * QUADRO
    assert abs(audio[0] - 1000 / 32768) < 1e-6


def test_vigia_dispara_cala_e_entrega_audio():
    falando = threading.Event()
    falando.set()
    fonte = FonteLista([SILENCIO] * 5 + [ALTO] * 15 + [SILENCIO] * 40)
    v, chamadas = _vigia(fonte, falando)
    assert v.vigiar_uma_vez() is True
    assert chamadas == [1] and v.disparou
    audio = v.pegar()
    assert audio is not None and audio.size >= 15 * QUADRO
    assert not v.disparou and v.pegar() is None


def test_vigia_desligada_nao_le():
    falando = threading.Event()
    falando.set()
    fonte = FonteLista([ALTO] * 30)
    v, chamadas = _vigia(fonte, falando, ligada=lambda: False)
    assert v.vigiar_uma_vez() is False
    assert fonte.lidos == 0 and chamadas == []


def test_vigia_nao_le_sem_fala():
    falando = threading.Event()
    fonte = FonteLista([ALTO] * 30)
    v, chamadas = _vigia(fonte, falando)
    assert v.vigiar_uma_vez() is False and fonte.lidos == 0


def test_vigia_sobrevive_pausa_entre_frases():
    falando = threading.Event()
    falando.set()

    def pausa(lidos):
        if lidos == 6 and not getattr(pausa, "feita", False):
            pausa.feita = True
            falando.clear()  # fim de uma frase...
            threading.Timer(0.2, falando.set).start()  # ...e começo da próxima

    fonte = FonteLista([ALTO] * 6 + [ALTO] * 4 + [SILENCIO] * 40, falando, ao_ler=pausa)
    v, chamadas = _vigia(fonte, falando)
    assert v.vigiar_uma_vez() is True and chamadas == [1]


def test_vigia_para_quando_ela_termina():
    falando = threading.Event()
    falando.set()
    fonte = FonteLista([ALTO] * 5, falando)  # acaba antes de 0,3 s de voz
    v, chamadas = _vigia(fonte, falando)
    t0 = time.monotonic()
    assert v.vigiar_uma_vez() is False
    assert chamadas == [] and time.monotonic() - t0 < 2


def test_vigia_em_thread():
    falando = threading.Event()
    fonte = FonteLista([ALTO] * 15 + [SILENCIO] * 40)
    v, chamadas = _vigia(fonte, falando)
    v.iniciar()
    try:
        falando.set()
        fim = time.monotonic() + 3
        while not chamadas and time.monotonic() < fim:
            time.sleep(0.01)
        assert chamadas == [1]
        assert v.pegar(timeout=3) is not None
    finally:
        v.encerrar()


def test_detector_real_silencio_e_ruido():
    det = DetectorVoz()
    assert det.prob(np.zeros(QUADRO, np.int16)) < 0.3
    rng = np.random.default_rng(1)
    assert max(det.prob((rng.standard_normal(QUADRO) * 3000).astype(np.int16)) for _ in range(20)) < 0.6


# ----- correções da revisão: corrida com o fim da fala e áudio velho na fila -----

def test_vigia_nao_dispara_depois_do_fim_da_fala():
    falando = threading.Event()
    falando.set()

    def acaba(lidos):
        if lidos == Disparo.QUADROS - 1:
            falando.clear()  # a fala dela acabou enquanto a vigia esperava o próximo quadro

    fonte = FonteLista([ALTO] * 40, ao_ler=acaba)
    v, chamadas = _vigia(fonte, falando)
    assert v.vigiar_uma_vez() is False
    assert chamadas == [] and not v.disparou
    assert fonte.lidos == Disparo.QUADROS  # não continuou gravando: o microfone é do laço principal


class FonteMic(FonteLista):
    """Como o Microfone: quadros que já estavam na fila antes de ela começar a falar."""

    def __init__(self, velhos, novos, falando):
        super().__init__(list(velhos) + list(novos), falando)
        self.velhos = len(velhos)

    def esvaziar(self):
        fora = [self.quadros.popleft() for _ in range(self.velhos)]
        self.velhos = 0
        return fora


def test_vigia_ignora_audio_velho_da_fila():
    falando = threading.Event()
    falando.set()
    fonte = FonteMic([ALTO] * 15, [SILENCIO] * 20, falando)  # você falou ANTES de ela começar
    v, chamadas = _vigia(fonte, falando)
    assert v.vigiar_uma_vez() is False and chamadas == []


def test_microfone_esvaziar():
    from morrigan.ouvido import Microfone
    m = Microfone.__new__(Microfone)
    import queue
    m._fila = queue.Queue()
    for _ in range(3):
        m._fila.put(ALTO)
    assert len(m.esvaziar()) == 3 and m._fila.empty()
