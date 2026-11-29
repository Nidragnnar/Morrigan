from datetime import datetime

import pytest

from morrigan import app as app_mod
from morrigan.comandos import Comando, interpretar, remover_ativacao
from morrigan.config import Config
from morrigan.pc import App, achar_app

PALAVRAS = Config().palavras_ativacao + ["morrigã", "morigan"]


@pytest.mark.parametrize("frase, esperado", [
    ("Abre o Chrome", Comando("abrir", "chrome")),
    ("abrir o bloco de notas", Comando("abrir", "bloco de notas")),
    ("inicia o Steam pra mim", Comando("abrir", "steam")),
    ("Pode abrir o Discord, por favor?", Comando("abrir", "discord")),
    ("abre a pasta de downloads", Comando("pasta", "Downloads")),
    ("abre documentos", Comando("pasta", "Documents")),
    ("fecha o Chrome", Comando("fechar", "chrome")),
    ("fechar a calculadora", Comando("fechar", "calculadora")),
    ("aumenta o volume", Comando("volume_subir", valor=10)),
    ("aumenta o volume em 20", Comando("volume_subir", valor=20)),
    ("abaixa o volume", Comando("volume_descer", valor=10)),
    ("diminui o volume em cinco", Comando("volume_descer", valor=5)),
    ("volume em 30%", Comando("volume_definir", valor=30)),
    ("coloca o volume em cinquenta", Comando("volume_definir", valor=50)),
    ("tira o som", Comando("mudo")),
    ("mutar", Comando("mudo")),
    ("volta o som", Comando("som")),
    ("pausa a música", Comando("midia_pausar")),
    ("continua", Comando("midia_pausar")),
    ("próxima música", Comando("midia_proxima")),
    ("pula essa", Comando("midia_proxima")),
    ("música anterior", Comando("midia_anterior")),
    ("Que horas são?", Comando("hora")),
    ("que dia é hoje", Comando("data")),
    ("pesquisa receita de bolo de cenoura", Comando("pesquisar", "receita de bolo de cenoura")),
    ("procura no google preço da RX 7600", Comando("pesquisar", "preco da rx 7600")),
    ("toca lofi no YouTube", Comando("youtube", "lofi")),
    ("pesquisa trailer do Hollow Knight no youtube", Comando("youtube", "trailer do hollow knight")),
    ("Presquisa no YouTube.", Comando("youtube", "")),
    ("pesquisa no youtube por receita de pão", Comando("youtube", "receita de pao")),
    ("pesquisar", Comando("pesquisar")),
    ("abre o YouTube", Comando("abrir", "youtube")),
    ("bloqueia o computador", Comando("bloquear")),
    ("desliga o PC", Comando("desligar")),
    ("reinicia o computador", Comando("reiniciar")),
    ("cancelar desligamento", Comando("cancelar_desligar")),
    ("minimiza tudo", Comando("area_de_trabalho")),
    ("tchau Morrigan", Comando("encerrar")),
])
def test_interpretar(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase", [
    "qual a capital da França",
    "me conta uma piada",
    "como você está",
    "",
])
def test_vai_para_o_cerebro(frase):
    assert interpretar(frase) is None


@pytest.mark.parametrize("frase, chamou, resto", [
    ("Morrigan, abre o Chrome.", True, "abre o chrome"),
    ("Oi Morrigan", True, ""),
    ("Ei, Morigan, que horas são?", True, "que horas sao"),
    ("Morrigã aumenta o volume", True, "aumenta o volume"),
    ("Morridão. Toca lofi no YouTube.", True, "toca lofi no youtube"),
    ("Mortadela é bom", False, "mortadela e bom"),
    ("Morango com chocolate", False, "morango com chocolate"),
    ("Moedas de ouro", False, "moedas de ouro"),
    ("eu estava falando com o Morgan ontem", False, "eu estava falando com o morgan ontem"),
    ("abre o chrome", False, "abre o chrome"),
])
def test_ativacao(frase, chamou, resto):
    assert remover_ativacao(frase, PALAVRAS) == (chamou, resto)


APPS = [App("Google Chrome", "Chrome"), App("Visual Studio Code", "Microsoft.VisualStudioCode"),
        App("Bloco de Notas", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"),
        App("Steam", "C:\\Program Files (x86)\\Steam\\steam.exe"), App("Steam VR", "x"),
        App("Discord", "com.squirrel.Discord.Discord"), App("Calculadora", "calc")]


@pytest.mark.parametrize("falado, nome", [
    ("chrome", "Google Chrome"),
    ("google chrome", "Google Chrome"),
    ("vs code", "Visual Studio Code"),
    ("visual studio", "Visual Studio Code"),
    ("bloco de notas", "Bloco de Notas"),
    ("steam", "Steam"),
    ("discorde", "Discord"),
    ("calculadora", "Calculadora"),
])
def test_achar_app(falado, nome):
    apelidos = {"chrome": "Google Chrome", "vs code": "Visual Studio Code"}
    assert achar_app(falado, APPS, apelidos).nome == nome


def test_achar_app_inexistente():
    assert achar_app("photoshop", APPS, {}) is None


@pytest.mark.parametrize("h, m, texto", [
    (0, 0, "É meia-noite em ponto."),
    (1, 1, "É uma hora e 1 minuto."),
    (12, 30, "É meio-dia e 30 minutos."),
    (13, 5, "São 13 horas e 5 minutos."),
    (21, 0, "São 21 horas em ponto."),
])
def test_hora_falada(h, m, texto):
    assert app_mod.hora_falada(datetime(2026, 11, 29, h, m)) == texto


@pytest.mark.parametrize("frase, termo", [
    ("bota uma música animada no youtube", "musica animada"),
    ("coloca o trailer novo no YouTube", "trailer novo"),
    ("acha receitas fáceis", "receitas faceis"),
])
def test_termo_da_frase(frase, termo):
    assert app_mod.termo_da_frase(frase) == termo


def test_data_falada():
    assert app_mod.data_falada(datetime(2026, 11, 29)) == "Hoje é domingo, 29 de novembro."


def test_pesquisa_sem_termo_pergunta(monkeypatch):
    buscas, perguntas = [], []
    monkeypatch.setattr(app_mod.pc, "youtube", buscas.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: perguntas.append(p) or "lofi")
    assert ex.executar(Comando("youtube", "")) == "Procurando lofi no YouTube."
    assert perguntas == ["O que você quer procurar no YouTube?"] and buscas == ["lofi"]
    calado = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    assert calado.executar(Comando("youtube", "youtube")) == ""


def test_abrir_site_quando_nao_e_programa(monkeypatch):
    abertos = []
    monkeypatch.setattr(app_mod.pc, "abrir_site", abertos.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    assert ex.executar(Comando("abrir", "youtube")) == "Abrindo youtube."
    assert abertos == ["https://www.youtube.com"]


def test_desligar_pede_confirmacao(monkeypatch):
    chamadas = []
    monkeypatch.setattr(app_mod.pc, "desligar", lambda **kw: chamadas.append(kw))
    nao = app_mod.Executor(Config(), [], perguntar=lambda p: "não")
    assert nao.executar(Comando("desligar")) == "Tudo bem, cancelei."
    assert chamadas == []
    sim = app_mod.Executor(Config(), [], perguntar=lambda p: "Sim, pode.")
    assert "um minuto" in sim.executar(Comando("desligar"))
    assert chamadas == [{"reiniciar": False, "segundos": 60}]
