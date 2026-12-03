"""Painel (E5b): o lado do processo do painel conversa com a Morrigan por linhas JSON."""

import io
import json
import os
import threading
import time

from morrigan.painel.janela import Api, Ponte


class Cano:
    """Um cano de texto de verdade (os.pipe): a Ponte lê linha a linha como no processo real."""

    def __init__(self) -> None:
        r, w = os.pipe()
        self.ler = io.open(r, "r", encoding="utf-8")
        self.escrever = io.open(w, "w", encoding="utf-8", buffering=1)

    def linha(self, d) -> None:
        self.escrever.write((d if isinstance(d, str) else json.dumps(d)) + "\n")
        self.escrever.flush()

    def fechar(self) -> None:
        self.escrever.close()


class Saida(io.StringIO):
    def linhas(self):
        return [json.loads(x) for x in self.getvalue().splitlines()]


def _ponte(ao_evento=None, ao_fim=None):
    cano, saida = Cano(), Saida()
    p = Ponte(cano.ler, saida, ao_evento or (lambda e: None), ao_fim=ao_fim or (lambda: None))
    p.iniciar()
    return p, cano, saida


def _espera(cond, s=2.0):
    fim = time.monotonic() + s
    while not cond() and time.monotonic() < fim:
        time.sleep(0.01)


def test_pedir_casa_resposta_pelo_id():
    p, cano, saida = _ponte()
    resultados = {}

    def pedir(nome):
        resultados[nome] = p.pedir(nome, {})
    ts = [threading.Thread(target=pedir, args=(n,)) for n in ("memorias", "lembretes")]
    [t.start() for t in ts]
    _espera(lambda: len(saida.linhas()) == 2)
    pedidos = {d["pedido"]: d["id"] for d in saida.linhas()}
    cano.linha({"resposta": pedidos["lembretes"], "dados": {"ok": True, "dados": "L"}})
    cano.linha({"resposta": pedidos["memorias"], "dados": {"ok": True, "dados": "M"}})
    [t.join(2) for t in ts]
    assert resultados == {"memorias": {"ok": True, "dados": "M"}, "lembretes": {"ok": True, "dados": "L"}}


def test_pedir_sem_resposta_devolve_erro():
    p, _, _ = _ponte()
    assert p.pedir("memorias", {}, espera=0.1) == {"ok": False, "erro": "A Morrigan não respondeu."}


def test_evento_vai_para_a_pagina():
    vistos = []
    p, cano, _ = _ponte(ao_evento=vistos.append)
    cano.linha({"evento": "assistant.state_changed", "estado": "ouvindo"})
    _espera(lambda: vistos)
    assert vistos == [{"evento": "assistant.state_changed", "estado": "ouvindo"}]


def test_linha_estranha_ignorada():
    vistos = []
    p, cano, _ = _ponte(ao_evento=vistos.append)
    cano.linha("{quebrado")
    cano.linha({"evento": "x.y"})
    cano.linha({"evento": "assistant.listening"})
    _espera(lambda: vistos)
    assert vistos == [{"evento": "assistant.listening"}]


def test_fim_da_entrada_chama_ao_fim():
    fim = threading.Event()
    p, cano, _ = _ponte(ao_fim=fim.set)
    cano.fechar()
    assert fim.wait(2)


def test_pedido_pendente_acorda_no_fim_da_entrada():
    p, cano, _ = _ponte()
    t0 = time.monotonic()
    threading.Timer(0.1, cano.fechar).start()
    r = p.pedir("memorias", {}, espera=5)
    assert not r["ok"] and time.monotonic() - t0 < 2


def test_api_recusa_pedido_invalido():
    p, _, saida = _ponte()
    r = Api(p).pedir("formatar_disco", {})
    assert not r["ok"] and saida.getvalue() == ""
    r = Api(p).pedir("lembrete_cancelar", {"item": "3"})
    assert not r["ok"] and saida.getvalue() == ""


def test_api_manda_pedido_valido():
    p, cano, saida = _ponte()
    resposta = {}
    t = threading.Thread(target=lambda: resposta.update(Api(p).pedir("lembrete_cancelar", {"item": 3})))
    t.start()
    _espera(lambda: saida.getvalue())
    d = saida.linhas()[0]
    assert d["pedido"] == "lembrete_cancelar" and d["item"] == 3
    cano.linha({"resposta": d["id"], "dados": {"ok": True, "dados": {}}})
    t.join(2)
    assert resposta == {"ok": True, "dados": {}}


def test_erro_da_pagina_so_vai_para_o_registro(caplog):
    import logging
    caplog.set_level(logging.INFO)
    p, _, saida = _ponte()
    assert Api(p).registrar_erro("x" * 5000) is None
    assert Api(p).registrar_erro({"não": "texto"}) is None
    assert saida.getvalue() == ""  # nada vai para a Morrigan
    linhas = [r.getMessage() for r in caplog.records if "erro na página" in r.getMessage()]
    assert len(linhas) == 2 and all(len(x) < 400 for x in linhas)
