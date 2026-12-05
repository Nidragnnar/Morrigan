"""Sistema: encerrar a Morrigan, desligar/reiniciar/bloquear o PC, área de trabalho e print."""

from __future__ import annotations

import re

from .. import pc
from ..comandos import Comando
from .base import Contexto, Encerrar, Evento, Habilidade, Regra


def _encerrar(t: str, original: str) -> Comando | None:
    # Encerrar a própria Morrigan.
    if re.fullmatch(r"(?:pode )?(?:encerrar|desligar|fechar|dormir|descansar)(?: a)?(?: morrigan| voce)?|tchau(?: morrigan)?|ate mais", t):
        return Comando("encerrar")
    return None


def _print(t: str, original: str) -> Comando | None:
    if re.search(r"\b(?:tir\w*|faz\w*|bat\w*) (?:um |uma )?(?:print|captura|screenshot|foto da tela)\b"
                 r"|^print\w*(?: (?:a |da )?tela| isso)?$|^captur\w* (?:a |da )?tela(?: inteira)?$", t):
        return Comando("print")
    return None


def _energia(t: str, original: str) -> Comando | None:
    # Desligar / reiniciar o PC (exigem confirmação).
    if re.search(r"cancel\w* (?:o )?(?:desligamento|reinicio|desligar)", t):
        return Comando("cancelar_desligar")
    if re.search(r"\b(?:deslig\w*|apag\w*)\b.*\b(?:pc|computador|maquina)\b", t):
        return Comando("desligar")
    if re.search(r"\breinici\w*\b.*\b(?:pc|computador|maquina)\b", t):
        return Comando("reiniciar")
    if re.search(r"\bbloque\w*\b.*\b(?:pc|computador|tela|maquina)\b", t):
        return Comando("bloquear")
    return None


def _area_de_trabalho(t: str, original: str) -> Comando | None:
    if re.search(r"\bminimiz\w* tudo\b|\bmostr\w* a area de trabalho\b", t):
        return Comando("area_de_trabalho")
    return None


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    a = c.acao
    if a == "encerrar":
        raise Encerrar
    if a == "print":
        pc.print_tela()
        return Evento("print.ok", "Print salvo na pasta Imagens, Screenshots.")
    if a == "area_de_trabalho":
        pc.area_de_trabalho()
        return ""
    if a == "bloquear":
        pc.bloquear()
        return ""
    if a in ("desligar", "reiniciar"):
        verbo = "reiniciar" if a == "reiniciar" else "desligar"  # a confirmação vem da segurança
        pc.desligar(reiniciar=a == "reiniciar", segundos=60)
        return Evento("energia.agendado", f"Vou {verbo} em um minuto. Se mudar de ideia, diga: cancelar desligamento.",
                      {"verbo": verbo})
    # cancelar_desligar
    if pc.cancelar_desligar():
        return Evento("energia.cancelado", "Cancelado.")
    return Evento("energia.nada", "Não havia nada agendado.", direto=True)


ACOES = ("encerrar", "print", "desligar", "reiniciar", "bloquear", "cancelar_desligar", "area_de_trabalho")
REGRAS = (Regra(10, _encerrar), Regra(150, _print), Regra(190, _energia), Regra(230, _area_de_trabalho))
HABILIDADE = Habilidade("sistema", ACOES, REGRAS, executar)
