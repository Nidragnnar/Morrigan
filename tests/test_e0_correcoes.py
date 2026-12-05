"""E0 da 0.4.8: erros conhecidos, cada um reproduzido antes de corrigir."""

from datetime import datetime

import pytest

from morrigan.agenda import calcular_quando
from morrigan.roteador import interpretar


# 1. "daqui a 2 dias às 9" agendava para hoje, com "daqui a 2 dias" no texto.
@pytest.mark.parametrize("frase, texto, dia", [
    ("me lembra daqui a 2 dias às 9 de pagar a conta", "pagar a conta", "+2"),
    ("me lembra daqui a dois dias às 9", "", "+2"),
    ("me lembra em 3 dias às 10 de ligar pro banco", "ligar pro banco", "+3"),
    ("daqui a uma semana às 8 me lembra da consulta", "consulta", "+7"),
    ("me lembra dentro de duas semanas às 9 de renovar o seguro", "renovar o seguro", "+14"),
])
def test_lembrete_daqui_a_n_dias(frase, texto, dia):
    c = interpretar(frase)
    assert (c.acao, c.alvo, c.hora, c.dia) == ("agendar", texto, "9:00" if "9" in frase else c.hora, dia)


def test_daqui_a_n_dias_vira_data():
    agora = datetime(2026, 11, 29, 14, 0)
    assert calcular_quando("9:00", "+2", agora) == datetime(2026, 12, 1, 9, 0)
    assert calcular_quando("9:00", "+7", agora) == datetime(2026, 12, 6, 9, 0)


# 2. "põe o despertador pra 7" gravava o texto "põe o".
@pytest.mark.parametrize("frase", [
    "põe o despertador pra 7", "coloca o despertador para as 7", "bota o alarme pras 7",
    "põe meu despertador pras 7", "coloca o meu alarme para as 7",
])
def test_despertador_com_artigo_sem_texto(frase):
    c = interpretar(frase)
    assert (c.acao, c.alvo, c.hora) == ("agendar", "", "7:00")


# 3. "vai fazer calor no sábado" respondia o clima de hoje.
@pytest.mark.parametrize("frase, dia", [
    ("vai fazer calor no sábado", "sabado"),
    ("vai chover no sábado", "sabado"),
    ("previsão do tempo para sexta-feira", "sexta"),
    ("vai chover depois de amanhã", "depois"),
    ("vai chover amanhã", "amanha"),
    ("como está o tempo", "hoje"),
])
def test_clima_de_outro_dia(frase, dia):
    c = interpretar(frase)
    assert (c.acao, c.alvo) == ("clima", dia)


def _previsao_falsa():
    # 05/12/2026 é sábado; 7 dias a partir de hoje.
    return {"current": {"temperature_2m": 20.4, "weather_code": 0},
            "daily": {"time": [f"2026-12-{d:02d}" for d in range(5, 12)],
                      "temperature_2m_max": [30, 31, 32, 33, 34, 35, 36],
                      "temperature_2m_min": [10, 11, 12, 13, 14, 15, 16],
                      "precipitation_probability_max": [0, 10, 20, 30, 40, 50, 60],
                      "weather_code": [0, 0, 0, 0, 0, 0, 0]}}


@pytest.mark.parametrize("dia, comeco, maxima", [
    ("hoje", "Agora em Toledo", 30),
    ("sabado", "Agora em Toledo", 30),     # hoje é sábado
    ("amanha", "Amanhã em Toledo", 31),
    ("domingo", "Amanhã em Toledo", 31),
    ("depois", "Depois de amanhã em Toledo", 32),
    ("quarta", "Na quarta-feira em Toledo", 34),
    ("sexta", "Na sexta-feira em Toledo", 36),
])
def test_frase_do_clima_pelo_dia(dia, comeco, maxima):
    from morrigan.clima import montar_frase
    frase = montar_frase(_previsao_falsa(), "Toledo", dia)
    assert frase.startswith(comeco) and f"máxima de {maxima}" in frase


def test_clima_pede_a_semana(monkeypatch):
    import morrigan.clima as clima
    pedidos = []

    class Resp:
        def __init__(self, dados):
            self.dados = dados

        def raise_for_status(self):
            pass

        def json(self):
            return self.dados

    class Cliente:
        def __init__(self, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def get(self, url, params=None):
            pedidos.append(params)
            return Resp(_previsao_falsa())
    monkeypatch.setattr(clima.httpx, "Client", Cliente)
    monkeypatch.setattr(clima, "_local", lambda cidade, http: (0.0, 0.0, "Toledo"))
    assert clima.previsao("Toledo", "sexta").startswith("Na sexta-feira")
    assert pedidos[-1]["forecast_days"] == 7


# 4. "o que está acontecendo hoje com meu PC?" virava notícias.
@pytest.mark.parametrize("frase", [
    "o que está acontecendo hoje com meu PC?", "o que tá acontecendo hoje com o computador",
    "o que está acontecendo no meu notebook hoje",
])
def test_acontecendo_com_o_pc_nao_e_noticia(frase):
    c = interpretar(frase)
    assert c is None or c.acao != "noticias"


@pytest.mark.parametrize("frase", ["o que está acontecendo no mundo hoje", "me dá as notícias", "o que tá acontecendo hoje"])
def test_noticias_continuam(frase):
    assert interpretar(frase).acao == "noticias"


# 7. "Modo jogo" pedido por voz com o Ollama fora do ar ficava no processador para sempre.
def test_modo_jogo_manual_sai_do_processador_quando_o_ollama_volta():
    from morrigan.config import Config
    from tests.test_jogo import GB, _controlador
    ctrl, cerebro, _ = _controlador([""], outros=4 * GB)
    ctrl.ligar_manual()
    cerebro.modelo, cerebro.so_processador = Config().ollama_modelo, True  # o que o modo_jogo fez sem Ollama
    cerebro.instalados = lambda: [Config().ollama_modelo, Config().jogo_modelo_leve]
    ctrl.passo()
    assert cerebro.trocas[-1] == (True, True) and len(cerebro.trocas) == 2
    assert ctrl.forcado  # continua no modo jogo pedido
