"""E2: achados da revisão independente (cada um falhou antes da correção)."""

import json
from datetime import datetime

import pytest

from morrigan import app as app_mod
from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.memoria import Memoria, entidades_de, validade_de


class Relogio:
    def __init__(self, agora=datetime(2026, 12, 10, 15, 0)):
        self.agora = agora

    def __call__(self):
        return self.agora


def _mem(tmp_path, relogio=None):
    return Memoria(tmp_path / "memoria.json", relogio or Relogio())


# C1: número, letra solta e palavra comum não são entidade
@pytest.mark.parametrize("texto", ["Eu jogo 2 vezes por semana", "Eu jogo O dia todo", "Meu canal 100% sobre terror",
                                   "Minha mãe Faz bolo aos domingos", "Meu chefe Ele é chato", "Meu time subiu pra série A"])
def test_nao_e_entidade(texto):
    assert entidades_de(texto) == []


def test_entidade_ruim_nao_contamina_a_memoria(tmp_path):
    m = _mem(tmp_path)
    for t in ["Meu time é o Flamengo", "Eu vou ao cinema com o meu irmão", "Eu acordo às 7", "Eu jogo O dia todo"]:
        m.adicionar(t)
    assert all(f["entidades"] == [] for f in m.listar())


# I1: só contradição de verdade; e a pergunta deixa guardar as duas
@pytest.mark.parametrize("antigo, novo", [
    ("Eu moro em Toledo", "Eu vivo cansado"), ("Eu moro em Toledo", "Eu vivo esquecendo as coisas"),
    ("Eu moro em Toledo", "Eu mudei de emprego"), ("Eu moro em Toledo", "Eu moro com minha namorada"),
    ("Eu nasci em 1990", "Eu nasci em Recife"), ("Eu trabalho como programador", "Eu trabalho na Petrobras"),
    ("Eu estudo na USP", "Eu estudo no período da noite"),
    ("Minha irmã Ana tem 2 filhos", "Minha irmã Ana tem um gato"),
])
def test_nao_contradiz(tmp_path, antigo, novo):
    m = _mem(tmp_path)
    m.adicionar(antigo)
    assert m.conflito(novo) is None


@pytest.mark.parametrize("antigo, novo", [("Eu moro em Toledo", "Agora eu moro em Lima"),
                                          ("Eu nasci em Toledo", "Eu nasci em Recife"),
                                          ("Eu trabalho na padaria", "Eu trabalho no banco")])
def test_contradiz(tmp_path, antigo, novo):
    m = _mem(tmp_path)
    m.adicionar(antigo)
    assert m.conflito(novo) == antigo


def _executor(tmp_path, resposta):
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: resposta, arquivo_memoria=tmp_path / "memoria.json")
    ex.agenda.parar()
    return ex


def test_voz_pode_guardar_as_duas(tmp_path):
    ex = _executor(tmp_path, "guarda as duas")
    ex.memoria.adicionar("Meu projeto Kingdom of Ashes usa Godot")
    perguntas = []
    ex.perguntar = lambda p: perguntas.append(p) or "guarda as duas"
    ex.executar(Comando("memorizar", "Kingdom of Ashes usa pixel art"))
    assert "as duas" in perguntas[0]
    assert ex.memoria.textos() == ["Meu projeto Kingdom of Ashes usa Godot", "Kingdom of Ashes usa pixel art"]


@pytest.mark.parametrize("resposta, esperado", [("troca", ["Eu moro em Curitiba"]), ("sim", ["Eu moro em Curitiba"]),
                                                ("as duas", ["Eu moro em Toledo", "Eu moro em Curitiba"]),
                                                ("não", ["Eu moro em Toledo"])])
def test_voz_respostas_da_troca(tmp_path, resposta, esperado):
    ex = _executor(tmp_path, resposta)
    ex.memoria.adicionar("Eu moro em Toledo")
    ex.executar(Comando("memorizar", "eu moro em Curitiba"))
    assert ex.memoria.textos() == esperado


def test_sugestao_pode_guardar_as_duas(tmp_path):
    from falsos import CerebroFalso, montar_morrigan
    cerebro = CerebroFalso([(None, "Legal.")])
    cerebro.sugestoes["meu jogo usa pixel art"] = {"texto": "Kingdom of Ashes usa pixel art", "assunto": "projetos"}
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro, respostas_usuario=["guarda as duas"])
    m.executor.memoria.adicionar("Meu projeto Kingdom of Ashes usa Godot")
    m.processar("meu jogo usa pixel art")
    m._oferecer_lembranca()
    assert len(m.executor.memoria.textos()) == 2


# I2: frase sua que é pergunta (sem "?") não vira lembrança
@pytest.mark.parametrize("frase", ["eu moro longe do centro, qual o melhor ônibus",
                                   "Eu tenho 30 anos e me sinto velho, normal isso",
                                   "Moro em Toledo ou em Cascavel, qual é mais frio", "como eu me mudo pra Lima"])
def test_frase_que_nao_e_fato_nao_vira_sugestao(tmp_path, frase):
    from falsos import CerebroFalso, montar_morrigan
    m = montar_morrigan(Config(), tmp_path, cerebro=CerebroFalso([(None, "Hum.")]), respostas_usuario=["sim"])
    m.executor.memoria.adicionar("Eu moro em Toledo")
    m.executor.memoria.adicionar("Eu tenho 29 anos")
    m.processar(frase)
    m._oferecer_lembranca()
    assert m.executor.memoria.textos() == ["Eu moro em Toledo", "Eu tenho 29 anos"]


# I3: temporária não troca duradoura; painel mantém o tipo
def test_temporaria_nao_contradiz_duradoura(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Eu trabalho na Petrobras")
    assert m.conflito("Eu trabalho de casa hoje") is None


def test_painel_mantem_o_tipo(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Eu sou vegetariano")
    m.substituir("Eu sou vegetariano", "Hoje eu sou vegetariano", via="painel")
    assert m.listar()[0]["tipo"] == "duradoura"


# I4: duradouras que pareciam temporárias
@pytest.mark.parametrize("texto", ["Eu trabalho de segunda até sexta-feira", "Trabalho até sexta toda semana",
                                   "Meu filho nasceu hoje", "Desde hoje eu sou vegetariano",
                                   "A partir de hoje parei de fumar", "Nesta semana comecei um projeto chamado Morvain",
                                   "Eu estudo até a quinta série", "Hoje me mudei para Curitiba"])
def test_duradoura(texto):
    assert validade_de(texto, datetime(2026, 12, 10).date()) == ""


def test_voz_diz_ate_quando_lembra(tmp_path):
    ex = _executor(tmp_path, "")
    r = ex.executar(Comando("memorizar", "esta semana estou de férias"))
    from datetime import date, timedelta
    domingo = date.today() + timedelta(days=6 - date.today().weekday())  # vale até o fim da semana
    assert domingo.strftime("%d/%m") in r  # (antes fixava 13/12 e quebrava passada a semana do teste)


# I5: arquivo estranho ou disco travado não impedem a Morrigan de abrir
@pytest.mark.parametrize("versao", ["2", None, "x", [3]])
def test_versao_estranha(tmp_path, versao):
    arq = tmp_path / "memoria.json"
    arq.write_text(json.dumps({"versao": versao, "fatos": [{"texto": "Eu gosto de café"}]}), encoding="utf-8")
    assert Memoria(arq, Relogio()).textos() == ["Eu gosto de café"]


def test_disco_travado_na_migracao(tmp_path, monkeypatch):
    from pathlib import Path
    arq = tmp_path / "memoria.json"
    arq.write_text(json.dumps({"versao": 2, "fatos": [{"texto": "Eu gosto de café"}]}), encoding="utf-8")

    def travado(*a, **k):
        raise PermissionError("travado")
    monkeypatch.setattr(Path, "write_bytes", travado)
    monkeypatch.setattr(Path, "write_text", travado)
    assert Memoria(arq, Relogio()).textos() == ["Eu gosto de café"]


# M1: cópia gravada inteira (via .tmp)
def test_copia_sem_tmp_sobrando(tmp_path):
    arq = tmp_path / "memoria.json"
    arq.write_text(json.dumps({"versao": 2, "fatos": [{"texto": "Eu gosto de café"}]}), encoding="utf-8")
    Memoria(arq, Relogio())
    assert sorted(p.name for p in tmp_path.iterdir()) == ["memoria.json", "memoria.json.v2.bak"]


# M2: "como você sabe que eu moro em Lima" não responde com Toledo
@pytest.mark.parametrize("termo", ["eu moro em Lima", "eu gosto de café"])
def test_achar_exige_parecido(tmp_path, termo):
    m = _mem(tmp_path)
    m.adicionar("Eu moro em Toledo")
    m.adicionar("Eu gosto de chá")
    assert m.achar(termo) is None


# M3: palavra que veio da pergunta não prova uso da memória
def test_resposta_geral_nao_e_da_memoria(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Meu projeto Morvain usa Godot")
    m.anotar_uso(m.relevantes("o que é Godot"), "Godot é um motor de jogos gratuito para projetos 2D e 3D.",
                 "o que é Godot")
    assert m.usadas_na_resposta() == []


# M4: dizer de novo o que já sabe não pergunta troca
def test_ja_sabia_antes_de_contradicao(tmp_path):
    perguntas = []
    ex = _executor(tmp_path, "sim")
    ex.perguntar = lambda p: perguntas.append(p) or "sim"
    ex.memoria.adicionar("Eu moro em Toledo")
    ex.memoria.adicionar("Eu moro com minha namorada")
    assert ex.executar(Comando("memorizar", "eu moro com minha namorada")) == "Isso eu já sabia."
    assert not perguntas


# M5: "meu app" não traz o jogo
def test_meu_app_nao_traz_o_jogo(tmp_path):
    m = _mem(tmp_path)
    m.adicionar("Meu projeto Kingdom of Ashes é um jogo de terror")
    m.adicionar("Kingdom of Ashes usa Godot 4")
    m.adicionar("Eu gosto de café")
    m.adicionar("Eu acordo às 7")  # as 2 mais recentes sempre vão
    assert "Kingdom of Ashes usa Godot 4" not in m.relevantes("meu app do banco não abre")
    assert "Kingdom of Ashes usa Godot 4" in m.relevantes("como vai meu jogo?")


# M7: contagem sem as vencidas
def test_contagem_sem_vencidas(tmp_path):
    r = Relogio()
    m = _mem(tmp_path, r)
    m.adicionar("Hoje estou de folga")
    r.agora = datetime(2026, 12, 12, 9, 0)
    assert sum(m.contagem().values()) == 0
