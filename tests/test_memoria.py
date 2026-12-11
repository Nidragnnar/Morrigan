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
    assert salvo["versao"] == 3 and len(salvo["fatos"]) == 3  # E2: convertido para a v3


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


# ----- frases novas de memória (E3) -----

@pytest.mark.parametrize("frase, esperado", [
    ("corrige: eu prefiro chá", Comando("memoria_corrigir", "eu prefiro chá")),
    ("corrija que minha mãe se chama Ana Maria", Comando("memoria_corrigir", "minha mãe se chama Ana Maria")),
    ("atualiza que eu acordo às 8", Comando("memoria_corrigir", "eu acordo às 8")),
    ("atualiza a página", Comando("tecla", "f5")),
    ("o que você sabe sobre meu projeto?", Comando("memoria_listar", "projetos")),
    ("o que você sabe sobre as minhas preferências?", Comando("memoria_listar", "preferencias")),
    ("o que você sabe sobre minha rotina", Comando("memoria_listar", "rotina")),
    ("o que você sabe sobre o meu gato?", Comando("memoria_listar", "busca:gato")),
    ("o que você sabe sobre mim?", Comando("memoria_listar")),
    ("o que você sabe sobre buracos negros?", None),
    ("esquece isso", Comando("memoria_esquecer", "ultima")),
    ("esquece o que eu acabei de falar", Comando("memoria_esquecer", "ultima")),
    ("esquece que eu gosto de café", Comando("memoria_esquecer", "eu gosto de café")),
    ("não guarda nada por hoje", Comando("memoria_pausar", valor=1)),
    ("para de sugerir", Comando("memoria_pausar", valor=1)),
    ("pode voltar a sugerir", Comando("memoria_pausar", valor=0)),
    ("na verdade eu queria saber outra coisa", None),
])
def test_frases_novas_de_memoria(frase, esperado):
    assert interpretar(frase) == esperado


def _ex(tmp_path, respostas=()):
    r = list(respostas)
    perguntas = []
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: perguntas.append(p) or (r.pop(0) if r else ""),
                          arquivo_memoria=tmp_path / "memoria.json")
    ex.agenda.parar()
    return ex, perguntas


def test_corrigir_troca_com_confirmacao(tmp_path):
    ex, perguntas = _ex(tmp_path, ["sim"])
    ex.memoria.adicionar("Eu gosto de café")
    assert ex.executar(Comando("memoria_corrigir", "eu prefiro chá")) == "Corrigido."
    assert perguntas == ["Troco 'Eu gosto de café' por 'Eu prefiro chá'?"] and ex.memoria.textos() == ["Eu prefiro chá"]


def test_corrigir_recusado_mantem(tmp_path):
    ex, _ = _ex(tmp_path, ["não"])
    ex.memoria.adicionar("Eu gosto de café")
    assert ex.executar(Comando("memoria_corrigir", "eu prefiro chá")) == "Tudo bem, deixei como estava."
    assert ex.memoria.textos() == ["Eu gosto de café"]


def test_corrigir_sem_parecido_guarda_novo_com_sim(tmp_path):
    ex, perguntas = _ex(tmp_path, ["sim"])
    assert ex.executar(Comando("memoria_corrigir", "eu tenho um gato")) == "Guardei como novo."
    assert perguntas == ["Não achei nada parecido. Guardo que você tem um gato?"]
    assert ex.memoria.textos() == ["Eu tenho um gato"]


def test_listar_por_assunto_e_busca(tmp_path):
    ex, _ = _ex(tmp_path)
    for f in ("Estou fazendo um jogo em Godot", "Eu tenho um gato chamado Pixel", "Eu gosto de café"):
        ex.memoria.adicionar(f)
    assert ex.executar(Comando("memoria_listar", "projetos")) == "Sobre seus projetos: Estou fazendo um jogo em Godot."
    assert ex.executar(Comando("memoria_listar", "busca:gato")) == "Sobre isso: Eu tenho um gato chamado Pixel."
    assert ex.executar(Comando("memoria_listar", "pessoas")) == "Não sei nada sobre isso ainda."


def test_resumo_quando_sabe_muito(tmp_path):
    ex, _ = _ex(tmp_path)
    for f in ["Meu nome é Nidra"] + [f"Eu gosto de comida {i}" for i in range(9)]:
        ex.memoria.adicionar(f)
    assert ex.executar(Comando("memoria_listar")) == \
        "Sei 10 coisas: 1 sobre você, 9 preferências. Quer ouvir algum assunto?"


def test_esquece_isso(tmp_path):
    ex, _ = _ex(tmp_path)
    limpou = []

    class Nucleo:
        class cerebro:
            limpar_conversa = staticmethod(lambda: limpou.append(1))
    ex.nucleo = Nucleo()
    assert ex.executar(Comando("memoria_esquecer", "ultima")) == \
        "Não guardei nada agora há pouco, mas apaguei a nossa conversa recente."
    ex.memoria.adicionar("Eu tenho um gato")
    assert ex.executar(Comando("memoria_esquecer", "ultima")) == "Esqueci: Eu tenho um gato."
    assert limpou == [1, 1] and ex.memoria.textos() == []


def test_pausar_sugestoes(tmp_path):
    ex, _ = _ex(tmp_path)
    assert ex.executar(Comando("memoria_pausar", valor=1)) == "Certo, sem sugestões até amanhã."
    assert ex.memoria.pausada()
    assert ex.executar(Comando("memoria_pausar", valor=0)) == "Certo, volto a sugerir."
    assert not ex.memoria.pausada()


def test_memoria_cheia_avisa(tmp_path, monkeypatch):
    monkeypatch.setattr("morrigan.memoria.LIMITE", 2)
    ex, _ = _ex(tmp_path)
    ex.executar(Comando(M, "Eu gosto de café"))
    ex.executar(Comando(M, "Eu gosto de chá"))
    assert ex.executar(Comando(M, "Eu gosto de bolo")) == \
        "Pode deixar, vou lembrar. Minha memória encheu; esqueci a mais antiga: Eu gosto de café."


# ----- correções da revisão (E3) -----

@pytest.mark.parametrize("frase, esperado", [
    ("atualiza que horas são", Comando("hora")),
    ("corrige o texto", None),
    ("corrige a ortografia", None),
    ("corrige: eu prefiro chá", Comando("memoria_corrigir", "eu prefiro chá")),
    ("corrija que minha mãe se chama Ana Maria", Comando("memoria_corrigir", "minha mãe se chama Ana Maria")),
])
def test_corrigir_so_com_fato_pessoal(frase, esperado):
    assert interpretar(frase) == esperado


def test_corrigir_sem_parecido_pergunta_antes(tmp_path):
    ex, perguntas = _ex(tmp_path, ["não"])
    assert ex.executar(Comando("memoria_corrigir", "eu tenho um gato")) == "Tudo bem, deixei como estava."
    assert perguntas == ["Não achei nada parecido. Guardo que você tem um gato?"] and ex.memoria.textos() == []


def test_segunda_corrupcao_nao_derruba(tmp_path):
    arq = tmp_path / "memoria.json"
    (tmp_path / "memoria.json.ruim").write_text("velho", encoding="utf-8")
    arq.write_text("{quebrado", encoding="utf-8")
    assert Memoria(arq).textos() == []


def test_campos_estranhos_nao_quebram(tmp_path):
    arq = tmp_path / "memoria.json"
    arq.write_text(json.dumps({"versao": 2, "fatos": [{"texto": "Eu gosto de café", "quando": None}],
                               "sugestoes": {"dia": "x", "n": "x"}, "sugestoes_pausadas_ate": "ontem"}),
                   encoding="utf-8")
    m = Memoria(arq)
    assert m.textos() == ["Eu gosto de café"]
    assert m.esquecer_ultima() is None and not m.pausada() and m.pode_sugerir_hoje()
