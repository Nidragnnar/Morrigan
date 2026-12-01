"""Tempo: pomodoro, timers, lembretes, alarmes, soneca, datas, hora e data."""

from __future__ import annotations

import re
from datetime import timedelta

from ..comandos import Comando, duracao
from ..falas import duracao_falada
from .base import Contexto, Habilidade, Regra


def _pomodoro(t: str, original: str) -> Comando | None:
    m = re.search(r"\b(?:comec\w*|inici\w*|lig\w*|faz\w*|bot\w*|poe|coloc\w*)?\s*(?:um |o )?pomodoro\b(?:\s+de\s+(.+))?", t)
    if m and not re.search(r"\b(?:cancel\w*|para|parar|desliga\w*)\b", t):
        return Comando("pomodoro", valor=(duracao(m.group(1)) if m.group(1) else None) or 1500)
    return None


def pomodoro(ctx: Contexto, foco: int, rodadas: int = 4, pausa: int = 300, pausa_longa: int = 900) -> str:
    """Agenda o ciclo inteiro: foco, pausa curta... e pausa longa no fim."""
    ctx.agenda.cancelar("pomodoro")  # um ciclo por vez
    t = ctx.relogio()
    for r in range(1, rodadas + 1):
        t += timedelta(seconds=foco)
        if r < rodadas:
            ctx.agenda.adicionar(t, f"Pomodoro: fim do foco {r} de {rodadas}. Pausa de "
                                    f"{duracao_falada(pausa)}.", tipo="aviso")
            t += timedelta(seconds=pausa)
            ctx.agenda.adicionar(t, f"Pomodoro: fim da pausa. Foco {r + 1} de {rodadas}.", tipo="aviso")
        else:
            ctx.agenda.adicionar(t, f"Pomodoro: ciclo completo! Pausa longa de {duracao_falada(pausa_longa)}.",
                                 tipo="aviso")
    return (f"Pomodoro começando: {rodadas} rodadas de {duracao_falada(foco)} de foco, com pausas de "
            f"{duracao_falada(pausa)}. Para parar, diga: cancela o pomodoro.")


def executar(c: Comando, ctx: Contexto) -> str:
    return pomodoro(ctx, int(c.valor or 1500))


ACOES = ("pomodoro",)
REGRAS = (Regra(40, _pomodoro),)
HABILIDADE = Habilidade("tempo", ACOES, REGRAS, executar)
