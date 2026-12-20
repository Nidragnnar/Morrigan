"""Segurança: decide se uma ação executa direto, pede confirmação ou é bloqueada.

Depende da ação e de onde ela veio: "regra" (frase entendida pelas regras), "cerebro"
(escolhida pelo modelo), "rotina" (passo de uma rotina do config) ou "contexto" ("faz de novo",
"o contrário", "fecha ele": vale o risco das regras, mas o que é sensível sempre confirma). O cérebro nunca tem
acesso a terminal ou comando livre: só escolhe entre as ações que as habilidades conhecem."""

from __future__ import annotations

from enum import Enum

from .comandos import Comando
from .memoria import sensivel
from .texto import normalizar, segunda_pessoa


class Risco(Enum):
    LIVRE = "livre"
    CONFIRMAR = "confirmar"
    BLOQUEADO = "bloqueado"


L, C, B = Risco.LIVRE, Risco.CONFIRMAR, Risco.BLOQUEADO

# Ação -> risco por origem (regra, cérebro, rotina). O que não está aqui é livre.
# Rotina (E4): quem escreve é você, no config; o que pede confirmação pergunta uma vez no início.
_TABELA = {
    "desligar": (C, C, C),
    "reiniciar": (C, C, C),
    "fechar": (L, C, L),
    "fechar_janela": (L, C, L),        # Comando("janela", "fechar")
    "digitar": (L, C, L),
    "tecla": (L, C, L),
    "esquecer_tudo": (C, C, B),        # Comando("memoria_esquecer", "tudo")
    "cancelar_todos": (L, C, C),       # Comando("timer_cancelar", "todos"): pelas regras segue direto, como antes
    "encerrar": (L, B, B),
    # Ações sobre a própria Morrigan: só por pedido direto (antes da E1 o cérebro não as alcançava).
    "repetir": (L, B, B),
    "voz_ajuste": (L, B, L),
    "modo_jogo": (L, B, L),          # "prepara o PC para jogar"
    "nao_perturbe": (L, B, L),
    "diagnostico": (L, B, L),
    "primeiros_passos": (L, B, B),
    "reiniciar_morrigan": (L, B, B),
    "voz_aprender": (L, B, B),       # voz do dono: só você pedindo, nunca o cérebro ou uma rotina
    "voz_esquecer": (L, B, B),
    "voz_quem": (L, B, B),
    "ver_tela": (L, B, B),  # olhar a tela só quando você pede com a frase
    "rotina": (L, C, B),             # pelo cérebro: só nome que existe, e confirma
    # Memória (E3): nada é guardado sem "lembra que" ou um "sim".
    "memorizar": (L, C, B),
    "memoria_corrigir": (L, L, B),     # a habilidade sempre pergunta "Troco X por Y?"
    "esquecer_ultima": (L, C, B),      # Comando("memoria_esquecer", "ultima")
    "memoria_esquecer": (L, L, B),     # "esquece que...": numa rotina, não (E4)
    "memoria_pausar": (L, L, B),
}
_ORIGENS = {"regra": 0, "cerebro": 1, "rotina": 2}
# Por referência ("faz de novo" depois de bloquear a tela) estas nunca seguem direto.
_CONTEXTO_CONFIRMA = frozenset({"desligar", "reiniciar", "bloquear", "fechar_janela", "digitar", "tecla",
                                "memorizar", "memoria_corrigir", "esquecer_tudo", "esquecer_ultima",
                                "cancelar_todos"})

BLOQUEADO_FRASE = "Isso eu não faço por aqui."


def _chave(cmd: Comando) -> str:
    alvo = normalizar(cmd.alvo)  # o cérebro pode mandar "Tudo", " todos "...
    if cmd.acao == "janela" and alvo == "fechar":
        return "fechar_janela"
    if cmd.acao == "memoria_esquecer" and alvo == "tudo":
        return "esquecer_tudo"
    if cmd.acao == "memoria_esquecer" and alvo == "ultima":
        return "esquecer_ultima"
    if cmd.acao == "timer_cancelar" and alvo == "todos":
        return "cancelar_todos"
    return cmd.acao


def avaliar(cmd: Comando, conhecidas: set[str]) -> Risco:
    if cmd.acao not in conhecidas:
        return B
    if cmd.acao in ("memorizar", "memoria_corrigir") and cmd.origem != "regra" and sensivel(cmd.alvo):
        return B  # o cérebro nunca oferece guardar senha, documento, dinheiro ou saúde
    chave = _chave(cmd)
    niveis = _TABELA.get(chave)
    if cmd.origem == "contexto":
        if chave == "encerrar":
            return B
        nivel = niveis[0] if niveis else L
        return C if nivel is L and chave in _CONTEXTO_CONFIRMA else nivel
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
        "rotina": f"Quer que eu rode a rotina {cmd.alvo}?",
        "memorizar": f"Quer que eu guarde que {segunda_pessoa(cmd.alvo)}?",
        "esquecer_ultima": "Quer que eu esqueça o que você acabou de falar?",
    }.get(chave, "Tem certeza?")


def recusa(cmd: Comando) -> str:
    """O que falar quando a confirmação não vem."""
    return "Tudo bem, não apaguei nada." if _chave(cmd) == "esquecer_tudo" else "Tudo bem, cancelei."
