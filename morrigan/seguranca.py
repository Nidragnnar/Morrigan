"""Segurança: decide se uma ação executa direto, pede confirmação ou é bloqueada.

Depende da ação e de onde ela veio: "regra" (frase entendida pelas regras), "cerebro"
(escolhida pelo modelo) ou "rotina" (passo de uma rotina do config). O cérebro nunca tem
acesso a terminal ou comando livre: só escolhe entre as ações que as habilidades conhecem."""

from __future__ import annotations

from enum import Enum

from .comandos import Comando


class Risco(Enum):
    LIVRE = "livre"
    CONFIRMAR = "confirmar"
    BLOQUEADO = "bloqueado"


L, C, B = Risco.LIVRE, Risco.CONFIRMAR, Risco.BLOQUEADO

# Ação -> risco por origem (regra, cérebro, rotina). O que não está aqui é livre.
_TABELA = {
    "desligar": (C, C, B),
    "reiniciar": (C, C, B),
    "fechar": (L, C, L),
    "fechar_janela": (L, C, L),        # Comando("janela", "fechar")
    "digitar": (L, C, L),
    "tecla": (L, C, L),
    "esquecer_tudo": (C, C, B),        # Comando("memoria_esquecer", "tudo")
    "cancelar_todos": (L, C, B),       # Comando("timer_cancelar", "todos"): pelas regras segue direto, como antes
    "encerrar": (L, B, B),
}
_ORIGENS = {"regra": 0, "cerebro": 1, "rotina": 2}

BLOQUEADO_FRASE = "Isso eu não faço por aqui."


def _chave(cmd: Comando) -> str:
    if cmd.acao == "janela" and cmd.alvo == "fechar":
        return "fechar_janela"
    if cmd.acao == "memoria_esquecer" and cmd.alvo == "tudo":
        return "esquecer_tudo"
    if cmd.acao == "timer_cancelar" and cmd.alvo == "todos":
        return "cancelar_todos"
    return cmd.acao


def avaliar(cmd: Comando, conhecidas: set[str]) -> Risco:
    if cmd.acao not in conhecidas:
        return B
    niveis = _TABELA.get(_chave(cmd))
    if niveis is None:
        return L
    return niveis[_ORIGENS.get(cmd.origem, 1)]  # origem estranha: trata como cérebro


def pergunta(cmd: Comando) -> str:
    chave = _chave(cmd)
    if chave in ("desligar", "reiniciar"):
        return f"Quer mesmo {chave} o computador?"
    return {
        "fechar": f"Quer mesmo que eu feche {cmd.alvo}?",
        "fechar_janela": "Quer mesmo que eu feche esta janela?",
        "digitar": "Quer que eu digite isso?",
        "tecla": f"Quer que eu aperte {cmd.alvo}?",
        "esquecer_tudo": "Quer que eu esqueça tudo o que sei sobre você?",
        "cancelar_todos": "Quer cancelar todos os lembretes?",
    }.get(chave, "Tem certeza?")


def recusa(cmd: Comando) -> str:
    """O que falar quando a confirmação não vem."""
    return "Tudo bem, não apaguei nada." if _chave(cmd) == "esquecer_tudo" else "Tudo bem, cancelei."
