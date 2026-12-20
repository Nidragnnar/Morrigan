"""Tela: "o que tem na minha tela?", "o que diz esse erro?" com um modelo de visão do próprio PC."""

from __future__ import annotations

import logging
import re
import threading

import httpx

from .. import pc, visao
from ..comandos import Comando
from .base import Contexto, Evento, Habilidade, Regra

log = logging.getLogger(__name__)

# "pode"/"você pode" já saem antes das regras ("pode me dizer..." chega como "me dizer...")
_ANTES = r"(?:(?:me )?(?:diz|dizer|fala|falar|conta|contar)(?: pra mim)? |(?:voce )?sabe (?:me )?(?:dizer )?)?"
_DEPOIS = r"(?: (?:agora|ai|aqui|pra mim|por favor|ali))*"
_TELA = r"(?:na|em|da|nessa|desta|dessa) (?:minha |essa |nessa )?tela"
_FRASES = re.compile(_ANTES + r"(?:"
    r"o que (?:tem|ta|esta|aparece|e isso|e que ta|e que esta)(?: escrito)?(?: ai| aqui| ali)? " + _TELA +
    r"|o que (?:voce )?(?:esta|ta) vendo"
    r"|(?:olha|olhe|olhar|ve|veja|ver|da uma olhada|de uma olhada|dar uma olhada)"
    r"(?: (?:na|a|para a|pra|pra a|para))? (?:minha |essa )?tela"
    r"|(?:o que (?:diz|significa|quer dizer)|(?:me )?explica) (?:esse|este|essa|o) (?:erro|aviso|mensagem)"
    r"|(?:que|qual) (?:erro|aviso) e esse"
    r"|(?:le|leia|ler) (?:pra mim )?o que (?:esta|ta) (?:escrito )?" + _TELA +
    r"|(?:le|leia|ler) (?:a |minha |a minha )?tela"
    r"|(?:que|qual) (?:jogo|programa|aplicativo|app|site) e esse"
    r")" + _DEPOIS)


def _olhar(t: str, original: str) -> Comando | None:
    if _FRASES.fullmatch(t):
        return Comando("ver_tela", original)
    return None


def _direto(chave: str, frase: str) -> Evento:
    return Evento(f"tela.{chave}", frase, direto=True)


def _devolver_cerebro(n) -> None:
    """Depois de olhar: o vigia olha o PC primeiro (um jogo pode ter aberto); só então o cérebro volta."""
    jogo = getattr(n, "jogo", None)
    try:
        if jogo is not None:
            jogo.passo()
        if jogo is None or not jogo.jogando:
            n.cerebro.aquecer()  # o modelo em uso agora (grande, ou o médio com a placa cheia)
    except Exception:
        log.exception("devolver o cérebro depois de olhar a tela")


def _olhar_trocando(n, pergunta: str, png: bytes) -> str:
    """Tira o cérebro da placa e olha; o cérebro volta em segundo plano (enquanto ela fala)."""
    jogo = getattr(n, "jogo", None)
    antes = getattr(jogo, "pausa_ate", None)
    try:
        with n._trava_cerebro:  # o modo jogo não troca de modelo no meio
            if jogo is not None:
                jogo.pausar(2 * visao.TEMPO + 30)  # a visão na placa não é um jogo
            n.cerebro.descarregar(n.cerebro.modelo)
            return n.olhos.olhar(pergunta, png)
    finally:
        if jogo is not None and antes is not None:
            jogo.pausa_ate = antes  # o vigia volta a olhar na hora (um jogo aberto logo depois conta)
        if getattr(n, "tem_cerebro", True):
            threading.Thread(target=_devolver_cerebro, args=(n,), name="cerebro-volta", daemon=True).start()


def executar(c: Comando, ctx: Contexto) -> Evento:
    n = ctx.nucleo
    olhos = getattr(n, "olhos", None)
    if olhos is None:
        return _direto("sem_ollama", "Preciso do Ollama aberto para olhar a tela.")
    if not ctx.cfg.visao_ligado:
        return _direto("desligada", "Olhar a tela está desligado nas configurações.")
    if olhos.baixando:
        return _direto("baixando", "Ainda estou baixando o modelo para olhar a tela. Eu aviso quando terminar.")
    jogo = getattr(n, "jogo", None)
    if jogo is not None and jogo.jogando:
        return _direto("jogo", "No modo jogo eu não olho a tela, para não pesar o jogo.")
    try:
        instalado = olhos.instalado()
    except httpx.HTTPError:
        return _direto("sem_ollama", "Preciso do Ollama aberto para olhar a tela.")
    if not instalado:
        if not ctx.confirmar("Para olhar a tela eu preciso baixar um modelo de 3 gigas. Posso baixar agora?"):
            return _direto("sem_modelo", "Tudo bem. Quando quiser, é só pedir de novo.")
        olhos.baixar_em_fundo(ctx.avisar)
        return _direto("baixando", "Baixando. Leva alguns minutos; eu aviso quando terminar.")
    if not visao.placa_livre():
        return _direto("placa_cheia", "A placa de vídeo está ocupada por outro programa agora, e olhar a tela "
                                      "ia demorar demais. Tente de novo com menos coisa aberta.")
    try:
        png = pc.print_da_tela()
    except Exception as e:  # tela bloqueada, janela do UAC...
        log.warning("print para olhar a tela: %s", e)
        return _direto("sem_print", "Não consegui tirar o print da tela agora.")
    falar = getattr(n, "_falar", None)
    if falar is not None:
        falar("Deixa eu olhar.")  # são uns 15 s calada
    try:
        texto = _olhar_trocando(n, c.alvo or "O que tem na minha tela?", png)
    except httpx.TimeoutException:
        return _direto("demorou", "Demorou demais para olhar a tela. A placa de vídeo deve estar ocupada.")
    except httpx.HTTPError as e:
        log.warning("olhar a tela: %s", e)
        return _direto("sem_ollama", "Preciso do Ollama aberto para olhar a tela.")
    if not texto:
        return _direto("nada", "Não consegui entender a tela agora. Tente de novo.")
    return Evento("tela.vista", texto, conteudo=True)


ACOES = ("ver_tela",)
REGRAS = (Regra(144, _olhar),)  # antes do print (150) e da seleção (160)
HABILIDADE = Habilidade("tela", ACOES, REGRAS, executar)
