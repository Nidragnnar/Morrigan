"""Registro das habilidades: cada uma traz suas regras (com prioridade) e suas ações."""

from __future__ import annotations

from ..comandos import ACOES
from . import legado, contas, escrita, informacoes, memoria, morrigan, sistema, tempo
from .base import Etapa, Habilidade, Regra

# O legado vem primeiro: a habilidade nova que assume uma ação ganha dele.
TODAS: list[Habilidade] = [legado.HABILIDADE, sistema.HABILIDADE, contas.HABILIDADE, tempo.HABILIDADE, informacoes.HABILIDADE, memoria.HABILIDADE, morrigan.HABILIDADE, escrita.HABILIDADE]


def passos_em_ordem(todas: list[Habilidade] | None = None) -> list[Regra | Etapa]:
    """Regras e etapas de todas as habilidades pela prioridade (empate: ordem do registro)."""
    passos = [p for h in (TODAS if todas is None else todas) for p in h.regras]
    return sorted(passos, key=lambda p: p.prioridade)


def por_acao() -> dict[str, Habilidade]:
    return {a: h for h in TODAS for a in h.acoes}


def acoes() -> tuple[str, ...]:
    """Ações que o cérebro pode escolher: as antigas na ordem de sempre, as novas no fim."""
    ordem = {a: i for i, a in enumerate(ACOES)}
    return tuple(sorted(por_acao(), key=lambda a: ordem.get(a, len(ordem))))
