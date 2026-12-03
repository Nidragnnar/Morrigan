"""Medidas de consumo do próprio processo (para o painel), sem dependência nova."""

import os

from morrigan import consumo


def test_memoria_do_processo():
    assert consumo.memoria_mb() > 10
    assert consumo.memoria_mb(os.getpid()) > 10


def test_processo_inexistente_da_zero():
    assert consumo.memoria_mb(999999) == 0.0


def test_processador_amostra():
    p = consumo.Processador()
    sum(range(200000))
    assert p.amostra() >= 0
    assert p.amostra() >= 0
