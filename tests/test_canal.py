"""Canal de eventos: o núcleo anuncia o que está fazendo; bandeja e corvo escutam (E5a)."""

import logging

import pytest

from morrigan import eventos
from morrigan.config import Config

from falsos import montar_morrigan


@pytest.fixture
def recebidos():
    lista = []
    eventos.canal.assinar(lista.append)
    yield lista
    eventos.canal.cancelar(lista.append)


def test_publica_para_assinantes():
    c = eventos.Canal()
    a, b = [], []
    c.assinar(a.append)
    c.assinar(b.append)
    c.publicar("assistant.listening")
    assert a == b == [{"evento": "assistant.listening"}]
    c.cancelar(a.append)
    c.publicar("assistant.thinking")
    assert len(a) == 1 and len(b) == 2


def test_nome_desconhecido_erro():
    with pytest.raises(ValueError):
        eventos.Canal().publicar("x.y")


def test_assinante_que_quebra_nao_derruba(caplog):
    c = eventos.Canal()
    bons = []

    def ruim(_e):
        raise RuntimeError("quebrei")
    c.assinar(ruim)
    c.assinar(bons.append)
    c.publicar("assistant.started")
    assert bons == [{"evento": "assistant.started"}]
    assert "quebrei" in caplog.text


def test_estado_publica(tmp_path, recebidos):
    m = montar_morrigan(Config(), tmp_path)
    m._estado("ouvindo")
    assert recebidos == [{"evento": "assistant.state_changed", "estado": "ouvindo"},
                         {"evento": "assistant.listening"}]
    m._estado("ouvindo")  # repetido: não anuncia de novo
    assert len(recebidos) == 2


def test_comando_publica_inicio_e_fim(tmp_path, recebidos):
    m = montar_morrigan(Config(), tmp_path)
    m.processar("que horas são")
    cmds = [e for e in recebidos if "command" in e["evento"]]
    assert cmds == [{"evento": "assistant.command_started", "acao": "hora"},
                    {"evento": "assistant.command_finished", "acao": "hora", "ok": True}]
    assert not any("horas" in str(v) for e in recebidos for v in e.values())  # nada do que você disse


def test_comando_que_falha_publica_erro(tmp_path, recebidos, monkeypatch):
    m = montar_morrigan(Config(), tmp_path)
    from morrigan import habilidades

    def quebra(c, ctx):
        raise OSError("disco")
    from dataclasses import replace
    donos = dict(habilidades.por_acao())
    donos["hora"] = replace(donos["hora"], executar=quebra)
    monkeypatch.setattr(habilidades, "por_acao", lambda: donos)
    m.processar("que horas são")
    assert {"evento": "assistant.command_finished", "acao": "hora", "ok": False} in recebidos
    assert {"evento": "assistant.error", "tipo": "OSError"} in recebidos


def test_modo_jogo_publica(tmp_path, recebidos):
    m = montar_morrigan(Config(), tmp_path)
    m.jogo.ligar_manual()
    assert {"evento": "assistant.game_mode_changed", "ligado": True} in recebidos
    m.jogo.desligar_manual()
    assert {"evento": "assistant.game_mode_changed", "ligado": False} in recebidos


def test_bandeja_segue_o_canal():
    from morrigan.app import Morrigan

    class B:
        visto = []

        def estado(self, nome):
            self.visto.append(nome)
    m = Morrigan.__new__(Morrigan)
    m.bandeja = B()
    m._ligar_bandeja()
    try:
        eventos.canal.publicar("assistant.state_changed", estado="pensando")
        eventos.canal.publicar("assistant.thinking")
        assert B.visto == ["pensando"]
    finally:
        eventos.canal.cancelar(m._evento_bandeja)


def test_assinante_que_quebra_loga_tipo(caplog):
    caplog.set_level(logging.WARNING)
    c = eventos.Canal()
    c.assinar(lambda e: 1 / 0)
    c.publicar("assistant.stopped")
    assert "ZeroDivisionError" in caplog.text


def test_chamar_com_pedido_de_uma_vez_anuncia_ouvindo(tmp_path, recebidos):
    # "Morrigan, que dia é hoje" de uma vez: o corvo também ergue a cabeça
    m = montar_morrigan(Config(), tmp_path)
    m._chamou_com_pedido()
    assert {"evento": "assistant.listening"} in recebidos
