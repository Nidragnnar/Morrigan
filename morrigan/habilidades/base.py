"""Peças de uma habilidade: regras que entendem a frase e a execução das ações."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from ..comandos import Comando


@dataclass(frozen=True)
class Regra:
    """funcao(t, original): t = frase normalizada (já preparada); original = como foi falada."""
    prioridade: int
    funcao: Callable[[str, str], Comando | None]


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


def _sem_execucao(cmd: Comando, ctx: Contexto) -> str:
    raise NotImplementedError(cmd.acao)


@dataclass(frozen=True)
class Habilidade:
    nome: str
    acoes: tuple[str, ...] = ()
    regras: tuple[Regra | Etapa, ...] = ()
    executar: Callable[[Comando, Contexto], str] = field(default=_sem_execucao)
