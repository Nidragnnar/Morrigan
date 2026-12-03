"""Painel (E5b): a ponte do lado da Morrigan abre o processo do painel, repassa eventos e atende pedidos."""

import io
import json
import logging
import subprocess
import threading
import time

from morrigan.config import Config
from morrigan.painel_ponte import PontePainel

from falsos import montar_morrigan


class ProcFalso:
    def __init__(self, vivo=True, saida=b""):
        self.stdin = io.BytesIO()
        self.stdin.close = lambda: setattr(self, "fechado", True)
        self.stdout = io.BytesIO(saida)
        self.vivo = vivo
        self.fechado = False

    def poll(self):
        return None if self.vivo else 1

    def wait(self, timeout=None):
        return 0

    def linhas(self):
        return [json.loads(x) for x in self.stdin.getvalue().decode().splitlines()]


class AtendenteFalso:
    def __init__(self):
        self.pedidos = []

    def atender(self, pedido):
        self.pedidos.append(pedido)
        return {"ok": True, "dados": pedido["pedido"]}


def _espera(cond, s=2.0):
    fim = time.monotonic() + s
    while not cond() and time.monotonic() < fim:
        time.sleep(0.01)


def _ponte(procs=None, falha=None):
    abertos = []

    def abrir(cmd, **k):
        if falha:
            raise falha
        p = procs.pop(0) if procs else ProcFalso()
        abertos.append((cmd, k, p))
        return p
    at = AtendenteFalso()
    return PontePainel(Config(), at, abrir=abrir), abertos, at


def test_abrir_duas_vezes_traz_para_frente():
    p, abertos, _ = _ponte()
    for _ in range(5):  # cinco cliques rápidos no corvo
        p.abrir()
    p.esperar_escrita(1)
    assert len(abertos) == 1
    assert [e["evento"] for e in abertos[0][2].linhas()] == ["painel.frente"] * 4


def test_abrir_com_secao_vai_no_comando_e_na_frente():
    p, abertos, _ = _ponte()
    p.abrir("config")
    p.abrir("memorias")
    p.esperar_escrita(1)
    cmd = abertos[0][0]
    assert cmd[1:3] == ["-m", "morrigan.painel"] and cmd[cmd.index("--secao") + 1] == "config"
    assert abertos[0][2].linhas() == [{"evento": "painel.frente", "secao": "memorias"}]
    assert abertos[0][1]["stdin"] == subprocess.PIPE and abertos[0][1]["stdout"] == subprocess.PIPE


def test_secao_desconhecida_nao_vai_no_comando():
    p, abertos, _ = _ponte()
    p.abrir("formatar")
    assert "--secao" not in abertos[0][0]


def test_abrir_que_falha_nao_derruba(caplog):
    caplog.set_level(logging.INFO)
    p, abertos, _ = _ponte(falha=OSError("sem webview"))
    antes = threading.active_count()
    for _ in range(3):
        p.abrir()  # tenta de novo a cada pedido, sem exceção
    assert "o painel não abriu" in caplog.text and caplog.text.count("o painel não abriu") == 3
    assert threading.active_count() <= antes


def test_processo_morto_reabre():
    morto = ProcFalso()
    p, abertos, _ = _ponte(procs=[morto, ProcFalso()])
    p.abrir()
    morto.vivo = False  # você fechou a janela
    p.abrir()
    assert len(abertos) == 2


def test_pedido_vira_resposta():
    linha = b'{"pedido": "memorias", "id": 7}\n'
    proc = ProcFalso(saida=linha)
    p, _, at = _ponte(procs=[proc])
    p.abrir()
    _espera(lambda: proc.linhas())
    assert proc.linhas() == [{"resposta": 7, "dados": {"ok": True, "dados": "memorias"}}]
    assert at.pedidos == [{"pedido": "memorias", "id": 7}]


def test_pedido_invalido_ignorado():
    saida = (b'{"pedido": "formatar_disco", "id": 1}\nlixo\n{"pedido": "memorias"}\n'
             + b"x" * 20000 + b'\n{"pedido": "lembretes", "id": 2}\n')
    proc = ProcFalso(saida=saida)
    p, _, at = _ponte(procs=[proc])
    p.abrir()
    _espera(lambda: proc.linhas())
    assert [d["pedido"] for d in at.pedidos] == ["lembretes"]
    assert proc.linhas() == [{"resposta": 2, "dados": {"ok": True, "dados": "lembretes"}}]


def test_resposta_grande_demais_vira_erro():
    proc = ProcFalso(saida=b'{"pedido": "memorias", "id": 3}\n')
    p, _, at = _ponte(procs=[proc])
    at.atender = lambda pedido: {"ok": True, "dados": "x" * (2 << 20)}
    p.abrir()
    _espera(lambda: proc.linhas())
    assert proc.linhas() == [{"resposta": 3, "dados": {"ok": False, "erro": "Não consegui fazer isso agora."}}]


def test_parar_fecha_a_entrada():
    proc = ProcFalso()
    p, abertos, _ = _ponte(procs=[proc])
    p.abrir()
    p.parar()
    assert proc.fechado  # fim da entrada: o painel fecha sozinho
    p.receber({"evento": "assistant.listening"})
    assert proc.linhas() == []


def test_evento_do_canal_chega_ao_painel_aberto():
    p, abertos, _ = _ponte()
    p.abrir()
    p.receber({"evento": "assistant.state_changed", "estado": "ouvindo"})
    p.esperar_escrita(1)
    assert abertos[0][2].linhas() == [{"evento": "assistant.state_changed", "estado": "ouvindo"}]


def test_sem_painel_nada_e_escrito():
    p, abertos, _ = _ponte()
    p.receber({"evento": "assistant.listening"})  # não abre nada sozinho
    assert abertos == []


def test_reiniciar_pede_painel_de_volta(tmp_path, monkeypatch):
    m = montar_morrigan(Config(), tmp_path)
    chamadas = []
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **k: chamadas.append(cmd))
    m.reiniciar(abrir_painel=True)
    m.reiniciar()
    assert "--abrir-painel" in chamadas[0] and "--reiniciado" in chamadas[0]
    assert "--abrir-painel" not in chamadas[1]


def test_app_pedido_painel_abre(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    secoes = []
    m.abrir_painel = lambda secao=None: secoes.append(secao)
    m._pedido_corvo("painel")
    assert secoes == [None]


def test_ponte_corvo_aceita_painel():
    from morrigan.corvo_ponte import PEDIDOS
    assert PEDIDOS == {"ouvir", "esconder", "painel"}


def test_abre_o_painel_vira_comando(tmp_path):
    from morrigan.roteador import interpretar
    for frase in ("abre o painel", "abrir o painel", "mostra o seu painel"):
        assert interpretar(frase).acao == "painel", frase
    assert interpretar("abre o painel de controle").acao == "abrir"  # o do Windows continua
    m = montar_morrigan(Config(), tmp_path)
    secoes = []
    m.abrir_painel = lambda secao=None: secoes.append(secao)
    m.processar("abre o painel")
    assert secoes == [None] and "painel" in m.voz.falas[-1].lower()
