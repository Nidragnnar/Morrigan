"""E5c: achados da revisão final, cada um preso por um teste."""

import tomllib
from datetime import datetime, timedelta

from morrigan import config
from morrigan.config import Config, salvar_valor
from morrigan.historico import Historico
from morrigan.painel.opcoes import OPCOES
from morrigan.painel_atendente import Atendente

from falsos import montar_morrigan


def test_lembrete_pelo_painel_com_tempo_desligado(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ", tmp_path)
    cfg = Config()
    cfg.habilidades_desligadas = ["tempo"]
    m = montar_morrigan(cfg, tmp_path)
    m.executor.agenda.parar()
    r = Atendente(m).atender({"pedido": "lembrete_criar", "id": 1, "texto": "pagar a luz", "quando": "amanhã às 9"})
    assert r["ok"] and [i.texto for i in m.executor.agenda.listar()] == ["pagar a luz"]


def test_dia_cortado_no_meio_da_pagina_fica_para_a_proxima(tmp_path):
    agora = datetime(2026, 12, 3, 21, 0)
    h = Historico(tmp_path / "h.jsonl", relogio=lambda: agora)
    for dias in (0, 1):
        for i in range(10):
            Historico(h.arquivo, relogio=lambda d=dias, i=i: agora - timedelta(days=d, minutes=i)).anotar(f"d{dias} {i}", "x" * 200)
    p1 = h.buscar(maximo_bytes=4000)  # cabe o primeiro dia e um pedaço do segundo
    assert [d["dia"] for d in p1["dias"]] == ["2026-12-03"] and p1["mais"] is True
    p2 = h.buscar(antes=datetime(2026, 12, 3).date(), maximo_bytes=4000)
    assert len(p2["dias"][0]["trocas"]) == 10  # o segundo dia aparece inteiro na página seguinte


def test_esquece_com_gravacao_desligada_nao_apaga_outra_troca(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    m.processar("que horas são")  # gravada
    m.cfg.historico_gravar = False
    m.processar("qual a data de hoje")  # não gravada
    m.processar("esquece o que eu acabei de falar")
    assert [t.voce for d in m.historico.buscar()["dias"] for t in d["trocas"]] == ["que horas são"]


def test_lista_escrita_em_varias_linhas_e_trocada_inteira(tmp_path):
    arq = tmp_path / "x.toml"
    arq.write_text('[jogo]\nprocessos = [\n  "a.exe",\n  "b.exe",\n]\nautomatico = true\n', encoding="utf-8")
    salvar_valor("jogo", "processos", ["c.exe"], arq)
    d = tomllib.loads(arq.read_text(encoding="utf-8"))
    assert d["jogo"] == {"processos": ["c.exe"], "automatico": True}


def test_nomes_de_jogo_com_apostrofo_e_mais():
    ok = OPCOES["jogo.processos"].valida
    assert ok(["Assassin'sCreed.exe", "Jogo+Extra.exe", "Tom & Jerry.exe"])
    assert not ok(["C:\\jogos\\a.exe"]) and not ok(["../a.exe"]) and not ok(["a.bat"])
