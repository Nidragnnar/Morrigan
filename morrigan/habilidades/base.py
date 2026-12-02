"""Peças de uma habilidade: regras que entendem a frase e a execução das ações."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from .. import pc
from ..comandos import Comando

log = logging.getLogger("morrigan.habilidades")


class Encerrar(Exception):
    """Pedido para fechar a própria Morrigan."""


@dataclass(frozen=True)
class Evento:
    """O que aconteceu, para a persona escolher a fala.

    padrao: a frase de sempre (intensidade sóbria e reserva se faltar fala no arquivo).
    direto: nunca recebe comentário. conteudo: padrao é conteúdo (não troca, só pode ganhar
    um comentário antes)."""
    chave: str
    padrao: str
    dados: dict = field(default_factory=dict)
    direto: bool = False
    conteudo: bool = False


# Frases de falha que calc, conversão, clima, notícias e música devolvem como texto.
_FALHAS = ("Não ", "Ainda não ", "Essas unidades não")


def conteudo(chave: str, texto: str) -> Evento:
    """Resultado em texto: conteúdo (pode ganhar comentário antes) ou, se for falha, fala direta."""
    if texto.startswith(_FALHAS):
        return Evento("resultado.falha", texto, direto=True)
    return Evento(chave, texto, conteudo=True)


# Uma regra devolve PARAR para encerrar a busca sem comando (a frase vai para o cérebro).
PARAR = object()


@dataclass(frozen=True)
class Regra:
    """funcao(t, original): t = frase normalizada (já preparada); original = como foi falada."""
    prioridade: int
    funcao: Callable[[str, str], Any]  # Comando, None (segue) ou PARAR


@dataclass(frozen=True)
class Etapa:
    """Passo que transforma a frase para as regras seguintes (ex.: tira o "bom dia")."""
    prioridade: int
    funcao: Callable[[str], str]


@dataclass
class Contexto:
    """O que as habilidades podem usar. nucleo = a Morrigan (voz, modo jogo...), None nos testes."""
    cfg: Any
    apps: list
    agenda: Any
    memoria: Any
    perguntar: Callable[[str], str]
    confirmar: Callable[[str], bool]
    avisar: Callable[[str], None]
    relogio: Callable[[], datetime] = datetime.now
    llm: Callable[[str, str], str] | None = None
    nucleo: Any = None
    estado: dict = field(default_factory=dict)  # o que precisa durar entre um pedido e outro


def achar_app_relendo(ctx: Contexto, falado: str):
    """Não achou o programa: relê o Menu Iniciar (algo pode ter sido instalado) e tenta de novo.

    Relê no máximo uma vez por minuto (a leitura leva ~2 s)."""
    agora = time.monotonic()
    if agora - ctx.estado.get("apps_relidos", -1e9) < 60:
        return None
    ctx.estado["apps_relidos"] = agora
    try:
        novos = pc.listar_apps()
    except Exception as e:
        log.warning("reler programas: %s", e)
        return None
    if novos:
        log.info("programas relidos: %d -> %d", len(ctx.apps), len(novos))
        ctx.apps[:] = novos  # mesma lista: quem guardou a referência vê os novos
    return pc.achar_app(falado, ctx.apps, ctx.cfg.apelidos)


def _sem_execucao(cmd: Comando, ctx: Contexto) -> str:
    raise NotImplementedError(cmd.acao)


@dataclass(frozen=True)
class Habilidade:
    nome: str
    acoes: tuple[str, ...] = ()
    regras: tuple[Regra | Etapa, ...] = ()
    executar: Callable[[Comando, Contexto], str] = field(default=_sem_execucao)
