"""Mídia: volume, mudo, tocar/pausar/pular, o que está tocando e busca no Spotify."""

from __future__ import annotations

import re

from .. import pc
from ..comandos import Comando, _limpar_alvo, _numero
from .base import Contexto, Evento, Habilidade, Regra, conteudo


def _volume(t: str, original: str) -> Comando | None:
    if re.search(r"\b(?:tir[ae]|tirar) o som\b|\bmut\w*\b|\bsilenci\w*\b|\bsem som\b", t) and "desmut" not in t:
        return Comando("mudo")
    if re.search(r"\bdesmut\w*|\bvolt[ae] o som\b|\bativ\w* o som\b|\bliga o som\b", t):
        return Comando("som")
    # "abaixa o som" também é volume.
    som = re.search(r"\b(?:aument\w*|sob[ae]|sub\w*|abaix\w*|diminu\w*|baix\w*|reduz\w*) (?:o |um pouco o )?som"
                    r"(?: (?:do (?:pc|computador)|um pouco|um pouquinho|em .+|(?:no|ao) maximo))?$"
                    r"|\b(?:poe|bota|coloca|deixa) o som (?:no|ao) maximo$", t)  # "baixa o som da Anitta" é download
    if "volume" in t or re.search(r"\b(?:mais|menos) alto\b", t) or som:
        n = _numero(t)
        if n is None and re.search(r"\b(?:no|ao|pro|pra o|para o) maximo$", t) and not re.search(r"\b(?:abaix|diminu|baix|reduz)", t):
            return Comando("volume_definir", valor=100)
        if re.search(r"\b(?:aument\w*|sub\w*|sob[ae]|mais alto|mais)\b", t):
            return Comando("volume_subir", valor=n or 10)
        if re.search(r"\b(?:diminu\w*|abaix\w*|baix\w*|reduz\w*|menos alto|menos)\b", t):
            return Comando("volume_descer", valor=n or 10)
        if n is not None:
            return Comando("volume_definir", valor=n)
    return None


def _midia(t: str, original: str) -> Comando | None:
    if re.search(r"\bproxima (?:musica|faixa|video)\b", t) or re.fullmatch(r"(?:proxima|pul\w*|avanc\w*|pass[ae])(?: (?:essa|esta|a|o)? ?(?:musica|faixa|video)?)?"
                                                                       r"|(?:pass[ae]|pul\w*|vai) (?:pra|para) (?:a )?proxima", t):
        return Comando("midia_proxima")
    if re.search(r"\b(?:musica|faixa) anterior\b|\bvolt[ae] a musica\b|\banterior\b", t):
        return Comando("midia_anterior")
    if re.fullmatch(r"(?:paus\w*|para|parar|continu\w*|play|toc\w*|retom\w*|despaus\w*)(?: (?:a|o)? ?(?:musica|video|som|midia|spotify))?"
                    r"|lig[ae] (?:a musica|o video|a midia)", t):
        return Comando("midia_pausar")
    return None


def _tocando_spotify(t: str, original: str) -> Comando | None:
    if re.search(r"\b(?:que|qual) (?:e )?(?:o nome (?:da|dessa|desta) |essa |esta )?musica(?: (?:e essa|e esta|esta tocando|ta tocando|tocando))?\b"
                 r"|\bo que (?:esta|ta) tocando\b|\bquem (?:canta|e o artista)\b", t) and not t.startswith(("toc", "pesquis", "procur")):
        return Comando("tocando")
    m = re.match(r"^(?:toc\w*|coloc\w*|bot\w*|pesquis\w*|procur\w*|busc\w*)\s+(.+?)\s+no spotify$", t)
    if m:
        return Comando("spotify", _limpar_alvo(m.group(1)))
    # "bota uma música" (ela pergunta o quê) e "toca Legião Urbana" sem dizer "no Spotify".
    if re.fullmatch(r"(?:toc\w*|bot\w*|coloc\w*|poe) (?:uma|um|alguma) (?:musica|som|coisa)|toca no spotify", t):
        return Comando("spotify")
    m = re.match(r"^toca (?!(?:a|o|as|os|essa|esta|esse|este|isso|isto|aqui|ai|agora|novamente|ela|ele|de|do|da|no|na"
                 r"|daqui|mais|outra|outro|um|uma|pra|para|alto|baixo|baixinho|musica|video|som|midia|spotify"
                 r"|alarme|despertador)\b)(.+)$", t)
    if m and "youtube" not in t:
        return Comando("spotify", _limpar_alvo(m.group(1)))
    return None


def _volume_em(v: int) -> Evento:
    return Evento("volume.definido", f"Volume em {v} por cento.", {"valor": v})


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    a = c.acao
    if a == "volume_subir":
        return _volume_em(pc.volume_definir(pc.volume_atual() + (c.valor or 10)))
    if a == "volume_descer":
        return _volume_em(pc.volume_definir(pc.volume_atual() - (c.valor or 10)))
    if a == "volume_definir":
        return _volume_em(pc.volume_definir(c.valor if c.valor is not None else 50))
    if a == "mudo":
        pc.volume_mudo(True)
        return ""  # sem som, não adianta falar
    if a == "som":
        pc.volume_mudo(False)
        return Evento("som.voltou", "Som de volta.")
    if a == "midia_pausar":
        pc.midia_pausar()
        return ""
    if a == "midia_proxima":
        pc.midia_proxima()
        return ""
    if a == "midia_anterior":
        pc.midia_anterior()
        return ""
    if a == "tocando":
        from ..musica import frase_tocando, tocando_agora
        return conteudo("musica.tocando", frase_tocando(tocando_agora()))
    # spotify
    from ..musica import spotify_buscar
    if not c.alvo:
        c = Comando(a, ctx.perguntar("O que você quer ouvir no Spotify?"))
        if not c.alvo:
            return ""
    spotify_buscar(c.alvo, tem_app=pc.achar_app("spotify", ctx.apps, {}) is not None)
    return Evento("spotify.busca", f"Abri a busca de {c.alvo} no Spotify.", {"termo": c.alvo})


ACOES = ("volume_subir", "volume_descer", "volume_definir", "mudo", "som", "midia_pausar", "midia_proxima",
         "midia_anterior", "tocando", "spotify")
REGRAS = (Regra(200, _volume), Regra(210, _midia), Regra(250, _tocando_spotify))
HABILIDADE = Habilidade("midia", ACOES, REGRAS, executar)
