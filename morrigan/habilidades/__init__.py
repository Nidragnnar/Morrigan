"""Registro das habilidades: cada uma traz suas regras (com prioridade) e suas ações."""

from __future__ import annotations

from ..comandos import ACOES
from . import (computador, contas, escrita, informacoes, janelas, memoria, midia, morrigan, navegacao, rotinas,
               sistema, tela, tempo)
from .base import Etapa, Habilidade, Regra

# A ordem só desempata regras de mesma prioridade.
TODAS: list[Habilidade] = [
    sistema.HABILIDADE, contas.HABILIDADE, tempo.HABILIDADE, informacoes.HABILIDADE, memoria.HABILIDADE,
    morrigan.HABILIDADE, escrita.HABILIDADE, midia.HABILIDADE, janelas.HABILIDADE, navegacao.HABILIDADE,
    computador.HABILIDADE, rotinas.HABILIDADE, tela.HABILIDADE,
]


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
