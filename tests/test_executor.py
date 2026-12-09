import pytest

from morrigan import app as app_mod
from morrigan.comandos import Comando
from morrigan.roteador import interpretar
from morrigan.config import Config
from morrigan.pc import App, achar_app


def test_frase_tocando():
    from morrigan.musica import Tocando, frase_tocando
    assert frase_tocando(None) == "Não tem nada tocando agora."
    assert frase_tocando(Tocando("Numb", "Linkin Park", "Spotify", True)) == \
        "Está tocando Numb, de Linkin Park no Spotify."
    assert frase_tocando(Tocando("Numb", "", "", False)) == "Está pausado: Numb."


def test_resumo_do_dia(tmp_path):
    from datetime import datetime as dt
    relogio = lambda: dt(2026, 11, 30, 8, 5)  # noqa: E731  segunda-feira
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "", arquivo_agenda=tmp_path / "l.json",
                          arquivo_memoria=tmp_path / "m.json", relogio=relogio)
    ex.agenda.parar()
    ex.memoria.adicionar("Meu nome é Nidra")
    ex.agenda.adicionar(dt(2026, 11, 30, 22, 0), "tomar o remédio", "diario")
    ex.agenda.adicionar(dt(2026, 11, 30, 9, 30), "reunião")
    ex.agenda.adicionar(dt(2026, 12, 1, 9, 0), "amanhã não entra")
    assert ex.executar(Comando("resumo")) == (
        "Bom dia, Nidra. São 8 horas e 5 minutos. Hoje é segunda-feira, 30 de novembro. "
        "Hoje ainda tem 2 lembretes: reunião às 9 horas e 30; tomar o remédio às 22 horas.")


def test_rotina_e_comando_personalizado(tmp_path, monkeypatch):
    feitos = []
    monkeypatch.setattr(app_mod.pc, "abrir_app", lambda app: feitos.append(("abrir", app.nome)))
    monkeypatch.setattr(app_mod.pc, "volume_definir", lambda v: feitos.append(("volume", v)) or v)
    monkeypatch.setattr(app_mod.pc, "abrir_site", lambda u: feitos.append(("site", u)))
    monkeypatch.setattr(app_mod.time, "sleep", lambda s: None)
    cfg = Config()
    cfg.rotinas = {"modo trabalho": ["abre o Chrome", "volume em 30", "faz um bolo", "desliga o PC"]}
    cfg.comandos = {"abre o email": "https://mail.google.com", "abre minha pasta": str(tmp_path / "nao-existe")}
    ex = app_mod.Executor(cfg, APPS, perguntar=lambda p: "sim")
    ex.agenda.parar()
    monkeypatch.setattr(app_mod.pc, "desligar", lambda **k: feitos.append(("desligar", k)))
    assert ex.personalizado("Ativa o modo trabalho.") == "Fiz 3 de 4. Não entendi \"faz um bolo\". Vou desligar em um minuto. Se mudar de ideia, diga: cancelar desligamento."
    # E4: desligar numa rotina pergunta uma vez no início (aqui a resposta é "sim")
    assert feitos[:2] == [("abrir", "Google Chrome"), ("volume", 30)] and feitos[2][0] == "desligar"
    assert ex.personalizado("abre o email") == "Abrindo." and feitos[-1] == ("site", "https://mail.google.com")
    assert ex.personalizado("abre minha pasta").startswith("Não achei")
    assert ex.personalizado("abre o Chrome") is None  # não é personalizado: segue o fluxo normal


def test_selecao_ler_traduzir_resumir(monkeypatch):
    area = []
    monkeypatch.setattr(app_mod.pc, "texto_selecionado", lambda: "Hello world.")
    monkeypatch.setattr(app_mod.pc, "escrever_area", area.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    ex.agenda.parar()
    assert ex.executar(Comando("ler_selecao")) == "Hello world."
    assert ex.executar(Comando("traduzir", "")) == "Preciso do Ollama aberto para isso."
    ex.llm = lambda instrucao, texto: "Olá, mundo." if "Traduza" in instrucao else "Um resumo."
    assert ex.executar(Comando("traduzir", "")).startswith("Olá, mundo. . A tradução ficou")
    assert area == ["Olá, mundo."]
    assert ex.executar(Comando("resumir")) == "Um resumo."
    monkeypatch.setattr(app_mod.pc, "texto_selecionado", lambda: "")
    assert ex.executar(Comando("ler_selecao")).startswith("Não tem nenhum texto selecionado")


def test_versao():
    from morrigan import __version__
    assert interpretar("qual é a sua versão?") == Comando("versao")
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    ex.agenda.parar()
    assert ex.executar(Comando("versao")).startswith(f"Sou a Morrigan versão {__version__}, de ")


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


@pytest.mark.parametrize("frase, termo", [
    ("bota uma música animada no youtube", "musica animada"),
    ("coloca o trailer novo no YouTube", "trailer novo"),
    ("acha receitas fáceis", "receitas faceis"),
])
def test_termo_da_frase(frase, termo):
    assert app_mod.termo_da_frase(frase) == termo


def test_pesquisa_sem_termo_pergunta(monkeypatch):
    buscas, perguntas = [], []
    monkeypatch.setattr(app_mod.pc, "youtube", buscas.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: perguntas.append(p) or "lofi")
    assert ex.executar(Comando("youtube", "")) == "Procurando lofi no YouTube."
    assert perguntas == ["O que você quer procurar no YouTube?"] and buscas == ["lofi"]
    calado = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    assert calado.executar(Comando("youtube", "youtube")) == ""


def test_pesquisa_youtube_vai_para_o_youtube(monkeypatch):
    buscas = []
    monkeypatch.setattr(app_mod.pc, "youtube", buscas.append)
    monkeypatch.setattr(app_mod.pc, "pesquisar", lambda t: buscas.append("GOOGLE:" + t))
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "vídeo sobre Dragon Age")
    ex.executar(Comando("pesquisar", "YouTube"))
    assert buscas == ["vídeo sobre Dragon Age"]


def test_abrir_programa_novo_e_oferecer_pesquisa(monkeypatch):
    abertos, buscas, leituras = [], [], []
    novos = APPS + [App("Blender", "blender.exe")]
    monkeypatch.setattr(app_mod.pc, "abrir_app", lambda a: abertos.append(a.nome))
    monkeypatch.setattr(app_mod.pc, "pesquisar", buscas.append)
    monkeypatch.setattr(app_mod.pc, "listar_apps", lambda: leituras.append(1) or list(novos))
    respostas = iter(["sim", "não"])
    ex = app_mod.Executor(Config(), list(APPS), perguntar=lambda p: next(respostas))
    ex.agenda.parar()
    # Instalado depois de a Morrigan abrir: relê o Menu Iniciar e acha.
    assert ex.executar(Comando("abrir", "blender")) == "Abrindo Blender."
    # Não existe: relê só uma vez por minuto e oferece pesquisar.
    assert ex.executar(Comando("abrir", "photoshop")) == "Pesquisando photoshop."
    assert ex.executar(Comando("abrir", "gimp")) == "Tudo bem."
    assert abertos == ["Blender"] and buscas == ["photoshop"] and len(leituras) == 1


def test_abrir_site_quando_nao_e_programa(monkeypatch):
    abertos = []
    monkeypatch.setattr(app_mod.pc, "abrir_site", abertos.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    assert ex.executar(Comando("abrir", "youtube")) == "Abrindo youtube."
    assert abertos == ["https://www.youtube.com"]


def test_digitar_usa_texto_original(monkeypatch):
    digitado = []
    monkeypatch.setattr(app_mod.pc, "digitar", digitado.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    ex.executar(interpretar("Digita: Olá, João! Já estou indo."))
    assert digitado == ["Olá, João! Já estou indo."]


def test_escolher_cidade():
    from morrigan.clima import escolher_local
    res = [
        {"name": "Toledópolis", "admin1": "Mato Grosso", "country_code": "BR"},
        {"name": "Toledo", "admin1": "Boyacá", "country_code": "CO"},
        {"name": "Toledo", "admin1": "Minas Gerais", "country_code": "BR"},
        {"name": "Toledo", "admin1": "Castela-Mancha", "country_code": "ES"},
    ]
    assert escolher_local("Toledo", res)["admin1"] == "Minas Gerais"
    assert escolher_local("Toledo, Castela", res)["country_code"] == "ES"
    assert escolher_local("Toledópolis", res)["admin1"] == "Mato Grosso"
    assert escolher_local("Toledo", []) is None


def test_clima_sem_cidade():
    from morrigan.clima import previsao
    assert "config" in previsao("")


def test_desligar_pede_confirmacao(monkeypatch):
    chamadas = []
    monkeypatch.setattr(app_mod.pc, "desligar", lambda **kw: chamadas.append(kw))
    nao = app_mod.Executor(Config(), [], perguntar=lambda p: "não")
    assert nao.executar(Comando("desligar")) == "Tudo bem, cancelei."
    assert chamadas == []
    sim = app_mod.Executor(Config(), [], perguntar=lambda p: "Sim, pode.")
    assert "um minuto" in sim.executar(Comando("desligar"))
    assert chamadas == [{"reiniciar": False, "segundos": 60}]
