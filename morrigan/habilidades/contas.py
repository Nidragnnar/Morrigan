"""Contas e conversões: resolvidas aqui, exatas (o cérebro às vezes erra matemática)."""

from __future__ import annotations

import logging
import re

from ..comandos import Comando
from .base import Contexto, Habilidade, Regra

log = logging.getLogger("morrigan.habilidades")


def _conta(t: str, original: str) -> Comando | None:
    from ..calc import extrair
    expr = extrair(original)
    return Comando("calcular", expr) if expr else None


def _conversao(t: str, original: str) -> Comando | None:
    # "10 milhas em quilômetros", "converte 100 dólares em reais".
    from ..conversao import extrair
    conv = extrair(original)
    if conv:
        valor, de, para = conv
        return Comando("converter", f"{valor}|{de}|{para}")
    return None


def executar(c: Comando, ctx: Contexto) -> str:
    if c.acao == "converter":
        from .. import info
        from ..conversao import converter
        valor, de, para = c.alvo.split("|")
        try:
            return converter(float(valor), de, para, cotacao=info.preco_em_reais)
        except Exception as e:
            log.warning("conversão: %s", e)
            return "Não consegui buscar a cotação agora. Verifique a internet."
    from ..calc import extrair, responder
    # Vindo do cérebro, o alvo pode ser a conta em palavras.
    return responder(c.alvo if not re.search(r"[a-z]", c.alvo) else (extrair("quanto é " + c.alvo) or c.alvo))


HABILIDADE = Habilidade("contas", ("calcular", "converter"), (Regra(20, _conta), Regra(30, _conversao)), executar)
