"""Registro em memória para o painel (E5b): conversas recentes, ações, erros e "não entendi".

Nada daqui vai para o disco: some ao fechar ou reiniciar a Morrigan.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

MAX_TROCAS = 10
VALIDADE = timedelta(minutes=30)  # como a memória curta do cérebro
MAX_ACOES = MAX_ERROS = 20


@dataclass(frozen=True)
class Troca:
    hora: datetime
    voce: str
    ela: str
    acao: str = ""  # "" = conversa


class Registro:
    def __init__(self, relogio: Callable[[], datetime] = datetime.now) -> None:
        self.relogio = relogio
        self.acordou = relogio()
        self.ultima_resposta: float | None = None  # segundos do último pedido
        self._trava = threading.Lock()
        self._trocas: list[Troca] = []
        self._acoes: list[tuple[datetime, str, bool]] = []
        self._erros: list[tuple[datetime, str]] = []
        self._nao_entendi: list[datetime] = []

    # ----- conversas -----

    def anotar_troca(self, voce: str, ela: str, acao: str = "") -> None:
        with self._trava:
            self._trocas = [*self._trocas, Troca(self.relogio(), voce, ela, acao)][-MAX_TROCAS:]

    def trocas(self) -> list[Troca]:
        limite = self.relogio() - VALIDADE
        with self._trava:
            self._trocas = [t for t in self._trocas if t.hora >= limite]
            return list(self._trocas)

    def limpar_trocas(self) -> None:
        with self._trava:
            self._trocas = []

    # ----- canal de eventos -----

    def evento(self, e: dict) -> None:
        agora, nome = self.relogio(), e.get("evento")
        with self._trava:
            if nome == "assistant.command_finished":
                self._acoes = [*self._acoes, (agora, str(e.get("acao", "")), bool(e.get("ok")))][-MAX_ACOES:]
            elif nome == "assistant.error":
                self._erros = [*self._erros, (agora, str(e.get("tipo", "")))][-MAX_ERROS:]
            elif nome == "assistant.not_understood":
                hoje = agora.date()
                self._nao_entendi = [d for d in self._nao_entendi if d.date() == hoje] + [agora]

    def acoes(self) -> list[tuple[datetime, str, bool]]:
        with self._trava:
            return list(self._acoes)

    def erros(self) -> list[tuple[datetime, str]]:
        with self._trava:
            return list(self._erros)

    def nao_entendi_hoje(self) -> int:
        hoje = self.relogio().date()
        with self._trava:
            return sum(d.date() == hoje for d in self._nao_entendi)
