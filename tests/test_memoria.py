import pytest

from morrigan import app as app_mod
from morrigan.comandos import Comando
from morrigan.roteador import interpretar
from morrigan.config import Config


M = "memorizar"


@pytest.mark.parametrize("frase, esperado", [
    ("lembra que eu prefiro café sem açúcar", Comando(M, "eu prefiro café sem açúcar")),
    ("Guarda que minha irmã se chama Ana.", Comando(M, "minha irmã se chama Ana")),
    ("anota isso: o Wi-Fi da casa é Morrigan123", Comando(M, "o Wi-Fi da casa é Morrigan123")),
    ("Meu nome é Nidragnnar.", Comando(M, "Meu nome é Nidragnnar")),
    ("o que você sabe sobre mim?", Comando("memoria_listar")),
    ("esquece que eu prefiro café", Comando("memoria_esquecer", "eu prefiro café")),
    ("esquece tudo sobre mim", Comando("memoria_esquecer", "tudo")),
    # "me lembra" continua sendo lembrete, não memória.
    ("me lembra amanhã às 9 de pagar a conta", Comando("agendar", "pagar a conta", hora="9:00", dia="amanha")),
])
def test_memoria_frases(frase, esperado):
    assert interpretar(frase) == esperado


def test_memoria_executor(tmp_path):
    arq = tmp_path / "memoria.json"
    respostas = iter(["não", "sim"])
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: next(respostas), arquivo_memoria=arq)
    ex.agenda.parar()
    assert ex.executar(Comando(M, "Meu nome é Nidragnnar.")) == "Prazer, Nidragnnar. Vou lembrar."
    assert ex.executar(Comando(M, "eu prefiro café sem açúcar")) == "Pode deixar, vou lembrar."
    assert ex.executar(Comando(M, "Eu prefiro café sem açúcar.")) == "Isso eu já sabia."
    assert ex.executar(Comando(M, "Meu nome é Nidra")) == "Prazer, Nidra. Vou lembrar."  # troca o nome
    assert ex.executar(Comando("memoria_listar")) == "Eu sei que: Eu prefiro café sem açúcar; Meu nome é Nidra."
    # Persistiu: outra "Morrigan" lê o mesmo arquivo.
    ex2 = app_mod.Executor(Config(), [], perguntar=lambda p: "", arquivo_memoria=arq)
    ex2.agenda.parar()
    assert ex2.memoria.nome() == "Nidra"
    assert ex.executar(Comando("memoria_esquecer", "tudo")) == "Tudo bem, não apaguei nada."
    assert ex.executar(Comando("memoria_esquecer", "café")) == "Esqueci."
    assert ex.executar(Comando("memoria_esquecer", "tudo")) == "Esqueci."
    assert ex.executar(Comando("memoria_listar")).startswith("Ainda não sei nada")
