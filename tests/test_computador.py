"""E5: perguntas sobre o computador (habilidade "computador")."""

import pytest

from morrigan.comandos import Comando
from morrigan.habilidades import computador as hab
from morrigan.maquina import Cerebro, Disco, Retrato
from morrigan.roteador import interpretar

G = 2**30
M = 2**20


# ---------- Frases -> comando ----------

@pytest.mark.parametrize("frase, alvo", [
    ("como está meu computador", "resumo"),
    ("como tá o pc", "resumo"),
    ("como está o meu notebook?", "resumo"),
    ("status do computador", "resumo"),
    ("por que o pc está lento", "lento"),
    ("por que meu computador está travando?", "lento"),
    ("o computador tá muito lento", "lento"),
    ("o que está deixando o pc lento", "lento"),
    ("o que está consumindo minha memória", "memoria"),
    ("quem está usando a memória ram", "memoria"),
    ("o que está comendo a ram", "memoria"),
    ("o que está usando o processador", "processador"),
    ("quem está gastando a cpu", "processador"),
    ("qual modelo você está usando", "modelo"),
    ("qual o cérebro que você está usando", "modelo"),
    ("que modelo você usa", "modelo"),
    ("meu pc está pronto para jogar", "jogar"),
    ("o computador tá pronto pra jogar?", "jogar"),
    ("dá pra jogar agora?", "jogar"),
    ("qual a temperatura do processador", "temperatura"),
    ("qual a temperatura da placa de vídeo", "temperatura"),
    ("o processador está muito quente?", "temperatura"),
])
def test_frases(frase, alvo):
    assert interpretar(frase) == Comando("computador", alvo)


@pytest.mark.parametrize("frase, acao", [
    ("qual a temperatura hoje", "clima"),
    ("pesquisa por que o pc fica lento", "pesquisar"),
    ("faz um diagnóstico", "diagnostico"),
    ("desliga o computador", "desligar"),
    ("o que você lembra de mim", "memoria_listar"),
])
def test_frases_vizinhas_continuam_onde_estavam(frase, acao):
    assert interpretar(frase).acao == acao


def test_lembrete_sobre_o_pc_nao_vira_pergunta():
    cmd = interpretar("me lembra amanhã às 10 de ver como está o computador")
    assert cmd is None or cmd.acao != "computador"


# ---------- Retratos de teste ----------

def _r(**k):
    base = dict(processador=30.0, processador_medio=28.0, processador_alto=False,
                processador_top=[("Edge", 12.0), ("Serviços do Windows", 6.0)],
                ram_total=16 * G, ram_usada=8 * G, memoria_top=[("Edge", 1.5 * G), ("Discord", 800 * M), ("eu", 600 * M)],
                discos=[Disco("C:", 200 * G, 500 * G, True), Disco("D:", 400 * G, 1000 * G)],
                placa_total=8 * G, placa_usada=2 * G, placa_uso=5.0, placa_top=[("Edge", 500 * M)],
                mudo=False, ollama=True, cerebro=None)
    base.update(k)
    return Retrato(**base)


# ---------- Resumo ----------

def test_resumo_com_numeros():
    t = hab.resumo(_r())
    assert "processador em 30 por cento" in t
    assert "memória em 50 por cento, 8 gigas de 16 gigas" in t
    assert "placa de vídeo com 2 gigas de 8 gigas ocupados" in t
    assert "Nada pesando" in t


def test_resumo_avisa_disco_com_pouco_espaco_e_mudo():
    t = hab.resumo(_r(discos=[Disco("C:", 12 * G, 250 * G, True)], mudo=True))
    assert "O disco C tem só 12 gigas livres." in t
    assert "O som está no mudo." in t


def test_resumo_sem_dados_nao_inventa():
    t = hab.resumo(Retrato())
    assert t == "Não consegui ler os dados do computador agora."


def test_resumo_omite_o_que_nao_leu():
    t = hab.resumo(_r(processador=None, placa_total=None))
    assert "processador" not in t and "placa" not in t
    assert t.startswith("Agora: memória em 50 por cento")


# ---------- Por que está lento ----------

def test_lento_por_memoria_com_culpado():
    t = hab.lento(_r(ram_usada=15 * G))
    assert "a memória está quase cheia (94 por cento)" in t
    assert "quem mais usa: Edge, com 1,5 giga" in t


def test_lento_por_processador_alto_com_culpado():
    t = hab.lento(_r(processador=95.0, processador_alto=True, processador_top=[("Chrome", 70.0)]))
    assert "o processador está acima de 85 por cento há alguns segundos" in t
    assert "quem mais usa: Chrome, com 70 por cento" in t


def test_pico_curto_do_processador_nao_e_causa():
    t = hab.lento(_r(processador=97.0, processador_alto=False))
    assert t.startswith("Não achei nada pesando agora")


def test_lento_por_disco_do_windows_cheio():
    t = hab.lento(_r(discos=[Disco("C:", 3 * G, 250 * G, True), Disco("D:", 1 * G, 900 * G)]))
    assert "o disco do Windows (C) tem só 3 gigas livres" in t
    assert "(D)" not in t  # disco que não é do Windows não deixa o PC lento


def test_lento_por_placa_cheia_e_o_cerebro_e_honesto():
    t = hab.lento(_r(placa_usada=7.8 * G, placa_top=[("meu cérebro", 5.4 * G), ("Edge", 1 * G)]))
    assert "a memória da placa de vídeo está cheia" in t
    assert "quem mais usa: meu cérebro, com 5,4 gigas" in t
    assert "modo jogo" in t


def test_lento_sem_causa_diz_os_numeros():
    t = hab.lento(_r())
    assert t == ("Não achei nada pesando agora: processador em 30 por cento e memória em 50 por cento. "
                 "Se travar de novo, me pergunte na hora.")


def test_lento_varias_causas():
    t = hab.lento(_r(ram_usada=15 * G, processador_alto=True, processador=92.0))
    assert t.count(" Também: ") == 1


def test_eu_aparece_como_eu_mesma():
    t = hab.lento(_r(ram_usada=15 * G, memoria_top=[("eu", 2 * G)]))
    assert "quem mais usa: eu mesma, com 2 gigas" in t


# ---------- O que consome ----------

def test_consumo_de_memoria_top3():
    t = hab.consumo(_r(), "memoria")
    assert t == ("Quem mais usa memória: Edge, 1,5 giga; Discord, 800 megas; eu mesma, 600 megas. "
                 "No total, 50 por cento em uso.")


def test_consumo_de_processador():
    t = hab.consumo(_r(), "processador")
    assert t == ("Quem mais usa o processador: Edge, 12 por cento; Serviços do Windows, 6 por cento. "
                 "No total, 30 por cento.")


def test_consumo_de_processador_sem_medida_ainda():
    t = hab.consumo(_r(processador=None, processador_top=[]), "processador")
    assert t == "Ainda estou medindo o processador. Pergunte de novo em alguns segundos."


def test_consumo_de_processador_ninguem_pesando():
    t = hab.consumo(_r(processador=3.0, processador_top=[]), "processador")
    assert t == "Nenhum programa está pesando no processador agora: 3 por cento no total."


# ---------- Pronto para jogar ----------

def test_pronto_para_jogar():
    t = hab.jogar(_r())
    assert t.startswith("Está pronto: processador em 28 por cento, memória em 50 por cento "
                        "e 6 gigas livres na placa de vídeo.")


def test_nao_pronto_diz_por_que():
    t = hab.jogar(_r(ram_usada=14 * G, processador_medio=70.0))
    assert t.startswith("Ainda não está ideal:")
    assert "a memória está em 88 por cento" in t and "o processador está em 70 por cento" in t


def test_jogar_lembra_do_modo_jogo_quando_o_cerebro_esta_na_placa():
    t = hab.jogar(_r(placa_usada=7 * G, cerebro=Cerebro("qwen3:8b", 5.6 * G, 5.2 * G)))
    assert "a placa de vídeo tem só 1 giga livre" in t
    assert "Meu cérebro ocupa 5,2 gigas da placa; se o jogo precisar, diga \"modo jogo\" que eu libero." in t


# ---------- Modelo ----------

def test_modelo_na_placa():
    t = hab.modelo(_r(cerebro=Cerebro("qwen3:8b", 5.6 * G, 5.6 * G)), "grande (qwen3:8b)")
    assert t == "Estou usando o grande (qwen3:8b), com 5,6 gigas, todo na placa de vídeo."


def test_modelo_dividido_e_no_processador():
    assert hab.modelo(_r(cerebro=Cerebro("qwen3:8b", 6 * G, 4 * G)), "qwen3:8b").endswith(
        "com 6 gigas: 4 gigas na placa de vídeo e o resto na memória comum.")
    assert hab.modelo(_r(cerebro=Cerebro("qwen3:1.7b", 1.5 * G, 0)), "leve (qwen3:1.7b)").endswith(
        "com 1,5 giga, no processador.")


def test_modelo_sem_ollama_ou_descarregado():
    assert hab.modelo(_r(ollama=False), "qwen3:8b") == "O Ollama não está respondendo, então estou sem cérebro agora."
    assert hab.modelo(_r(cerebro=None), "grande (qwen3:8b)") == (
        "Estou configurada para o grande (qwen3:8b), mas ele não está carregado agora; carrega quando eu precisar.")


# ---------- Temperatura ----------

def test_temperatura_diz_que_nao_sabe():
    assert hab.TEMPERATURA.startswith("Não sei a temperatura")
    assert "fabricante" in hab.TEMPERATURA


# ---------- Execução ----------

def test_executar_sem_a_morrigan_rodando_responde_com_dados_reais():
    from morrigan.habilidades.base import Contexto
    ctx = Contexto(cfg=None, apps=[], agenda=None, memoria=None, perguntar=lambda p: "", confirmar=lambda p: True,
                   avisar=lambda f: None)
    ev = hab.executar(Comando("computador", "memoria"), ctx)
    assert ev.padrao.startswith("Quem mais usa memória:")
    ev = hab.executar(Comando("computador", "temperatura"), ctx)
    assert ev.padrao == hab.TEMPERATURA
    ev = hab.executar(Comando("computador", "qualquer coisa"), ctx)  # o cérebro pode mandar alvo estranho
    assert "memória em" in ev.padrao.lower()


# ---------- Ligações com a Morrigan ----------

def test_diagnostico_inclui_o_computador(tmp_path, monkeypatch):
    import httpx

    from morrigan.config import Config
    from tests.falsos import montar_morrigan

    def sem_internet(*a, **k):
        raise httpx.ConnectError("teste")
    monkeypatch.setattr(httpx, "get", sem_internet)
    m = montar_morrigan(Config(), tmp_path)
    m.mic.funcionando, m.mic.dispositivo = True, "teste"
    texto = m.diagnostico()
    assert "Computador: memória em" in texto


def test_morrigan_usa_a_vigia_e_o_cliente_do_cerebro(tmp_path, monkeypatch):
    from morrigan.config import Config
    from tests.falsos import montar_morrigan
    m = montar_morrigan(Config(), tmp_path)
    vistos = {}

    def retratar(vigia, ollama, modelo=""):
        vistos.update(vigia=vigia, ollama=ollama, modelo=modelo)
        return Retrato(ram_total=16 * G, ram_usada=8 * G, memoria_top=[("Edge", G)])
    monkeypatch.setattr(hab.maquina, "retratar", retratar)
    m.maquina, m.cerebro.http, m.cerebro.modelo = object(), object(), "qwen3:8b"
    assert m.executor.executar(Comando("computador", "memoria"), falar=False, voz=False) is not None
    assert vistos == {"vigia": m.maquina, "ollama": m.cerebro.http, "modelo": "qwen3:8b"}


def test_modulo_computador_pode_ser_desligado():
    from morrigan.config import DESLIGAVEIS
    from morrigan.painel_atendente import HABILIDADES
    assert "computador" in DESLIGAVEIS
    assert any(x["modulo"] == "computador" for x in HABILIDADES)


def test_seguranca_deixa_perguntar_sobre_o_pc_de_qualquer_origem():
    from dataclasses import replace

    from morrigan.seguranca import Risco, avaliar
    for origem in ("regra", "cerebro", "rotina", "contexto"):
        assert avaliar(replace(Comando("computador", "lento"), origem=origem), {"computador"}) == Risco.LIVRE


def test_contexto_descreve_a_pergunta():
    from morrigan.contexto import Recente
    r = Recente(relogio=lambda: 100.0)
    r.anotar(Comando("computador", "lento"))
    assert "falou de como está o computador (lento)" in r.linha()


# ---------- Achados da medição ----------

def test_disco_grande_com_folga_nao_ganha_aviso():
    # Z com 38 GB livres de 500 GB (7,6%): ainda é muito espaço, não diz "só"
    t = hab.resumo(_r(discos=[Disco("C:", 11 * G, 250 * G, True), Disco("Z:", 38 * G, 500 * G)]))
    assert "O disco C tem só 11 gigas livres." in t
    assert "disco Z" not in t


def test_windows_vale_mais_que_o_ollama_sobre_a_placa():
    # o Ollama listava o modelo "na placa", mas o processo dele tinha sumido: o Windows mostrava 0
    c = Cerebro("qwen3:8b", 5.6 * G, 5.6 * G)
    t = hab.modelo(_r(cerebro=c, cerebro_na_placa=0), "grande (qwen3:8b)")
    assert t == ("O Ollama diz que o grande (qwen3:8b) está carregado, "
                 "mas o Windows não mostra ele na placa de vídeo agora.")
    assert "Meu cérebro ocupa" not in hab.jogar(_r(cerebro=c, cerebro_na_placa=0))
    # medida do Windows menor que o tamanho do Ollama (que tem folga) não vira "o resto na memória comum"
    t = hab.modelo(_r(cerebro=c, cerebro_na_placa=4 * G), "qwen3:8b")
    assert t.endswith("com 5,6 gigas, todo na placa de vídeo.")
    assert "Meu cérebro ocupa 5,6 gigas da placa" in hab.jogar(_r(cerebro=c, cerebro_na_placa=4 * G))


def test_retrato_mede_o_cerebro_na_placa_pelos_processos():
    from morrigan import maquina
    from morrigan.maquina import Proc

    class VigiaFalsa:
        def processador(self): return None
        def processador_medio(self): return None
        def processador_alto(self): return False
        def processador_top(self): return []
        def placa(self): return (5.0, 3 * G, {77: 2 * G, 78: 1 * G})
    procs = [Proc(77, "ollama.exe", 10, 0.0), Proc(78, "msedge.exe", 10, 0.0)]
    import pytest as _p
    mp = _p.MonkeyPatch()
    mp.setattr(maquina, "processos", lambda: procs)
    try:
        r = maquina.retratar(VigiaFalsa())
    finally:
        mp.undo()
    assert r.cerebro_na_placa == 2 * G
    assert maquina.retratar().cerebro_na_placa is None  # sem vigia não dá para saber
