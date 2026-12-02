"""Estado visual do corvo, a partir dos eventos da Morrigan."""

from __future__ import annotations

from enum import Enum


class Visual(Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    EXECUTING = "executing"
    GAME_MODE = "game_mode"
    DISABLED = "disabled"


DO_NUCLEO = {"esperando": Visual.IDLE, "ouvindo": Visual.LISTENING, "pensando": Visual.THINKING,
             "falando": Visual.SPEAKING, "jogo": Visual.GAME_MODE}
URGENTES = {Visual.LISTENING, Visual.SPEAKING, Visual.GAME_MODE, Visual.DISABLED}  # entram na hora
MINIMO = 0.6       # cada estado fica pelo menos isso na tela
COMANDO_LONGO = 1.0  # só voa "executando" se o comando passar disso


class Maquina:
    def __init__(self) -> None:
        self._base = Visual.IDLE
        self._jogo = False
        self._escondido = False
        self._cmd_desde: float | None = None
        self._mostrado = Visual.IDLE
        self._desde = float("-inf")

    def receber(self, msg: dict, agora: float) -> None:
        ev = msg["evento"]
        if ev == "assistant.state_changed":
            self._base = DO_NUCLEO[msg["estado"]]
        elif ev == "assistant.command_started":
            self._cmd_desde = agora
        elif ev == "assistant.command_finished":
            self._cmd_desde = None
        elif ev == "assistant.game_mode_changed":
            self._jogo = msg["ligado"]

    def esconder(self) -> None:
        self._escondido = True

    def _desejado(self, agora: float) -> Visual:
        if self._escondido:
            return Visual.DISABLED
        if self._jogo or self._base is Visual.GAME_MODE:
            return Visual.GAME_MODE
        if self._base in (Visual.LISTENING, Visual.SPEAKING):
            return self._base
        if self._cmd_desde is not None and agora - self._cmd_desde > COMANDO_LONGO:
            return Visual.EXECUTING
        return self._base

    def atual(self, agora: float) -> Visual:
        quer = self._desejado(agora)
        if quer is not self._mostrado and (quer in URGENTES or agora - self._desde >= MINIMO):
            self._mostrado, self._desde = quer, agora
        return self._mostrado
