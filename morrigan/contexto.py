"""Contexto curto (E1): o que ela fez nos últimos 2 minutos e as referências a isso.

"fecha ele", "faz de novo", "e amanhã?", "agora faz o contrário", "mais um pouco", "coloca Legião Urbana"
(com o Spotify aberto). Tudo por regra, antes do cérebro; o cérebro só recebe uma linha com as últimas
ações. Nada daqui vai para o disco."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, replace
from typing import Callable

from .comandos import _RE_DIA, Comando, _limpar_alvo
from .texto import normalizar, trecho_original

EXPIRA = 120  # s: depois disso "ele", "de novo" e "o contrário" não valem mais

# Não se repetem por "de novo" (falar de novo já é o "repete"; o resto mexe na própria Morrigan).
NAO_REPETE = frozenset({"repetir", "encerrar", "memorizar", "memoria_esquecer", "memoria_corrigir",
                        "primeiros_passos", "reiniciar_morrigan"})
_VOLUME = ("volume_subir", "volume_descer", "volume_definir")
_MOEDAS = {"dolar": "USD", "euro": "EUR", "bitcoin": "BTC", "libra": "GBP", "peso argentino": "ARS"}

# Como cada ação aparece na linha do cérebro.
_DESCRICAO = {
    "abrir": "abriu {alvo}", "fechar": "fechou {alvo}", "focar": "trouxe {alvo} para a frente",
    "spotify": "abriu a busca de {alvo} no Spotify", "pesquisar": "pesquisou {alvo}",
    "youtube": "procurou {alvo} no YouTube", "clima": "disse a previsão do tempo ({alvo})",
    "cotacao": "disse a cotação ({alvo})", "volume_subir": "aumentou o volume", "volume_descer": "abaixou o volume",
    "volume_definir": "mudou o volume", "mudo": "tirou o som", "som": "voltou o som", "hora": "disse a hora",
    "data": "disse a data", "noticias": "leu as notícias", "agendar": "criou um lembrete ({alvo})",
    "timer": "pôs um timer", "midia_proxima": "pulou para a próxima música", "midia_anterior": "voltou a música",
    "midia_pausar": "pausou ou continuou a música", "modo_jogo": "mudou o modo jogo",
}


@dataclass(frozen=True)
class _Feito:
    cmd: Comando
    quando: float


class Recente:
    """As ações dos últimos 2 minutos (só na memória)."""

    def __init__(self, relogio: Callable[[], float] = time.monotonic) -> None:
        self.relogio = relogio
        self._feitos: list[_Feito] = []

    def anotar(self, cmd: Comando) -> None:
        self._feitos = [f for f in self._feitos if self.relogio() - f.quando <= EXPIRA][-9:]
        self._feitos.append(_Feito(cmd, self.relogio()))

    def _validos(self) -> list[_Feito]:
        agora = self.relogio()
        return [f for f in reversed(self._feitos) if agora - f.quando <= EXPIRA]

    def recentes(self) -> list[Comando]:
        """Mais nova primeiro."""
        return [f.cmd for f in self._validos()]

    def limpar(self) -> None:
        self._feitos = []

    def linha(self) -> str:
        """Uma linha para o cérebro (as 3 últimas), ou "" se não houver nada recente."""
        agora = self.relogio()
        partes = []
        for f in self._validos()[:3]:
            seg = int(agora - f.quando)
            quando = f"há {seg} s" if seg < 60 else f"há {seg // 60} min"
            modelo = _DESCRICAO.get(f.cmd.acao, "fez a ação " + f.cmd.acao + (" ({alvo})" if f.cmd.alvo else ""))
            partes.append(f"{quando} {modelo.format(alvo=f.cmd.alvo or 'hoje')}")
        return ("Últimas ações suas (a mais nova primeiro): " + "; ".join(partes) + ".") if partes else ""


# ----- frases -----

_LIMPAR_INICIO = re.compile(r"^(?:(?:morrigan|agora|entao|e entao|ok|ta|beleza)\s+)+")
_LIMPAR_FIM = re.compile(r"(?:\s+(?:morrigan|por favor|pfv|ai))+$")
_DE_NOVO = re.compile(r"(?:(?:faz|faca|fazer|repete)(?: isso)? |isso )?(?:de novo|novamente|outra vez|mais uma vez)")
_CONTRARIO = re.compile(r"(?:(?:faz|faca|fazer) )?(?:o|ao) contrario")
_POUCO = r"(?: mais)?(?: um pouco| um pouquinho)?"
_MAIS = re.compile(r"mais(?: um pouco| um pouquinho)?")
_MENOS = re.compile(r"menos(?: um pouco| um pouquinho)?")
_SOBE = re.compile(rf"(?:aumenta|sobe){_POUCO}")
_DESCE = re.compile(rf"(?:abaixa|baixa|diminui|desce){_POUCO}")
_PRONOME = re.compile(r"(?P<v>abr[ae]|abrir|fech[ae]|fechar|foc[ae]|vai pr[ao]|volta pr[ao])"
                      r"(?: (?:ele|ela|esse programa|esse app|o programa))?(?P<denovo> de novo| novamente| outra vez)?")
_E_DIA = re.compile(r"e (?:pra |para |o tempo |o clima )?(?P<resto>.+)")
_E_MOEDA = re.compile(r"e (?:o |a )?(?P<m>dolar|euro|bitcoin|libra|peso argentino)")
_CUSTA = re.compile(r"(?:e )?(?:quanto (?:custa|e|ta|esta|sai|fica) (?:isso|isto|ele|ela|esse|essa)"
                    r"|qual (?:e )?o preco (?:disso|disto|dele|dela))")
_COLOCA = re.compile(r"(?:coloc\w*|bot\w*|poe|ponha|pode por) (?P<x>.+)")
_SEM_MUSICA = re.compile(r"(?:nao|qualquer|tanto faz|nenhuma|pode ser qualquer|so (?:o|a|ele|ela)\b)")
_SIM = re.compile(r"(?:sim|quero|claro|pode ser|tem)")
_VERBO_MUSICA = re.compile(r"^(?:(?:toca|toque|coloca|bota|poe|quero ouvir|quero|a musica|musica|a|o)\s+)+")


def _preparar(frase: str) -> str:
    t = normalizar(frase)
    t = _LIMPAR_INICIO.sub("", t)
    return _LIMPAR_FIM.sub("", t).strip()


def _ctx(acao: str, alvo: str = "", valor: int | None = None) -> Comando:
    return Comando(acao, alvo, valor, origem="contexto")


def _programas(recentes: list[Comando]) -> tuple[list[str], list[str]]:
    """(ainda abertos, fechados), do mais novo ao mais velho, sem repetir o mesmo programa."""
    abertos, fechados, vistos = [], [], set()
    for c in recentes:
        if c.acao not in ("abrir", "focar", "fechar") or not c.alvo:
            continue
        nome = normalizar(c.alvo)
        if nome in vistos:
            continue
        vistos.add(nome)
        (fechados if c.acao == "fechar" else abertos).append(c.alvo)
    return abertos, fechados


def _do_programa(acao: str, candidatos: list[str], perguntar: Callable[[str], str]) -> Comando | str:
    verbo = {"abrir": ("Abro", "Abrir", "abri"), "fechar": ("Fecho", "Fechar", "fechei"),
             "focar": ("Vou para", "Ir para", "fui para")}[acao]
    if len(candidatos) == 1:
        return _ctx(acao, candidatos[0])
    if not candidatos:  # ninguém para "ele": pergunta, e a resposta é um pedido direto
        resposta = perguntar(f"{verbo[1]} qual programa?")
        alvo = _limpar_alvo(normalizar(resposta))
        return Comando(acao, trecho_original(resposta, alvo)) if alvo else ""
    a, b = candidatos[:2]
    r = normalizar(perguntar(f"{verbo[0]} o {a} ou o {b}?"))
    for nome in (a, b):
        if normalizar(nome) in r:
            return _ctx(acao, nome)
    return f"Tudo bem, não {verbo[2]} nada."


def _inverso(c: Comando) -> Comando | None:
    a = c.acao
    if a in ("volume_subir", "volume_descer"):
        return _ctx("volume_descer" if a == "volume_subir" else "volume_subir", valor=c.valor or 10)
    pares = {"mudo": "som", "som": "mudo", "midia_proxima": "midia_anterior", "midia_anterior": "midia_proxima"}
    if a in pares:
        return _ctx(pares[a])
    if a in ("abrir", "fechar") and c.alvo:
        return _ctx("fechar" if a == "abrir" else "abrir", c.alvo)
    if a == "modo_jogo":
        return _ctx("modo_jogo", valor=0 if c.valor else 1)
    if a == "nao_perturbe":
        return _ctx("nao_perturbe", valor=0 if c.valor else 3600)
    return None


def _volume(t: str, ultimo: Comando | None) -> Comando | None:
    if ultimo is None or ultimo.acao not in _VOLUME:
        return None
    subindo = ultimo.acao != "volume_descer"  # depois de "deixa em 30", "mais" é para cima
    if _SOBE.fullmatch(t):
        return _ctx("volume_subir", valor=10)
    if _DESCE.fullmatch(t):
        return _ctx("volume_descer", valor=10)
    if _MAIS.fullmatch(t):
        return _ctx("volume_subir" if subindo else "volume_descer", valor=10)
    if _MENOS.fullmatch(t):
        return _ctx("volume_descer" if subindo else "volume_subir", valor=10)
    return None


def _spotify_recente(recentes: list[Comando]) -> bool:
    return any(c.acao == "spotify" or (c.acao in ("abrir", "focar") and "spotify" in normalizar(c.alvo))
               for c in recentes)


def _coloca(frase: str, t: str, recentes: list[Comando], perguntar: Callable[[str], str]) -> Comando | None:
    """Com o Spotify aberto, "coloca Legião Urbana": pergunta a música e busca as duas coisas juntas."""
    m = _COLOCA.fullmatch(t)
    if not m or not _spotify_recente(recentes):
        return None
    from .roteador import interpretar
    if interpretar(frase) is not None:  # "coloca o volume em 30" é outra coisa
        return None
    artista = trecho_original(frase, m.group("x")).strip(" .,!?")
    resposta = perguntar(f"Quer ouvir alguma música específica de {artista}?")
    r = normalizar(resposta)
    if r and _SIM.fullmatch(r):
        resposta = perguntar("Qual música?")
        r = normalizar(resposta)
    if not r or _SEM_MUSICA.match(r):
        return _ctx("spotify", artista)
    musica = trecho_original(resposta, _VERBO_MUSICA.sub("", r)).strip(" .,!?")
    return _ctx("spotify", f"{musica} {artista}" if musica else artista)


def resolver(frase: str, recente: Recente, perguntar: Callable[[str], str]) -> Comando | str | None:
    """A frase se refere ao que ela acabou de fazer?

    Comando (origem "contexto", ou "regra" quando você respondeu o nome): é para executar.
    str: a fala direta (não havia o que repetir ou desfazer, ou você não escolheu).
    None: não é referência; segue o caminho de sempre (regras e cérebro)."""
    t = _preparar(frase)
    if not t:
        return None
    recentes = recente.recentes()
    ultimo = recentes[0] if recentes else None

    m = _PRONOME.fullmatch(t)
    if m and (m.group("denovo") or re.search(r" (?:ele|ela|esse programa|esse app|o programa)\b", t)):
        v = m.group("v")
        acao = "abrir" if v.startswith("abr") else "fechar" if v.startswith("fech") else "focar"
        abertos, fechados = _programas(recentes)
        candidatos = abertos if acao in ("fechar", "focar") else (fechados or abertos)
        return _do_programa(acao, candidatos, perguntar)

    if _DE_NOVO.fullmatch(t):
        for c in recentes:
            if c.acao not in NAO_REPETE:
                return replace(c, origem="contexto")
        return "Não fiz nada agora há pouco para repetir."

    if _CONTRARIO.fullmatch(t):
        if ultimo is None:
            return "Não fiz nada agora há pouco para desfazer."
        return _inverso(ultimo) or "Isso eu não tenho como desfazer."

    if (c := _volume(t, ultimo)) is not None:
        return c

    if ultimo is not None and ultimo.acao == "clima" and (m := _E_DIA.fullmatch(t)):
        d = _RE_DIA.fullmatch(m.group("resto"))
        if d:
            dia = {"depois de amanha": "depois"}.get(d.group("d") or "", d.group("d") or d.group("s"))
            return _ctx("clima", dia)

    if ultimo is not None and ultimo.acao == "cotacao" and (m := _E_MOEDA.fullmatch(t)):
        return _ctx("cotacao", _MOEDAS[m.group("m")])

    if ultimo is not None and ultimo.acao == "pesquisar" and ultimo.alvo and _CUSTA.fullmatch(t):
        return _ctx("pesquisar", f"preço {ultimo.alvo}")

    return _coloca(frase, t, recentes, perguntar)
