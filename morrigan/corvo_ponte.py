"""Ponte com o corvo: abre o processo dele, manda os eventos e ouve os três pedidos que ele pode fazer.

O corvo vive em outro processo (pythonw -m morrigan.corvo). Se ele cair, a Morrigan segue
normal e reabre até 3 vezes em 5 minutos; depois desiste até você mandar mostrar de novo.
"""

from __future__ import annotations

import json
import logging
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .config import RAIZ, Config, salvar_valor

log = logging.getLogger(__name__)

PEDIDOS = frozenset({"ouvir", "esconder", "painel"})  # único caminho do corvo até a Morrigan
QUEDAS, JANELA = 3, 300.0
LEMBRAR = ("assistant.state_changed", "assistant.game_mode_changed")  # repetidos ao reabrir


class _Entrada:
    """Escreve no corvo numa thread própria: um corvo pendurado nunca segura quem publica
    (laço principal, executor, modo jogo)."""

    LIMITE = 100

    def __init__(self, p) -> None:
        self.p = p
        self.fila: queue.Queue = queue.Queue(maxsize=self.LIMITE)
        self.falhou = threading.Event()
        self._t = threading.Thread(target=self._escrever, daemon=True)
        self._t.start()

    def mandar(self, evento: dict) -> None:
        try:
            self.fila.put_nowait(evento)
        except queue.Full:
            pass  # o corvo não está lendo: descarta (o próximo estado chega de novo)

    def _escrever(self) -> None:
        while True:
            ev = self.fila.get()
            try:
                if ev is None:
                    self.p.stdin.close()  # fim da entrada: o corvo voa para fora e termina
                    return
                self.p.stdin.write((json.dumps(ev, ensure_ascii=False) + "\n").encode("utf-8"))
                self.p.stdin.flush()
            except (OSError, ValueError):
                self.falhou.set()
                if ev is None:
                    return
            finally:
                self.fila.task_done()

    def fechar(self, espera: float = 0.5) -> None:
        while True:
            try:
                self.fila.put_nowait(None)
                break
            except queue.Full:  # abre espaço para o aviso de fim
                try:
                    self.fila.get_nowait()
                    self.fila.task_done()
                except queue.Empty:
                    pass
        self._t.join(espera)

    def esperar(self, timeout: float) -> None:
        fim = time.monotonic() + timeout
        while self.fila.unfinished_tasks and time.monotonic() < fim:
            time.sleep(0.01)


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
        self._entrada: _Entrada | None = None
        self._quedas: list[float] = []
        self._ultimos: dict[str, dict] = {}
        self._trava = threading.RLock()
        self._leitores: list[threading.Thread] = []

    def _comando(self) -> list[str]:
        c = self.cfg
        return [_python(), "-m", "morrigan.corvo", "--tamanho", str(c.corvo_tamanho),
                "--velocidade", c.corvo_velocidade, "--frequencia", c.corvo_frequencia,
                "--no-jogo", c.corvo_no_jogo, "--tela", c.corvo_tela,
                "--olhar-cursor", "sim" if c.corvo_olhar_cursor else "nao"]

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
        self._entrada = _Entrada(p)
        for ev in list(self._ultimos.values()):  # o corvo novo já nasce no estado certo
            self._entrada.mandar(ev)
        log.info("corvo aberto")
        return p

    def iniciar(self) -> None:
        if self.cfg.corvo_mostrar:
            with self._trava:
                self._quedas = []
                self._proc = self._abrir()

    def receber(self, evento: dict) -> None:
        """Assinante do canal de eventos. Nunca espera o corvo: só põe na fila da escrita."""
        with self._trava:
            if evento.get("evento") in LEMBRAR:
                self._ultimos[evento["evento"]] = evento
            p = self._proc
            if p is None:
                return
            if p.poll() is not None or (self._entrada and self._entrada.falhou.is_set()):
                self._caiu()  # o novo recebe o estado lembrado ao abrir
                return
            self._entrada.mandar(evento)

    def _caiu(self) -> None:
        agora = self._relogio()
        self._quedas = [t for t in self._quedas if agora - t < JANELA] + [agora]
        if len(self._quedas) > QUEDAS:
            log.warning("o corvo caiu %d vezes em 5 minutos: desisti do corvo", len(self._quedas))
            self._proc, self._entrada = None, None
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
                    pedido = d.get("pedido") if isinstance(d, dict) and set(d) == {"pedido"} else None
                    if isinstance(pedido, str) and pedido in PEDIDOS:
                        self.ao_pedido(pedido)
                except ValueError:
                    continue
                except Exception:  # uma linha estranha não pode parar a escuta dos cliques
                    log.exception("pedido do corvo")
        except (OSError, ValueError):
            pass

    def esperar_escrita(self, timeout: float) -> None:
        """Para os testes: espera a fila de escrita esvaziar."""
        if self._entrada:
            self._entrada.esperar(timeout)

    def esperar_leitura(self, timeout: float) -> None:
        """Para os testes: espera as threads de leitura terminarem."""
        for t in self._leitores:
            t.join(timeout)

    def _fechar(self) -> None:
        e, self._proc, self._entrada = self._entrada, None, None
        if e is not None:
            e.fechar()  # fim da entrada: o corvo voa para fora e termina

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

    def reabrir(self) -> None:
        """Opções do corvo mudaram (painel): fecha e abre de novo, que ele lê as opções ao abrir."""
        with self._trava:
            if self._proc is None:
                return
            self._fechar()
            self._quedas = []
            self._proc = self._abrir()  # o novo espera a trava do antigo (--espera)

    def parar(self) -> None:
        with self._trava:
            p = self._proc
            self._fechar()
        if p is not None:
            try:
                p.wait(timeout=3)
            except Exception:
                pass  # ele sai sozinho pelo fim da entrada
