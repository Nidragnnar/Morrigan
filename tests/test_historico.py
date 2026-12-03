"""Histórico de conversas em disco (E5c)."""

import json
from datetime import date, datetime, timedelta

from morrigan.historico import Historico

AGORA = datetime(2026, 12, 3, 21, 0, 0)


def _hist(tmp_path, agora=AGORA):
    relogio = {"t": agora}
    h = Historico(tmp_path / "historico.jsonl", relogio=lambda: relogio["t"])
    return h, relogio


def _em(h, relogio, quando, voce, ela="ok", acao=""):
    relogio["t"] = quando
    h.anotar(voce, ela, acao)
    relogio["t"] = AGORA


def _todas(r):
    return [t for d in r["dias"] for t in d["trocas"]]


def test_anotar_acrescenta_linha_json(tmp_path):
    h, _ = _hist(tmp_path)
    h.anotar("que horas são", "São 21 horas.", "hora")
    h.anotar("oi", "Olá.")
    linhas = (tmp_path / "historico.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 2
    assert all(json.loads(x).keys() == {"hora", "voce", "ela", "acao"} for x in linhas)
    assert json.loads(linhas[0])["hora"] == "2026-12-03T21:00:00"


def test_linha_quebrada_e_pulada(tmp_path):
    h, _ = _hist(tmp_path)
    h.anotar("um", "1")
    with open(tmp_path / "historico.jsonl", "a", encoding="utf-8") as f:
        f.write("{lixo\n")
    h.anotar("dois", "2")
    assert [t.voce for t in _todas(h.buscar())] == ["dois", "um"]


def test_sem_arquivo_busca_vazia(tmp_path):
    h, _ = _hist(tmp_path)
    assert h.buscar() == {"dias": [], "mais": False}
    assert h.limpar_velhos() == 0 and h.esquecer_ultima() is False


def test_limpar_velhos_tira_mais_de_30_dias(tmp_path):
    h, r = _hist(tmp_path)
    _em(h, r, AGORA - timedelta(days=31), "velha")
    _em(h, r, AGORA - timedelta(days=29), "nova")
    assert h.limpar_velhos() == 1
    assert [t.voce for t in _todas(h.buscar())] == ["nova"]


def test_busca_ignora_acento_e_maiuscula(tmp_path):
    h, _ = _hist(tmp_path)
    h.anotar("previsao do tempo", "Sol.")
    h.anotar("oi", "Prevejo chuva, Previsão ruim")
    h.anotar("nada", "nada")
    assert len(_todas(h.buscar("Previsão"))) == 2


def test_filtro_tipo(tmp_path):
    h, _ = _hist(tmp_path)
    h.anotar("que horas são", "21h", "hora")
    h.anotar("quem foi Napoleão", "Um general.")
    assert [t.acao for t in _todas(h.buscar(tipo="comandos"))] == ["hora"]
    assert [t.acao for t in _todas(h.buscar(tipo="conversas"))] == [""]


def test_pagina_de_7_dias(tmp_path):
    h, r = _hist(tmp_path)
    for i in range(9):
        _em(h, r, AGORA - timedelta(days=i), f"dia {i}")
    p1 = h.buscar()
    assert [d["dia"] for d in p1["dias"]] == [(AGORA - timedelta(days=i)).date().isoformat() for i in range(7)]
    assert p1["mais"] is True
    p2 = h.buscar(antes=date.fromisoformat(p1["dias"][-1]["dia"]))
    assert [t.voce for t in _todas(p2)] == ["dia 7", "dia 8"] and p2["mais"] is False


def test_dia_grande_e_cortado(tmp_path):
    h, r = _hist(tmp_path)
    for i in range(50):
        _em(h, r, AGORA - timedelta(minutes=50 - i), f"pedido {i}", "x" * 300)
    res = h.buscar(maximo_bytes=5000)
    dia = res["dias"][0]
    assert dia["cortado"] is True and dia["trocas"][0].voce == "pedido 49"
    tamanho = len(json.dumps([[t.voce, t.ela, t.acao, t.hora.isoformat()] for t in dia["trocas"]]))
    assert tamanho < 5000


def test_esquecer_ultima_respeita_30_min(tmp_path):
    h, r = _hist(tmp_path)
    _em(h, r, AGORA - timedelta(minutes=50), "antiga")
    _em(h, r, AGORA - timedelta(minutes=10), "recente")
    assert h.esquecer_ultima() is True
    assert [t.voce for t in _todas(h.buscar())] == ["antiga"]
    assert h.esquecer_ultima() is False  # 50 min: fica
    assert [t.voce for t in _todas(h.buscar())] == ["antiga"]


def test_apagar_remove_arquivo(tmp_path):
    h, _ = _hist(tmp_path)
    h.anotar("oi", "olá")
    h.apagar()
    assert not (tmp_path / "historico.jsonl").exists()
    h.apagar()  # sem arquivo: nada acontece
