"""Navegação: pesquisar, YouTube, abrir/fechar programas e sites, abrir pastas."""

from __future__ import annotations

import re

from .. import pc
from ..comandos import PASTAS, V_ABRIR, V_FECHAR, Comando, _limpar_alvo
from ..texto import normalizar
from .base import PARAR, Contexto, Evento, Habilidade, Regra, achar_app_relendo

SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "whatsapp": "https://web.whatsapp.com",
    "twitch": "https://www.twitch.tv", "netflix": "https://www.netflix.com",
}


def _pesquisa(t: str, original: str) -> Comando | None:
    # O "no" às vezes some no reconhecimento: "toca lofi youtube".
    m = re.match(r"^(?:pesquis\w*|procur\w*|busc\w*|toc\w*|coloc\w*|bot\w*)\s+(.+?)\s+(?:no |na )?youtube$", t)
    if m and m.group(1) not in ("no", "na"):  # "pesquisa no youtube" sem termo: regra de baixo pergunta
        return Comando("youtube", _limpar_alvo(m.group(1)))
    # "pesquisa no youtube [por] X" (X pode faltar: pergunta depois).
    m = re.match(r"^(?:pesquis\w*|procur\w*|busc\w*)\s+no youtube(?:\s+(?:por|sobre))?\s*(.*)$", t)
    if m:
        return Comando("youtube", _limpar_alvo(m.group(1)))
    # "joga no google X" / "joga X no google".
    m = re.match(r"^(?:jog\w*|bot\w*|coloc\w*|poe)\s+(?:no google\s+(.+)|(.+?)\s+no google)$", t)
    if m:
        return Comando("pesquisar", _limpar_alvo(m.group(1) or m.group(2)))
    if t in ("pesquisa", "pesquisar", "pesquisa no google", "faz uma pesquisa"):
        return Comando("pesquisar")
    m = re.match(r"^(?:pesquis\w*|procur\w*|busc\w*)(?: (?:no|na) (?:google|internet|web))?(?: (?:sobre|por))?\s+(.+?)(?: no google| na internet)?$", t)
    if m:
        return Comando("pesquisar", _limpar_alvo(m.group(1)))
    return None


# "liga o/a X" só abre programa: luz, TV, wi-fi, painel, modo... ficam com o cérebro.
_NAO_LIGA = re.compile(r"^(?:musicas?|videos?|som|luz(?:es)?|tv|televisao|ar(?: condicionado)?|ventilador|wi ?fi|internet"
                       r"|bluetooth|microfone|volume|painel|legendas?|modo\b.*|computador|pc|monitor|tela|alarme"
                       r"|despertador|timer|cobrar)$")


def _abrir_fechar(t: str, original: str):
    # Abrir pasta ou programa.
    m = re.match(rf"^(?:me )?{V_ABRIR}\s+(.+)$", t)
    if m:
        alvo = _limpar_alvo(m.group(1))
        alvo_pasta = re.sub(r"^(?:meus|minhas|os|as)\s+", "", alvo)
        alvo_pasta = re.sub(r"^(?:a )?pasta (?:de |do |da |dos |das )?", "", alvo_pasta)
        if re.match(r"^(?:me )?lig", t) and (alvo_pasta in PASTAS or _NAO_LIGA.match(alvo)):
            return None
        if alvo_pasta in PASTAS:
            return Comando("pasta", PASTAS[alvo_pasta])
        return Comando("abrir", alvo) if alvo else PARAR
    m = re.match(rf"^{V_FECHAR}\s+(.+)$", t)
    if m:
        alvo = _limpar_alvo(m.group(1))
        return Comando("fechar", alvo) if alvo else PARAR
    return None


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    a = c.acao
    if a == "pesquisar" and normalizar(c.alvo) == "youtube":
        a = "youtube"  # "pesquisa no YouTube" que veio como pesquisa comum
    if a in ("pesquisar", "youtube") and normalizar(c.alvo) in ("", "youtube", "google", "internet"):
        onde = "no YouTube" if a == "youtube" else ""
        termo = ctx.perguntar(f"O que você quer procurar {onde}?".replace("  ", " ").replace(" ?", "?"))
        if not termo:
            return ""
        c = Comando(a, termo)
    if a == "abrir":
        site = SITES.get(normalizar(c.alvo))
        app = pc.achar_app(c.alvo, ctx.apps, ctx.cfg.apelidos)
        if not app and site:
            pc.abrir_site(site)
            return Evento("abrir.site", f"Abrindo {c.alvo}.", {"nome": c.alvo})
        app = app or achar_app_relendo(ctx, c.alvo)
        if not app:
            if ctx.confirmar(f"Não achei o programa {c.alvo}. Quer que eu pesquise na internet?"):
                pc.pesquisar(c.alvo)
                return Evento("abrir.pesquisando", f"Pesquisando {c.alvo}.", {"nome": c.alvo})
            return Evento("abrir.nao_achou", "Tudo bem.", {"nome": c.alvo})
        pc.abrir_app(app)
        return Evento("abrir.app", f"Abrindo {app.nome}.", {"nome": app.nome})
    if a == "fechar":
        n = pc.fechar(c.alvo, ctx.apps, ctx.cfg.apelidos)
        if n:
            return Evento("fechar.ok", f"Fechando {c.alvo}.", {"nome": c.alvo})
        return Evento("fechar.nao_aberto", f"Não encontrei {c.alvo} aberto.", {"nome": c.alvo}, direto=True)
    if a == "pasta":
        pc.abrir_pasta(c.alvo)
        return Evento("pasta.abrindo", "Abrindo a pasta.")
    if a == "pesquisar":
        pc.pesquisar(c.alvo)
        return Evento("pesquisa.google", f"Pesquisando {c.alvo}.", {"termo": c.alvo})
    # youtube
    pc.youtube(c.alvo)
    return Evento("pesquisa.youtube", f"Procurando {c.alvo} no YouTube.", {"termo": c.alvo})


ACOES = ("abrir", "fechar", "pasta", "pesquisar", "youtube")
REGRAS = (Regra(260, _pesquisa), Regra(270, _abrir_fechar))
HABILIDADE = Habilidade("navegacao", ACOES, REGRAS, executar)
