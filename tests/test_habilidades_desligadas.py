"""Módulo desligado no painel recusa pedidos de voz (E5c)."""

from dataclasses import replace

from morrigan import app as app_mod
from morrigan import eventos
from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.executor import FRASE_DESLIGADA

from falsos import montar_morrigan


def _ex(tmp_path, monkeypatch, desligadas, **cfg_extra):
    feitos = []
    monkeypatch.setattr(app_mod.pc, "volume_definir", lambda v: feitos.append(("volume", v)) or v)
    monkeypatch.setattr(app_mod.pc, "abrir_site", lambda u: feitos.append(("site", u)))
    monkeypatch.setattr(app_mod.time, "sleep", lambda s: None)
    cfg = Config()
    cfg.habilidades_desligadas = list(desligadas)
    for k, v in cfg_extra.items():
        setattr(cfg, k, v)
    ex = app_mod.Executor(cfg, [], perguntar=lambda p: "sim", arquivo_agenda=tmp_path / "l.json",
                          arquivo_memoria=tmp_path / "m.json")
    ex.agenda.parar()
    return ex, feitos


def test_frase():
    assert FRASE_DESLIGADA == "Essa habilidade está desligada no painel."


def test_comando_de_modulo_desligado_recusa(tmp_path, monkeypatch):
    ex, feitos = _ex(tmp_path, monkeypatch, ["midia"])
    vistos = []
    eventos.canal.assinar(vistos.append)
    try:
        assert ex.executar(Comando("volume_definir", valor=30)) == FRASE_DESLIGADA
    finally:
        eventos.canal.cancelar(vistos.append)
    assert feitos == []
    assert {"evento": "assistant.command_finished", "acao": "volume_definir", "ok": False}.items() <= vistos[-1].items()


def test_vindo_do_cerebro_e_rotina_tambem(tmp_path, monkeypatch):
    ex, feitos = _ex(tmp_path, monkeypatch, ["midia"], rotinas={"modo festa": ["volume em 30"]})
    for origem in ("cerebro", "rotina"):
        assert ex.executar(replace(Comando("volume_definir", valor=30), origem=origem)) == FRASE_DESLIGADA
    assert ex.personalizado("modo festa") == "Fiz 0 de 1. \"volume em 30\": essa habilidade está desligada no painel."
    assert feitos == []


def test_ligado_executa(tmp_path, monkeypatch):
    ex, feitos = _ex(tmp_path, monkeypatch, ["tempo"])
    ex.executar(Comando("volume_definir", valor=30))
    assert feitos == [("volume", 30)]


def test_excecoes_passam(tmp_path, monkeypatch):
    from morrigan import pc
    cancelou = []
    monkeypatch.setattr(pc, "cancelar_desligar", lambda: cancelou.append(1) or True)
    cfg = Config()
    cfg.habilidades_desligadas = ["memoria", "sistema"]
    m = montar_morrigan(cfg, tmp_path)
    m.processar("que horas são")  # tempo continua ligado
    m.processar("esquece o que eu acabei de falar")
    assert m.registro.trocas() == []  # o esquece rodou
    assert m.executor.executar(Comando("cancelar_desligar")) != FRASE_DESLIGADA and cancelou == [1]


def test_personalizado_nao_bloqueia(tmp_path, monkeypatch):
    ex, feitos = _ex(tmp_path, monkeypatch, ["navegacao"], comandos={"abre o email": "https://mail.google.com"})
    assert ex.personalizado("abre o email") == "Abrindo."
    assert feitos == [("site", "https://mail.google.com")]


def test_desligar_vale_na_hora(tmp_path, monkeypatch):
    ex, feitos = _ex(tmp_path, monkeypatch, [])
    ex.executar(Comando("volume_definir", valor=30))
    ex.cfg.habilidades_desligadas = ["midia"]
    assert ex.executar(Comando("volume_definir", valor=40)) == FRASE_DESLIGADA
    assert feitos == [("volume", 30)]
