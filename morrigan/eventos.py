"""Canal de eventos do núcleo: a Morrigan anuncia o que está fazendo; bandeja e corvo escutam.

Só estados e nomes de ação passam por aqui, nunca o que você disse.
"""

from __future__ import annotations

import logging
import threading
from typing import Callable

log = logging.getLogger(__name__)

NOMES = frozenset({
    "assistant.started", "assistant.stopped", "assistant.state_changed",
    "assistant.listening", "assistant.thinking", "assistant.speaking",
    "assistant.command_started", "assistant.command_finished",
    "assistant.game_mode_changed", "assistant.error",
    "assistant.not_understood",  # ouviu o nome, mas o pedido veio vazio ou sem sentido
})


class Canal:
    def __init__(self) -> None:
        self._assinantes: list[Callable[[dict], None]] = []
        self._trava = threading.Lock()

    def assinar(self, fn: Callable[[dict], None]) -> None:
        with self._trava:
            self._assinantes.append(fn)

    def cancelar(self, fn: Callable[[dict], None]) -> None:
        with self._trava:
            if fn in self._assinantes:
                self._assinantes.remove(fn)

    def publicar(self, nome: str, **dados) -> None:
        if nome not in NOMES:
            raise ValueError(f"evento desconhecido: {nome}")
        evento = {"evento": nome, **dados}
        with self._trava:
            lista = list(self._assinantes)
        for fn in lista:
            try:
                fn(dict(evento))  # cópia: um assinante não mexe no do outro
            except Exception as e:  # quem escuta não pode derrubar a Morrigan
                log.warning("assinante de %s falhou: %s: %s", nome, type(e).__name__, e)


canal = Canal()
