"""Sobre a própria Morrigan: não me perturbe, repetir, voz, modo jogo, versão, diagnóstico e reiniciar.

Quase tudo aqui mexe no núcleo (ctx.nucleo = a Morrigan rodando)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from ..comandos import Comando, duracao
from .base import Contexto, Habilidade, Regra


def _nao_perturbe(t: str, original: str) -> Comando | None:
    if re.fullmatch(r"(?:pode )?volt(?:a|ar)", t) or re.search(r"\b(?:pode voltar|desativ\w* o (?:nao perturbe|modo silencioso)|sai\w* do (?:nao perturbe|modo silencioso)|volta a me ouvir)\b", t):
        return Comando("nao_perturbe", valor=0)
    if re.search(r"\bnao (?:me )?perturb\w*\b|\bmodo silencioso\b|\bfica quiet\w*\b|\bsilencio total\b", t):
        return Comando("nao_perturbe", valor=duracao(t) or 3600)
    return None


def executar(c: Comando, ctx: Contexto) -> str:
    n = ctx.nucleo
    if n is None:  # sem a Morrigan rodando (testes do executor)
        return "Ainda não sei fazer isso."
    if c.acao == "nao_perturbe":
        if not c.valor:
            n.silencio_ate = None
            n._estado("esperando")
            return "Voltei. Pode me chamar."
        n.silencio_ate = datetime.now() + timedelta(seconds=int(c.valor))
        from ..agenda import hora_curta
        return (f"Certo, não vou atender pelo nome até as {hora_curta(n.silencio_ate)}. "
                f"Lembretes só na tela. Para me chamar, use o atalho.")
    raise NotImplementedError(c.acao)


ACOES = ("nao_perturbe",)
REGRAS = (Regra(130, _nao_perturbe),)
HABILIDADE = Habilidade("morrigan", ACOES, REGRAS, executar)
