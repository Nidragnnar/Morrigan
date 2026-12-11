"""Chamadas do Windows para a janela do corvo: DPI, estilos, monitores e instância única."""

from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes

from .voo import Monitor

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_NOACTIVATE = 0x08000000
HWND_TOPMOST = -1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_FRAMECHANGED = 0x1, 0x2, 0x10, 0x20

user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.FindWindowExW.restype = wintypes.HWND
user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_uint]
kernel32.CreateMutexW.restype = wintypes.HANDLE
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.MonitorFromWindow.restype = wintypes.HMONITOR
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
MONITOR_DEFAULTTONEAREST = 2

_trava = None  # fica aberta enquanto o corvo viver


def per_monitor_dpi() -> None:
    """Pixels de verdade em cada monitor (sem o Windows esticar a janela)."""
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


def estilos_corvo(hwnd: int) -> int:
    """Fora da barra de tarefas e do Alt+Tab, não rouba o foco, sempre por cima."""
    ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    ex = (ex | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST) & ~WS_EX_APPWINDOW
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED)
    return ex


def posicao_cursor() -> tuple[int, int] | None:
    """Onde está o mouse (pixels de verdade, como os monitores). None se não der para ler."""
    p = wintypes.POINT()
    return (p.x, p.y) if user32.GetCursorPos(ctypes.byref(p)) else None


def janela_da_frente() -> int:
    return user32.GetForegroundWindow() or 0


# A área de trabalho ocupa todos os monitores juntos: não diz em qual você está.
_AREA_DE_TRABALHO = ("Progman", "WorkerW")


def escolher_ponto(classe: str, monitor: tuple[int, int, int, int] | None) -> tuple[int, int] | None:
    """Meio do monitor da janela da frente; None (fica onde está) para a área de trabalho."""
    if classe in _AREA_DE_TRABALHO or monitor is None:
        return None
    esq, topo, dir_, base = monitor
    return (esq + dir_) // 2, (topo + base) // 2


def ponto_da_janela_ativa() -> tuple[int, int] | None:
    """Meio do monitor da janela em que você está (para o corvo ficar nele); None se não souber.

    MonitorFromWindow acerta também com a janela minimizada (usa onde ela volta a aparecer)."""
    h = user32.GetForegroundWindow()
    if not h:
        return None
    nome = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(h, nome, 64)
    hmon = user32.MonitorFromWindow(h, MONITOR_DEFAULTTONEAREST)
    info = _MONITORINFO()
    info.cbSize = ctypes.sizeof(info)
    if not hmon or not user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
        return None
    m = info.rcMonitor
    return escolher_ponto(nome.value, (m.left, m.top, m.right, m.bottom))


def devolver_foco(anterior: int) -> bool:
    """Com o usuário parado, o Windows deixa uma janela nova tomar o foco ao nascer (mesmo
    sem ativar): se foi o corvo que ficou na frente, devolve para quem estava."""
    if not anterior:
        return False
    dono = wintypes.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(dono))
    if dono.value != os.getpid():
        return False
    return bool(user32.SetForegroundWindow(anterior))


def estilos_de(hwnd: int) -> int:
    return user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def descontar_barra(area: tuple[int, int, int, int], barra: tuple[int, int, int, int] | None,
                    monitor: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Barra de tarefas em "ocultar automaticamente" não sai da área útil do Windows,
    mas aparece por cima: o corvo pousa em cima dela, não atrás."""
    if not barra:
        return area
    esq, topo, dir_, base = area
    bx0, by0, bx1, by1 = barra
    mx0, my0, mx1, my1 = monitor
    # encostada embaixo deste monitor (escondida, ela fica quase toda fora da tela: vale a altura)
    if bx0 < mx1 and bx1 > mx0 and by1 >= my1 and by0 > (my0 + my1) / 2:
        base = min(base, my1 - (by1 - by0))
    return esq, topo, dir_, base


def _barras() -> list[tuple[int, int, int, int]]:
    lista = []
    for classe in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        h = user32.FindWindowW(classe, None)
        while h:
            r = wintypes.RECT()
            if user32.IsWindowVisible(h) and user32.GetWindowRect(h, ctypes.byref(r)):
                lista.append((r.left, r.top, r.right, r.bottom))
            h = user32.FindWindowExW(None, h, classe, None)
    return lista


def monitores() -> list[Monitor]:
    """Monitores conectados, com área útil (sem a barra de tarefas) e escala."""
    lista: list[Monitor] = []
    barras = _barras()
    Proc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC,
                              ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def um(hmon, _hdc, _rc, _dado):
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            escala = 1.0
            try:
                dx, dy = wintypes.UINT(), wintypes.UINT()
                if ctypes.windll.shcore.GetDpiForMonitor(hmon, 0, ctypes.byref(dx), ctypes.byref(dy)) == 0:
                    escala = dx.value / 96
            except Exception:
                pass
            m, w = info.rcMonitor, info.rcWork
            area = (w.left, w.top, w.right, w.bottom)
            for b in barras:
                area = descontar_barra(area, b, (m.left, m.top, m.right, m.bottom))
            lista.append(Monitor(m.left, m.top, m.right - m.left, m.bottom - m.top, area=area, escala=escala,
                                 principal=bool(info.dwFlags & 1)))
        return 1
    user32.EnumDisplayMonitors(None, None, Proc(um), 0)
    return lista or [Monitor(0, 0, 1920, 1080, area=(0, 0, 1920, 1040), principal=True)]


def trava_unica(nome: str, espera: float = 0.0) -> bool:
    """Um corvo só. espera > 0: aguarda o anterior sair (Morrigan reiniciando)."""
    global _trava
    fim = time.monotonic() + espera
    while True:
        h = kernel32.CreateMutexW(None, False, nome)
        if kernel32.GetLastError() != 183:  # ERROR_ALREADY_EXISTS
            _trava = h
            return True
        kernel32.CloseHandle(h)
        if time.monotonic() >= fim:
            return False
        time.sleep(0.25)
