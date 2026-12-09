"""Rotinas: rodar uma rotina do config pelo nome (o cérebro só escolhe nomes que existem) e parar a que roda.

Quem planeja e roda os passos é morrigan/rotinas.py; quem guarda a rotina em andamento é a Morrigan (app)."""

from __future__ import annotations

import re

from ..comandos import Comando
from .base import Contexto, Habilidade, Regra

ACOES = ("rotina", "rotina_parar")

_PARAR = re.compile(r"(?:para|pare|parar|cancela|cancele|cancelar|interromp\w*|chega)\s+(?:(?:a|essa|esta)\s+)?rotina")


def _parar(t: str, original: str):
    return Comando("rotina_parar") if _PARAR.fullmatch(t) else None


def executar(c: Comando, ctx: Contexto) -> str:
    rodar = ctx.estado.get("rodar_rotina")
    if c.acao == "rotina_parar":
        parar = getattr(ctx.nucleo, "parar_rotina", None)
        return (parar() if parar else "") or "Nenhuma rotina está rodando."
    return rodar(c.alvo) if rodar else "Não conheço essa rotina."


REGRAS = (Regra(5, _parar),)
HABILIDADE = Habilidade("rotinas", ACOES, REGRAS, executar)
