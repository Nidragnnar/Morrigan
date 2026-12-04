"""Primeiros passos: a conversa da primeira abertura (sem microfone, voz nem cérebro de verdade)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from morrigan.config import Config
from morrigan.primeiros_passos import ARQUIVO, PrimeirosPassos

from falsos import montar_morrigan


class BandejaFalsa:
    def __init__(self):
        self.textos = []

    def notificar(self, texto):
        self.textos.append(texto)


def _montar(tmp_path, respostas=(), cfg=None):
    m = montar_morrigan(cfg or Config(), tmp_path, respostas_usuario=respostas)
    m.bandeja = BandejaFalsa()
    return m, PrimeirosPassos(m, tmp_path)


def _marca(tmp_path):
    return json.loads((tmp_path / ARQUIVO).read_text(encoding="utf-8"))


def _falas(m):
    return " | ".join(m.voz.falas)


def test_precisa_sem_marca_e_sem_dados(tmp_path):
    _, pp = _montar(tmp_path)
    assert pp.precisa()


def test_nao_precisa_com_dados_e_grava_marca(tmp_path):
    (tmp_path / "memoria.json").write_text("{}", encoding="utf-8")
    _, pp = _montar(tmp_path)
    assert not pp.precisa()
    assert _marca(tmp_path)["feito"] is True


def test_nao_precisa_depois_de_feito(tmp_path):
    (tmp_path / ARQUIVO).write_text('{"feito": true, "tentativas": 0}', encoding="utf-8")
    _, pp = _montar(tmp_path)
    assert not pp.precisa()


@pytest.mark.parametrize("conteudo", ["{x", "[]", '{"feito": "sim"}', '{"feito": false, "tentativas": "2"}'])
def test_marca_quebrada_conta_como_nova(tmp_path, conteudo):
    (tmp_path / ARQUIVO).write_text(conteudo, encoding="utf-8")
    _, pp = _montar(tmp_path)
    assert pp.precisa()


def test_ouviu_atende_e_ensina(tmp_path):
    m, pp = _montar(tmp_path, ["Morrigan, que horas são"])
    pedidos = []
    original = m.processar
    m.processar = lambda frase: pedidos.append(frase) or original(frase)
    pp.rodar()
    f = _falas(m)
    assert "Diga: Morrigan, que horas são?" in f
    assert pedidos == ["que horas são"]  # atendeu de verdade (sem o nome)
    assert "Te ouvi direitinho" in f
    assert "Morrigan, põe um timer de 5 minutos" in f
    assert "Pronto!" in m.voz.falas[-1]
    assert _marca(tmp_path)["feito"] is True


def test_so_o_nome_conta_como_ouvido(tmp_path):
    m, pp = _montar(tmp_path, ["Morrigan"])
    pp.rodar()
    assert "Te ouvi direitinho" in _falas(m)
    assert _marca(tmp_path)["feito"] is True


def test_pular(tmp_path):
    m, pp = _montar(tmp_path, ["agora não"])
    pp.rodar()
    f = _falas(m)
    assert "me ensina a te usar" in f
    assert "timer" not in f
    assert _marca(tmp_path)["feito"] is True


def test_silencio_duas_vezes_conta_tentativa(tmp_path):
    m, pp = _montar(tmp_path, ["", ""])
    pp.rodar()
    f = _falas(m)
    assert "Tenta de novo" in f
    assert "Não estou te ouvindo" in f
    assert "timer" not in f
    assert _marca(tmp_path) == {"feito": False, "tentativas": 1}


def test_terceira_tentativa_desiste(tmp_path):
    (tmp_path / ARQUIVO).write_text('{"feito": false, "tentativas": 2}', encoding="utf-8")
    m, pp = _montar(tmp_path, ["", ""])
    pp.rodar()
    assert _marca(tmp_path)["feito"] is True


def test_microfone_mudo_pula_o_teste(tmp_path):
    m, pp = _montar(tmp_path)
    m.mic.funcionando = False
    ouviu = []
    m._ouvir = lambda espera: ouviu.append(espera) or ""
    pp.rodar()
    assert not ouviu
    assert "Não estou te ouvindo" in _falas(m)


def test_escuta_quinze_segundos(tmp_path):
    m, pp = _montar(tmp_path)
    esperas = []
    m._ouvir = lambda espera: esperas.append(espera) or "Morrigan, que horas são"
    pp.rodar()
    assert esperas == [15]


def test_modo_atalho_ensina_o_atalho(tmp_path):
    cfg = Config()
    cfg.modo = "atalho"
    m, pp = _montar(tmp_path, ["que horas são"], cfg)
    m.pedido_atalho = True
    m.acordar.set()
    pp.rodar()
    f = _falas(m)
    assert f"Aperte {cfg.atalho.upper()}" in f
    assert "Te ouvi direitinho" in f
    assert "Morrigan, põe" not in f and "põe um timer de 5 minutos" in f
    assert m.pedido_atalho is False


def test_modo_atalho_sem_apertar(tmp_path, monkeypatch):
    cfg = Config()
    cfg.modo = "atalho"
    m, pp = _montar(tmp_path, ["que horas são"], cfg)
    monkeypatch.setattr(m.acordar, "wait", lambda t=None: False)  # 30 s sem ninguém apertar
    pp.rodar()
    assert "Não estou te ouvindo" in _falas(m)
    assert m.respostas_usuario == ["que horas são"]  # nem chegou a escutar


def test_notifica_os_exemplos(tmp_path):
    m, pp = _montar(tmp_path, ["Morrigan, que horas são"])
    pp.rodar()
    assert len(m.bandeja.textos) == 1
    t = m.bandeja.textos[0]
    assert "timer" in t and "painel" in t and len(t) <= 250


def test_sem_bandeja_nao_quebra(tmp_path):
    m, pp = _montar(tmp_path, ["Morrigan, que horas são"])
    m.bandeja = None
    pp.rodar()
    assert _marca(tmp_path)["feito"] is True


def test_repetir_mantem_feito(tmp_path):
    (tmp_path / ARQUIVO).write_text('{"feito": true, "tentativas": 0}', encoding="utf-8")
    m, pp = _montar(tmp_path, ["", ""])
    pp.rodar()
    assert "Diga: Morrigan, que horas são?" in _falas(m)
    assert _marca(tmp_path)["feito"] is True


def test_falha_ao_gravar_nao_quebra(tmp_path, monkeypatch):
    def falha(*a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(Path, "replace", falha)
    m, pp = _montar(tmp_path, ["Morrigan, que horas são"])
    pp.rodar()
    assert "Pronto!" in m.voz.falas[-1]
