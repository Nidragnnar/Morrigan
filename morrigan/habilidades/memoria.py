"""Memória: guardar, listar e esquecer o que você conta para a Morrigan."""

from __future__ import annotations

import re

from ..comandos import Comando, _trecho_original
from ..texto import normalizar
from .base import Contexto, Evento, Habilidade, Regra


def _memoria(t: str, original: str) -> Comando | None:
    # "lembra que eu ...", "meu nome é ...", "o que você sabe sobre mim", "esquece que ...".
    # "lembra que" às vezes sai "lembrei que" no reconhecimento.
    m = re.match(r"^(?:lembr(?:a|e|ei)|guard[ae]|anot[ae]|grav[ae]|memoriz[ae])(?: (?:se|ai|isso))?\s+(?:que|isso|disso)\s+(.+)$", t)
    if m:
        return Comando("memorizar", _trecho_original(original, m.group(1)))
    m = re.match(r"^(?:o )?meu nome (?:e|eh)\s+(.+)$", t)
    if m:
        return Comando("memorizar", "Meu nome é " + _trecho_original(original, m.group(1)))
    if re.search(r"\bo que (?:voce|vc) (?:sabe|lembra|guardou) (?:sobre|de) mim\b|\bo que (?:voce|vc) sabe de mim\b", t):
        return Comando("memoria_listar")
    m = re.match(r"^esquec\w*\s+(?:(tudo)(?: (?:sobre|de) mim)?|(?:que|o que|isso de|sobre)\s+(.+))$", t)
    if m:
        return Comando("memoria_esquecer", "tudo" if m.group(1) else _trecho_original(original, m.group(2)))
    return None


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    if c.acao == "memorizar":
        if not ctx.memoria.adicionar(c.alvo):
            return Evento("memoria.ja_sabia", "Isso eu já sabia.")
        nome = ctx.memoria.nome()
        if normalizar(c.alvo).startswith("meu nome e") and nome:
            return Evento("memoria.nome", f"Prazer, {nome}. Vou lembrar.")
        return Evento("memoria.guardou", "Pode deixar, vou lembrar.")
    if c.acao == "memoria_listar":
        fatos = ctx.memoria.textos()
        if not fatos:
            return Evento("memoria.vazia", "Ainda não sei nada sobre você. Diga, por exemplo: lembra que eu gosto de café.")
        return Evento("memoria.lista", "Eu sei que: " + "; ".join(fatos[:8]) + "."
                      + (f" E mais {len(fatos) - 8}." if len(fatos) > 8 else ""), conteudo=True)
    # memoria_esquecer ("tudo" já foi confirmado pela segurança)
    fora = ctx.memoria.esquecer(c.alvo)
    if not fora:
        return Evento("memoria.nao_achou", "Não achei isso na minha memória.", direto=True)
    if len(fora) == 1:
        return Evento("memoria.esqueceu", "Esqueci.")
    return Evento("memoria.esqueceu", f"Esqueci {len(fora)} coisas.", conteudo=True)  # a contagem fica


ACOES = ("memorizar", "memoria_listar", "memoria_esquecer")
REGRAS = (Regra(70, _memoria),)
HABILIDADE = Habilidade("memoria", ACOES, REGRAS, executar)
