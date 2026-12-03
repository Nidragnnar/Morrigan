"""Janela do painel (pywebview + WebView2) e a ponte com a Morrigan pelas linhas JSON.

A página só fala com o Python pela Api (js_api): cada pedido é conferido antes de sair.
"""

from __future__ import annotations

import ctypes
import itertools
import json
import logging
import threading
import time
from pathlib import Path
from typing import Callable, TextIO

from .mensagens import SECOES, validar_do_nucleo, validar_pedido

log = logging.getLogger(__name__)

PAGINA = Path(__file__).with_name("web") / "index.html"
SEM_RESPOSTA = {"ok": False, "erro": "A Morrigan não respondeu."}
MAXIMO_COPIAR = 20_000  # caracteres
CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002


class SemWebView2(RuntimeError):
    """Falta o WebView2: sem ele o pywebview cai no motor do Internet Explorer e a página quebra."""


_CHAVES_WEBVIEW2 = (
    ("HKEY_LOCAL_MACHINE", r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
    ("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
    ("HKEY_CURRENT_USER", r"Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
)


def _ler_pv() -> list[str | None]:
    """Versão ('pv') do WebView2 em cada chave do registro; None onde não existe."""
    import winreg
    valores: list[str | None] = []
    for raiz, caminho in _CHAVES_WEBVIEW2:
        try:
            with winreg.OpenKey(getattr(winreg, raiz), caminho) as k:
                valores.append(str(winreg.QueryValueEx(k, "pv")[0]))
        except OSError:
            valores.append(None)
    return valores


def tem_webview2(ler: Callable[[], list] = _ler_pv) -> bool:
    """Mesma conferência do instalador: alguma versão que não seja vazia nem 0.0.0.0."""
    return any(v and v != "0.0.0.0" for v in ler())


def _criar_janela(*a, **k):
    import webview
    return webview.create_window(*a, **k)


def _cb():
    """user32 e kernel32 com os tipos certos (ponteiros de 64 bits)."""
    from ctypes import wintypes
    u32, k32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u32.SetClipboardData.restype = wintypes.HANDLE
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    k32.GlobalFree.restype = wintypes.HGLOBAL
    return u32, k32


class Ponte:
    """Lê eventos e respostas da Morrigan numa thread; pedidos esperam a resposta pelo id."""

    def __init__(self, entrada: TextIO, saida: TextIO, ao_evento: Callable[[dict], None],
                 ao_fim: Callable[[], None] = lambda: None) -> None:
        self.entrada, self.saida = entrada, saida
        self.ao_evento, self.ao_fim = ao_evento, ao_fim
        self._ids = itertools.count(1)
        self._esperando: dict[int, tuple[threading.Event, list]] = {}
        self._trava = threading.Lock()
        self._acabou = threading.Event()

    def iniciar(self) -> None:
        threading.Thread(target=self._ler, daemon=True).start()

    def _ler(self) -> None:
        try:
            for linha in self.entrada:
                try:
                    d = validar_do_nucleo(linha.strip())
                    if d is None:
                        continue
                    if "resposta" in d:
                        with self._trava:
                            espera = self._esperando.pop(d["resposta"], None)
                        if espera:
                            espera[1].append(d["dados"])
                            espera[0].set()
                    else:
                        self.ao_evento(d)
                except Exception:  # uma linha ruim não para a leitura
                    log.exception("linha da Morrigan")
        except (OSError, ValueError):
            pass
        finally:
            self._acabou.set()
            with self._trava:
                pendentes, self._esperando = list(self._esperando.values()), {}
            for ev, _ in pendentes:  # ninguém fica esperando uma Morrigan que já foi
                ev.set()
            self.ao_fim()

    def pedir(self, nome: str, campos: dict, espera: float = 5.0) -> dict:
        if self._acabou.is_set():
            return SEM_RESPOSTA
        id_ = next(self._ids)
        ev, caixa = threading.Event(), []
        with self._trava:
            self._esperando[id_] = (ev, caixa)
            try:
                self.saida.write(json.dumps({"pedido": nome, "id": id_, **campos}, ensure_ascii=False) + "\n")
                self.saida.flush()
            except (OSError, ValueError):
                self._esperando.pop(id_, None)
                return SEM_RESPOSTA
        ev.wait(espera)
        with self._trava:
            self._esperando.pop(id_, None)
        return caixa[0] if caixa else SEM_RESPOSTA


class Api:
    """O que a página enxerga (window.pywebview.api)."""

    def __init__(self, ponte: Ponte) -> None:
        self._ponte = ponte

    def pedir(self, nome: str, campos: dict | None = None) -> dict:
        campos = campos if isinstance(campos, dict) else {}
        pedido = {"pedido": nome, "id": 1, **campos}
        try:
            linha = json.dumps(pedido, ensure_ascii=False)
        except (TypeError, ValueError):
            linha = ""
        if validar_pedido(linha) is None:
            return {"ok": False, "erro": "Pedido recusado."}
        return self._ponte.pedir(nome, campos, espera=8.0 if nome == "diagnostico" else 5.0)

    def copiar(self, texto) -> bool:
        """'Copiar relatório': a página não copia sozinha (CSP), então copia daqui."""
        if not isinstance(texto, str):
            return False
        h = None
        try:
            dados = (texto[:MAXIMO_COPIAR] + "\0").encode("utf-16-le")  # texto quebrado cai no except
            u32, k32 = _cb()
            # Prepara a memória antes: se falhar, o que você tinha copiado continua lá.
            h = k32.GlobalAlloc(GMEM_MOVEABLE, len(dados))
            if not h:
                return False
            ptr = k32.GlobalLock(h)
            if not ptr:
                return False
            ctypes.memmove(ptr, dados, len(dados))
            k32.GlobalUnlock(h)
            for _ in range(10):  # outro programa (histórico do Windows, Ditto) pode estar com ela
                if u32.OpenClipboard(None):
                    break
                time.sleep(0.05)
            else:
                return False
            try:
                u32.EmptyClipboard()
                if u32.SetClipboardData(CF_UNICODETEXT, h):
                    h = None  # agora é do Windows
                    return True
                return False
            finally:
                u32.CloseClipboard()
        except Exception:
            log.warning("copiar falhou", exc_info=True)
            return False
        finally:
            if h:
                k32.GlobalFree(h)  # o Windows não ficou com ela

    def registrar_erro(self, texto) -> None:
        """Erro de script na página: só vai para o painel.log (nunca para a Morrigan)."""
        log.warning("erro na página: %s", str(texto)[:300])


def _ler_posicao(arquivo: Path) -> dict:
    try:
        d = json.loads(arquivo.read_text(encoding="utf-8"))
        if all(isinstance(d.get(k), int) for k in ("x", "y", "largura", "altura")):
            return d
    except (OSError, ValueError, AttributeError):
        pass
    return {}


def abrir(entrada: TextIO, saida: TextIO, secao: str | None, posicao: Path) -> None:
    """Cria a janela e só volta quando ela fecha (fechada por você ou pelo fim da entrada)."""
    if not tem_webview2():
        raise SemWebView2("falta o WebView2 Runtime")
    import webview

    pos = _ler_posicao(posicao)
    janela = None
    pronta = threading.Event()
    fila: list[str] = []  # eventos que chegam antes da página carregar

    def rodar_js(codigo: str) -> None:
        if not pronta.is_set():
            fila.append(codigo)
            return
        try:
            janela.evaluate_js(codigo)
        except Exception:
            log.debug("evaluate_js falhou", exc_info=True)

    def ao_evento(e: dict) -> None:
        if e["evento"] == "painel.frente":
            try:
                janela.restore()
                janela.on_top = True  # traz para frente sem ficar sempre por cima
                janela.on_top = False
            except Exception:
                pass
            if e.get("secao") in SECOES:
                rodar_js(f"morrigan.abrir({json.dumps(e['secao'])})")
            return
        rodar_js(f"morrigan.evento({json.dumps(e, ensure_ascii=False)})")

    def ao_fim() -> None:
        try:
            janela.destroy()
        except Exception:
            pass

    ponte = Ponte(entrada, saida, ao_evento, ao_fim)
    janela = _criar_janela(
        "Morrigan", PAGINA.as_uri(), js_api=Api(ponte),
        width=pos.get("largura", 1120), height=pos.get("altura", 700), x=pos.get("x"), y=pos.get("y"),
        min_size=(960, 620), background_color="#070509")

    def carregou() -> None:
        pronta.set()
        if secao in SECOES:
            fila.append(f"morrigan.abrir({json.dumps(secao)})")
        while fila:
            rodar_js(fila.pop(0))

    def fechando() -> None:
        try:
            posicao.write_text(json.dumps({"x": janela.x, "y": janela.y, "largura": janela.width,
                                           "altura": janela.height}), encoding="utf-8")
        except Exception:
            pass

    janela.events.loaded += carregou
    janela.events.closing += fechando
    ponte.iniciar()
    webview.start(private_mode=True)
