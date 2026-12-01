"""Sistema: encerrar a Morrigan, desligar/reiniciar/bloquear o PC, área de trabalho e print."""

from __future__ import annotations

import re

from ..comandos import Comando
from .base import Contexto, Encerrar, Habilidade, Regra


def _encerrar(t: str, original: str) -> Comando | None:
    # Encerrar a própria Morrigan.
    if re.fullmatch(r"(?:pode )?(?:encerrar|desligar|fechar|dormir|descansar)(?: a)?(?: morrigan| voce)?|tchau(?: morrigan)?|ate mais", t):
        return Comando("encerrar")
    return None


def executar(c: Comando, ctx: Contexto) -> str:
    if c.acao == "encerrar":
        raise Encerrar
    raise NotImplementedError(c.acao)


HABILIDADE = Habilidade("sistema", ("encerrar",), (Regra(10, _encerrar),), executar)
