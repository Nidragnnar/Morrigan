"""Aprender uma voz pela conversa: ela fala 3 frases, você repete cada uma depois do bipe.

Textos fixos: são instruções e precisam sair sempre iguais (não passam pela persona)."""

from __future__ import annotations

import logging
import re
from typing import Callable

from .voz_dono import FRASES, SR, VOZ_APRENDER, baixar_modelo, so_voz

log = logging.getLogger(__name__)

TENTATIVAS = 2   # por frase
ESPERA = 8       # segundos para começar a repetir
_PREFIXO = re.compile(r"(?i)^(?:(?:o )?nome (?:dela|dele) (?:é|e)|(?:ela|ele) se chama|se chama|chama|é (?:a|o)|é)\s+")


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
        try:
            self._conversa(alvo)
        finally:
            self.rodando = False

    def _gravar(self, frase: str):
        n = self.n
        from .ouvido import alucinacao
        for tentativa in range(TENTATIVAS):
            n._falar(("Repita: " if tentativa == 0 else "De novo, um pouco mais alto: ") + frase)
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
        if alvo == "outra":
            nome = nome_da_resposta(n._perguntar("Como se chama a pessoa?"))
            nome = nome or f"Pessoa {len(dono.vozes()) + 1}"
        else:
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
