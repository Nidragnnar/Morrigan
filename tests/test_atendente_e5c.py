"""Atendente do painel na E5c: histórico, eixos, habilidades e volume."""

import json
import tomllib
from datetime import datetime, timedelta

import pytest

from morrigan import config
from morrigan.config import Config
from morrigan.historico import Historico
from morrigan.painel.mensagens import MAXIMO_RESPOSTA, validar_pedido
from morrigan.painel_atendente import Atendente

from falsos import montar_morrigan

AGORA = datetime(2026, 12, 3, 21, 0)


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ", tmp_path)  # config.local.toml do teste, não o seu
    return tmp_path


def _atendente(pasta, cfg=None):
    m = montar_morrigan(cfg or Config(), pasta)
    m.historico = Historico(pasta / "historico.jsonl", relogio=lambda: AGORA)
    return m, Atendente(m)


def _pedir(a, nome, **campos):
    pedido = {"pedido": nome, "id": 1, **campos}
    assert validar_pedido(json.dumps(pedido)) is not None, pedido
    return a.atender(pedido)


def _local(pasta):
    return tomllib.loads((pasta / "config.local.toml").read_text(encoding="utf-8"))


def test_historico_paginado_com_titulos(pasta):
    m, a = _atendente(pasta)
    m.historico.relogio = lambda: AGORA - timedelta(days=1)
    m.historico.anotar("ontem", "ok")
    m.historico.relogio = lambda: AGORA - timedelta(days=5)
    m.historico.anotar("antes", "ok")
    m.historico.relogio = lambda: AGORA
    m.historico.anotar("que horas são", "21h", "hora")
    a.relogio = lambda: AGORA
    r = _pedir(a, "historico", busca="", tipo="todos", antes="")
    assert r["ok"]
    d = r["dados"]
    assert [x["titulo"] for x in d["dias"]] == ["Hoje", "Ontem", "28/11"]
    assert d["dias"][0]["trocas"][0] == {"hora": "21:00", "voce": "que horas são", "ela": "21h", "acao": "hora"}
    assert d["mais"] is False and d["gravando"] is True
    r = _pedir(a, "historico", busca="", tipo="todos", antes="2026-12-02")
    assert [t["voce"] for x in r["dados"]["dias"] for t in x["trocas"]] == ["antes"]


def test_historico_resposta_cabe(pasta):
    m, a = _atendente(pasta)
    for i in range(4000):
        m.historico.anotar(f"pedido {i} " + "x" * 200, "y" * 200)
    r = a.atender({"pedido": "historico", "id": 1, "busca": "", "tipo": "todos", "antes": ""})
    assert len(json.dumps({"resposta": 1, "dados": r["dados"]}, ensure_ascii=False)) < MAXIMO_RESPOSTA - 100
    assert r["dados"]["dias"][0]["cortado"] is True


def test_historico_apagar_limpa_arquivo_e_registro(pasta):
    m, a = _atendente(pasta)
    m.processar("que horas são")
    assert (pasta / "historico.jsonl").exists() and m.registro.trocas()
    assert _pedir(a, "historico_apagar")["ok"]
    assert not (pasta / "historico.jsonl").exists() and m.registro.trocas() == []


@pytest.mark.parametrize("campos", [
    {"busca": "", "tipo": "x", "antes": ""},
    {"busca": "a" * 101, "tipo": "todos", "antes": ""},
    {"busca": "", "tipo": "todos", "antes": "ontem"},
    {"busca": "", "tipo": "todos"},
])
def test_pedido_historico_invalido_recusado(campos):
    assert validar_pedido(json.dumps({"pedido": "historico", "id": 1, **campos})) is None


def test_mexer_eixo_grava_e_vale_na_hora(pasta):
    m, a = _atendente(pasta)
    assert _pedir(a, "config_mudar", chave="personalidade.sarcasmo", valor=4)["dados"] == {"reiniciar": False}
    assert _pedir(a, "config_mudar", chave="personalidade.intensidade", valor="personalizada")["ok"]
    assert m.cfg.sarcasmo == 4 and m.cfg.personalidade == "personalizada"
    assert _local(pasta)["personalidade"]["sarcasmo"] == 4
    assert not _pedir(a, "config_mudar", chave="personalidade.sarcasmo", valor=5)["ok"]


def test_instrucoes_com_aspas_aceitas_e_quebra_recusada(pasta):
    m, a = _atendente(pasta)
    t = 'me chame de "chefe" \\ {acoes} ' + "a" * 250
    assert _pedir(a, "config_mudar", chave="personalidade.instrucoes", valor=t)["ok"]
    assert m.cfg.instrucoes == t and _local(pasta)["personalidade"]["instrucoes"] == t
    assert not _pedir(a, "config_mudar", chave="personalidade.instrucoes", valor="a\nb")["ok"]
    assert not a.atender({"pedido": "config_mudar", "id": 1, "chave": "personalidade.instrucoes",
                          "valor": "a" * 301})["ok"]


def test_desligar_habilidades(pasta):
    m, a = _atendente(pasta)
    assert _pedir(a, "config_mudar", chave="habilidades.desligadas", valor=["midia"])["ok"]
    assert m.cfg.habilidades_desligadas == ["midia"] and _local(pasta)["habilidades"]["desligadas"] == ["midia"]
    for ruim in (["morrigan"], ["midia", "midia"], ["xyz"], "midia"):
        assert not a.atender({"pedido": "config_mudar", "id": 1, "chave": "habilidades.desligadas",
                              "valor": ruim})["ok"], ruim


def test_volume_vale_na_hora(pasta):
    m, a = _atendente(pasta)
    assert _pedir(a, "config_mudar", chave="voz.volume", valor=1.5)["dados"] == {"reiniciar": False}
    assert m.cfg.voz_volume == 1.5 and _local(pasta)["voz"]["volume"] == 1.5
    assert not _pedir(a, "config_mudar", chave="voz.volume", valor=2.5)["ok"]


def test_historico_gravar_e_jogo(pasta):
    m, a = _atendente(pasta)
    assert _pedir(a, "config_mudar", chave="historico.gravar", valor=False)["ok"]
    assert m.cfg.historico_gravar is False
    assert _pedir(a, "config_mudar", chave="jogo.processos", valor=["eldenring.exe", "Hades II.exe"])["ok"]
    assert m.cfg.jogo_processos == ["eldenring.exe", "Hades II.exe"]
    assert not _pedir(a, "config_mudar", chave="jogo.processos", valor=["../x.bat"])["ok"]
    assert _pedir(a, "config_mudar", chave="jogo.modelo_leve", valor="qwen3:1.7b")["ok"]


def test_habilidades_mostra_estado(pasta):
    cfg = Config()
    cfg.habilidades_desligadas = ["midia"]
    m, a = _atendente(pasta, cfg)
    lista = _pedir(a, "habilidades")["dados"]
    por = {h["modulo"]: h for h in lista}
    assert len(lista) == 11 and por["midia"]["ligada"] is False and por["tempo"]["ligada"] is True
    assert por["morrigan"]["desligavel"] is False and por["midia"]["desligavel"] is True
    assert por["memoria"]["pausada"] is False


def test_memoria_pausar(pasta):
    m, a = _atendente(pasta)
    assert _pedir(a, "memoria_pausar", ligar=True)["ok"] and m.executor.memoria.pausada()
    assert _pedir(a, "memoria_pausar", ligar=False)["ok"] and not m.executor.memoria.pausada()


def test_exemplo_personalizado(pasta):
    cfg = Config()
    cfg.sarcasmo, cfg.formalidade, cfg.humor, cfg.objetividade = 4, 2, 4, 4
    m, a = _atendente(pasta, cfg)
    assert _pedir(a, "personalidade_exemplo", jeito="personalizada")["dados"]["frase"] == "Abrindo o Chrome."


def test_volume_com_voz_do_windows_pede_reiniciar(pasta):
    m, a = _atendente(pasta)
    m.voz._sapi = object()  # a voz do Windows (COM) só pega o volume novo ao recarregar
    assert _pedir(a, "config_mudar", chave="voz.volume", valor=0.5)["dados"] == {"reiniciar": True}
