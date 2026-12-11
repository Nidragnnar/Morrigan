"""E2: memória v3 — origem, temporárias, entidades, "de onde você tirou isso?" e contradição."""

import json
import time
from datetime import datetime

import pytest

from morrigan import app as app_mod
from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.memoria import LIMITE, Memoria, entidades_de, validade_de
from morrigan.roteador import interpretar


class Relogio:
    def __init__(self, agora=datetime(2026, 12, 10, 15, 0)):  # quinta-feira
        self.agora = agora

    def __call__(self):
        return self.agora


def _mem(tmp_path, relogio=None):
    return Memoria(tmp_path / "memoria.json", relogio or Relogio())


# ----- (a) migração v2 -> v3, com cópia -----

V2 = {"versao": 2, "fatos": [
    {"texto": "Eu gosto de café", "assunto": "preferencias", "quando": "2026-12-01T10:00:00"},
    {"texto": "Meu projeto Kingdom of Ashes é um jogo de terror", "assunto": "projetos", "quando": "2026-12-02T10:00:00"}],
    "recusados": ["eu odeio segunda"], "sugestoes_pausadas_ate": "", "sugestoes": {"dia": "", "n": 0}}


def test_migracao_faz_copia_e_grava_v3(tmp_path):
    arq = tmp_path / "memoria.json"
    bruto = json.dumps(V2, ensure_ascii=False)
    arq.write_text(bruto, encoding="utf-8")
    m = Memoria(arq, Relogio())
    copia = tmp_path / "memoria.json.v2.bak"
    assert copia.read_text(encoding="utf-8") == bruto  # byte a byte: a volta é só renomear
    dados = json.loads(arq.read_text(encoding="utf-8"))
    assert dados["versao"] == 3
    f = dados["fatos"][1]
    assert f["texto"] == V2["fatos"][1]["texto"] and f["assunto"] == "projetos" and f["quando"] == "2026-12-02T10:00:00"
    assert f["origem"]["via"] == "antes" and f["tipo"] == "duradoura" and f["entidades"] == ["Kingdom of Ashes"]
    assert dados["recusados"] == ["eu odeio segunda"]
    assert m.textos() == ["Eu gosto de café", "Meu projeto Kingdom of Ashes é um jogo de terror"]


def test_migracao_nao_sobrescreve_copia_antiga(tmp_path):
    arq = tmp_path / "memoria.json"
    (tmp_path / "memoria.json.v2.bak").write_text("cópia de antes", encoding="utf-8")
    arq.write_text(json.dumps(V2), encoding="utf-8")
    Memoria(arq, Relogio())
    assert (tmp_path / "memoria.json.v2.bak").read_text(encoding="utf-8") == "cópia de antes"


def test_v3_aberta_de_novo_nao_copia(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Eu gosto de chá")
    Memoria(tmp_path / "memoria.json", Relogio())
    assert not (tmp_path / "memoria.json.v2.bak").exists()


def test_v3_lida_como_v2_continua_valida(tmp_path):
    """Reversível: o leitor da v2 (texto, assunto, quando) entende o arquivo v3."""
    m = _mem(tmp_path)
    m.adicionar("Eu gosto de chá", origem={"via": "voz", "frase": "lembra que eu gosto de chá"})
    dados = json.loads((tmp_path / "memoria.json").read_text(encoding="utf-8"))
    f = dados["fatos"][0]
    assert {"texto", "assunto", "quando"} <= set(f) and isinstance(dados["recusados"], list)


# ----- origem -----

def test_origem_guardada(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Eu gosto de chá", origem={"via": "voz", "frase": "lembra que eu gosto de chá"})
    f = m.listar()[0]
    assert f["origem"] == {"via": "voz", "frase": "lembra que eu gosto de chá", "quando": "2026-12-10T15:00:00"}


def test_substituir_registra_correcao(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Eu gosto de chá")
    m.substituir("Eu gosto de chá", "Eu gosto de café", via="painel")
    assert m.listar()[0]["origem"]["via"] == "painel"


# ----- temporárias -----

@pytest.mark.parametrize("texto, validade", [
    ("Esta semana estou de férias", "2026-12-13"),
    ("Essa semana estou sem carro", "2026-12-13"),
    ("Hoje estou de folga", "2026-12-10"),
    ("Amanhã tenho prova de cálculo", "2026-12-11"),
    ("Até sexta estou viajando", "2026-12-11"),
    ("Até segunda estou em Toledo", "2026-12-14"),
    ("Este mês estou trabalhando de casa", "2026-12-31"),
    ("Nos próximos 3 dias estou de plantão", "2026-12-13"),
    ("Eu gosto de café", ""),
    ("Meu aniversário é em março", ""),
    ("Eu jogo toda sexta", ""),
])
def test_validade(texto, validade):
    assert validade_de(texto, datetime(2026, 12, 10, 15, 0).date()) == validade


def test_temporaria_vence_sozinha(tmp_path):
    r = Relogio()
    m = _mem(tmp_path, r)
    m.adicionar("Esta semana estou de férias")
    m.adicionar("Eu gosto de café")
    assert m.listar()[0]["tipo"] == "temporaria" and m.listar()[0]["validade"] == "2026-12-13"
    assert any("férias" in t for t in m.relevantes("vou viajar?"))
    r.agora = datetime(2026, 12, 14, 9, 0)
    assert not any("férias" in t for t in m.relevantes("vou viajar?"))
    assert m.textos() == ["Eu gosto de café"]
    assert Memoria(tmp_path / "memoria.json", r).textos() == ["Eu gosto de café"]


def test_temporaria_vai_ao_cerebro_com_a_validade(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Esta semana estou de férias")
    assert "Esta semana estou de férias (vale até 13/12)" in m.relevantes("estou de férias?")


def test_temporarias_nao_contam_no_limite(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Hoje estou de folga")
    for i in range(LIMITE):
        m.adicionar(f"Eu gosto do número {i}")
    assert "Hoje estou de folga" in m.textos()
    assert sum(f["tipo"] == "duradoura" for f in m.listar()) == LIMITE


# ----- (b) entidades e projetos -----

@pytest.mark.parametrize("texto, esperado", [
    ("Meu projeto Kingdom of Ashes é um jogo de terror", ["Kingdom of Ashes"]),
    ("Estou fazendo um jogo chamado Kingdom of Ashes em Godot", ["Kingdom of Ashes"]),
    ("Meu projeto se chama Vitral", ["Vitral"]),
    ("Minha irmã Ana mora em Curitiba", ["Ana"]),
    ("Meu amigo João joga comigo", ["João"]),
    ("Eu gosto de café", []),
    ("Meu projeto é aprender piano", []),
    ("Meu amigo de infância mora longe", []),
])
def test_entidades(texto, esperado):
    assert entidades_de(texto) == esperado


def test_projeto_traz_todas_as_lembrancas_dele(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Meu projeto Kingdom of Ashes é um jogo de terror")
    m.adicionar("Kingdom of Ashes usa Godot 4")
    m.adicionar("O vilão de Kingdom of Ashes se chama Morvain")
    for i in range(20):
        m.adicionar(f"Eu gosto da cor {i}")
    assert m.listar()[1]["entidades"] == ["Kingdom of Ashes"]  # herdou a entidade conhecida
    r = m.relevantes("me dá uma ideia de fase para o kingdom of ashes")
    assert {"Meu projeto Kingdom of Ashes é um jogo de terror", "Kingdom of Ashes usa Godot 4",
            "O vilão de Kingdom of Ashes se chama Morvain"} <= set(r)


def test_buscar_por_entidade(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Meu projeto Kingdom of Ashes é um jogo de terror")
    m.adicionar("O vilão se chama Morvain no Kingdom of Ashes")
    assert len(m.buscar("projeto Kingdom of Ashes")) == 2


# ----- (c) "de onde você tirou isso?" -----

@pytest.mark.parametrize("frase, alvo", [
    ("de onde você tirou isso?", ""),
    ("como você sabe disso?", ""),
    ("quem te disse isso?", ""),
    ("de onde você tirou que eu gosto de café?", "eu gosto de café"),
    ("como você sabe que eu moro em Toledo?", "eu moro em Toledo"),
])
def test_origem_frases(frase, alvo):
    assert interpretar(frase) == Comando("memoria_origem", alvo)


def test_como_voce_sabe_que_horas_nao_e_origem():
    c = interpretar("como você sabe que horas são?")
    assert c is None or c.acao != "memoria_origem"


def _executor(tmp_path, respostas=()):
    r = iter(respostas)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: next(r, ""), arquivo_memoria=tmp_path / "memoria.json")
    ex.agenda.parar()
    ex.memoria.relogio = Relogio()
    return ex


def test_de_onde_tirou_a_ultima_resposta(tmp_path):
    ex = _executor(tmp_path)
    ex.memoria.adicionar("Eu gosto de café", origem={"via": "voz", "frase": "lembra que eu gosto de café"})
    ex.memoria.adicionar("Minha irmã se chama Ana")
    ex.memoria.anotar_uso(ex.memoria.relevantes("o que eu bebo?"), "Você gosta de café, então um café cai bem.")
    r = ex.executar(Comando("memoria_origem"))
    assert "por voz" in r and "10/12" in r and "lembra que eu gosto de café" in r and "Ana" not in r


def test_de_onde_tirou_sem_memoria(tmp_path):
    ex = _executor(tmp_path)
    ex.memoria.adicionar("Eu gosto de café")
    ex.memoria.anotar_uso(ex.memoria.relevantes("qual a capital da França?"), "A capital da França é Paris.")
    assert "não veio da minha memória" in ex.executar(Comando("memoria_origem"))


def test_de_onde_tirou_que(tmp_path):
    ex = _executor(tmp_path)
    ex.memoria.adicionar("Eu gosto de café", origem={"via": "sugestao", "frase": "adoro um café de manhã"})
    r = ex.executar(Comando("memoria_origem", "eu gosto de café"))
    assert "conversa" in r and "adoro um café de manhã" in r


def test_de_onde_tirou_lembranca_antiga(tmp_path):
    arq = tmp_path / "memoria.json"
    arq.write_text(json.dumps(V2), encoding="utf-8")
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "", arquivo_memoria=arq)
    ex.agenda.parar()
    r = ex.executar(Comando("memoria_origem", "eu gosto de café"))
    assert "01/12" in r and "antes" in r


def test_app_anota_o_uso_das_lembrancas(tmp_path):
    from falsos import CerebroFalso, montar_morrigan
    m = montar_morrigan(Config(), tmp_path, cerebro=CerebroFalso([(None, "Você gosta de café, então pega um.")]))
    m.executor.memoria.adicionar("Eu gosto de café", origem={"via": "voz", "frase": "lembra que eu gosto de café"})
    m.processar("o que eu bebo agora?")
    m.processar("de onde você tirou isso?")
    assert "lembra que eu gosto de café" in m.voz.falas[-1]


def test_app_guarda_a_frase_da_voz_como_origem(tmp_path):
    from falsos import montar_morrigan
    m = montar_morrigan(Config(), tmp_path)
    m.processar("lembra que eu gosto de chá verde")
    f = m.executor.memoria.listar()[0]
    assert f["origem"]["via"] == "voz" and f["origem"]["frase"] == "lembra que eu gosto de chá verde"


# ----- (d) contradição -----

@pytest.mark.parametrize("antigo, novo, contradiz", [
    ("Eu gosto de café", "Eu não gosto de café", True),
    ("Eu gosto de café", "Eu odeio café", True),
    ("Eu moro em Toledo", "Eu moro em Curitiba", True),
    ("Eu trabalho na padaria", "Eu trabalho no banco", True),
    ("Kingdom of Ashes usa Godot 4", "Kingdom of Ashes usa Unity", True),
    ("Eu gosto de café", "Eu gosto de chá", False),
    ("Eu gosto de café", "Minha irmã se chama Ana", False),
    ("Meu projeto Kingdom of Ashes é um jogo de terror", "Kingdom of Ashes usa Godot 4", False),
])
def test_contradicao(tmp_path, antigo, novo, contradiz):
    m = _mem(tmp_path)
    if "Kingdom" in novo and not antigo.startswith("Meu projeto"):
        m.adicionar("Meu projeto Kingdom of Ashes é um jogo de terror")  # o projeto já é conhecido
    m.adicionar(antigo)
    assert (m.conflito(novo) == antigo) is contradiz


def test_voz_pergunta_antes_de_trocar(tmp_path):
    ex = _executor(tmp_path, ["sim"])
    ex.memoria.adicionar("Eu moro em Toledo")
    perguntas = []
    ex.perguntar = lambda p: perguntas.append(p) or "sim"
    r = ex.executar(Comando("memorizar", "eu moro em Curitiba"))
    assert perguntas and "Toledo" in perguntas[0] and "Curitiba" in perguntas[0]
    assert ex.memoria.textos() == ["Eu moro em Curitiba"] and "troquei" in r.lower()


def test_voz_nao_guarda_as_duas(tmp_path):
    ex = _executor(tmp_path)
    ex.memoria.adicionar("Eu gosto de café")
    ex.perguntar = lambda p: "não"
    ex.executar(Comando("memorizar", "eu não gosto de café"))
    assert ex.memoria.textos() == ["Eu gosto de café"]


def test_sugestao_que_contradiz_pergunta_se_troca(tmp_path):
    from falsos import CerebroFalso, montar_morrigan
    cerebro = CerebroFalso([(None, "Que mudança!")])
    cerebro.sugestoes["me mudei para Curitiba"] = {"texto": "Eu moro em Curitiba", "assunto": "voce"}
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro, respostas_usuario=["sim"])
    m.executor.memoria.adicionar("Eu moro em Toledo")
    m._sugestao_pendente = None
    m.processar("me mudei para Curitiba")
    m._oferecer_lembranca()
    assert any("Toledo" in f and "Curitiba" in f for f in m.voz.falas)
    assert m.executor.memoria.textos() == ["Eu moro em Curitiba"]
    assert m.executor.memoria.listar()[0]["origem"]["via"] == "sugestao"


# ----- (e) tempo da busca -----

def test_busca_rapida_com_350(tmp_path):
    m = Memoria(None, Relogio())
    for i in range(LIMITE):
        m.adicionar(f"Meu projeto Projeto{i} usa a ferramenta {i} e a cor {i * 7}")
    for i in range(50):
        m.adicionar(f"Hoje estou de folga número {i}")
    m.relevantes("aquecimento")
    t0 = time.perf_counter()
    for _ in range(20):
        m.relevantes("me fala do projeto Projeto150 e da ferramenta nova")
    assert (time.perf_counter() - t0) / 20 < 0.010


# ----- achados da medição com o cérebro de verdade -----

def test_meu_jogo_sem_o_nome_traz_o_projeto(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Meu projeto Kingdom of Ashes é um jogo de terror")
    m.adicionar("Kingdom of Ashes usa Godot 4")
    for i in range(20):
        m.adicionar(f"Eu gosto da cor {i}")
    assert "Kingdom of Ashes usa Godot 4" in m.relevantes("qual engine eu uso no meu jogo?")
    assert "Kingdom of Ashes usa Godot 4" in m.relevantes("como vai meu projeto?")


def test_nome_proprio_na_resposta_conta_como_uso(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("O vilão de Kingdom of Ashes se chama Morvain")
    m.anotar_uso(m.relevantes("ideia de fase"), "Um templo subterrâneo, com Morvain esperando por você.")
    assert [f["texto"] for f in m.usadas_na_resposta()] == ["O vilão de Kingdom of Ashes se chama Morvain"]


def test_cerebro_sabe_sugerir_o_fato_novo_quando_muda():
    from morrigan.cerebro import LEMBRAR
    assert "mudou" in LEMBRAR


@pytest.mark.parametrize("antigo, novo", [
    ("Eu moro em Toledo", "Me mudei pra Curitiba semana passada"),
    ("Eu gosto de café sem açúcar", "Comecei a odiar café sem açúcar"),
])
def test_contradicao_dita_de_outro_jeito(tmp_path, antigo, novo):
    m = _mem(tmp_path)
    m.adicionar(antigo)
    assert m.conflito(novo) == antigo


@pytest.mark.parametrize("sugestao", ["Esta semana estou de férias (vale até 13/12)", "O vilão do meu jogo se chama Morvain",
                                      "Kingdom of Ashes usa Godot 4."])
def test_ja_sabe(tmp_path, sugestao):
    m = _mem(tmp_path)
    for t in ["Esta semana estou de férias", "O vilão de Kingdom of Ashes se chama Morvain", "Kingdom of Ashes usa Godot 4"]:
        m.adicionar(t)
    assert m.ja_sabe(sugestao)


@pytest.mark.parametrize("sugestao", ["Eu gosto de chá", "Minha irmã Ana faz aniversário em março", "O vilão usa uma espada"])
def test_nao_sabe(tmp_path, sugestao):
    m = _mem(tmp_path)
    for t in ["Eu gosto de café", "Minha irmã Ana mora em Curitiba", "O vilão de Kingdom of Ashes se chama Morvain"]:
        m.adicionar(t)
    assert not m.ja_sabe(sugestao)


def test_nome_que_voce_disse_nao_conta_como_memoria(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Minha irmã Ana mora em Curitiba")
    m.anotar_uso(m.relevantes("me mudei pra Curitiba"), "Curitiba é um lugar bonito.", "me mudei pra Curitiba")
    assert m.usadas_na_resposta() == []


def test_app_nao_oferece_o_que_ja_sabe(tmp_path):
    from falsos import CerebroFalso, montar_morrigan
    cerebro = CerebroFalso([(None, "Aproveite.")])
    cerebro.sugestoes["o que faço essa semana?"] = {"texto": "Esta semana estou de férias (vale até 13/12)",
                                                     "assunto": "rotina"}
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro, respostas_usuario=["sim"])
    m.executor.memoria.adicionar("Esta semana estou de férias")
    m.processar("o que faço essa semana?")
    m._oferecer_lembranca()
    assert not any("guarde" in f for f in m.voz.falas) and len(m.executor.memoria.textos()) == 1


@pytest.mark.parametrize("sugestao", [None, {"texto": "Eu gosto de café sem açúcar", "assunto": "preferencias"}])
def test_frase_que_contradiz_vira_pergunta_mesmo_sem_o_cerebro(tmp_path, sugestao):
    from falsos import CerebroFalso, montar_morrigan
    cerebro = CerebroFalso([(None, "Entendo.")])
    if sugestao:
        cerebro.sugestoes["comecei a odiar café sem açúcar"] = sugestao  # o modelo sugeriu a antiga de volta
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro, respostas_usuario=["sim"])
    m.executor.memoria.adicionar("Eu gosto de café sem açúcar")
    m.processar("comecei a odiar café sem açúcar")
    m._oferecer_lembranca()
    assert any("Troco" in f for f in m.voz.falas)
    assert m.executor.memoria.textos() == ["Comecei a odiar café sem açúcar"]


def test_pergunta_nao_vira_sugestao(tmp_path):
    from falsos import CerebroFalso, montar_morrigan
    m = montar_morrigan(Config(), tmp_path, cerebro=CerebroFalso([(None, "Mora sim.")]), respostas_usuario=["sim"])
    m.executor.memoria.adicionar("Eu moro em Toledo")
    m.processar("eu moro em Curitiba?")
    m._oferecer_lembranca()
    assert m.executor.memoria.textos() == ["Eu moro em Toledo"]
