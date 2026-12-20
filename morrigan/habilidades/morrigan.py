"""Sobre a própria Morrigan: não me perturbe, repetir, voz, modo jogo, versão, diagnóstico, reiniciar, corvo,
painel, primeiros passos e a voz do dono (aprender, esquecer, "você reconhece a minha voz?").

Quase tudo aqui mexe no núcleo (ctx.nucleo = a Morrigan rodando)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from ..comandos import Comando, duracao
from ..falas import MESES
from ..texto import trecho_original
from .base import Contexto, Evento, Habilidade, Regra


def _nao_perturbe(t: str, original: str) -> Comando | None:
    if re.fullmatch(r"(?:pode )?volt(?:a|ar)", t) or re.search(r"\b(?:pode voltar|desativ\w* o (?:nao perturbe|modo silencioso)|sai\w* do (?:nao perturbe|modo silencioso)|volta a me ouvir)\b", t):
        return Comando("nao_perturbe", valor=0)
    if re.search(r"\bnao (?:me )?perturb\w*\b|\bmodo silencioso\b|\bfica quiet\w*\b|\bsilencio total\b", t):
        return Comando("nao_perturbe", valor=duracao(t) or 3600)
    return None


_GRAVAR = r"(?:aprend\w*|grav\w*|cadastr\w*)"
_APAGAR = r"(?:esquec\w*|apag\w*|remov\w*)"
_DEPOIS = r"(?: de novo| outra vez| agora)?"


def _voz_dono(t: str, original: str) -> Comando | None:
    """Antes da memória: "esquece a minha voz" não é uma lembrança."""
    if re.fullmatch(_GRAVAR + r" (?:a )?minha voz" + _DEPOIS, t):
        return Comando("voz_aprender")
    if re.fullmatch(r"aprend\w* (?:mais uma voz|outra voz|uma voz nova|a voz de outra pessoa)" + _DEPOIS, t):
        return Comando("voz_aprender", "outra")
    m = re.fullmatch(_GRAVAR + r" a voz d[aoe] (.{1,40}?)" + _DEPOIS, t)
    if m and m.group(1) not in ("dono", "outra pessoa"):
        return Comando("voz_aprender", trecho_original(original, m.group(1)))
    if (re.fullmatch(r"(?:" + _APAGAR + r"|deslig\w*) (?:a )?(?:minha voz|as vozes|todas as vozes|a voz do dono)", t)
            or re.fullmatch(r"(?:para|pare|parar) de reconhecer (?:a )?(?:minha voz|as vozes|vozes)", t)):
        return Comando("voz_esquecer")
    m = re.fullmatch(_APAGAR + r" a voz d[aoe] (.{1,40})", t)
    if m:
        return Comando("voz_esquecer", trecho_original(original, m.group(1)))
    if re.fullmatch(r"(?:voce )?(?:me )?reconhec\w* (?:a )?minha voz|de quem (?:e|eh) (?:essa|esta) voz"
                    r"|quem (?:esta|ta) falando", t):
        return Comando("voz_quem")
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
    if c.acao.startswith("voz_"):
        return _voz(c, n)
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


def _nota(j) -> str:
    return f"{j.nota:.2f}".replace(".", ",")


def _voz(c: Comando, n) -> Evento | str:
    """Voz do dono: aprender (o laço conduz a conversa), esquecer e dizer a nota da última fala."""
    if c.acao == "voz_aprender":
        n.aprender_voz.rodar(c.alvo)
        return ""
    dono = getattr(n, "dono", None)
    vozes = dono.vozes() if dono is not None else []
    if c.acao == "voz_esquecer":
        if not vozes:
            return Evento("voz_dono.nada", "Não tenho nenhuma voz aprendida. Já ouço todo mundo.", direto=True)
        quantas = dono.esquecer(c.alvo or None)
        if c.alvo and not quantas:
            return Evento("voz_dono.nada", f"Não conheço a voz de {c.alvo}.", direto=True)
        if c.alvo and dono.vozes():
            return Evento("voz_dono.esqueceu", f"Esqueci a voz de {c.alvo}.", direto=True)
        return Evento("voz_dono.esqueceu", "Esqueci as vozes. Agora ouço todo mundo.", direto=True)
    # voz_quem
    if not vozes:
        return Evento("voz_dono.nada", "Ainda não aprendi nenhuma voz. Para isso, diga: Morrigan, aprende a minha voz.",
                      direto=True)
    if not dono.ativo:
        return Evento("voz_dono.desligada", "A voz do dono está desligada no painel, então ouço todo mundo.",
                      direto=True)
    j = getattr(n, "_ultimo_julgamento", None)
    if j is None or j.nota is None:
        return Evento("voz_dono.curta", "Essa frase foi curta demais para eu conferir. Pergunte com uma frase "
                      "mais longa, como: Morrigan, você reconhece a minha voz agora?", direto=True)
    if not j.aceita:
        return Evento("voz_dono.quem", f"Não reconheço essa voz (nota {_nota(j)}).", direto=True)
    quem = "a sua voz" if j.nome == "Você" else f"a voz de {j.nome}"
    return Evento("voz_dono.quem", f"Sim, reconheço {quem} (nota {_nota(j)}, o mínimo é "
                  f"{n.cfg.voz_dono_limite:.2f}).".replace("0.", "0,"), direto=True)


ACOES = ("nao_perturbe", "repetir", "voz_ajuste", "modo_jogo", "versao", "diagnostico", "reiniciar_morrigan",
         "corvo", "painel", "primeiros_passos", "voz_aprender", "voz_esquecer", "voz_quem")
REGRAS = (Regra(60, _voz_dono), Regra(130, _nao_perturbe), Regra(180, _sobre_mim))
HABILIDADE = Habilidade("morrigan", ACOES, REGRAS, executar)
