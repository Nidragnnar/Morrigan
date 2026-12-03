"""A Morrigan grava o histórico (E5c)."""

from datetime import datetime, timedelta

from morrigan.config import Config
from morrigan.historico import Historico

from falsos import montar_morrigan


def _trocas(m):
    return [t for d in m.historico.buscar()["dias"] for t in d["trocas"]]


def test_comando_e_conversa_vao_para_o_historico(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    m.processar("que horas são")
    t = _trocas(m)
    assert len(t) == 1 and t[0].acao == "hora" and t[0].voce == "que horas são"
    assert (tmp_path / "historico.jsonl").exists()


def test_nao_gravar_desliga(tmp_path):
    cfg = Config()
    cfg.historico_gravar = False
    m = montar_morrigan(cfg, tmp_path)
    m.processar("que horas são")
    assert _trocas(m) == [] and len(m.registro.trocas()) == 1


def test_esquece_o_que_acabei_de_falar_tira_do_historico(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    m.processar("que horas são")
    m.processar("esquece o que eu acabei de falar")
    assert _trocas(m) == []


def test_inicio_limpa_velhos(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    velho = Historico(tmp_path / "historico.jsonl", relogio=lambda: datetime.now() - timedelta(days=40))
    velho.anotar("antiga", "ok")
    m.historico.anotar("nova", "ok")
    m._limpar_historico(repetir=False)
    assert [t.voce for t in _trocas(m)] == ["nova"]
