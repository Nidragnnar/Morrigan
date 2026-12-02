"""Ponte com o corvo: abre o processo dele, manda os eventos e ouve os dois pedidos que ele pode fazer.

O corvo vive em outro processo (pythonw -m morrigan.corvo). Se ele cair, a Morrigan segue
normal e reabre até 3 vezes em 5 minutos; depois desiste até você mandar mostrar de novo.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .config import RAIZ, Config, salvar_valor

log = logging.getLogger(__name__)

PEDIDOS = frozenset({"ouvir", "esconder"})  # único caminho do corvo até a Morrigan
QUEDAS, JANELA = 3, 300.0
LEMBRAR = ("assistant.state_changed", "assistant.game_mode_changed")  # repetidos ao reabrir


def _python() -> str:
    """pythonw ao lado do python atual: o corvo abre sem janela de console."""
    w = Path(sys.executable).with_name("pythonw.exe")
    return str(w if w.exists() else sys.executable)


class PonteCorvo:
    def __init__(self, cfg: Config, ao_pedido: Callable[[str], None],
                 abrir: Callable[..., Any] = subprocess.Popen,
                 relogio: Callable[[], float] = time.monotonic) -> None:
        self.cfg, self.ao_pedido = cfg, ao_pedido
        self._abrir_fn, self._relogio = abrir, relogio
        self._proc = None
        self._quedas: list[float] = []
        self._ultimos: dict[str, dict] = {}
        self._trava = threading.RLock()
        self._leitores: list[threading.Thread] = []

    def _comando(self) -> list[str]:
        c = self.cfg
        return [_python(), "-m", "morrigan.corvo", "--tamanho", str(c.corvo_tamanho),
                "--velocidade", c.corvo_velocidade, "--frequencia", c.corvo_frequencia,
                "--no-jogo", c.corvo_no_jogo]

    def _abrir(self):
        try:
            p = self._abrir_fn(self._comando(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, cwd=str(RAIZ),
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as e:
            log.warning("o corvo não abriu: %s", e)
            return None
        t = threading.Thread(target=self._ouvir, args=(p,), daemon=True)
        t.start()
        self._leitores.append(t)
        for ev in self._ultimos.values():  # o corvo novo já nasce no estado certo
            self._escrever(p, ev)
        log.info("corvo aberto")
        return p

    def iniciar(self) -> None:
        if self.cfg.corvo_mostrar:
            with self._trava:
                self._quedas = []
                self._proc = self._abrir()

    @staticmethod
    def _escrever(p, evento: dict) -> bool:
        try:
            p.stdin.write((json.dumps(evento, ensure_ascii=False) + "\n").encode("utf-8"))
            p.stdin.flush()
            return True
        except (OSError, ValueError):
            return False

    def receber(self, evento: dict) -> None:
        """Assinante do canal de eventos."""
        if evento.get("evento") in LEMBRAR:
            self._ultimos[evento["evento"]] = evento
        with self._trava:
            p = self._proc
            if p is None:
                return
            if p.poll() is not None or not self._escrever(p, evento):
                self._caiu()

    def _caiu(self) -> None:
        agora = self._relogio()
        self._quedas = [t for t in self._quedas if agora - t < JANELA] + [agora]
        if len(self._quedas) > QUEDAS:
            log.warning("o corvo caiu %d vezes em 5 minutos: desisti do corvo", len(self._quedas))
            self._proc = None
            return
        log.warning("o corvo caiu; abrindo de novo")
        self._proc = self._abrir()  # o novo recebe o estado atual ao abrir

    def _ouvir(self, p) -> None:
        try:
            for linha in p.stdout:
                if len(linha) > 200:
                    continue
                try:
                    d = json.loads(linha)
                except ValueError:
                    continue
                if isinstance(d, dict) and set(d) == {"pedido"} and d["pedido"] in PEDIDOS:
                    try:
                        self.ao_pedido(d["pedido"])
                    except Exception:
                        log.exception("pedido do corvo")
        except (OSError, ValueError):
            pass

    def esperar_leitura(self, timeout: float) -> None:
        """Para os testes: espera as threads de leitura terminarem."""
        for t in self._leitores:
            t.join(timeout)

    def _fechar(self) -> None:
        p, self._proc = self._proc, None
        if p is not None:
            try:
                p.stdin.close()  # fim da entrada: o corvo voa para fora e termina
            except (OSError, ValueError):
                pass

    def mostrar(self, ligar: bool) -> None:
        """Bandeja, voz ou o menu do corvo: grava a escolha e abre/fecha o corvo."""
        self.cfg.corvo_mostrar = ligar
        try:
            salvar_valor("corvo", "mostrar", ligar)
        except Exception as e:
            log.warning("não gravei a escolha do corvo: %s", e)
        with self._trava:
            if ligar:
                if self._proc is None or self._proc.poll() is not None:
                    self._quedas = []
                    self._proc = self._abrir()
            else:
                self._fechar()

    def parar(self) -> None:
        with self._trava:
            p = self._proc
            self._fechar()
        if p is not None:
            try:
                p.wait(timeout=3)
            except Exception:
                pass  # ele sai sozinho pelo fim da entrada
