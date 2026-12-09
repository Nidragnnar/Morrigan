"""Retrato do PC com dados reais e locais: processador, memória, discos, placa de vídeo, processos e Ollama.

Nada aqui vai para a internet: só chamadas ao Windows (ctypes, psutil) e ao Ollama do config.
O que não der para ler vira None, e quem fala omite a parte (não inventa número)."""

from __future__ import annotations

import ctypes
import logging
import os
import re
import threading
import time
from collections import deque
from ctypes import wintypes
from dataclasses import dataclass, field
from typing import Callable

import psutil

log = logging.getLogger(__name__)

INTERVALO = 2.0   # segundos entre amostras da vigia
AMOSTRAS = 30     # 1 minuto de história
JANELA = 5        # últimas amostras para "por alguns segundos" (~10 s)
ALTAS = 4         # quantas da janela acima do limite para dizer que o processador está alto
PROCESSADOR_ALTO = 85.0


# ---------- Processos (uma chamada só ao Windows) ----------

@dataclass(frozen=True)
class Proc:
    pid: int
    nome: str       # executável ("msedge.exe")
    memoria: int    # bytes de memória privada (a coluna "Memória" do Gerenciador de Tarefas)
    cpu: float      # segundos de processador usados desde que abriu
    pai: int = 0    # quem abriu o processo


class _Nome(ctypes.Structure):
    _fields_ = [("Length", wintypes.USHORT), ("MaximumLength", wintypes.USHORT), ("Buffer", ctypes.c_void_p)]


class _InfoProcesso(ctypes.Structure):  # SYSTEM_PROCESS_INFORMATION
    _fields_ = [("NextEntryOffset", wintypes.ULONG), ("NumberOfThreads", wintypes.ULONG),
                ("WorkingSetPrivateSize", ctypes.c_longlong), ("HardFaultCount", wintypes.ULONG),
                ("NumberOfThreadsHighWatermark", wintypes.ULONG), ("CycleTime", ctypes.c_ulonglong),
                ("CreateTime", ctypes.c_longlong), ("UserTime", ctypes.c_longlong), ("KernelTime", ctypes.c_longlong),
                ("ImageName", _Nome), ("BasePriority", ctypes.c_long), ("UniqueProcessId", ctypes.c_void_p),
                ("InheritedFromUniqueProcessId", ctypes.c_void_p), ("HandleCount", wintypes.ULONG),
                ("SessionId", wintypes.ULONG), ("UniqueProcessKey", ctypes.c_void_p)]


_LISTA_PROCESSOS = 5            # SystemProcessInformation
_FALTA_ESPACO = 0xC0000004      # STATUS_INFO_LENGTH_MISMATCH


def processos() -> list[Proc]:
    """Todos os processos de uma vez (~6 ms; o psutil.process_iter levou ~800 ms neste PC)."""
    nt = ctypes.windll.ntdll
    tamanho = 1 << 20
    for _ in range(8):
        buf = ctypes.create_string_buffer(tamanho)
        precisa = wintypes.ULONG(0)
        r = nt.NtQuerySystemInformation(_LISTA_PROCESSOS, buf, tamanho, ctypes.byref(precisa)) & 0xFFFFFFFF
        if r == _FALTA_ESPACO:
            tamanho = max(tamanho * 2, precisa.value + 65536)
            continue
        if r != 0:
            raise OSError(f"NtQuerySystemInformation: {r:#x}")
        break
    else:
        raise OSError("lista de processos grande demais")
    lista, pos, base = [], 0, ctypes.addressof(buf)
    while True:
        e = _InfoProcesso.from_address(base + pos)
        nome = ctypes.wstring_at(e.ImageName.Buffer, e.ImageName.Length // 2) if e.ImageName.Buffer else ""
        lista.append(Proc(e.UniqueProcessId or 0, nome, max(0, e.WorkingSetPrivateSize),
                          (e.UserTime + e.KernelTime) / 1e7, e.InheritedFromUniqueProcessId or 0))
        if not e.NextEntryOffset:
            return lista
        pos += e.NextEntryOffset


# Nome falado dos programas comuns (o resto fala o executável sem ".exe").
CONHECIDOS = {
    "msedge": "Edge", "msedgewebview2": "Edge", "chrome": "Chrome", "firefox": "Firefox", "opera": "Opera",
    "opera_gx": "Opera GX", "brave": "Brave", "discord": "Discord", "spotify": "Spotify", "steam": "Steam",
    "steamwebhelper": "Steam", "explorer": "Explorador de Arquivos", "code": "VS Code", "javaw": "Java",
    "java": "Java", "msmpeng": "Antivírus do Windows", "tiworker": "Windows Update", "svchost": "Serviços do Windows",
    "dwm": "Janelas do Windows", "searchhost": "Pesquisa do Windows", "searchindexer": "Pesquisa do Windows",
    "vmmem": "Máquina virtual do Windows", "vmmemwsl": "Máquina virtual do Windows", "whatsapp": "WhatsApp",
    "ms-teams": "Teams", "teams": "Teams", "obs64": "OBS", "epicgameslauncher": "Epic Games",
    "ollama": "meu cérebro", "ollama app": "meu cérebro", "ollama_llama_server": "meu cérebro",
    "llama-server": "meu cérebro", "claude": "Claude",
}
# Partes do próprio Windows que não são "um programa consumindo".
_FORA = {"", "idle", "system", "registry", "memory compression", "secure system", "system idle process"}


def nome_falado(exe: str) -> str | None:
    base = re.sub(r"\.exe$", "", exe or "", flags=re.I)
    if base.lower() in _FORA:
        return None
    return CONHECIDOS.get(base.lower(), base)


def familia(procs: list[Proc], pid: int) -> set[int]:
    """A própria Morrigan: o processo, o lançador do .venv (python que a abriu) e tudo que ela abriu
    (painel, corvo e o WebView2 do painel)."""
    por_pid = {p.pid: p for p in procs}
    grupo = {pid}
    pai = por_pid.get(por_pid[pid].pai) if pid in por_pid else None
    if pai is not None and pai.nome.lower().startswith("python"):
        grupo.add(pai.pid)
    filhos: dict[int, list[int]] = {}
    for p in procs:
        filhos.setdefault(p.pai, []).append(p.pid)
    pendentes = list(grupo)
    while pendentes:
        for f in filhos.get(pendentes.pop(), []):
            if f not in grupo and f != 0:
                grupo.add(f)
                pendentes.append(f)
    return grupo


_WEBVIEW = "msedgewebview2.exe"


def por_programa(procs: list[Proc], valor: Callable[[Proc], float],
                 proprio: int | set[int] | None = None) -> dict[str, float]:
    """Soma por programa (20 processos do Edge = Edge), como a aba Processos do Gerenciador.

    proprio: pid(s) da Morrigan (viram "eu"). O WebView2 conta para o programa que o abriu (Teams, painel)."""
    eu = proprio if isinstance(proprio, set) else ({proprio} if proprio is not None else set())
    por_pid = {p.pid: p for p in procs}
    soma: dict[str, float] = {}
    for p in procs:
        dono = p
        for _ in range(8):  # sobe pelos WebView2 até o programa dono
            pai = por_pid.get(dono.pai)
            if dono.nome.lower() != _WEBVIEW or pai is None or pai.pid == dono.pid:
                break
            dono = pai
        nome = "eu" if (p.pid in eu or dono.pid in eu) else nome_falado(dono.nome)
        if nome is not None:
            soma[nome] = soma.get(nome, 0) + valor(p)
    return soma


def maiores(soma: dict, n: int, minimo: float = 0) -> list[tuple]:
    return [(k, v) for k, v in sorted(soma.items(), key=lambda kv: -kv[1]) if v > minimo][:n]


# ---------- Contadores do Windows (PDH) ----------

class _Valor(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class _Item(ctypes.Structure):
    _fields_ = [("szName", wintypes.LPWSTR), ("FmtValue", _Valor)]


_DOUBLE_SEM_TETO = 0x00000200 | 0x00008000  # PDH_FMT_DOUBLE | PDH_FMT_NOCAP100
_MAIS_DADOS = 0x800007D2


class Contador:
    """Contador com a consulta aberta: os de taxa (% de uso) precisam de duas coletas."""

    def __init__(self, caminho: str) -> None:
        self._pdh = ctypes.windll.pdh
        self._q, self._c = ctypes.c_void_p(), ctypes.c_void_p()
        if self._pdh.PdhOpenQueryW(None, None, ctypes.byref(self._q)) != 0:
            raise OSError(f"PDH não abriu: {caminho}")
        if self._pdh.PdhAddEnglishCounterW(self._q, caminho, None, ctypes.byref(self._c)) != 0:
            self.fechar()
            raise OSError(f"contador não existe: {caminho}")
        self._pdh.PdhCollectQueryData(self._q)

    def ler(self) -> dict[str, float]:
        """{instância: valor} desta coleta (vazio se não houver dado)."""
        if self._pdh.PdhCollectQueryData(self._q) != 0:
            return {}
        tamanho, quantos = wintypes.DWORD(0), wintypes.DWORD(0)
        r = self._pdh.PdhGetFormattedCounterArrayW(self._c, _DOUBLE_SEM_TETO, ctypes.byref(tamanho),
                                                   ctypes.byref(quantos), None)
        if (r & 0xFFFFFFFF) != _MAIS_DADOS or tamanho.value == 0:
            return {}
        buf = ctypes.create_string_buffer(tamanho.value)
        if self._pdh.PdhGetFormattedCounterArrayW(self._c, _DOUBLE_SEM_TETO, ctypes.byref(tamanho),
                                                  ctypes.byref(quantos), buf) != 0:
            return {}
        itens = ctypes.cast(buf, ctypes.POINTER(_Item))
        lidos: dict[str, float] = {}
        for i in range(quantos.value):
            if itens[i].FmtValue.CStatus in (0, 1):  # dado válido / novo
                nome = itens[i].szName or ""
                lidos[nome] = lidos.get(nome, 0.0) + itens[i].FmtValue.doubleValue
        return lidos

    def fechar(self) -> None:
        if self._q:
            self._pdh.PdhCloseQuery(self._q)
            self._q = ctypes.c_void_p()


_PID = re.compile(r"pid_(\d+)_")


def uso_da_placa(itens: dict[str, float]) -> float | None:
    """% da placa como o Gerenciador: soma os processos por motor e fica com o motor mais ocupado."""
    motores: dict[str, float] = {}
    for nome, v in itens.items():
        motor = _PID.sub("", nome, count=1)
        motores[motor] = motores.get(motor, 0.0) + v
    return min(100.0, max(motores.values())) if motores else None


def por_pid(itens: dict[str, float]) -> dict[int, int]:
    soma: dict[int, int] = {}
    for nome, v in itens.items():
        m = _PID.match(nome)
        if m:
            soma[int(m.group(1))] = soma.get(int(m.group(1)), 0) + int(v)
    return soma


class _Processador:
    """% do processador como o Gerenciador ("Processor Utility"); sem o contador, o do psutil."""

    def __init__(self) -> None:
        self._vazios = 0
        try:
            self._c: Contador | None = Contador(r"\Processor Information(_Total)\% Processor Utility")
        except OSError:
            self._c = None
            psutil.cpu_percent(None)

    def __call__(self) -> float | None:
        if self._c is not None:
            v = self._c.ler().get("_Total")
            if v is not None:
                self._vazios = 0
                return round(min(100.0, max(0.0, v)), 1)
            self._vazios += 1
            if self._vazios < 3:
                return None
            log.info("contador do processador sempre vazio; usando o psutil")
            self._c.fechar()
            self._c = None
            psutil.cpu_percent(None)
            return None
        return psutil.cpu_percent(None)

    def fechar(self) -> None:
        if self._c is not None:
            self._c.fechar()


class _Placa:
    """(uso %, memória dedicada usada, memória dedicada por pid). Cada parte pode faltar."""

    def __init__(self) -> None:
        self._c = {}
        for chave, caminho in (("uso", r"\GPU Engine(*)\Utilization Percentage"),
                               ("usada", r"\GPU Adapter Memory(*)\Dedicated Usage"),
                               ("pid", r"\GPU Process Memory(*)\Dedicated Usage")):
            try:
                self._c[chave] = Contador(caminho)
            except OSError:
                log.info("contador da placa indisponível: %s", caminho)

    def __call__(self) -> tuple[float | None, int | None, dict[int, int]]:
        uso = uso_da_placa(self._c["uso"].ler()) if "uso" in self._c else None
        adaptadores = self._c["usada"].ler() if "usada" in self._c else {}
        usada = int(max(adaptadores.values())) if adaptadores else None  # a placa principal
        pids = por_pid(self._c["pid"].ler()) if "pid" in self._c else {}
        return uso, usada, pids

    def fechar(self) -> None:
        for c in self._c.values():
            c.fechar()


# ---------- Vigia (amostras de fundo) ----------

@dataclass
class Amostra:
    quando: float
    processador: float | None
    placa_uso: float | None = None
    placa_usada: int | None = None
    placa_por_pid: dict = field(default_factory=dict)
    por_programa: dict = field(default_factory=dict)  # % do processador por programa desde a amostra anterior


class Vigia:
    """A cada 2 s guarda processador, placa e quem gastou o processador (1 minuto de história).

    O que ela fala usa a janela dos últimos ~10 s (mediana e média), não a última amostra: a última
    costuma ser de quando a Morrigan transcrevia a própria pergunta.
    Os leitores padrão abrem os contadores do Windows na primeira amostra, já na linha de fundo
    (o primeiro contador da placa leva ~1 s para abrir)."""

    def __init__(self, ler_processador=None, ler_placa=None, ler_processos=processos,
                 relogio=time.monotonic, nucleos: int | None = None, intervalo: float = INTERVALO) -> None:
        self._ler_processador = ler_processador
        self._ler_placa = ler_placa
        self._ler_processos = ler_processos
        self._relogio = relogio
        self._nucleos = nucleos or psutil.cpu_count() or 1
        self._intervalo = intervalo
        self._lista: deque[Amostra] = deque(maxlen=AMOSTRAS)
        self._trava = threading.Lock()
        self._antes: tuple[float, list[Proc]] | None = None
        self._parar = threading.Event()
        self._fio: threading.Thread | None = None

    @staticmethod
    def _seguro(ler):
        try:
            return ler()
        except Exception:  # contador sumiu, processo fechou: a amostra fica sem essa parte
            log.debug("leitura da vigia falhou", exc_info=True)
            return None

    def amostrar(self) -> None:
        if self._ler_processador is None:
            self._ler_processador = self._seguro(_Processador) or (lambda: None)
        if self._ler_placa is None:
            self._ler_placa = self._seguro(_Placa) or (lambda: (None, None, {}))
        agora = self._relogio()
        processador = self._seguro(self._ler_processador)
        placa = self._seguro(self._ler_placa) or (None, None, {})
        procs = self._seguro(self._ler_processos)
        uso: dict[str, float] = {}
        if procs is not None and self._antes is not None and agora > self._antes[0]:
            antes = {p.pid: p for p in self._antes[1]}
            gasto = [Proc(p.pid, p.nome, 0, max(0.0, p.cpu - antes[p.pid].cpu), p.pai)
                     for p in procs if p.pid in antes and antes[p.pid].nome == p.nome]
            escala = 100 / ((agora - self._antes[0]) * self._nucleos)
            soma = por_programa(gasto, lambda p: p.cpu, proprio=familia(procs, os.getpid()))
            uso = {k: v * escala for k, v in soma.items() if v > 0}
        if procs is not None:
            self._antes = (agora, procs)
        with self._trava:
            self._lista.append(Amostra(agora, processador, placa[0], placa[1], placa[2] or {}, uso))

    def amostras(self) -> list[Amostra]:
        with self._trava:
            return list(self._lista)

    def _valores(self) -> list[float]:
        return [a.processador for a in self.amostras()[-JANELA:] if a.processador is not None]

    def processador(self) -> float | None:
        """Mediana da janela: o pico da transcrição da pergunta não vira "o processador está em 95%"."""
        v = sorted(self._valores())
        if not v:
            return None
        meio = len(v) // 2
        return v[meio] if len(v) % 2 else round((v[meio - 1] + v[meio]) / 2, 1)

    def processador_medio(self) -> float | None:
        v = self._valores()
        return round(sum(v) / len(v), 1) if v else None

    def processador_alto(self) -> bool:
        v = self._valores()
        return len(v) >= JANELA and sum(x > PROCESSADOR_ALTO for x in v) >= ALTAS

    def processador_top(self) -> list[tuple[str, float]]:
        """Média da janela por programa; abaixo de 1% não conta como "consumindo"."""
        validas = [a.por_programa for a in self.amostras()[-JANELA:] if a.por_programa]
        if not validas:
            return []
        soma: dict[str, float] = {}
        for m in validas:
            for k, v in m.items():
                soma[k] = soma.get(k, 0.0) + v
        return maiores({k: round(v / len(validas), 1) for k, v in soma.items()}, 5, minimo=1.0)

    def placa(self) -> tuple[float | None, int | None, dict[int, int]]:
        a = self.amostras()
        return (a[-1].placa_uso, a[-1].placa_usada, dict(a[-1].placa_por_pid)) if a else (None, None, {})

    def _rodar(self) -> None:
        while not self._parar.is_set():
            try:
                self.amostrar()
            except Exception:  # um erro não pode calar a vigia para sempre
                log.exception("amostra da vigia falhou")
            self._parar.wait(self._intervalo)
        for leitor in (self._ler_processador, self._ler_placa):
            fechar = getattr(leitor, "fechar", None)
            if fechar:
                self._seguro(fechar)

    def iniciar(self) -> None:
        if self._fio is None:
            self._fio = threading.Thread(target=self._rodar, name="vigia-maquina", daemon=True)
            self._fio.start()

    def parar(self) -> None:
        self._parar.set()


# ---------- Retrato ----------

@dataclass(frozen=True)
class Disco:
    letra: str
    livre: int
    total: int
    sistema: bool = False


@dataclass(frozen=True)
class Cerebro:
    modelo: str
    tamanho: int     # bytes ocupados pelo modelo carregado
    na_placa: int    # quanto disso está na memória da placa


def cerebro_do_ollama(dados: dict, modelo: str = "") -> Cerebro | None:
    """Resposta do /api/ps do Ollama -> o modelo dela carregado agora (outro programa pode ter outro)."""
    modelos = dados.get("models") or []
    if modelo:
        modelos = [m for m in modelos if m.get("name") == modelo or m.get("model") == modelo]
    if not modelos:
        return None
    m = modelos[0]
    return Cerebro(str(m.get("name", "")), int(m.get("size", 0) or 0), int(m.get("size_vram", 0) or 0))


@dataclass
class Retrato:
    processador: float | None = None
    processador_medio: float | None = None
    processador_alto: bool = False
    processador_top: list = field(default_factory=list)   # [(programa, %)]
    ram_total: int | None = None
    ram_usada: int | None = None
    memoria_top: list = field(default_factory=list)       # [(programa, bytes)]
    discos: list = field(default_factory=list)            # [Disco]
    placa_total: int | None = None
    placa_usada: int | None = None
    placa_uso: float | None = None
    placa_top: list = field(default_factory=list)         # [(programa, bytes)]
    mudo: bool | None = None
    ollama: bool | None = None                            # False = fora do ar; None = não perguntado ou resposta estranha
    cerebro: Cerebro | None = None
    cerebro_na_placa: int | None = None                  # medido pelo Windows (o Ollama às vezes lista um modelo que já saiu)
    ms: float = 0.0

    @property
    def ram_pct(self) -> float | None:
        if not self.ram_total or self.ram_usada is None:
            return None
        return round(100 * self.ram_usada / self.ram_total, 1)


def _discos() -> list[Disco]:
    sistema = (os.environ.get("SystemDrive") or "C:").upper()
    lista = []
    for p in psutil.disk_partitions(all=False):
        if "fixed" not in p.opts:
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except OSError:
            continue
        letra = p.mountpoint[:2].upper()
        lista.append(Disco(letra, u.free, u.total, letra == sistema))
    return lista


def retratar(vigia: Vigia | None = None, ollama=None, modelo: str = "") -> Retrato:
    """Retrato de agora. vigia: dá o processador e a placa; ollama: cliente httpx do cérebro;
    modelo: o modelo dela (o Ollama pode ter outros carregados por outros programas)."""
    t0 = time.perf_counter()
    r = Retrato()
    por_pid_placa: dict[int, int] = {}
    if vigia is not None:
        r.processador, r.processador_medio = vigia.processador(), vigia.processador_medio()
        r.processador_alto, r.processador_top = vigia.processador_alto(), vigia.processador_top()
        r.placa_uso, r.placa_usada, por_pid_placa = vigia.placa()
    try:
        vm = psutil.virtual_memory()
        r.ram_total, r.ram_usada = vm.total, vm.total - vm.available
    except Exception:
        log.debug("memória ilegível", exc_info=True)
    try:
        r.discos = _discos()
    except Exception:
        log.debug("discos ilegíveis", exc_info=True)
    try:
        procs = processos()
        eu = familia(procs, os.getpid())
        r.memoria_top = maiores(por_programa(procs, lambda p: p.memoria, proprio=eu), 5)
        if por_pid_placa:
            na_placa = [Proc(p.pid, p.nome, por_pid_placa.get(p.pid, 0), 0.0, p.pai) for p in procs]
            placa = por_programa(na_placa, lambda p: p.memoria, proprio=eu)
            r.placa_top = maiores(placa, 3)
            r.cerebro_na_placa = int(placa.get("meu cérebro", 0))
    except Exception:
        log.debug("processos ilegíveis", exc_info=True)
    try:
        from .jogo import memoria_total_placa
        r.placa_total = memoria_total_placa() or None
    except Exception:
        log.debug("total da placa ilegível", exc_info=True)
    try:
        from . import pc
        r.mudo = pc.esta_mudo()
    except Exception:
        log.debug("áudio ilegível", exc_info=True)
    if ollama is not None:
        try:
            resposta = ollama.get("/api/ps", timeout=0.3)
        except Exception:
            r.ollama = False  # não conectou: fora do ar
        else:
            try:
                resposta.raise_for_status()
                r.cerebro = cerebro_do_ollama(resposta.json(), modelo)
                r.ollama = True
            except Exception:
                log.debug("resposta estranha do Ollama", exc_info=True)  # versão antiga: não dá para saber
    r.ms = 1000 * (time.perf_counter() - t0)
    return r


# ---------- Números falados ----------

def tamanho(b: float) -> str:
    """800 megas, 1,5 giga, 12 gigas."""
    if b < 2**30:
        return f"{round(b / 2**20)} megas"
    gb = b / 2**30
    if gb >= 10:
        return f"{round(gb)} gigas"
    texto = f"{gb:.1f}".removesuffix(".0")
    return f"{texto.replace('.', ',')} {'giga' if float(texto) < 2 else 'gigas'}"


def pct(v: float) -> str:
    return f"{round(v)} por cento"
