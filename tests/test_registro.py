"""Registro em memória (E5b): conversas recentes, ações, erros e "não entendi", nunca em disco."""

from datetime import datetime, timedelta

from morrigan import eventos
from morrigan.config import Config
from morrigan.registro import Registro

from falsos import CerebroFalso, montar_morrigan


class Relogio:
    def __init__(self, agora: datetime) -> None:
        self.agora = agora

    def __call__(self) -> datetime:
        return self.agora


def test_troca_vence_em_30_min():
    r = Relogio(datetime(2026, 12, 3, 20, 0))
    reg = Registro(r)
    reg.anotar_troca("oi", "olá")
    assert len(reg.trocas()) == 1
    r.agora += timedelta(minutes=31)
    assert reg.trocas() == []


def test_guarda_no_maximo_10():
    reg = Registro()
    for i in range(12):
        reg.anotar_troca(f"pedido {i}", "ok")
    t = reg.trocas()
    assert len(t) == 10 and t[0].voce == "pedido 2" and t[-1].voce == "pedido 11"


def test_acoes_e_erros_vem_do_canal():
    reg = Registro()
    reg.evento({"evento": "assistant.command_finished", "acao": "hora", "ok": True})
    reg.evento({"evento": "assistant.error", "tipo": "OSError"})
    assert reg.acoes()[-1][1:] == ("hora", True)
    assert reg.erros()[-1][1] == "OSError"


def test_nao_entendi_conta_so_hoje():
    r = Relogio(datetime(2026, 12, 2, 22, 0))
    reg = Registro(r)
    reg.evento({"evento": "assistant.not_understood"})
    reg.evento({"evento": "assistant.not_understood"})
    r.agora = datetime(2026, 12, 3, 9, 0)
    reg.evento({"evento": "assistant.not_understood"})
    assert reg.nao_entendi_hoje() == 1


def test_nome_novo_no_canal():
    assert "assistant.not_understood" in eventos.NOMES


def test_processar_anota_comando(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    m.processar("que horas são")
    t = m.registro.trocas()[-1]
    assert t.voce == "que horas são" and t.acao == "hora" and t.ela


def test_processar_anota_conversa(tmp_path):
    m = montar_morrigan(Config(), tmp_path, cerebro=CerebroFalso([(None, "Corvos são espertos.")]))
    m.processar("me fala de corvos")
    t = m.registro.trocas()[-1]
    assert t.voce == "me fala de corvos" and t.acao == "" and t.ela == "Corvos são espertos."


def test_esquece_o_que_acabei_de_falar_limpa_registro(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    m.processar("que horas são")
    m.processar("esquece o que eu acabei de falar")
    assert m.registro.trocas() == []


def test_registro_nao_grava_disco(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    antes = set(tmp_path.rglob("*"))
    m.registro.anotar_troca("segredo", "ok")
    m.registro.evento({"evento": "assistant.error", "tipo": "OSError"})
    assert set(tmp_path.rglob("*")) == antes
