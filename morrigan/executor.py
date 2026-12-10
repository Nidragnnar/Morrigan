"""Executor: transforma um Comando em ação no PC e na frase que a Morrigan fala."""

from __future__ import annotations

import logging
import os
import re
import time  # noqa: F401 (os testes antigos trocam time.sleep)
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import eventos, habilidades, pc, rotinas, seguranca
from .comandos import Comando
from .roteador import interpretar  # noqa: F401 (reexportado)
from .texto import normalizar, termo_da_frase  # noqa: F401
from .config import Config
from .habilidades.base import Contexto, Encerrar, achar_app_relendo  # noqa: F401 (Encerrar reexportado)
from .habilidades.navegacao import SITES  # noqa: F401 (reexportado)
from .falas import DIAS, MESES, data_falada, duracao_falada, hora_falada  # noqa: F401

log = logging.getLogger("morrigan.executor")

FRASE_DESLIGADA = "Essa habilidade está desligada no painel."
SEMPRE_PERMITIDO = frozenset({"encerrar", "cancelar_desligar"})

# Resultado de habilidade que quer dizer "não deu" (para o resumo da rotina).
_FALHA = frozenset({"abrir.nao_achou", "fechar.nao_aberto", "focar.nao_achou", "resultado.falha", "info.sem_internet",
                    "contas.sem_internet", "selecao.sem_cerebro", "morrigan.erro", "memoria.nao_achou"})
_FALHA_TEXTO = ("Não ", "Ainda não ", "Erro", "Preciso ")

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
        self.ultima_falha = False  # a última ação falhou? (E3)
        self.nucleo = None  # a Morrigan (voz, modo jogo...), quando roda de verdade
        # Tarefas de texto livre no cérebro (traduzir, resumir): llm(instrução, texto) -> texto.
        self.llm: Callable[[str, str], str] | None = None

    def achar_app_relendo(self, falado: str):
        return achar_app_relendo(self.contexto(), falado)

    def contexto(self) -> Contexto:
        self._estado["rodar_rotina"] = self.rodar_rotina
        return Contexto(self.cfg, self.apps, self.agenda, self.memoria, self.perguntar, self.confirmar,
                        self.avisar, self.relogio, self.llm, self.nucleo, self._estado)

    def personalizado(self, frase: str, profundidade: int = 0) -> str | None:
        """Rotinas e comandos do config ([rotinas] e [comandos]). None = não é personalizado."""
        nome = rotinas.achar(frase, self.cfg.rotinas)
        if nome is not None:
            return self.rodar_rotina(nome)
        resto = rotinas.pedido_de_rotina(frase)
        if resto is not None and self.cfg.rotinas:  # "roda a rotina de trabalho": a única parecida, perguntando
            nome = rotinas.parecida(resto, self.cfg.rotinas)
            if nome is None:
                return "Não conheço essa rotina."
            if not self.confirmar(f"Quer que eu rode a rotina {nome}?"):
                return "Tudo bem."
            return self.rodar_rotina(nome)
        for frase_cfg, alvo in self.cfg.comandos.items():
            if normalizar(frase) == normalizar(frase_cfg):
                return self._abrir_alvo(alvo)
        return None

    # ----- rotinas (E4) -----

    def rodar_rotina(self, nome: str) -> str:
        """Confirma uma vez o que é sensível e roda. Com a Morrigan de pé, roda em fundo e devolve ""
        (o resumo chega como aviso); sozinho (testes, painel antigo), roda aqui e devolve o resumo."""
        real = rotinas.achar(nome, self.cfg.rotinas)
        if real is None:
            return "Não conheço essa rotina."
        rodando = getattr(self.nucleo, "rotina", None)
        if rodando is not None:
            return f"Já estou rodando a rotina {rodando.plano.nome}."
        plano = rotinas.planejar(real, self.cfg.rotinas, comandos=self.cfg.comandos)
        conhecidas = set(habilidades.acoes())
        sensiveis = plano.sensiveis(conhecidas)
        if sensiveis and not self.confirmar(rotinas.pergunta_inicio(plano, sensiveis)):
            return "Tudo bem, não fiz nada."
        execucao = self.nova_execucao(plano)
        iniciar = getattr(self.nucleo, "iniciar_rotina", None)
        if iniciar is not None:
            return iniciar(execucao)
        return rotinas.resumo(plano, execucao.rodar())

    def nova_execucao(self, plano: rotinas.Plano) -> rotinas.Execucao:
        return rotinas.Execucao(plano, self.executar_passo,
                                lambda cmd: rotinas.ja_feito(cmd, self.apps, self.cfg.apelidos),
                                set(habilidades.acoes()), pausa=rotinas.PAUSA)

    def executar_passo(self, c: Comando) -> tuple[bool, str]:
        """Passo de rotina: (deu certo, texto). Não pergunta nada no meio (a confirmação foi no início)."""
        if c.acao == rotinas.COMANDO:  # um comando seu ([comandos])
            texto = self._abrir_alvo(c.alvo)
            return not texto.startswith("Não achei"), texto
        ok, texto, ev = self._executar(c, falar=False, voz=True, passo=True)
        if not ok:
            return False, texto
        chave = getattr(ev, "chave", "")
        if chave == "abrir.nao_achou":
            return False, f"Não achei {ev.dados.get('nome') or c.alvo}."
        if chave in _FALHA or (isinstance(ev, str) and ev.startswith(_FALHA_TEXTO)):
            return False, texto
        if ev == "" and c.acao in ("pesquisar", "youtube", "spotify") and not c.alvo.strip():
            return False, ""  # perguntaria o que procurar; numa rotina ninguém responde
        return True, texto  # "" é sucesso calado (pausar a música, mudo, teclas...)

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
        return self._executar(c, falar, voz)[1]

    def _executar(self, c: Comando, falar: bool, voz: bool, passo: bool = False) -> tuple[bool, str, object]:
        """(rodou, frase, o que a habilidade devolveu). passo=True: passo de rotina, sem perguntas."""
        donos = habilidades.por_acao()
        self.ultimo_ok = False  # só vira True se a habilidade rodou (nem recusado, nem bloqueado, nem desligado)
        self.ultima_falha = True  # o pedido não deu certo? (E3: o próximo turno fica "atento")
        if voz and self._desligada(c, donos):
            log.info("habilidade desligada: %s", c)
            eventos.canal.publicar("assistant.command_finished", acao=c.acao, ok=False)
            return False, FRASE_DESLIGADA, None
        if c.acao == "rotina" and c.origem != "rotina":
            real = rotinas.achar(c.alvo, self.cfg.rotinas)
            if real is None and c.origem == "cerebro":  # "modo jogar": a única parecida (e ela pergunta antes)
                real = rotinas.parecida(c.alvo, self.cfg.rotinas)
            if real is None:  # o cérebro só escolhe rotina que existe
                return False, "Não conheço essa rotina.", None
            c = replace(c, alvo=real)
        risco = seguranca.avaliar(c, set(donos))
        if risco is seguranca.Risco.BLOQUEADO:
            log.info("bloqueado: %s", c)
            return False, seguranca.BLOQUEADO_FRASE, None
        if risco is seguranca.Risco.CONFIRMAR and not passo and not self.confirmar(seguranca.pergunta(c)):
            self.ultima_falha = False  # você disse "não": não é falha
            return False, seguranca.recusa(c), None
        eventos.canal.publicar("assistant.command_started", acao=c.acao)
        ok = False
        try:
            ctx = self.contexto()
            if passo:  # no meio da rotina ninguém é perguntado: "não" para tudo
                ctx = replace(ctx, perguntar=lambda p: "", confirmar=lambda p: False)
            ev = donos[c.acao].executar(c, ctx)
            r = self.persona.falar(ev, registrar=falar)
            ok = self.ultimo_ok = True
            self.ultima_falha = getattr(ev, "chave", "") in _FALHA or (isinstance(ev, str) and ev.startswith(_FALHA_TEXTO))
            return True, r, ev
        finally:
            eventos.canal.publicar("assistant.command_finished", acao=c.acao, ok=ok)
