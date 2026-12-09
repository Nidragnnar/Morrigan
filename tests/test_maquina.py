"""E5: retrato do PC (maquina.py) com dados reais e locais."""

import os
import socket
import time

import pytest

from morrigan import maquina
from morrigan.maquina import Proc


# ---------- Processos ----------

def test_processos_le_todos_de_uma_vez_e_rapido():
    maquina.processos()  # aquece
    t = time.perf_counter()
    procs = maquina.processos()
    ms = 1000 * (time.perf_counter() - t)
    eu = [p for p in procs if p.pid == os.getpid()]
    assert len(procs) > 20
    assert eu and eu[0].memoria > 5 * 2**20 and eu[0].nome.lower().startswith("python")
    assert ms < 100  # psutil.process_iter levou ~800 ms aqui


def test_nome_falado_conhecidos_e_resto():
    assert maquina.nome_falado("msedge.exe") == "Edge"
    assert maquina.nome_falado("MsMpEng.exe") == "Antivírus do Windows"
    assert maquina.nome_falado("ollama_llama_server.exe") == "meu cérebro"
    assert maquina.nome_falado("llama-server.exe") == "meu cérebro"
    assert maquina.nome_falado("RobloxPlayerBeta.exe") == "RobloxPlayerBeta"
    assert maquina.nome_falado("Memory Compression") is None
    assert maquina.nome_falado("System") is None
    assert maquina.nome_falado("") is None


def test_por_programa_soma_processos_do_mesmo_programa():
    procs = [Proc(1, "msedge.exe", 100, 0.0), Proc(2, "msedge.exe", 200, 0.0), Proc(3, "notepad.exe", 50, 0.0),
             Proc(4, "Memory Compression", 900, 0.0), Proc(5, "System", 10, 0.0), Proc(6, "python.exe", 70, 0.0)]
    soma = maquina.por_programa(procs, lambda p: p.memoria, proprio=6)
    assert soma == {"Edge": 300, "notepad": 50, "eu": 70}


def test_maiores_ordena_e_corta():
    assert maquina.maiores({"a": 1, "b": 5, "c": 3}, 2) == [("b", 5), ("c", 3)]
    assert maquina.maiores({"a": 0.0, "b": 0.0}, 3) == []  # zero não é "consumindo"


# ---------- Contadores da placa ----------

def test_uso_da_placa_e_o_motor_mais_ocupado_somando_processos():
    itens = {
        "pid_10_luid_0x0_0x1_phys_0_eng_0_engtype_3D": 30.0,
        "pid_11_luid_0x0_0x1_phys_0_eng_0_engtype_3D": 25.0,
        "pid_10_luid_0x0_0x1_phys_0_eng_3_engtype_VideoDecode": 40.0,
    }
    assert maquina.uso_da_placa(itens) == 55.0
    assert maquina.uso_da_placa({}) is None
    assert maquina.uso_da_placa({"pid_1_luid_0x0_0x1_phys_0_eng_0_engtype_3D": 180.0}) == 100.0


def test_memoria_da_placa_por_pid():
    itens = {"pid_10_luid_0x0_0x1_phys_0": 2 * 2**30, "pid_10_luid_0x0_0x2_phys_0": 2**20,
             "pid_x_luid": 5.0, "_Total": 9.0}
    assert maquina.por_pid(itens) == {10: 2 * 2**30 + 2**20}


# ---------- Ollama ----------

def test_cerebro_do_ollama():
    dados = {"models": [{"name": "qwen3:8b", "size": 5_600_000_000, "size_vram": 5_000_000_000}]}
    c = maquina.cerebro_do_ollama(dados)
    assert (c.modelo, c.tamanho, c.na_placa) == ("qwen3:8b", 5_600_000_000, 5_000_000_000)
    assert maquina.cerebro_do_ollama({"models": []}) is None
    assert maquina.cerebro_do_ollama({}) is None


# ---------- Vigia ----------

class Relogio:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def _vigia(valores, procs_por_amostra=None, nucleos=4):
    fila = list(valores)
    procs = list(procs_por_amostra or [[] for _ in valores])
    relogio = Relogio()
    v = maquina.Vigia(ler_processador=lambda: fila.pop(0), ler_placa=lambda: (None, None, {}),
                      ler_processos=lambda: procs.pop(0), relogio=relogio, nucleos=nucleos)
    for _ in valores:
        v.amostrar()
        relogio.t += 2.0
    return v


def test_processador_alto_so_com_4_de_5_amostras():
    assert _vigia([90, 90, 90, 40, 90]).processador_alto() is True
    assert _vigia([90, 90, 40, 40, 90]).processador_alto() is False
    assert _vigia([90, 90, 90]).processador_alto() is False  # pouco tempo para dizer "por alguns segundos"
    assert _vigia([10, 10, 90, 90, 90, 90]).processador_alto() is True  # olha só as últimas 5


def test_media_e_mediana():  # a última amostra pode ser a transcrição da própria pergunta
    v = _vigia([20, 40, 60])
    assert v.processador() == 40
    assert v.processador_medio() == 40


def test_vigia_guarda_so_um_minuto():
    v = _vigia([5] * 40)
    assert len(v.amostras()) == maquina.AMOSTRAS


def test_processador_por_programa_entre_amostras():
    a = [Proc(1, "chrome.exe", 0, 10.0), Proc(2, "chrome.exe", 0, 1.0), Proc(3, "notepad.exe", 0, 5.0)]
    b = [Proc(1, "chrome.exe", 0, 13.0), Proc(2, "chrome.exe", 0, 2.0), Proc(3, "notepad.exe", 0, 5.0)]
    v = _vigia([50, 50], [a, b], nucleos=4)
    # 4 s de CPU em 2 s com 4 núcleos = 50% do PC inteiro
    assert v.processador_top() == [("Chrome", 50.0)]


def test_leitor_que_falha_nao_derruba_a_vigia():
    def quebra():
        raise OSError("contador sumiu")
    v = maquina.Vigia(ler_processador=quebra, ler_placa=quebra, ler_processos=quebra, relogio=Relogio(), nucleos=4)
    v.amostrar()
    assert v.processador() is None and v.processador_top() == []


# ---------- Retrato ----------

def test_retrato_com_dados_reais_rapido_e_sem_internet(monkeypatch):
    conexoes = []
    original = socket.socket.connect

    def conectar(self, endereco):
        conexoes.append(endereco)
        return original(self, endereco)
    monkeypatch.setattr(socket.socket, "connect", conectar)
    maquina.retratar()  # aquece
    r = maquina.retratar()
    assert r.ms < 300
    assert r.ram_total and 0 < r.ram_usada < r.ram_total
    assert any(d.sistema for d in r.discos)
    assert all(d.livre <= d.total for d in r.discos)
    assert r.memoria_top and r.memoria_top[0][1] > 0
    assert all(e[0] in ("127.0.0.1", "::1", "localhost") for e in conexoes)


def test_retrato_usa_a_vigia_para_o_processador():
    v = _vigia([90, 90, 90, 90, 90])
    r = maquina.retratar(v)
    assert r.processador == 90 and r.processador_alto is True


def test_ollama_fora_do_ar_vira_none():
    class Quebrado:
        def get(self, *a, **k):
            raise OSError("recusado")
    r = maquina.retratar(ollama=Quebrado())
    assert r.ollama is False and r.cerebro is None


def test_ram_pct():
    assert maquina.Retrato(ram_total=16, ram_usada=12).ram_pct == 75.0
    assert maquina.Retrato().ram_pct is None


# ---------- Números falados ----------

@pytest.mark.parametrize("b, falado", [
    (800 * 2**20, "800 megas"), (1.5 * 2**30, "1,5 giga"), (1.0 * 2**30, "1 giga"),
    (2.04 * 2**30, "2 gigas"), (12.4 * 2**30, "12 gigas"), (3.25 * 2**30, "3,2 gigas"), (5 * 2**20, "5 megas"),
])
def test_tamanho_falado(b, falado):
    assert maquina.tamanho(b) == falado
