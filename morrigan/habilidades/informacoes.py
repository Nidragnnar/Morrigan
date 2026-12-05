"""Informações: cotações, notícias, resumo do dia e clima."""

from __future__ import annotations

import logging
import re

from ..comandos import _RE_DIA, Comando
from ..falas import data_falada, hora_falada
from .base import Contexto, Etapa, Evento, Habilidade, Regra, conteudo

log = logging.getLogger("morrigan.habilidades")


def _cotacoes_noticias(t: str, original: str) -> Comando | None:
    m = re.search(r"\b(dolar|euro|bitcoin|libra|peso argentino)\b", t)
    if m and re.search(r"\b(?:quanto|cotacao|preco|valor|como (?:esta|ta))\b", t):
        return Comando("cotacao", {"dolar": "USD", "euro": "EUR", "bitcoin": "BTC", "libra": "GBP",
                                   "peso argentino": "ARS"}[m.group(1)])
    if re.search(r"\bcotac\w*\b|\bcomo (?:esta|ta)o? (?:o )?cambio\b", t):
        return Comando("cotacao")
    if re.search(r"\bnoticias?\b|\bmanchetes?\b|\bo que (?:esta |ta )?acontec\w* (?:no mundo|no brasil|hoje)\b", t) \
            and not re.match(r"^(?:pesquis|procur|busc)", t) \
            and not re.search(r"\b(?:com|no|na) (?:o |a |meu |minha |o meu |a minha )?(?:pc|computador|notebook|maquina)\b", t):
        return Comando("noticias")
    return None


def _resumo(t: str, original: str) -> Comando | None:
    # Resumo do dia: saudação sozinha ou pedido de resumo.
    if re.fullmatch(r"(?:(?:oi|ola|e ai)\s+)?(?:bom dia|boa tarde|boa noite)(?: morrigan)?", t) \
            or re.search(r"\bresumo do (?:dia|meu dia)\b|\bo que (?:eu )?tenho (?:pra|para) hoje\b|\bcomo (?:esta|e|vai ser) (?:o )?meu dia\b", t):
        return Comando("resumo")
    return None


def _sem_saudacao(t: str) -> str:
    return re.sub(r"^(?:bom dia|boa tarde|boa noite)\s+(?=\S)", "", t)  # "bom dia, abre o Chrome"


def _clima(t: str, original: str) -> Comando | None:
    if re.search(r"\b(?:clima|previsao do tempo|temperatura|vai chover|esta chovendo|como (?:esta|ta) o tempo|tempo (?:hoje|amanha|agora))\b"
                 r"|\bvai fazer (?:sol|frio|calor)\b|\b(?:esta|ta) (?:fazendo )?(?:frio|calor|quente) (?:la fora|ai fora|hoje)\b"
                 r"|\b(?:preciso|devo|tenho que|vou precisar|precisa|e bom) (?:de )?levar (?:o |um )?guarda chuva\b", t):
        d = _RE_DIA.search(t)  # "no sábado", "depois de amanhã"
        dia = {"depois de amanha": "depois", "amanha": "amanha"}.get(d.group("d") or "", d.group("s") or "hoje") if d else "hoje"
        return Comando("clima", dia)
    return None


def resumo(ctx: Contexto) -> str:
    """Saudação + hora + data + clima + lembretes de hoje."""
    from ..agenda import hora_curta
    agora = ctx.relogio()
    saudacao = "Bom dia" if 5 <= agora.hour < 12 else ("Boa tarde" if 12 <= agora.hour < 18 else "Boa noite")
    nome = ctx.memoria.nome()
    partes = [f"{saudacao}{', ' + nome if nome else ''}.", hora_falada(agora), data_falada(agora)]
    if ctx.cfg.cidade:
        try:
            from ..clima import previsao
            partes.append(previsao(ctx.cfg.cidade, "hoje"))
        except Exception as e:
            log.warning("clima no resumo: %s", e)
    hoje = [i for i in ctx.agenda.listar() if i.dt.date() == agora.date() and i.dt > agora]
    if hoje:
        itens = [f"{i.texto or 'alarme'} às {hora_curta(i.dt)}" for i in hoje[:4]]
        plural = "lembretes" if len(hoje) > 1 else "lembrete"
        partes.append(f"Hoje ainda tem {len(hoje)} {plural}: " + "; ".join(itens) + ".")
    else:
        partes.append("Nenhum lembrete para o resto de hoje.")
    return " ".join(partes)


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    a = c.acao
    if a == "resumo":
        return Evento("info.resumo", resumo(ctx), conteudo=True)
    if a == "clima":
        from ..clima import previsao
        try:
            return conteudo("info.clima", previsao(ctx.cfg.cidade, c.alvo or "hoje"))
        except Exception as e:  # sem internet etc.
            log.warning("clima: %s", e)
            return Evento("info.sem_internet", "Não consegui ver o clima agora. Verifique a internet.", direto=True)
    from .. import info
    try:
        if a == "cotacao":
            return conteudo("info.cotacao", info.cotacao(c.alvo))
        return conteudo("info.noticias", info.noticias())
    except Exception as e:
        log.warning("%s: %s", a, e)
        return Evento("info.sem_internet", "Não consegui buscar isso agora. Verifique a internet.", direto=True)


ACOES = ("cotacao", "noticias", "resumo", "clima")
REGRAS = (Regra(50, _cotacoes_noticias), Regra(60, _resumo), Etapa(65, _sem_saudacao), Regra(151, _clima))
HABILIDADE = Habilidade("informacoes", ACOES, REGRAS, executar)
