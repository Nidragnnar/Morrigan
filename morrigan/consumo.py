"""Memória e processador de um processo, por chamadas diretas ao Windows (sem dependência nova)."""

from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_psapi = ctypes.WinDLL("psapi", use_last_error=True)
_CONSULTA = 0x1000 | 0x0010  # PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ


class _Contadores(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


_k32.OpenProcess.restype = wintypes.HANDLE
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]


def _abrir(pid: int | None):
    return _k32.OpenProcess(_CONSULTA, False, pid or os.getpid())


def memoria_mb(pid: int | None = None) -> float:
    """Memória em uso (working set) em MB; 0 se o processo não existe."""
    h = _abrir(pid)
    if not h:
        return 0.0
    try:
        c = _Contadores()
        c.cb = ctypes.sizeof(c)
        if not _psapi.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
            return 0.0
        return c.WorkingSetSize / 2**20
    finally:
        _k32.CloseHandle(h)


def _tempo_cpu(pid: int | None) -> float:
    h = _abrir(pid)
    if not h:
        return 0.0
    try:
        a, b, kernel, usuario = (wintypes.FILETIME() for _ in range(4))
        if not _k32.GetProcessTimes(h, ctypes.byref(a), ctypes.byref(b), ctypes.byref(kernel), ctypes.byref(usuario)):
            return 0.0
        total = 0
        for f in (kernel, usuario):
            total += (f.dwHighDateTime << 32) | f.dwLowDateTime
        return total / 1e7  # unidades de 100 ns -> segundos
    finally:
        _k32.CloseHandle(h)


class Processador:
    """% de um núcleo usado desde a amostra anterior."""

    def __init__(self, pid: int | None = None) -> None:
        self.pid = pid
        self._cpu, self._t = _tempo_cpu(pid), time.monotonic()

    def amostra(self) -> float:
        cpu, t = _tempo_cpu(self.pid), time.monotonic()
        passou = t - self._t
        uso = 100 * (cpu - self._cpu) / passou if passou > 0 else 0.0
        self._cpu, self._t = cpu, t
        return max(0.0, uso)
