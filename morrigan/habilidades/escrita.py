"""Escrita: ditado, teclas faladas e o texto selecionado (ler, traduzir, resumir)."""

from __future__ import annotations

import re

from .. import pc
from ..comandos import IDIOMAS, TECLAS, Comando, _resto_original
from .base import PARAR, Contexto, Evento, Habilidade, Regra


def _ditado(t: str, original: str) -> Comando | None:
    # Digita o texto falado (com acentos) na janela em foco.
    m = re.match(r"^(?:digit[ae]|digitar|escrev[ae]|escrever)\b\s*(.*)$", t)
    if m and m.group(1):
        return Comando("digitar", _resto_original(original, m.group(1)))
    return None


def _selecao(t: str, original: str):
    # Texto selecionado: ler, traduzir, resumir.
    if re.fullmatch(r"(?:le|leia|ler|le pra mim|leia pra mim|le em voz alta)(?: (?:isso|isto|o texto(?: selecionado)?|o que (?:esta|ta) selecionado|o que (?:eu )?selecionei|esse texto|pra mim))*", t):
        return Comando("ler_selecao")
    m = re.match(r"^(?:traduz\w*|traduza)(?: (?:isso|isto|esse texto|o texto(?: selecionado)?))?(?: (?:para|pro|pra|em) (?:o )?(\w+))?$", t)
    if m:
        idioma = IDIOMAS.get(m.group(1) or "", "")
        if m.group(1) and not idioma:
            return PARAR  # idioma desconhecido: o cérebro responde
        return Comando("traduzir", idioma)
    if re.fullmatch(r"(?:resum\w*|faz um resumo|faca um resumo)(?: (?:disso|isso|isto|desse texto|esse texto|este texto|do texto(?: selecionado)?|o que (?:eu )?selecionei|pra mim))*", t):
        return Comando("resumir")
    return None


def _teclas(t: str, original: str) -> Comando | None:
    # "aperta enter", "copia", "nova aba".
    tecla = re.sub(r"^(?:aperta|aperte|clica|pressiona)\s+(?:o |a |no |na )?(?:tecla )?(?=\S)", "aperta ", t)
    if tecla in TECLAS:
        return Comando("tecla", TECLAS[tecla])
    if tecla.startswith("aperta ") and tecla[7:] in TECLAS:
        return Comando("tecla", TECLAS[tecla[7:]])
    return None


def selecao(c: Comando, ctx: Contexto) -> str:
    """Lê, traduz ou resume o texto selecionado na janela em foco."""
    texto = pc.texto_selecionado()
    if not texto:
        return Evento("selecao.vazia", "Não tem nenhum texto selecionado. Selecione com o mouse e peça de novo.", direto=True)
    if c.acao == "ler_selecao":
        return Evento("selecao.lida", texto[:3000], conteudo=True)  # textos enormes: Ctrl+Alt+M faz ela calar
    if ctx.llm is None:
        return Evento("selecao.sem_cerebro", "Preciso do Ollama aberto para isso.", direto=True)
    if c.acao == "traduzir":
        idioma = c.alvo or "português"
        instrucao = f"Traduza o texto para {idioma}. Se ele já estiver em {idioma}, traduza para inglês."
        resultado = ctx.llm(instrucao, texto)
        pc.escrever_area(resultado)
        return Evento("selecao.traduzida", f"{resultado} . A tradução ficou na área de transferência.", conteudo=True)
    resumo = ctx.llm("Resuma o texto em português, em 2 ou 3 frases curtas para ler em voz alta.", texto)
    return Evento("selecao.resumida", resumo, conteudo=True)


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    if c.acao == "digitar":
        pc.digitar(c.alvo)
        return ""
    if c.acao == "tecla":
        pc.tecla(c.alvo)
        return ""
    return selecao(c, ctx)


ACOES = ("digitar", "ler_selecao", "traduzir", "resumir", "tecla")
REGRAS = (Regra(140, _ditado), Regra(160, _selecao), Regra(170, _teclas))
HABILIDADE = Habilidade("escrita", ACOES, REGRAS, executar)
