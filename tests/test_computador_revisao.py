"""E5: achados da revisão independente (cada um reproduzido antes da correção)."""

import pytest

from morrigan import maquina
from morrigan.comandos import Comando
from morrigan.habilidades import computador as hab
from morrigan.maquina import Cerebro, Disco, Proc, Retrato
from morrigan.roteador import interpretar

G = 2**30
M = 2**20


def _r(**k):
    base = dict(processador=30.0, processador_medio=28.0, processador_alto=False,
                processador_top=[("Edge", 12.0)], ram_total=16 * G, ram_usada=8 * G,
                memoria_top=[("Edge", 1.5 * G)], discos=[Disco("C:", 200 * G, 500 * G, True)],
                placa_total=8 * G, placa_usada=2 * G, placa_uso=5.0, mudo=False, ollama=True)
    base.update(k)
    return Retrato(**base)


# 1. "temperatura do meu PC" ia para o clima
@pytest.mark.parametrize("frase", [
    "qual a temperatura do meu pc", "qual a temperatura do meu processador", "qual a temperatura do meu computador",
    "temperatura da minha placa de vídeo", "qual a temperatura ideal do processador",
])
def test_temperatura_do_meu_pc(frase):
    assert interpretar(frase) == Comando("computador", "temperatura")


def test_temperatura_de_fora_continua_clima():
    assert interpretar("qual a temperatura em Toledo").acao == "clima"
    assert interpretar("qual a temperatura amanhã").acao == "clima"


# 2. disco grande com muito espaço virava culpado
def test_disco_grande_com_90_gigas_nao_e_culpado():
    r = _r(discos=[Disco("C:", 90 * G, 2000 * G, True)])
    assert hab.lento(r).startswith("Não achei nada pesando agora")
    assert hab.jogar(r).startswith("Está pronto")
    assert "Nada pesando agora." in hab.resumo(r)


def test_disco_do_windows_com_menos_de_10_gigas_e_culpado_e_nao_repete():
    r = _r(discos=[Disco("C:", 3 * G, 250 * G, True)])
    assert "o disco do Windows (C) tem só 3 gigas livres" in hab.lento(r)
    assert hab.resumo(r).count("3 gigas livres") == 1


# 3. a última amostra é de quando ela transcrevia a pergunta
def _vigia(valores, gastos=None, nucleos=1):
    """gastos: por amostra, {nome: segundos de CPU gastos desde a anterior} (2 s por amostra)."""
    fila = list(valores)
    relogio = [0.0]
    acumulado: dict = {}
    seq = list(gastos or [{} for _ in valores])

    def processos():
        for nome, s in seq.pop(0).items():
            acumulado[nome] = acumulado.get(nome, 0.0) + s
        return [Proc(i + 10, f"{n}.exe", 0, c) for i, (n, c) in enumerate(sorted(acumulado.items()))]
    v = maquina.Vigia(ler_processador=lambda: fila.pop(0), ler_placa=lambda: (None, None, {}),
                      ler_processos=processos, relogio=lambda: relogio[0], nucleos=nucleos)
    for _ in valores:
        v.amostrar()
        relogio[0] += 2.0
    return v


def test_processador_falado_e_a_mediana_da_janela():
    assert _vigia([20, 22, 20, 21, 95]).processador() == 21


def test_quem_usa_o_processador_e_a_media_da_janela_sem_quem_fica_abaixo_de_1():
    gastos = [{"chrome": 0, "discord": 0, "whisperzinho": 0}] + [{"chrome": 1.0, "discord": 0.004}] * 4 + [{"chrome": 1.0, "whisperzinho": 1.8}]
    v = _vigia([30] * 6, gastos)
    top = dict(v.processador_top())
    assert top["Chrome"] == 50.0
    assert "discord" not in top  # 0,2%: não é "consumindo"
    assert top["whisperzinho"] == 18.0  # um pico de 90% em 1 de 5 amostras vira a média


# 4. frases naturais sem regra
@pytest.mark.parametrize("frase, alvo", [
    ("o que está usando mais memória", "memoria"),
    ("qual programa está usando mais memória", "memoria"),
    ("quem está usando mais o processador", "processador"),
    ("o que está usando a minha cpu", "processador"),
    ("por que meu pc trava", "lento"),
    ("o pc travou", "lento"),
    ("o pc ficou lento", "lento"),
    ("o pc está ficando lento", "lento"),
    ("a máquina está lenta", "lento"),
    ("como tá a máquina", "resumo"),
    ("tá tudo bem com o computador", "resumo"),
    ("quanta memória está sendo usada", "memoria"),
    ("quanto espaço livre tem no disco", "disco"),
    ("quanto espaço tem no c", "disco"),
])
def test_frases_naturais(frase, alvo):
    assert interpretar(frase) == Comando("computador", alvo)


@pytest.mark.parametrize("frase", [
    "que modelo de celular você usa", "qual modelo de fone você está usando",
    "o que está usando a memória do celular",
])
def test_frases_de_outro_assunto_nao_viram_pergunta_do_pc(frase):
    cmd = interpretar(frase)
    assert cmd is None or cmd.acao != "computador"


def test_lembrete_sobre_o_pc_continua_lembrete():
    assert interpretar("me lembra amanhã às 10 de ver como está o computador").acao == "agendar"


def test_cerebro_sabe_da_acao_computador_e_de_nao_inventar():
    from morrigan.cerebro import SISTEMA
    assert '"computador"' in SISTEMA and "nunca invente números" in SISTEMA


def test_disco():
    t = hab.disco(_r(discos=[Disco("C:", 11 * G, 250 * G, True), Disco("Z:", 38 * G, 500 * G)]))
    assert t == "Disco C: 11 gigas livres de 250 gigas. Disco Z: 38 gigas livres de 500 gigas."
    assert hab.disco(_r(discos=[])) == "Não consegui ler os discos agora."


def test_alvo_com_acento_do_cerebro():
    from morrigan.habilidades.base import Contexto
    ctx = Contexto(cfg=None, apps=[], agenda=None, memoria=None, perguntar=lambda p: "", confirmar=lambda p: True,
                   avisar=lambda f: None)
    assert hab.executar(Comando("computador", "Memória"), ctx).padrao.startswith("Quem mais usa memória:")


# 5. processos da própria Morrigan (lançador, painel, corvo, WebView2) contavam como outros programas
def test_familia_da_morrigan_e_webview_vai_para_o_pai():
    procs = [Proc(1, "python.exe", 1 * M, 0, pai=900),          # lançador do .venv
             Proc(2, "python.exe", 100 * M, 0, pai=1),          # a Morrigan
             Proc(3, "pythonw.exe", 50 * M, 0, pai=2),          # painel
             Proc(4, "msedgewebview2.exe", 200 * M, 0, pai=3),  # WebView2 do painel
             Proc(5, "pythonw.exe", 30 * M, 0, pai=2),          # corvo
             Proc(6, "ms-teams.exe", 300 * M, 0, pai=900),
             Proc(7, "msedgewebview2.exe", 400 * M, 0, pai=6),  # WebView2 do Teams
             Proc(8, "msedge.exe", 10 * M, 0, pai=900),
             Proc(9, "python.exe", 5 * M, 0, pai=900)]          # outro Python qualquer
    familia = maquina.familia(procs, 2)
    assert familia == {1, 2, 3, 4, 5}
    soma = maquina.por_programa(procs, lambda p: p.memoria, proprio=familia)
    assert soma == {"eu": 381 * M, "Teams": 700 * M, "Edge": 10 * M, "python": 5 * M}


# 6. Ollama com outro modelo carregado (de outro programa)
def test_cerebro_do_ollama_escolhe_o_modelo_dela():
    dados = {"models": [{"name": "llama3:70b", "size": 40 * G, "size_vram": 8 * G},
                        {"name": "qwen3:8b", "size": 5.6 * G, "size_vram": 5.6 * G}]}
    assert maquina.cerebro_do_ollama(dados, "qwen3:8b").modelo == "qwen3:8b"
    assert maquina.cerebro_do_ollama(dados, "qwen3:4b") is None  # o dela não está carregado
    assert maquina.cerebro_do_ollama(dados).modelo == "llama3:70b"  # sem saber o dela, o primeiro


# 7. "o resto na memória comum" sem ser verdade
def test_ollama_todo_na_placa_e_windows_mede_menos_continua_todo_na_placa():
    c = Cerebro("qwen3:8b", 5.6 * G, 5.6 * G)
    assert hab.modelo(_r(cerebro=c, cerebro_na_placa=5.2 * G), "qwen3:8b").endswith("todo na placa de vídeo.")
    assert hab.modelo(_r(cerebro=c, cerebro_na_placa=0), "qwen3:8b").startswith("O Ollama diz")


def test_ollama_dividido_usa_a_divisao_do_ollama():
    c = Cerebro("qwen3:8b", 6 * G, 4 * G)
    assert hab.modelo(_r(cerebro=c, cerebro_na_placa=3.9 * G), "qwen3:8b").endswith(
        "4 gigas na placa de vídeo e o resto na memória comum.")


# Menores reclassificados pelo efeito na fala
def test_explicacao_sem_o_motivo_nao_quebra_a_frase():
    class Jogo:
        def explicar(self):
            return "leve (qwen3:1.7b) só no processador, porque você está jogando (Steam)"

    class N:
        jogo = Jogo()
    from morrigan.habilidades.base import Contexto
    ctx = Contexto(cfg=None, apps=[], agenda=None, memoria=None, perguntar=lambda p: "", confirmar=lambda p: True,
                   avisar=lambda f: None, nucleo=N())
    assert hab._explicacao(ctx) == "leve (qwen3:1.7b)"


def test_placa_com_usado_maior_que_o_total_fica_de_fora():
    r = _r(placa_total=8 * G, placa_usada=8.5 * G)
    assert "placa" not in hab.resumo(r)
    assert "placa" not in hab.jogar(r)
    assert "placa" not in hab.lento(r)


def test_pronto_para_jogar_exige_os_dados_principais():
    r = _r(ram_total=None, ram_usada=None)
    assert hab.jogar(r) == "Não consegui medir tudo agora. Pergunte de novo em alguns segundos."


def test_vigia_nao_morre_com_erro_fora_do_esperado(monkeypatch):
    v = maquina.Vigia(ler_processador=lambda: 10.0, ler_placa=lambda: (None, None, {}), ler_processos=lambda: [],
                      intervalo=0.01)
    chamadas = []

    def amostrar():
        chamadas.append(1)
        if len(chamadas) == 1:
            raise RuntimeError("inesperado")
        v.parar()
    monkeypatch.setattr(v, "amostrar", amostrar)
    v._rodar()
    assert len(chamadas) == 2


def test_processador_vazio_cai_para_o_psutil():
    p = maquina._Processador.__new__(maquina._Processador)

    class Vazio:
        def ler(self):
            return {}

        def fechar(self):
            pass
    p._c, p._vazios = Vazio(), 0
    for _ in range(3):
        p()
    assert p._c is None
    assert isinstance(p(), float)


def test_ollama_que_responde_errado_nao_e_ollama_fora():
    class Antigo:
        def get(self, *a, **k):
            class R:
                status_code = 404

                def raise_for_status(self):
                    raise ValueError("404")

                def json(self):
                    raise ValueError("não é json")
            return R()
    r = maquina.retratar(ollama=Antigo())
    assert r.ollama is None
    assert hab.modelo(r, "grande (qwen3:8b)") == (
        "Não consegui perguntar ao Ollama qual modelo está carregado; o configurado é o grande (qwen3:8b).")


def test_retrato_com_ollama_passa_o_modelo_e_so_fala_com_ele():
    pedidos = []

    class Ollama:
        def get(self, caminho, **k):
            pedidos.append(caminho)

            class R:
                def raise_for_status(self):
                    pass

                def json(self):
                    return {"models": [{"name": "outro:1b", "size": G, "size_vram": G},
                                       {"name": "qwen3:8b", "size": 5 * G, "size_vram": 5 * G}]}
            return R()
    r = maquina.retratar(ollama=Ollama(), modelo="qwen3:8b")
    assert pedidos == ["/api/ps"] and r.ollama is True and r.cerebro.modelo == "qwen3:8b"


def test_contador_real_do_processador_le_um_numero():
    import time
    p = maquina._Processador()
    time.sleep(0.3)
    v = p()
    assert v is None or 0 <= v <= 100
