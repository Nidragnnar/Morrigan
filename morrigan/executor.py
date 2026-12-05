"""Executor: transforma um Comando em ação no PC e na frase que a Morrigan fala."""

from __future__ import annotations

import logging
import os
import re
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import eventos, habilidades, pc, seguranca
from .comandos import Comando
from .roteador import interpretar
from .texto import normalizar, termo_da_frase  # noqa: F401
from .config import Config
from .habilidades.base import Contexto, Encerrar, achar_app_relendo  # noqa: F401 (Encerrar reexportado)
from .habilidades.navegacao import SITES  # noqa: F401 (reexportado)
from .falas import DIAS, MESES, data_falada, duracao_falada, hora_falada  # noqa: F401

log = logging.getLogger("morrigan.executor")

FRASE_DESLIGADA = "Essa habilidade está desligada no painel."
SEMPRE_PERMITIDO = frozenset({"encerrar", "cancelar_desligar"})

SIM = {"sim", "pode", "confirmo", "confirma", "isso", "claro", "manda", "pode sim", "sim pode", "com certeza"}


class Executor:
    """Executa um Comando e devolve a frase que a Morrigan fala.

    perguntar(frase) fala a frase e devolve o que o usuário respondeu ("" se nada).
    avisar(frase) é chamado (de outra thread) quando um timer ou lembrete vence.
    arquivo_agenda: onde guardar timers/lembretes (None = só na memória, para testes)."""

    def __init__(self, cfg: Config, apps: list[pc.App], perguntar: Callable[[str], str],
                 avisar: Callable[[str], None] = lambda frase: None,
                 arquivo_agenda=None, relogio: Callable[[], datetime] = datetime.now,
                 arquivo_memoria=None) -> None:
        from .agenda import Agenda
        from .memoria import Memoria
        self.cfg, self.apps, self.perguntar, self.avisar = cfg, apps, perguntar, avisar
        self.relogio = relogio
        self.agenda = Agenda(arquivo_agenda, avisar, relogio)
        self.memoria = Memoria(arquivo_memoria)
        from .persona import Persona
        self.persona = Persona(cfg, relogio)  # escolhe como ela fala cada resultado
        self.persona.nome_usuario = self.memoria.nome
        self._estado: dict = {}  # estado das habilidades (ex.: última releitura do Menu Iniciar)
        self.ultimo_ok = False  # a última ação foi feita de verdade? (entra no contexto do E1)
        self.nucleo = None  # a Morrigan (voz, modo jogo...), quando roda de verdade
        # Tarefas de texto livre no cérebro (traduzir, resumir): llm(instrução, texto) -> texto.
        self.llm: Callable[[str, str], str] | None = None

    def achar_app_relendo(self, falado: str):
        return achar_app_relendo(self.contexto(), falado)

    def contexto(self) -> Contexto:
        return Contexto(self.cfg, self.apps, self.agenda, self.memoria, self.perguntar, self.confirmar,
                        self.avisar, self.relogio, self.llm, self.nucleo, self._estado)

    def personalizado(self, frase: str, profundidade: int = 0) -> str | None:
        """Rotinas e comandos do config ([rotinas] e [comandos]). None = não é personalizado."""
        t = normalizar(frase)
        t = re.sub(r"^(?:ativ\w*|liga\w*|inici\w*|faz\w*|execut\w*|rod\w*)\s+(?:o |a )?", "", t)
        for nome, passos in self.cfg.rotinas.items():
            if t == normalizar(nome) and profundidade < 2:
                falhas = []
                for passo in passos:
                    sub = self.personalizado(passo, profundidade + 1)
                    if sub is None:
                        cmd = interpretar(passo)
                        if cmd is not None:
                            cmd = replace(cmd, origem="rotina")
                        if cmd is None or seguranca.avaliar(cmd, set(habilidades.acoes())) is seguranca.Risco.BLOQUEADO:
                            falhas.append(passo)
                            continue
                        try:
                            if self.executar(cmd, falar=False) == FRASE_DESLIGADA:
                                falhas.append(passo)
                        except Exception as e:
                            log.warning("rotina %s, passo %r: %s", nome, passo, e)
                            falhas.append(passo)
                    time.sleep(0.3)  # dá tempo de cada programa abrir
                if falhas:
                    return f"Rotina {nome} feita, mas não entendi: {'; '.join(falhas)}."
                return f"Rotina {nome} pronta."
        for frase_cfg, alvo in self.cfg.comandos.items():
            if normalizar(frase) == normalizar(frase_cfg):
                return self._abrir_alvo(alvo)
        return None

    def _abrir_alvo(self, alvo: str) -> str:
        """Abre site, pasta, arquivo ou programa (comandos personalizados)."""
        if re.match(r"^https?://", alvo):
            pc.abrir_site(alvo)
            return "Abrindo."
        caminho = Path(os.path.expandvars(os.path.expanduser(alvo)))
        if caminho.exists():
            os.startfile(caminho)
            return "Abrindo."
        app = pc.achar_app(alvo, self.apps, self.cfg.apelidos)
        if app:
            pc.abrir_app(app)
            return f"Abrindo {app.nome}."
        return f"Não achei {alvo}. Confira o caminho no config."

    def confirmar(self, pergunta: str) -> bool:
        r = normalizar(self.perguntar(pergunta))
        return r in SIM or r.startswith("sim")

    def _descrever(self, item) -> str:
        from .habilidades.tempo import descrever
        return descrever(item, self.relogio())

    def _desligada(self, c: Comando, donos: dict) -> bool:
        """Módulo desligado no painel (E5c): só pedidos de voz; o que já está marcado continua."""
        dono = donos.get(c.acao)
        if dono is None or dono.nome not in getattr(self.cfg, "habilidades_desligadas", ()):
            return False
        if c.acao in SEMPRE_PERMITIDO or (c.acao == "memoria_esquecer" and c.alvo == "ultima"):
            return False  # fechar, cancelar desligamento e o "esquece..." nunca ficam presos
        return True

    def executar(self, c: Comando, falar: bool = True, voz: bool = True) -> str:
        """falar=False: o resultado não é dito (passo de rotina) e não entra no histórico da persona.
        voz=False: pedido do painel, que não obedece às habilidades desligadas (só a voz obedece)."""
        donos = habilidades.por_acao()
        self.ultimo_ok = False  # só vira True se a habilidade rodou (nem recusado, nem bloqueado, nem desligado)
        if voz and self._desligada(c, donos):
            log.info("habilidade desligada: %s", c)
            eventos.canal.publicar("assistant.command_finished", acao=c.acao, ok=False)
            return FRASE_DESLIGADA
        risco = seguranca.avaliar(c, set(donos))
        if risco is seguranca.Risco.BLOQUEADO:
            log.info("bloqueado: %s", c)
            return seguranca.BLOQUEADO_FRASE
        if risco is seguranca.Risco.CONFIRMAR and not self.confirmar(seguranca.pergunta(c)):
            return seguranca.recusa(c)
        eventos.canal.publicar("assistant.command_started", acao=c.acao)
        ok = False
        try:
            r = self.persona.falar(donos[c.acao].executar(c, self.contexto()), registrar=falar)
            ok = self.ultimo_ok = True
            return r
        finally:
            eventos.canal.publicar("assistant.command_finished", acao=c.acao, ok=ok)
