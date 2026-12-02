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


# ----- Memória v2 (E3) -----

import json
import time
from datetime import datetime, timedelta
from pathlib import Path

from morrigan.memoria import ASSUNTOS, LIMITE, Memoria, assunto_de, sensivel

BUSCA = json.loads((Path(__file__).parent / "dados" / "memoria_busca.json").read_text(encoding="utf-8"))


class Relogio:
    def __init__(self):
        self.agora = datetime(2026, 12, 2, 15, 0)

    def __call__(self):
        return self.agora


def _memoria(tmp_path, fatos=(), relogio=None):
    m = Memoria(tmp_path / "memoria.json", relogio or Relogio())
    for f in fatos:
        m.adicionar(f)
    return m


def test_le_formato_antigo(tmp_path):
    arq = tmp_path / "memoria.json"
    arq.write_text(json.dumps([{"texto": "Eu gosto de café", "quando": "2026-11-30T10:00:00"},
                               {"texto": "Meu nome é Nidra", "quando": "2026-11-30T10:01:00"}]), encoding="utf-8")
    m = Memoria(arq)
    assert m.textos() == ["Eu gosto de café", "Meu nome é Nidra"]
    assert [f["assunto"] for f in m.fatos] == ["preferencias", "voce"]
    m.adicionar("Eu tenho um gato")
    salvo = json.loads(arq.read_text(encoding="utf-8"))
    assert salvo["versao"] == 2 and len(salvo["fatos"]) == 3


def test_arquivo_v2_sem_assunto_nao_quebra(tmp_path):
    arq = tmp_path / "memoria.json"
    arq.write_text(json.dumps({"versao": 2, "fatos": [{"texto": "Eu acordo às 7"}]}), encoding="utf-8")
    m = Memoria(arq)
    assert m.fatos[0]["assunto"] == "rotina" and m.textos() == ["Eu acordo às 7"]


@pytest.mark.parametrize("texto, assunto", [
    ("eu gosto de café", "preferencias"), ("estou fazendo um jogo em Godot", "projetos"),
    ("minha mãe se chama Ana", "pessoas"), ("eu acordo às 7", "rotina"),
    ("meu nome é Nidra", "voce"), ("eu tenho um gato", "voce"),
])
def test_assunto_por_palavras(texto, assunto):
    assert assunto_de(texto) == assunto and assunto in ASSUNTOS


def test_limite_remove_o_mais_antigo_menos_o_nome(tmp_path):
    m = Memoria(None, Relogio())  # sem arquivo: 300 gravações deixariam o teste lento
    for f in ["Meu nome é Nidra"] + [f"Fato número {i}" for i in range(LIMITE - 1)]:
        m.adicionar(f)
    assert m.removido_por_limite is None
    m.adicionar("Fato novo")
    assert len(m.fatos) == LIMITE and m.removido_por_limite == "Fato número 0"
    assert m.nome() == "Nidra"


def test_relevantes_traz_o_certo(tmp_path):
    m = _memoria(tmp_path, BUSCA["fatos"])
    acertos = sum(BUSCA["fatos"][i] in m.relevantes(p) for p, i in BUSCA["perguntas"])
    assert acertos >= 18, acertos


def test_relevantes_sempre_tem_nome_e_e_curto(tmp_path):
    m = _memoria(tmp_path, BUSCA["fatos"])
    r = m.relevantes("me conta uma piada")
    assert "Meu nome é Nidra" in r and len(r) <= 11


def test_relevantes_rapido(tmp_path):
    m = Memoria(None, Relogio())
    for f in [f"{f} variação {i}" for i in range(10) for f in BUSCA["fatos"]]:
        m.adicionar(f)
    t0 = time.perf_counter()
    for p, _ in BUSCA["perguntas"] * 5:
        m.relevantes(p)
    assert (time.perf_counter() - t0) / 100 < 0.005


def test_candidata_por_palavra_e_por_assunto(tmp_path):
    m = _memoria(tmp_path, ["Eu gosto de café", "Minha mãe se chama Ana", "Eu acordo às 7"])
    assert m.candidata("eu prefiro chá") == "Eu gosto de café"          # mesmo assunto, sem palavra
    assert m.candidata("minha mãe se chama Ana Maria") == "Minha mãe se chama Ana"  # palavras
    assert Memoria(None).candidata("algo") is None


def test_substituir_mantem_assunto(tmp_path):
    m = _memoria(tmp_path, ["Eu gosto de café"])
    m.substituir("Eu gosto de café", "Eu prefiro chá")
    assert m.textos() == ["Eu prefiro chá"] and m.fatos[0]["assunto"] == "preferencias"


def test_esquecer_ultima_so_recente(tmp_path):
    r = Relogio()
    m = _memoria(tmp_path, ["Eu gosto de café"], r)
    r.agora += timedelta(minutes=11)
    assert m.esquecer_ultima() is None and m.textos() == ["Eu gosto de café"]
    m.adicionar("Eu tenho um gato")
    assert m.esquecer_ultima() == "Eu tenho um gato" and m.textos() == ["Eu gosto de café"]


def test_quase_igual(tmp_path):
    m = _memoria(tmp_path, ["Eu gosto de café sem açúcar"])
    assert m.quase_igual("eu gosto de cafe sem acucar.") and not m.quase_igual("eu gosto de chá")


def test_recusados_e_pausa(tmp_path):
    r = Relogio()
    m = _memoria(tmp_path, relogio=r)
    m.recusar("Eu estou fazendo um jogo")
    assert m.recusado("eu estou fazendo um jogo") and not m.recusado("eu tenho um gato")
    m.pausar(1)
    assert m.pausada()
    r.agora += timedelta(days=1)
    assert not m.pausada()
    m.pausar(1)
    m.pausar(0)
    assert not m.pausada()
    assert Memoria(tmp_path / "memoria.json", r).recusado("eu estou fazendo um jogo")  # gravado


def test_tres_sugestoes_por_dia(tmp_path):
    r = Relogio()
    m = _memoria(tmp_path, relogio=r)
    for _ in range(3):
        assert m.pode_sugerir_hoje()
        m.contar_sugestao()
    assert not m.pode_sugerir_hoje()
    r.agora += timedelta(days=1)
    assert m.pode_sugerir_hoje()


@pytest.mark.parametrize("texto, esperado", [
    ("minha senha do banco é 1234", True), ("meu cpf é 123", True), ("eu tomo remédio para pressão", True),
    ("eu gosto de café", False), ("estou fazendo um jogo", False),
])
def test_sensivel(texto, esperado):
    assert sensivel(texto) is esperado
