"""Janelas: maximizar/minimizar/fechar a janela em foco, alternar e trazer um programa para a frente."""

from __future__ import annotations

import re

from .. import pc
from ..comandos import Comando, _limpar_alvo
from .base import Contexto, Evento, Habilidade, Regra, achar_app_relendo


def _janelas(t: str, original: str) -> Comando | None:
    m = re.fullmatch(r"(maximiz\w*|minimiz\w*|fech\w*)(?: (?:essa|esta|a|aquela) janela| isso| a janela| essa| esta)?", t)
    if m and (m.group(0) != m.group(1) or not m.group(1).startswith("fech")):
        modo = "maximizar" if m.group(1).startswith("maxim") else ("minimizar" if m.group(1).startswith("minim") else "fechar")
        return Comando("janela", modo)
    if re.search(r"\b(?:troc\w*|alter\w*|mud\w*) de janela\b|\bjanela anterior\b|^alt tab$", t):
        return Comando("alternar_janela")
    m = re.match(r"^(?:mud\w*|vai|v[aá]|volt\w*|troc\w*|alterna\w*|mostr\w*|traz\w*)\s+(?:para|pra|pro|no|na)\s+(?:o |a )?(.+)$", t)
    if m:
        return Comando("focar", _limpar_alvo(m.group(1)))
    return None


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    if c.acao == "focar":
        achadas = pc.janelas_do(c.alvo, ctx.apps, ctx.cfg.apelidos)
        if achadas:
            pc.focar(achadas[0])
            return ""
        app = pc.achar_app(c.alvo, ctx.apps, ctx.cfg.apelidos) or achar_app_relendo(ctx, c.alvo)
        if app:  # não estava aberto: abre
            pc.abrir_app(app)
            return Evento("focar.abrindo", f"{app.nome} não estava aberto. Abrindo.", {"nome": app.nome})
        return Evento("focar.nao_achou", f"Não achei {c.alvo} aberto.", {"nome": c.alvo}, direto=True)
    if c.acao == "janela":
        hwnd = pc.janela_atual()
        if hwnd:
            pc.janela_mostrar(hwnd, c.alvo)
        return ""
    # alternar_janela
    pc.alternar_janela()
    return ""


ACOES = ("focar", "janela", "alternar_janela")
REGRAS = (Regra(240, _janelas),)
HABILIDADE = Habilidade("janelas", ACOES, REGRAS, executar)
