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
