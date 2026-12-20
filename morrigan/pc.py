"""Ações no Windows: programas, janelas, volume, mídia, energia."""

from __future__ import annotations

import ctypes
import difflib
import json
import os
import subprocess
import time
import webbrowser
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus

import psutil

from .texto import normalizar

user32 = ctypes.windll.user32
SEM_JANELA = 0x08000000  # CREATE_NO_WINDOW


@dataclass(frozen=True)
class App:
    nome: str
    appid: str

    @property
    def exe(self) -> str:
        """Nome do executável, quando o AppID aponta para um .exe."""
        return Path(self.appid).stem.lower() if self.appid.lower().endswith(".exe") else ""


# ---------- Programas ----------

def listar_apps() -> list[App]:
    """Programas do Menu Iniciar (os mesmos que o Windows mostra)."""
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
        capture_output=True, text=True, encoding="utf-8", creationflags=SEM_JANELA, timeout=30,
    )
    dados = json.loads(r.stdout or "[]")
    if isinstance(dados, dict):
        dados = [dados]
    return [App(d["Name"], d["AppID"]) for d in dados if d.get("Name") and d.get("AppID")]


def achar_app(falado: str, apps: list[App], apelidos: dict[str, str]) -> App | None:
    """Acha o programa mais parecido com o que foi falado."""
    alvo = normalizar(falado)
    apelidos_n = {normalizar(k): normalizar(v) for k, v in apelidos.items()}
    alvo = apelidos_n.get(alvo, alvo)
    if not alvo:
        return None
    por_nome = {normalizar(a.nome): a for a in apps}
    if alvo in por_nome:
        return por_nome[alvo]
    # Nome começa com o falado ("visual studio" -> "visual studio code").
    comeca = sorted((n for n in por_nome if n.startswith(alvo + " ")), key=len)
    if comeca:
        return por_nome[comeca[0]]
    # Falado aparece como palavra(s) inteira(s) no nome ("steam" em "steam vr").
    contem = sorted((n for n in por_nome if f" {alvo} " in f" {n} "), key=len)
    if contem:
        return por_nome[contem[0]]
    parecido = difflib.get_close_matches(alvo, list(por_nome), n=1, cutoff=0.75)
    return por_nome[parecido[0]] if parecido else None


def abrir_app(app: App) -> None:
    subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app.appid}"], creationflags=SEM_JANELA)


def abrir_pasta(pasta_usuario: str) -> Path:
    p = Path.home() / pasta_usuario
    os.startfile(p)
    return p


# ---------- Janelas ----------

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def janelas() -> list[tuple[int, str, str]]:
    """(hwnd, título, nome do processo) das janelas visíveis com título."""
    saida: list[tuple[int, str, str]] = []

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        try:
            proc = psutil.Process(pid.value).name()
        except psutil.Error:
            proc = ""
        saida.append((hwnd, buf.value, proc))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return saida


def janelas_do(falado: str, apps: list[App], apelidos: dict[str, str]) -> list[int]:
    """Janelas do programa falado (pelo processo ou pelo fim do título)."""
    alvo = normalizar(falado)
    alvo = {normalizar(k): normalizar(v) for k, v in apelidos.items()}.get(alvo, alvo)
    app = achar_app(falado, apps, apelidos)
    nomes = {alvo}
    if app:
        nomes.add(normalizar(app.nome))
        if app.exe:
            nomes.add(app.exe)
    achadas = []
    for hwnd, titulo, proc in janelas():
        p = normalizar(Path(proc).stem)
        t = normalizar(titulo)
        if p in nomes or any(n and (t == n or t.endswith(" " + n)) for n in nomes):
            achadas.append(hwnd)
    return achadas


def fechar(falado: str, apps: list[App], apelidos: dict[str, str]) -> int:
    """Fecha (como clicar no X) as janelas do programa. Devolve quantas."""
    achadas = janelas_do(falado, apps, apelidos)
    for hwnd in achadas:
        user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    return len(achadas)


def focar(hwnd: int) -> None:
    """Traz a janela para a frente (restaura se estiver minimizada)."""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    # O Windows só deixa trocar o foco se "houve tecla": um Alt solto libera.
    user32.keybd_event(0x12, 0, 0, 0)
    user32.keybd_event(0x12, 0, 2, 0)
    user32.SetForegroundWindow(hwnd)


def janela_atual() -> int:
    return user32.GetForegroundWindow()


def janela_mostrar(hwnd: int, modo: str) -> None:
    """modo: 'maximizar', 'minimizar' ou 'fechar'."""
    if modo == "fechar":
        user32.PostMessageW(hwnd, 0x0010, 0, 0)
    else:
        user32.ShowWindow(hwnd, 3 if modo == "maximizar" else 6)  # SW_MAXIMIZE / SW_MINIMIZE


# ---------- Área de transferência (só texto) ----------

_k32 = ctypes.windll.kernel32
_k32.GlobalLock.restype = ctypes.c_void_p
_k32.GlobalLock.argtypes = [ctypes.c_void_p]
_k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
_k32.GlobalAlloc.restype = ctypes.c_void_p
user32.GetClipboardData.restype = ctypes.c_void_p
user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
CF_UNICODETEXT = 13


def _abrir_area() -> bool:
    for _ in range(10):  # outro programa pode estar com ela aberta
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.05)
    return False


def ler_area() -> str | None:
    """Texto da área de transferência (None se não houver texto)."""
    if not _abrir_area():
        return None
    try:
        h = user32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return None
        p = _k32.GlobalLock(h)
        try:
            return ctypes.wstring_at(p)
        finally:
            _k32.GlobalUnlock(h)
    finally:
        user32.CloseClipboard()


def escrever_area(texto: str) -> None:
    dados = ctypes.create_unicode_buffer(texto)
    tam = ctypes.sizeof(dados)
    h = _k32.GlobalAlloc(0x0002, tam)  # GMEM_MOVEABLE
    p = _k32.GlobalLock(h)
    ctypes.memmove(p, dados, tam)
    _k32.GlobalUnlock(h)
    if _abrir_area():
        try:
            user32.EmptyClipboard()
            user32.SetClipboardData(CF_UNICODETEXT, h)
        finally:
            user32.CloseClipboard()


def texto_selecionado() -> str:
    """Copia o texto selecionado na janela em foco e devolve a área de transferência como estava."""
    antes = ler_area()
    marca = "⁣morrigan⁣"  # se continuar lá depois do Ctrl+C, nada estava selecionado
    escrever_area(marca)
    tecla("ctrl+c")
    texto = marca
    for _ in range(10):
        time.sleep(0.05)
        texto = ler_area() or ""
        if texto != marca:
            break
    if antes is not None:
        escrever_area(antes)
    return "" if texto == marca else texto.strip()


def tecla(combinacao: str) -> None:
    """Aperta a tecla/atalho na janela em foco ('enter', 'ctrl+c')."""
    import keyboard
    keyboard.send(combinacao)


def alternar_janela() -> None:
    import keyboard
    keyboard.send("alt+tab")


def digitar(texto: str) -> None:
    """Digita o texto na janela em foco (aceita acentos)."""
    import keyboard
    keyboard.write(texto, delay=0.005)


def print_tela() -> Path:
    """Salva um print de todas as telas em Imagens\\Screenshots."""
    from datetime import datetime

    from PIL import ImageGrab
    pasta = Path.home() / "Pictures" / "Screenshots"
    pasta.mkdir(parents=True, exist_ok=True)
    arq = pasta / f"Morrigan_{datetime.now():%Y-%m-%d_%H-%M-%S}.png"
    ImageGrab.grab(all_screens=True).save(arq)
    return arq


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def _monitor_em_foco() -> tuple[int, int, int, int] | None:
    """Retângulo (em pixels de verdade) do monitor da janela em foco."""
    antes = None
    try:
        antes = user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # por monitor (v2): pixels reais
    except Exception:
        pass
    try:
        hmon = user32.MonitorFromWindow(user32.GetForegroundWindow(), 2)  # 2 = o mais perto
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(info)
        if not hmon or not user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            return None
        r = info.rcMonitor
        return r.left, r.top, r.right, r.bottom
    finally:
        if antes:
            user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(antes))


def print_da_tela() -> bytes:
    """Print do monitor em foco, reduzido, em PNG só na memória (nunca vai para o disco)."""
    import io

    from PIL import ImageGrab

    from .visao import reduzir
    caixa = _monitor_em_foco()
    img = ImageGrab.grab(bbox=caixa, all_screens=True) if caixa else ImageGrab.grab()
    saida = io.BytesIO()
    reduzir(img.convert("RGB")).save(saida, "PNG")
    return saida.getvalue()


def area_de_trabalho() -> None:
    import keyboard
    keyboard.send("windows+d")


# ---------- Volume ----------

def _volume():
    from pycaw.pycaw import AudioUtilities
    return AudioUtilities.GetSpeakers().EndpointVolume


def volume_atual() -> int:
    return round(_volume().GetMasterVolumeLevelScalar() * 100)


def volume_definir(pct: int) -> int:
    pct = max(0, min(100, pct))
    v = _volume()
    v.SetMasterVolumeLevelScalar(pct / 100, None)
    if pct > 0:
        v.SetMute(0, None)
    return pct


def volume_mudo(mudo: bool) -> None:
    _volume().SetMute(1 if mudo else 0, None)


def esta_mudo() -> bool:
    return bool(_volume().GetMute())


# ---------- Mídia ----------

def _tecla(vk: int) -> None:
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, 2, 0)  # KEYEVENTF_KEYUP


def midia_pausar() -> None:
    _tecla(0xB3)


def midia_proxima() -> None:
    _tecla(0xB0)


def midia_anterior() -> None:
    _tecla(0xB1)


# ---------- Web ----------

def abrir_site(url: str) -> None:
    webbrowser.open(url)


def pesquisar(termo: str) -> None:
    webbrowser.open("https://www.google.com/search?q=" + quote_plus(termo))


def youtube(termo: str) -> None:
    webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(termo))


# ---------- Energia ----------

def bloquear() -> None:
    user32.LockWorkStation()


def desligar(reiniciar: bool = False, segundos: int = 60) -> None:
    subprocess.run(["shutdown", "/r" if reiniciar else "/s", "/t", str(segundos)], creationflags=SEM_JANELA)


def cancelar_desligar() -> bool:
    return subprocess.run(["shutdown", "/a"], creationflags=SEM_JANELA).returncode == 0
