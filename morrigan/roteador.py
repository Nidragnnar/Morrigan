"""Roteador: prepara a frase e passa pelas regras das habilidades, na ordem de prioridade."""

from __future__ import annotations

import re
from dataclasses import replace

from . import habilidades
from .comandos import Comando, ativacao
from .habilidades.base import PARAR, Etapa, Regra
from .texto import normalizar, termo_da_frase, trecho_original

# Preparo da frase (antes de qualquer habilidade).
PREPARO = [
    Etapa(0, lambda t: re.sub(r"\bpresquis", "pesquis", t)),  # erro comum do reconhecimento
    Etapa(1, lambda t: re.sub(r"^(?:por favor|pfv|voce pode|pode|consegue|quero que voce|queria que voce)\s+", "", t)),
    Etapa(2, lambda t: re.sub(r"\s+por favor$", "", t)),
]

# Ações cujo alvo volta com acentos: a Morrigan fala "música", não "musica".
REACENTUAR = ("pesquisar", "youtube", "spotify", "abrir", "fechar", "focar")


def ordenar(passos: list[Regra | Etapa]) -> list[Regra | Etapa]:
    """Preparo + regras das habilidades, pela prioridade."""
    return sorted(PREPARO + list(passos), key=lambda p: p.prioridade)


def rotear(texto: str, passos: list[Regra | Etapa], ordenados: bool = False) -> Comando | None:
    t = normalizar(texto)
    for p in passos if ordenados else ordenar(passos):
        if isinstance(p, Etapa):
            t = p.funcao(t)
            if not t:
                return None
            continue
        cmd = p.funcao(t, texto)
        if cmd is PARAR:
            return None
        if cmd is not None:
            return cmd
    return None


_PASSOS: list[Regra | Etapa] | None = None


def interpretar(texto: str) -> Comando | None:
    """Tenta entender a frase com regras fixas. None = deixa para o cérebro."""
    global _PASSOS
    if _PASSOS is None:
        _PASSOS = ordenar(habilidades.passos_em_ordem())
    c = rotear(texto, _PASSOS, ordenados=True)
    if c and c.alvo and c.acao in REACENTUAR:
        c = replace(c, alvo=trecho_original(texto, c.alvo))
    return c


def corrigir_comando_do_cerebro(cmd: Comando | None, resposta: str, frase: str) -> tuple[Comando | None, str]:
    """Conserta escolhas tortas do modelo pequeno antes de executar."""
    if cmd is None:
        return cmd, resposta
    if cmd.acao in ("pesquisar", "youtube") and not cmd.alvo:
        return Comando(cmd.acao, termo_da_frase(frase)), resposta  # esqueceu o termo: usa a frase
    if cmd.acao == "pesquisar" and re.search(r"\byoutube\b", normalizar(cmd.alvo)):
        termo = re.sub(r"(?i)\s*\b(?:no |na )?youtube\b\s*", " ", cmd.alvo).strip()
        return Comando("youtube", termo), resposta  # "música animada youtube" era para o YouTube
    if cmd.acao == "calcular" and not re.search(r"\d", cmd.alvo):
        return None, resposta  # escolheu "calcular" sem a conta: fala a resposta do próprio cérebro
    return cmd, resposta


# Confiança mínima do Whisper (avg_logprob) quando o nome veio só "parecido" ("Morigan"): abaixo disso,
# provavelmente foi TV, música ou outra pessoa. O nome escrito certo sempre vale.
CONFIANCA_MINIMA = -1.0


def acordou(texto: str, palavras: list[str], confianca: float | None) -> tuple[bool, str]:
    """Como remover_ativacao, para a escuta de fundo: nome parecido com o Whisper em dúvida não acorda."""
    chamou, resto, exato = ativacao(texto, palavras)
    if not chamou or exato:
        return chamou, resto
    if confianca is not None and confianca < CONFIANCA_MINIMA:
        return False, texto.strip()
    # Nome só parecido ("Morgana chegou atrasada"): vale se foi chamado (vírgula ou ponto depois),
    # se é só o nome, ou se o resto é um pedido que ela entende.
    i = texto.find(resto) if resto else -1
    antes = texto[:i].rstrip() if i > 0 else ""
    if not resto or (antes and antes[-1] in ",.!?:;"):
        return chamou, resto
    if interpretar(resto) is not None:
        return chamou, resto
    return False, texto.strip()
