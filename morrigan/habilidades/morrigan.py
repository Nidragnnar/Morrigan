"""Sobre a própria Morrigan: não me perturbe, repetir, voz, modo jogo, versão, diagnóstico, reiniciar, corvo,
painel e primeiros passos.

Quase tudo aqui mexe no núcleo (ctx.nucleo = a Morrigan rodando)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from ..comandos import Comando, duracao
from ..falas import MESES
from .base import Contexto, Evento, Habilidade, Regra


def _nao_perturbe(t: str, original: str) -> Comando | None:
    if re.fullmatch(r"(?:pode )?volt(?:a|ar)", t) or re.search(r"\b(?:pode voltar|desativ\w* o (?:nao perturbe|modo silencioso)|sai\w* do (?:nao perturbe|modo silencioso)|volta a me ouvir)\b", t):
        return Comando("nao_perturbe", valor=0)
    if re.search(r"\bnao (?:me )?perturb\w*\b|\bmodo silencioso\b|\bfica quiet\w*\b|\bsilencio total\b", t):
        return Comando("nao_perturbe", valor=duracao(t) or 3600)
    return None


def _sobre_mim(t: str, original: str) -> Comando | None:
    # Repetir, ajustar a voz, modo jogo, versão, diagnóstico, reiniciar.
    if re.fullmatch(r"(?:repet\w*|repita|fala de novo|diz de novo|o que (?:voce )?(?:disse|falou)|nao entendi|como)(?: (?:por favor|de novo|isso|o que (?:voce )?disse))?", t):
        return Comando("repetir")
    m = re.search(r"\b(?:fal\w*|voz|fale)\b.*\bmais (devagar|lento|rapido|depressa|baixo|alto|baixinho)\b", t)
    if m:
        return Comando("voz_ajuste", {"lento": "devagar", "depressa": "rapido", "baixinho": "baixo"}.get(m.group(1), m.group(1)))
    if re.search(r"\b(?:escond\w*|some\w* com|sumir com|tira\w*|deslig\w*|guard\w*) (?:o |esse |aquele )?corvo\b", t):
        return Comando("corvo", valor=0)
    if re.search(r"\b(?:mostr\w*|cham\w*|traz\w*|trag\w*|volt\w*|lig\w*) (?:o |esse |aquele )?corvo\b|\bcade o corvo\b", t):
        return Comando("corvo", valor=1)
    if re.search(r"\b(?:abr\w*|mostr\w*|cham\w*) (?:o |seu |o seu )?painel\b(?! de controle)"
                 r"|\b(?:abr\w*|mostr\w*) (?:as |os )?(?:suas|seus|tuas|teus) (?:configuracoes|opcoes|ajustes)\b", t):
        return Comando("painel")
    if re.search(r"\b(?:sai\w*|desativ\w*|deslig\w*|tira\w*|acab\w*) (?:do |o |a )?modo (?:de )?jogo\b|\bacabei de jogar\b|\bparei de jogar\b", t):
        return Comando("modo_jogo", valor=0)
    if re.search(r"\bmodo (?:de )?jogo\b|\bvou jogar\b|\bvou comecar a jogar\b", t):
        return Comando("modo_jogo", valor=1)
    if re.search(r"\b(?:qual|que) (?:e )?(?:a )?(?:sua )?versao\b|\bversao da morrigan\b", t):
        return Comando("versao")
    if re.search(r"\bdiagnostic\w*\b|\bta tudo (?:bem|funcionando) com voce\b|\bteste (?:do|de) sistema\b|\bverific\w* (?:o )?sistema\b", t):
        return Comando("diagnostico")
    if re.search(r"\bme ensin\w* a (?:te )?usar\b|\bcomo (?:eu )?(?:te uso|uso voce)\b|\bprimeiros passos\b"
                 r"|\bo que (?:voce )?sabe fazer\b", t):
        return Comando("primeiros_passos")
    if re.fullmatch(r"(?:se )?reinici\w*(?: (?:voce|a morrigan|morrigan|se))?|recarreg\w* (?:a )?configurac\w*", t):
        return Comando("reiniciar_morrigan")
    return None


def versao() -> str:
    from .. import DATA_VERSAO, __version__
    ano, mes, dia = (int(x) for x in DATA_VERSAO.split("-"))
    return f"Sou a Morrigan versão {__version__}, de {dia} de {MESES[mes - 1]} de {ano}."


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    if c.acao == "versao":
        return Evento("morrigan.versao", versao(), conteudo=True)
    n = ctx.nucleo
    if n is None:  # sem a Morrigan rodando (testes do executor)
        return Evento("morrigan.erro", "Ainda não sei fazer isso.", direto=True)
    if c.acao == "repetir":
        if not n.ultima_fala:
            return Evento("morrigan.erro", "Ainda não falei nada.", direto=True)
        n._falar(n.ultima_fala, guardar=False)
        return ""
    if c.acao == "voz_ajuste":
        frase = {"devagar": "Assim, mais devagar, está melhor?", "rapido": "Assim, mais rápido, está melhor?",
                 "baixo": "Assim está melhor?", "alto": "Assim está melhor?"}.get(c.alvo)
        if frase is None:  # alvo estranho: não mexe (ajustar grava no config)
            return Evento("morrigan.erro", "Não entendi como mudar a voz.", direto=True)
        n.voz.ajustar(c.alvo)
        return Evento("voz.ajustada", frase)
    if c.acao == "diagnostico":
        return n.diagnostico()
    if c.acao == "primeiros_passos":
        n.primeiros.rodar()
        return ""
    if c.acao == "modo_jogo":
        if c.valor:
            n.jogo.ligar_manual()
            return Evento("jogo.ligado", "Modo jogo ligado. Liberei a placa de vídeo; para conversar uso o cérebro leve.")
        n.jogo.desligar_manual()
        return Evento("jogo.desligado", "Modo jogo desligado. O cérebro completo está voltando.")
    if c.acao == "corvo":
        n._mostrar_corvo(bool(c.valor))
        if c.valor:
            return Evento("corvo.mostrado", "Pronto, o corvo voltou.")
        return Evento("corvo.escondido", "Pronto, escondi o corvo.")
    if c.acao == "painel":
        n.abrir_painel()
        return Evento("painel.aberto", "Abri o painel.")
    if c.acao == "nao_perturbe":
        if not c.valor:
            n.silencio_ate = None
            n._estado("esperando")
            return Evento("silencio.desligado", "Voltei. Pode me chamar.")
        n.silencio_ate = datetime.now() + timedelta(seconds=int(c.valor))
        from ..agenda import hora_curta
        return Evento("silencio.ligado", f"Certo, não vou atender pelo nome até as {hora_curta(n.silencio_ate)}. "
                      f"Lembretes só na tela. Para me chamar, use o atalho.", conteudo=True)
    # reiniciar_morrigan
    n._falar("Reiniciando.")
    n.reiniciar()
    return ""


ACOES = ("nao_perturbe", "repetir", "voz_ajuste", "modo_jogo", "versao", "diagnostico", "reiniciar_morrigan",
         "corvo", "painel", "primeiros_passos")
REGRAS = (Regra(130, _nao_perturbe), Regra(180, _sobre_mim))
HABILIDADE = Habilidade("morrigan", ACOES, REGRAS, executar)
