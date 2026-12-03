import pytest

from morrigan import app as app_mod
from morrigan.comandos import Comando, remover_ativacao
from morrigan.roteador import interpretar
from morrigan.config import Config


@pytest.mark.parametrize("frase, resposta", [
    ("quanto é 17 vezes 23?", "Dá 391."),
    ("Quanto é 17 x 23?", "Dá 391."),
    ("quanto é 15% de 230", "Dá 34,5."),
    ("quanto é quinze por cento de duzentos e trinta", None),  # números grandes por extenso: cérebro
    ("calcula 1.250,50 mais 349,50", "Dá 1600."),
    ("quanto dá 100 dividido por 3", "Dá 33,333."),
    ("quanto é raiz de 144", "Dá 12."),
    ("quanto é 2 elevado a 10", "Dá 1024."),
    ("quanto é 7 ao quadrado", "Dá 49."),
    ("quanto é 10 menos 25", "Dá -15."),
    ("quanto é 5 dividido por 0", "Não dá para dividir por zero."),
    ("quanto é dois mais dois", "Dá 4."),
])
def test_calculadora(frase, resposta):
    c = interpretar(frase)
    if resposta is None:
        assert c is None or c.acao != "calcular"
        return
    assert c.acao == "calcular", c
    assert app_mod.Executor(Config(), [], perguntar=lambda p: "").executar(c) == resposta


@pytest.mark.parametrize("frase, resposta", [
    ("conta 17 vezes 20 e 3", "Dá 391."),          # "quanto é ... vinte e três" mal ouvido
    ("quanto é 100 e 5 mais 20 e 1", "Dá 126."),
    ("quanto é 2 e 3", None),                       # "2 e 3" não é número composto
])
def test_calculadora_mal_ouvida(frase, resposta):
    c = interpretar(frase)
    if resposta is None:
        assert c is None or c.acao != "calcular" or "2" in c.alvo
        return
    assert c and c.acao == "calcular", c
    assert app_mod.Executor(Config(), [], perguntar=lambda p: "").executar(c) == resposta


@pytest.mark.parametrize("frase, resposta", [
    ("raiz de 144", "Dá 12."),  # E6: frases do GUIA sem o "quanto é"
    ("raiz quadrada de 81", "Dá 9."),
    ("2 elevado a 10", "Dá 1024."),
    ("7 ao quadrado", "Dá 49."),
    ("raiz de nove", "Dá 3."),  # números por extenso (o Whisper às vezes escreve assim)
    ("dois elevado a dez", "Dá 1024."),
    ("três ao quadrado", "Dá 9."),
    ("raiz quadrada de dezesseis", "Dá 4."),
])
def test_conta_sem_quanto_e(frase, resposta):
    c = interpretar(frase)
    assert c and c.acao == "calcular", c
    assert app_mod.Executor(Config(), [], perguntar=lambda p: "").executar(c) == resposta


@pytest.mark.parametrize("frase", ["raiz do problema", "a raiz de tudo", "elevado a sério"])
def test_raiz_e_elevado_sem_numero_nao_sao_conta(frase):
    c = interpretar(frase)
    assert c is None or c.acao != "calcular"


def test_reconhecimento_tortinho():
    from morrigan.config import Config as Cfg
    assert remover_ativacao("E Morrigan, bom dia!", Cfg().palavras_ativacao) == (True, "bom dia!")
    assert remover_ativacao("Em Morrigan, bom dia.", Cfg().palavras_ativacao) == (True, "bom dia.")
    assert interpretar("lembrei que eu prefiro café") == Comando("memorizar", "eu prefiro café")
    assert interpretar("toca lofi YouTube") == Comando("youtube", "lofi")


@pytest.mark.parametrize("frase", ["quanto é 9 elevado a 999999", "quanto é __import__"])
def test_calculadora_segura(frase):
    c = interpretar(frase)
    if c and c.acao == "calcular":
        assert app_mod.Executor(Config(), [], perguntar=lambda p: "").executar(c) == "Não consegui fazer essa conta."


@pytest.mark.parametrize("frase", ["quanto custa um PS5", "quanto tempo falta", "quanto é o dólar hoje"])
def test_nao_e_conta(frase):
    c = interpretar(frase)
    assert c is None or c.acao != "calcular"


@pytest.mark.parametrize("valor, texto", [
    (5.5582, "5 reais e 56 centavos"), (1.0, "1 real"), (6.999, "7 reais"),
    (331696, "331 mil e 696 reais"), (2000, "2 mil reais"),
])
def test_reais_falado(valor, texto):
    from morrigan.info import reais_falado
    assert reais_falado(valor) == texto


@pytest.mark.parametrize("valor, de, para, frase", [
    (10, "milhas", "quilometros", "10 milhas dão 16,09 quilômetros."),
    (1, "milha", "metros", "1 milha dá 1609 metros."),
    (5, "polegadas", "centimetros", "5 polegadas dão 12,7 centímetros."),
    (30, "graus celsius", "fahrenheit", "30 graus Celsius dão 86 graus Fahrenheit."),
    (100, "fahrenheit", "celsius", "100 graus Fahrenheit dão 37,78 graus Celsius."),
    (2.5, "quilos", "libras", "2,5 quilos dão 5,51 libras."),
    (3, "metros", "quilos", "Essas unidades não combinam."),
])
def test_converter_unidades(valor, de, para, frase):
    from morrigan.conversao import converter
    assert converter(valor, de, para) == frase


def test_converter_moedas():
    from morrigan.conversao import converter
    precos = {"USD": 5.0, "EUR": 6.0}
    assert converter(100, "dolares", "reais", precos.__getitem__) == "100 dólares dão 500 reais, pela cotação de agora."
    assert converter(60, "reais", "euros", precos.__getitem__) == "60 reais dão 10 euros, pela cotação de agora."
    assert converter(12, "euros", "dolares", precos.__getitem__) == "12 euros dão 14,4 dólares, pela cotação de agora."
