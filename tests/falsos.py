"""Peças falsas para testar o laço da Morrigan sem microfone, voz nem cérebro de verdade."""

from __future__ import annotations

import queue
import threading

from morrigan.app import Morrigan
from morrigan.executor import Executor


class VozFalsa:
    pode_falar_de_outra_thread = True

    def __init__(self, interromper_apos: int | None = None) -> None:
        self.falas: list[str] = []
        self.falando = threading.Event()
        self._interromper_apos = interromper_apos  # simula o atalho depois de N falas

    def falar(self, texto: str) -> None:
        self.falas.append(texto)

    def foi_interrompida(self) -> bool:
        return self._interromper_apos is not None and len(self.falas) >= self._interromper_apos

    def parar(self) -> None:
        pass


class CerebroFalso:
    """Devolve as respostas da lista, na ordem: (comando ou None, resposta)."""

    modelo = "falso"

    def __init__(self, respostas) -> None:
        self.respostas = list(respostas)
        self.frases: list[str] = []
        self.fatos: list[list[str]] = []   # lembranças recebidas em cada pergunta
        self.sugestao = None
        self.sugestoes = {}                # frase -> sugestão de lembrança devolvida junto

    def disponivel(self) -> bool:
        return True

    def pensar(self, frase, fatos=None):
        self.frases.append(frase)
        self.fatos.append(list(fatos or []))
        self.sugestao = self.sugestoes.get(frase)
        return self.respostas.pop(0)

    def pensar_em_fluxo(self, frase, fatos=None, ao_falar=lambda f: None):
        cmd, resposta = self.pensar(frase, fatos)
        if cmd is None:
            from morrigan.voz import dividir_frases
            for f in dividir_frases(resposta):
                ao_falar(f)
        return cmd, resposta

    def tarefa(self, instrucao, texto):
        return texto

    def modo_jogo(self, ligar, leve=""):
        self.modelo = leve if ligar else "falso"
        return self.modelo

    def aquecer(self):
        pass


class MicFalso:
    def limpar(self) -> None:
        pass


def montar_morrigan(cfg, pasta, apps=(), voz=None, cerebro=None, respostas_usuario=()) -> Morrigan:
    """Morrigan sem carregar modelos; respostas_usuario = o que você 'fala' quando ela pergunta."""
    m = Morrigan.__new__(Morrigan)
    m.cfg = cfg
    m.bipe = m.alarme = lambda *a, **k: None
    m.acordar = threading.Event()
    m.pedido_atalho = m.sair = False
    m.ultima_fala = ""
    m.silencio_ate = None
    m.bandeja = None
    m.avisos = queue.Queue()
    m.voz = voz or VozFalsa()
    m.cerebro = cerebro or CerebroFalso([])
    m.tem_cerebro = True
    m.apps = list(apps)
    m.mic = MicFalso()
    respostas = list(respostas_usuario)
    m._ouvir = lambda espera: respostas.pop(0) if respostas else ""
    m.executor = Executor(cfg, m.apps, m._perguntar, m._avisar,
                          arquivo_agenda=pasta / "lembretes.json", arquivo_memoria=pasta / "memoria.json")
    m.executor.llm = m.cerebro.tarefa
    m.executor.nucleo = m
    m._trava_cerebro = threading.Lock()
    from morrigan.jogo import ControladorJogo, MemoriaPlaca
    m.jogo = ControladorJogo(cfg, m.cerebro, m._trava_cerebro, verificar=lambda lista: "",
                             memoria=MemoriaPlaca, total=lambda: 8 * 2**30, em_fundo=lambda f: None)
    return m
