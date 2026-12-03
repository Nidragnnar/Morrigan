"""Ponte com o painel: abre o processo dele, repassa os eventos e atende os pedidos da página.

O painel vive em outro processo (pythonw -m morrigan.painel). Ele nunca toca nos arquivos:
cada pedido vem por uma linha JSON, é conferido aqui e respondido pelo Atendente.
Se o painel não abrir (sem WebView2, por exemplo), a Morrigan segue normal.
"""

from __future__ import annotations

import json
import logging
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from .config import RAIZ, Config
from .corvo_ponte import _Entrada, _python
from .painel.mensagens import CODIGO_SEM_WEBVIEW2, MAXIMO, MAXIMO_RESPOSTA, SECOES, validar_pedido

log = logging.getLogger(__name__)

ERRO = {"ok": False, "erro": "Não consegui fazer isso agora."}
AVISO_SEM_PAINEL = "O painel não abriu. Veja no GUIA o que fazer (WebView2)."
MORTE_RAPIDA = 10.0  # segundos: saiu antes disso sem pedir nada = não abriu


class PontePainel:
    def __init__(self, cfg: Config, atendente, abrir: Callable[..., Any] = subprocess.Popen,
                 avisar: Callable[[str], None] | None = None,
                 relogio: Callable[[], float] = time.monotonic) -> None:
        self.cfg, self.atendente = cfg, atendente
        self._abrir_fn = abrir
        self._avisar, self._relogio = avisar, relogio
        self._parando = False
        self._proc = None
        self._entrada: _Entrada | None = None
        self._trava = threading.Lock()
        self._fila = ThreadPoolExecutor(max_workers=2, thread_name_prefix="painel")

    def _vivo(self) -> bool:
        return (self._proc is not None and self._proc.poll() is None
                and self._entrada is not None and not self._entrada.falhou.is_set())

    def abrir(self, secao: str | None = None) -> None:
        """Clique no corvo, bandeja ou voz. Já aberto: só traz para frente (e muda de seção)."""
        with self._trava:
            if self._vivo():
                frente = {"evento": "painel.frente"}
                if secao in SECOES:
                    frente["secao"] = secao
                self._entrada.mandar(frente)
                return
            if self._entrada is not None:  # o anterior morreu: solta a thread de escrita dele
                self._entrada.fechar(espera=0)
            self._proc, self._entrada = None, None
            cmd = [_python(), "-m", "morrigan.painel"] + (["--secao", secao] if secao in SECOES else [])
            try:
                p = self._abrir_fn(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, cwd=str(RAIZ),
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except Exception as e:
                log.warning("o painel não abriu: %s", e)
                return
            self._proc, self._entrada = p, _Entrada(p)
            threading.Thread(target=self._ouvir, args=(p, self._entrada, self._relogio()), daemon=True).start()
            log.info("painel aberto")

    def receber(self, evento: dict) -> None:
        """Assinante do canal de eventos. Nunca espera o painel: só põe na fila da escrita.

        Painel abrindo agora (trava ocupada pelo Popen): o evento é descartado; a página nova
        lê o estado atual ao carregar, e a voz não espera o Windows criar o processo."""
        if not self._trava.acquire(blocking=False):
            return
        try:
            if self._vivo():
                self._entrada.mandar(evento)
        finally:
            self._trava.release()

    def _ouvir(self, p, entrada: _Entrada, inicio: float) -> None:
        respondeu = False
        try:
            for linha in p.stdout:
                if len(linha) > MAXIMO:
                    continue
                try:
                    pedido = validar_pedido(linha.decode("utf-8", "replace").strip())
                    if pedido is not None:
                        respondeu = True
                        self._fila.submit(self._responder, entrada, pedido)
                except Exception:  # uma linha estranha não para a escuta dos pedidos
                    log.exception("pedido do painel")
        except (OSError, ValueError):
            pass
        # Avisa se faltou o WebView2 (o painel diz pelo código de saída) ou se ele quebrou logo,
        # sem a página pedir nada. Saída 0 (você fechou, ou já havia um painel) nunca avisa.
        try:
            codigo = p.wait(timeout=5)
        except Exception:
            codigo = None
        quebrou = codigo not in (0, None) and not respondeu and self._relogio() - inicio < MORTE_RAPIDA
        if not self._parando and (codigo == CODIGO_SEM_WEBVIEW2 or quebrou):
            log.warning("o painel fechou sem abrir a página")
            if self._avisar is not None:
                try:
                    self._avisar(AVISO_SEM_PAINEL)
                except Exception:
                    log.exception("aviso do painel")

    def _responder(self, entrada: _Entrada, pedido: dict) -> None:
        try:
            dados = self.atendente.atender(pedido)
            if len(json.dumps(dados, ensure_ascii=False)) > MAXIMO_RESPOSTA - 100:  # cabe na linha com o id
                log.warning("resposta grande demais para o painel: %s", pedido["pedido"])
                dados = ERRO
        except Exception:
            log.exception("pedido do painel: %s", pedido.get("pedido"))
            dados = ERRO
        entrada.mandar({"resposta": pedido["id"], "dados": dados})

    def esperar_escrita(self, timeout: float) -> None:
        """Para os testes: espera a fila de escrita esvaziar."""
        if self._entrada:
            self._entrada.esperar(timeout)

    def parar(self) -> None:
        """Fecha a entrada: o painel fecha a janela e termina sozinho."""
        with self._trava:
            self._parando = True  # a Morrigan saindo fecha o painel: não é "não abriu"
            e, self._proc, self._entrada = self._entrada, None, None
        if e is not None:
            e.fechar()
        self._fila.shutdown(wait=False, cancel_futures=True)
