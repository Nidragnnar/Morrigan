"""Cérebro segue os eixos e as suas instruções (E5c)."""

import json

import pytest

from morrigan.cerebro import Cerebro, montar_sistema
from morrigan.config import Config


def _cfg(intensidade="personalizada", eixos=(1, 2, 2, 2), instrucoes=""):
    c = Config()
    c.personalidade = intensidade
    c.sarcasmo, c.formalidade, c.humor, c.objetividade = eixos
    c.instrucoes = instrucoes
    return c


@pytest.mark.parametrize("jeito", ["sobria", "discreta", "afiada"])
@pytest.mark.parametrize("leve", [False, True])
def test_atalhos_prompt_identico(jeito, leve):
    assert montar_sistema(_cfg(jeito, (4, 0, 4, 0)), leve) == montar_sistema(jeito, leve)


def test_personalizada_usa_frases_dos_eixos():
    alto = montar_sistema(_cfg(eixos=(2, 4, 2, 4)), False)
    assert "senhor" in alto and "uma frase" in alto
    neutro = montar_sistema(_cfg(eixos=(2, 2, 2, 2)), False)
    assert "senhor" not in neutro and "uma frase" not in neutro
    assert "Seu jeito" in neutro  # a base do jeito continua


def test_eixos_mudam_o_prompt():
    vistos = {montar_sistema(_cfg(eixos=(n, 2, 2, 2)), False) for n in range(5)}
    assert len(vistos) == 5


def _mensagem_sistema(cfg, leve=False):
    c = Cerebro(cfg)
    c.so_conversa = leve
    pedido = c._pedido("oi", None, False)
    json.dumps(pedido)  # vai para o Ollama como JSON
    return pedido["messages"][0]["content"]


def test_instrucoes_com_chaves_nao_quebram():
    t = 'use {acoes} e "aspas" \\ {0}'
    sistema = _mensagem_sistema(_cfg(instrucoes=t))
    assert "Pedidos do usuário sobre o seu jeito: " + t in sistema


def test_instrucoes_valem_com_atalho_e_no_leve():
    assert "me chame de chefe" in _mensagem_sistema(_cfg("discreta", instrucoes="me chame de chefe"))
    assert "me chame de chefe" in _mensagem_sistema(_cfg("sobria", instrucoes="me chame de chefe"), leve=True)
    assert "Pedidos do usuário" not in _mensagem_sistema(_cfg("discreta"))


def test_modelo_leve_sem_exemplos():
    assert "Ex.:" not in montar_sistema(_cfg(eixos=(4, 4, 4, 4)), True)
