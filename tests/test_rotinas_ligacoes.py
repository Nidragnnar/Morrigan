"""E4: rotinas v2 ligadas ao executor, à Morrigan (linha de fundo + "para"), ao cérebro e ao painel."""

import threading
import time
import tomllib

import pytest

from morrigan import app as app_mod
from morrigan import habilidades, pc, rotinas
from morrigan.comandos import Comando
from morrigan.config import RAIZ, Config
from morrigan.pc import App

from falsos import montar_morrigan

APPS = [App("Google Chrome", "chrome.exe"), App("Discord", "discord.exe")]


def _executor(cfg, respostas=()):
    perguntas = []
    fila = list(respostas)

    def perguntar(p):
        perguntas.append(p)
        return fila.pop(0) if fila else ""
    ex = app_mod.Executor(cfg, APPS, perguntar=perguntar)
    ex.agenda.parar()
    return ex, perguntas


@pytest.fixture
def feitos(monkeypatch):
    lista = []
    monkeypatch.setattr(pc, "abrir_app", lambda app: lista.append(("abrir", app.nome)))
    monkeypatch.setattr(pc, "volume_definir", lambda v: lista.append(("volume", v)) or v)
    monkeypatch.setattr(pc, "volume_atual", lambda: 0)
    monkeypatch.setattr(pc, "janelas_do", lambda *a: [])
    monkeypatch.setattr(pc, "desligar", lambda **k: lista.append(("desligar", k)))
    monkeypatch.setattr(rotinas, "PAUSA", 0.0)
    return lista


# ---------- Executor sozinho (sem a Morrigan rodando): roda na hora e devolve o resumo ----------

def test_rotina_antiga_continua_funcionando(feitos):
    cfg = Config()
    cfg.rotinas = {"modo trabalho": ["abre o Chrome", "volume em 30", "faz um bolo"]}
    ex, perguntas = _executor(cfg)
    assert ex.personalizado("Ativa o modo trabalho.") == "Fiz 2 de 3. Não entendi \"faz um bolo\"."
    assert feitos == [("abrir", "Google Chrome"), ("volume", 30)] and perguntas == []


def test_passo_que_falha_diz_qual(feitos):
    cfg = Config()
    cfg.rotinas = {"jogar": ["abre o Steam", "volume em 60"]}
    ex, _ = _executor(cfg)
    texto = ex.personalizado("jogar")
    assert texto.startswith("Fiz 1 de 2. ") and "Steam" in texto


def test_sensivel_confirma_uma_vez_no_inicio(feitos):
    cfg = Config()
    cfg.rotinas = {"dormir": ["volume em 10", "desliga o PC", "reinicia o computador"]}
    ex, perguntas = _executor(cfg, ["sim"])
    assert ex.personalizado("dormir") == ("Rotina dormir pronta. Vou desligar em um minuto. Se mudar de ideia, diga: cancelar desligamento."
                                          " Vou reiniciar em um minuto. Se mudar de ideia, diga: cancelar desligamento.")
    assert perguntas == ["A rotina dormir vai desligar o computador e reiniciar o computador. Posso seguir?"]
    assert [f[0] for f in feitos] == ["volume", "desligar", "desligar"]


def test_sensivel_recusado_nao_faz_nada(feitos):
    cfg = Config()
    cfg.rotinas = {"dormir": ["volume em 10", "desliga o PC"]}
    for resposta in ("não", ""):
        ex, perguntas = _executor(cfg, [resposta])
        assert ex.personalizado("dormir") == "Tudo bem, não fiz nada."
        assert len(perguntas) == 1
    assert feitos == []


def test_bloqueado_em_rotina_nao_roda(feitos):
    cfg = Config()
    cfg.rotinas = {"tchau geral": ["tchau Morrigan", "esquece tudo sobre mim", "volume em 30"]}
    ex, perguntas = _executor(cfg, ["sim", "sim"])
    assert ex.personalizado("tchau geral") == (
        "Fiz 1 de 3. \"tchau Morrigan\" eu não faço numa rotina. \"esquece tudo sobre mim\" eu não faço numa rotina.")
    assert perguntas == [] and feitos == [("volume", 30)]


def test_programa_aberto_e_volume_no_valor_sao_pulados(feitos, monkeypatch):
    monkeypatch.setattr(pc, "janelas_do", lambda falado, *a: [1] if "chrome" in falado.lower() else [])
    monkeypatch.setattr(pc, "volume_atual", lambda: 30)
    cfg = Config()
    cfg.rotinas = {"modo trabalho": ["abre o Chrome", "abre o Discord", "volume em 30"]}
    ex, _ = _executor(cfg)
    assert ex.personalizado("modo trabalho") == "Rotina modo trabalho pronta. 2 coisas já estavam feitas."
    assert feitos == [("abrir", "Discord")]


def test_executar_passo_diz_se_deu_certo(feitos):
    ex, _ = _executor(Config())
    assert ex.executar_passo(Comando("volume_definir", valor=30, origem="rotina"))[0] is True
    ok, texto = ex.executar_passo(Comando("abrir", "Steam", origem="rotina"))
    assert ok is False and "Steam" in texto


# ---------- Cérebro: só escolhe o nome de uma rotina que existe ----------

def test_cerebro_nao_inventa_rotina(feitos):
    cfg = Config()
    cfg.rotinas = {"modo trabalho": ["volume em 30"]}
    ex, perguntas = _executor(cfg, ["sim"])
    assert ex.executar(Comando("rotina", "apaga tudo do disco", origem="cerebro")) == "Não conheço essa rotina."
    assert perguntas == [] and feitos == []
    assert ex.executar(Comando("rotina", "modo trabalho", origem="cerebro")) == "Rotina modo trabalho pronta."
    assert perguntas == ["Quer que eu rode a rotina modo trabalho?"]


def test_rotina_dentro_de_rotina_nao_e_acao_da_rotina():
    from morrigan.seguranca import Risco, avaliar
    assert avaliar(Comando("rotina", "x", origem="rotina"), set(habilidades.acoes())) is Risco.BLOQUEADO
    assert avaliar(Comando("rotina", "x", origem="regra"), set(habilidades.acoes())) is Risco.LIVRE


def test_prompt_lista_os_nomes_das_rotinas():
    from morrigan.cerebro import montar_sistema
    cfg = Config()
    cfg.rotinas = {"modo trabalho": ["volume em 30"], "prepara o PC para jogar": ["modo jogo"]}
    s = montar_sistema(cfg, so_conversa=False)
    assert 'ação "rotina"' in s and '"modo trabalho"' in s and '"prepara o PC para jogar"' in s
    assert "Nunca invente rotina" in s
    assert "rotina" not in montar_sistema(cfg, so_conversa=True)
    cfg.rotinas = {}
    assert 'ação "rotina"' not in montar_sistema(cfg, so_conversa=False)


# ---------- Morrigan rodando: linha de fundo, "para" e resumo ----------

def _esperar(cond, t=3.0):
    fim = time.monotonic() + t
    while time.monotonic() < fim:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_rotina_roda_em_fundo_e_o_resumo_chega_pelos_avisos(tmp_path, feitos):
    cfg = Config()
    cfg.rotinas = {"modo foco": ["volume em 30", "quais são meus lembretes"]}
    m = montar_morrigan(cfg, tmp_path)
    m.processar("ativa o modo foco")
    assert _esperar(lambda: not m.avisos.empty())
    assert m.avisos.get() == "Rotina modo foco pronta. Você não tem nenhum lembrete."
    assert feitos == [("volume", 30)] and m.rotina is None


def test_para_interrompe_a_rotina_em_menos_de_1_segundo(tmp_path, feitos, monkeypatch):
    liberar = threading.Event()

    def volume_lento(v):
        feitos.append(("volume", v))
        liberar.wait(3)
        return v
    monkeypatch.setattr(pc, "volume_definir", volume_lento)
    cfg = Config()
    cfg.rotinas = {"modo foco": ["volume em 10", "volume em 20", "volume em 30"]}
    m = montar_morrigan(cfg, tmp_path)
    m.processar("modo foco")
    assert _esperar(lambda: feitos == [("volume", 10)])
    m.processar("abre o Discord")  # outro pedido no meio: não faz, avisa
    assert m.voz.falas[-1] == "Estou no meio da rotina modo foco. Diga \"para\" se quiser interromper."
    t = time.perf_counter()
    m.processar("para")
    liberar.set()
    assert _esperar(lambda: not m.avisos.empty(), 1.0)
    assert time.perf_counter() - t < 1.0
    assert m.avisos.get() == "Parei a rotina modo foco: fiz 1 de 3."
    assert feitos == [("volume", 10)]


def test_para_sem_rotina_continua_pausando_a_musica(tmp_path, feitos):
    m = montar_morrigan(Config(), tmp_path)
    assert app_mod.interpretar("para").acao == "midia_pausar"
    m.processar("cancela a rotina")
    assert m.voz.falas[-1] == "Nenhuma rotina está rodando."


def test_segunda_rotina_espera_a_primeira(tmp_path, feitos, monkeypatch):
    liberar = threading.Event()
    monkeypatch.setattr(pc, "volume_definir", lambda v: liberar.wait(3) or v)
    cfg = Config()
    cfg.rotinas = {"manhã": ["volume em 10"], "noite": ["volume em 20"]}
    m = montar_morrigan(cfg, tmp_path)
    m.processar("manhã")
    assert _esperar(lambda: m.rotina is not None)
    assert m.executor.executar(Comando("rotina", "noite"), falar=False) == "Já estou rodando a rotina manhã."
    liberar.set()


# ---------- Painel ----------

def test_painel_recusa_rotina_que_pede_confirmacao(tmp_path, feitos):
    from morrigan.painel_atendente import Atendente
    cfg = Config()
    cfg.rotinas = {"dormir": ["desliga o PC"], "foco": ["volume em 30"]}
    m = montar_morrigan(cfg, tmp_path)
    a = Atendente(m)
    r = a.atender({"pedido": "rotina_rodar", "id": 1, "nome": "dormir"})
    assert not r["ok"] and r["erro"] == "Essa rotina pede confirmação; peça por voz."
    assert a.atender({"pedido": "rotina_rodar", "id": 2, "nome": "foco"})["ok"]
    assert _esperar(lambda: ("volume", 30) in feitos)


# ---------- Rotinas prontas ----------

def test_duas_rotinas_prontas_no_config_e_todo_passo_e_entendido():
    d = tomllib.loads((RAIZ / "config.toml").read_text(encoding="utf-8"))["rotinas"]
    assert set(d) == {"prepara meu ambiente de trabalho", "prepara o PC para jogar"}
    for nome, passos in d.items():
        for frase in passos:
            assert rotinas.interpretar_passo(frase) is not None, (nome, frase)
    jogar = [rotinas.interpretar_passo(f).acao for f in d["prepara o PC para jogar"]]
    assert jogar == ["modo_jogo", "computador"]
    trabalho = [rotinas.interpretar_passo(f).acao for f in d["prepara meu ambiente de trabalho"]]
    assert trabalho == ["abrir", "volume_definir", "lembretes_listar"]


# ---------- Medição com o cérebro de verdade (qwen3:8b) ----------

def test_cerebro_rotina_sem_nome_vira_conversa(tmp_path):
    import json
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config(), tmp_path / "conversa.json")
    bruto = json.dumps({"acao": "rotina", "resposta": "Rotina é uma lista de pedidos que eu faço de uma vez.", "alvo": ""})
    assert c._resultado("o que é uma rotina?", bruto) == (None, "Rotina é uma lista de pedidos que eu faço de uma vez.")


def test_prompt_manda_criar_rotina_pelo_arquivo():
    from morrigan.cerebro import montar_sistema
    cfg = Config()
    cfg.rotinas = {"modo foco": ["volume em 20"]}
    s = montar_sistema(cfg, so_conversa=False)
    assert "criar ou mudar rotina" in s and "nenhuma combinar" in s


def test_cerebro_com_nome_parecido_pergunta_a_rotina_certa(feitos):
    cfg = Config()
    cfg.rotinas = {"prepara o PC para jogar": ["volume em 60"], "modo foco": ["volume em 20"]}
    ex, perguntas = _executor(cfg, ["não"])
    assert ex.executar(Comando("rotina", "modo jogar", origem="cerebro")) != "Não conheço essa rotina."
    assert perguntas == ["Quer que eu rode a rotina prepara o PC para jogar?"] and feitos == []
