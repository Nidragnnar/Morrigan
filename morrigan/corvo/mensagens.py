"""Mensagens que chegam ao corvo (uma linha JSON por evento): tudo é conferido antes de usar."""

from __future__ import annotations

import json

from ..eventos import NOMES

MAXIMO = 1024
OBRIGATORIOS = {"assistant.state_changed": "estado", "assistant.game_mode_changed": "ligado"}
ESTADOS = frozenset({"esperando", "ouvindo", "pensando", "falando", "jogo"})
# campo -> conferência do valor
CAMPOS = {
    "estado": lambda v: isinstance(v, str) and v in ESTADOS,
    "ligado": lambda v: isinstance(v, bool),
    "ok": lambda v: isinstance(v, bool),
    "acao": lambda v: isinstance(v, str) and len(v) <= 64,
    "tipo": lambda v: isinstance(v, str) and len(v) <= 64,
}


def validar(linha: str) -> dict | None:
    """Devolve só o evento conhecido com os campos conhecidos; qualquer coisa estranha vira None."""
    if len(linha.encode("utf-8", "replace")) > MAXIMO:
        return None
    try:
        dado = json.loads(linha)
    except ValueError:
        return None
    if not isinstance(dado, dict) or not isinstance(dado.get("evento"), str) or dado["evento"] not in NOMES:
        return None
    limpo = {"evento": dado["evento"]}
    for campo, ok in CAMPOS.items():
        if campo in dado:
            if not ok(dado[campo]):
                return None
            limpo[campo] = dado[campo]
    if OBRIGATORIOS.get(limpo["evento"], "evento") not in limpo:
        return None
    return limpo
