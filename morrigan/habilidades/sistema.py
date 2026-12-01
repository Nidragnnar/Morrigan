"""Sistema: encerrar a Morrigan, desligar/reiniciar/bloquear o PC, área de trabalho e print."""

from __future__ import annotations

import re

from .. import pc
from ..comandos import Comando
from .base import Contexto, Encerrar, Habilidade, Regra


def _encerrar(t: str, original: str) -> Comando | None:
    # Encerrar a própria Morrigan.
    if re.fullmatch(r"(?:pode )?(?:encerrar|desligar|fechar|dormir|descansar)(?: a)?(?: morrigan| voce)?|tchau(?: morrigan)?|ate mais", t):
        return Comando("encerrar")
    return None


def _print(t: str, original: str) -> Comando | None:
    if re.search(r"\b(?:tir\w*|faz\w*|bat\w*) (?:um |uma )?(?:print|captura|screenshot|foto da tela)\b|^print(?: da tela)?$", t):
        return Comando("print")
    return None


def executar(c: Comando, ctx: Contexto) -> str:
    if c.acao == "encerrar":
        raise Encerrar
    if c.acao == "print":
        pc.print_tela()
        return "Print salvo na pasta Imagens, Screenshots."
    raise NotImplementedError(c.acao)


ACOES = ("encerrar", "print")
REGRAS = (Regra(10, _encerrar), Regra(150, _print))
HABILIDADE = Habilidade("sistema", ACOES, REGRAS, executar)
