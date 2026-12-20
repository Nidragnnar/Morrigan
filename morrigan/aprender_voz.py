"""Aprender uma voz pela conversa: ela fala 3 frases, você repete cada uma depois do bipe.

Textos fixos: são instruções e precisam sair sempre iguais (não passam pela persona)."""

from __future__ import annotations

import logging
import re
from typing import Callable

from .texto import normalizar, ordem_de_parar
from .voz_dono import FRASES, SR, VOZ_APRENDER, baixar_modelo, so_voz

log = logging.getLogger(__name__)

TENTATIVAS = 2   # por frase
ESPERA = 8       # segundos para começar a repetir
_PREFIXO = re.compile(r"(?i)^(?:(?:o )?nome (?:dela|dele) (?:é|e)|(?:o )?meu nome (?:é|e)|eu sou (?:a |o )?|sou (?:a |o )?"
                      r"|(?:ela|ele) se chama|eu me chamo|me chamo|se chama|chama|é (?:a|o)|é)\s*")
_DESISTIR = re.compile(r"(?:nao|deixa (?:pra|para) la|cancela|esquece|nada|ninguem|nenhuma|agora nao)(?: .*)?")


class _Desistiu(Exception):
    """A pessoa disse "para", "cancela" ou "deixa pra lá" no meio."""


def _desistiu(texto: str) -> bool:
    t = normalizar(texto)
    return ordem_de_parar(texto) or _DESISTIR.fullmatch(t) is not None


def _segundos_de_voz(audio) -> float:
    return len(so_voz(audio)) / SR


def nome_da_resposta(resposta: str) -> str:
    """ "O nome dela é Bia." -> "Bia" (até 40 letras)."""
    nome = _PREFIXO.sub("", " ".join(resposta.split())).strip(" .,!?")
    return nome[:40]


class AprenderVoz:
    def __init__(self, nucleo, medir: Callable | None = None, baixar: Callable[[], bool] | None = None) -> None:
        self.n = nucleo
        self.medir = medir or _segundos_de_voz
        self.baixar = baixar or baixar_modelo
        self.rodando = False

    def rodar(self, alvo: str = "") -> None:
        """alvo: "" = você; "outra" = pergunta o nome; outro texto = o nome da pessoa."""
        if self.rodando:
            return
        self.rodando = True
        self.n.aprendendo_voz = True  # enquanto aprende, toda voz vale (a pessoa nova responde o nome)
        try:
            self._conversa(alvo)
        except _Desistiu:
            self.n._falar("Tudo bem, deixei para depois.")
        except Exception:
            log.exception("aprender voz")
            self.n._falar("Não consegui aprender a voz agora. Tente de novo mais tarde.")
        finally:
            self.n.aprendendo_voz = False
            self.rodando = False

    def _por_cima(self) -> None:
        """Falou por cima da instrução: descarta (não vira pedido no laço depois); "para" desiste."""
        vigia = getattr(self.n, "vigia", None)
        if vigia is None or not vigia.disparou:
            return
        audio = vigia.pegar()
        texto = self.n.ouvido.transcrever(audio) if audio is not None else ""
        if texto.strip() and _desistiu(texto):
            raise _Desistiu

    def _gravar(self, frase: str):
        n = self.n
        from .ouvido import alucinacao
        for tentativa in range(TENTATIVAS):
            n._falar(("Repita: " if tentativa == 0 else "De novo, um pouco mais alto: ") + frase)
            self._por_cima()
            if n.sair:
                return None
            n.mic.limpar()
            n.bipe()
            audio = n.cortador.proxima_fala(n.mic, espera_max=ESPERA, pausar=n.voz.falando)
            if audio is None or self.medir(audio) < VOZ_APRENDER:
                continue
            texto = n.ouvido.transcrever(audio)
            if not texto.strip() or alucinacao(texto, getattr(n.ouvido, "sem_fala", None)):
                continue
            if _desistiu(texto):
                raise _Desistiu
            return audio
        return None

    def _conversa(self, alvo: str) -> None:
        n = self.n
        dono = n.dono
        if not dono.impressor.disponivel:
            n._falar("Para aprender vozes, preciso baixar um arquivo de 26 megas. Um momento.")
            if not self.baixar():
                n._falar("Não consegui baixar o arquivo. Confira a internet e tente de novo.")
                return
        nome = ""
        if not alvo and dono.vozes():
            # "aprende a minha voz" com vozes já guardadas: se é uma delas, aprende de novo a mesma;
            # se ela não conhece quem pediu, é outra pessoa (nunca troca a voz do dono pela de outro)
            j = getattr(n, "_ultimo_julgamento", None)
            if j is not None and j.aceita and j.nome:
                nome = j.nome
            else:
                alvo = "outra"
        if alvo == "outra":
            resposta = n._perguntar("Como se chama a pessoa?")
            if resposta.strip() and _desistiu(resposta):
                raise _Desistiu
            nome = nome_da_resposta(resposta) or f"Pessoa {len(dono.vozes()) + 1}"
        elif not nome:
            nome = alvo or n.executor.memoria.nome() or "Você"
        if alvo:
            n._falar(f"Vou aprender a voz de {nome}. Eu falo uma frase e, depois do bipe, {nome} repete "
                     "com a voz de sempre.")
        else:
            n._falar("Vou aprender a sua voz. Eu falo uma frase e, depois do bipe, você repete com a voz de sempre.")
        audios = []
        for frase in FRASES:
            audio = self._gravar(frase)
            if n.sair:
                return
            if audio is None:
                n._falar("Não consegui gravar. Vamos tentar outra hora, num lugar mais quieto.")
                return
            audios.append(audio)
        ok, coerencia, motivo = dono.aprender(nome, audios)
        log.info("aprender voz de %s: %s (coerência %s)", nome, "ok" if ok else motivo, coerencia)
        if not ok:
            n._falar(f"{motivo} Tente de novo num lugar mais quieto, com a TV desligada.")
            return
        fim = f"Pronto, aprendi a voz de {nome}." if alvo else "Pronto, aprendi a sua voz."
        if len(dono.vozes()) == 1:
            fim += " Agora só atendo quem eu conheço. Para desligar, diga: Morrigan, esquece as vozes."
        if not n.cfg.voz_dono_ligado:
            fim += " Mas a opção está desligada no painel, em Voz e áudio."
        n._falar(fim)
