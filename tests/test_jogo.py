import pytest

from morrigan.comandos import Comando
from morrigan.roteador import interpretar
from morrigan.config import Config


GB = 2**30


def test_modo_jogo_decidir_e_caber():
    from morrigan.jogo import cabe_o_cerebro, decidir
    assert decidir(False, 0, []) == ""
    assert decidir(True, 0, []) == "app em tela cheia"
    assert decidir(False, int(1.26 * GB), []).startswith("placa cheia (1.3 GB")  # o caso do Minecraft
    assert decidir(False, 50 * 2**20, []) == ""                                 # um pouco na RAM é normal
    assert decidir(False, 0, ["javaw"]) == "jogo aberto: javaw"
    total = int(7.98 * GB)
    assert not cabe_o_cerebro(int(3.96 * GB), int(5.72 * GB), total)  # com o Minecraft: não cabe
    assert cabe_o_cerebro(int(1.6 * GB), int(5.72 * GB), total)       # sem jogo: cabe
    assert cabe_o_cerebro(int(9 * GB), int(5.72 * GB), 0)             # não sei o total: deixa


def test_modo_jogo_histerese():
    from morrigan.jogo import ModoJogo
    m = ModoJogo(confirmar=2)
    t = 1000.0
    assert m.atualizar("placa cheia", False, int(4.0 * GB), t) == "entrar"
    # Depois de descarregar, o sinal some, mas nem cabe nem liberou memória (jogo aberto): fica.
    assert [m.atualizar("", False, int(4.0 * GB), t + 15 * i) for i in range(1, 6)] == [""] * 5
    # O jogo fechou: os outros programas soltaram 1,4 GB. Duas checagens seguidas: sai.
    assert m.atualizar("", False, int(2.6 * GB), t + 100) == ""
    assert m.atualizar("", False, int(2.6 * GB), t + 115) == "sair"
    # Placa encheu de novo 1 min depois de sair: volta e não tenta sair por 10 min.
    assert m.atualizar("placa cheia", False, int(2.6 * GB), t + 175) == "entrar"
    assert m.atualizar("", True, int(1.0 * GB), t + 190) == ""
    assert m.atualizar("", True, int(1.0 * GB), t + 205) == ""
    assert m.atualizar("", True, int(1.0 * GB), t + 175 + 600) == ""
    assert m.atualizar("", True, int(1.0 * GB), t + 175 + 615) == "sair"
    # Voltou rápido de novo: agora espera 20 min.
    assert m.atualizar("jogo aberto: javaw", False, int(4 * GB), t + 175 + 700) == "entrar"
    assert m.atualizar("", True, int(1 * GB), t + 175 + 700 + 1100) == ""
    assert m.atualizar("", True, int(1 * GB), t + 175 + 700 + 1210) == ""
    assert m.atualizar("", True, int(1 * GB), t + 175 + 700 + 1225) == "sair"


@pytest.mark.parametrize("frase, valor", [
    ("modo jogo", 1), ("ativa o modo de jogo", 1), ("vou jogar", 1),
    ("sai do modo jogo", 0), ("desativa o modo jogo", 0), ("acabei de jogar", 0),
])
def test_modo_jogo_frases(frase, valor):
    assert interpretar(frase) == Comando("modo_jogo", valor=valor)


def test_cerebro_modo_jogo_troca_modelo(monkeypatch):
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config())
    tirados = []
    monkeypatch.setattr(c, "descarregar", tirados.append)
    monkeypatch.setattr(c, "instalados", lambda: ["qwen3:8b", "qwen3:1.7b"])
    assert c.modo_jogo(True, "qwen3:1.7b") == "qwen3:1.7b"
    assert tirados == ["qwen3:8b"] and c._pedido("oi", None, False)["model"] == "qwen3:1.7b"
    # O leve só conversa (escolhia ações erradas): o esquema só permite "conversa".
    assert c._pedido("oi", None, False)["format"]["properties"]["acao"]["enum"] == ["conversa"]
    assert c.modo_jogo(False) == "qwen3:8b" and tirados[-1] == "qwen3:1.7b"
    # Leve não instalado: usa o grande só no processador (não ocupa a placa).
    monkeypatch.setattr(c, "instalados", lambda: ["qwen3:8b"])
    assert c.modo_jogo(True, "qwen3:1.7b") == "qwen3:8b (só processador)"
    assert c._pedido("oi", None, False)["options"]["num_gpu"] == 0
    c.modo_jogo(False)
    assert "num_gpu" not in c._pedido("oi", None, False)["options"]


class _CerebroDoJogo:
    def __init__(self):
        self.modelo = Config().ollama_modelo
        self.trocas, self.aquecidas = [], 0

    def modo_jogo(self, ligar, leve, medio="", jogo=True):
        self.trocas.append((ligar, jogo) if ligar else (False, None))
        self.modelo = (leve if jogo else medio) if ligar else Config().ollama_modelo
        return self.modelo

    def aquecer(self):
        self.aquecidas += 1


def _controlador(sinal, agora=None, outros=GB, na_ram=None):
    import threading

    from morrigan.jogo import ControladorJogo, MemoriaPlaca
    cerebro, mudancas = _CerebroDoJogo(), []
    o = outros if isinstance(outros, list) else [outros]
    ctrl = ControladorJogo(Config(), cerebro, threading.Lock(), ao_mudar=lambda lig, mod: mudancas.append(lig),
                           verificar=lambda lista: sinal[0], memoria=lambda: MemoriaPlaca(outros_na_placa=o[0], cerebro_na_ram=(na_ram or [0])[0]),
                           total=lambda: 8 * GB, relogio=lambda: agora[0] if agora else 0.0,
                           em_fundo=lambda f: f())
    return ctrl, cerebro, mudancas


def test_controlador_entra_com_placa_cheia():
    ctrl, cerebro, mudancas = _controlador(["placa cheia"])
    ctrl.passo()
    assert ctrl.ativo and ctrl.motivo == "placa cheia"
    assert cerebro.trocas == [(True, False)] and mudancas == [True]


def test_controlador_nao_aquece_o_grande_se_comeca_em_jogo():
    ctrl, cerebro, _ = _controlador(["tela cheia"])
    ctrl.primeira_volta()
    assert ctrl.ativo and cerebro.aquecidas == 0
    ctrl, cerebro, _ = _controlador([""])
    ctrl.primeira_volta()
    assert not ctrl.ativo and cerebro.aquecidas == 1


def test_controlador_desligar_manual_pausa_30_minutos():
    agora = [1000.0]
    ctrl, cerebro, _ = _controlador(["placa cheia"], agora)
    ctrl.ligar_manual()
    assert ctrl.ativo and ctrl.motivo == "pedido"
    ctrl.desligar_manual()
    assert not ctrl.ativo
    agora[0] += 29 * 60
    ctrl.passo()
    assert not ctrl.ativo
    agora[0] += 2 * 60
    ctrl.passo()
    assert ctrl.ativo


# ---------- Cérebro médio ----------

def test_config_modelo_medio(tmp_path):
    from morrigan.config import carregar
    assert Config().ollama_modelo_medio == "qwen3:4b"
    arq = tmp_path / "config.toml"
    arq.write_text('[cerebro]\nmodelo_medio = "qwen3:1.7b"\n', encoding="utf-8")
    assert carregar(arq).ollama_modelo_medio == "qwen3:1.7b"


def _cerebro(monkeypatch, instalados):
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config())
    tirados = []
    monkeypatch.setattr(c, "descarregar", tirados.append)
    monkeypatch.setattr(c, "instalados", lambda: list(instalados))
    return c, tirados


def test_cerebro_placa_cheia_usa_o_medio_com_acoes(monkeypatch):
    c, tirados = _cerebro(monkeypatch, ["qwen3:8b", "qwen3:4b", "qwen3:1.7b"])
    assert c.modo_jogo(True, "qwen3:1.7b", "qwen3:4b", jogo=False) == "qwen3:4b"
    p = c._pedido("oi", None, False)
    assert p["model"] == "qwen3:4b" and "num_gpu" not in p["options"]
    assert len(p["format"]["properties"]["acao"]["enum"]) > 1  # com ações
    assert tirados == ["qwen3:8b"]


def test_cerebro_jogo_sem_leve_usa_o_medio_no_processador(monkeypatch):
    c, _ = _cerebro(monkeypatch, ["qwen3:8b", "qwen3:4b"])
    assert c.modo_jogo(True, "qwen3:1.7b", "qwen3:4b", jogo=True) == "qwen3:4b (só processador)"
    assert c._pedido("oi", None, False)["options"]["num_gpu"] == 0


def test_cerebro_placa_para_jogo_descarrega_o_medio(monkeypatch):
    c, tirados = _cerebro(monkeypatch, ["qwen3:8b", "qwen3:4b", "qwen3:1.7b"])
    c.modo_jogo(True, "qwen3:1.7b", "qwen3:4b", jogo=False)
    assert c.modo_jogo(True, "qwen3:1.7b", "qwen3:4b", jogo=True) == "qwen3:1.7b"
    assert tirados == ["qwen3:8b", "qwen3:4b"]
    c.modo_jogo(True, "qwen3:1.7b", "qwen3:4b", jogo=True)  # mesma troca: não descarrega de novo
    assert tirados == ["qwen3:8b", "qwen3:4b"]
    assert c.modo_jogo(False, "qwen3:1.7b", "qwen3:4b") == "qwen3:8b" and tirados[-1] == "qwen3:1.7b"


@pytest.mark.parametrize("medio, instalados", [
    ("qwen3:4b", ["qwen3:8b", "qwen3:1.7b"]),   # médio não instalado
    ("", ["qwen3:8b", "qwen3:4b", "qwen3:1.7b"]),  # sem médio no config
    ("qwen3:8b", ["qwen3:8b", "qwen3:1.7b"]),   # médio igual ao grande
])
def test_cerebro_sem_medio_fica_como_hoje(monkeypatch, medio, instalados):
    c, _ = _cerebro(monkeypatch, instalados)
    assert c.modo_jogo(True, "qwen3:1.7b", medio, jogo=False) == "qwen3:1.7b"
    c.modo_jogo(False)
    c, _ = _cerebro(monkeypatch, [m for m in instalados if m != "qwen3:1.7b"])
    assert c.modo_jogo(True, "qwen3:1.7b", medio, jogo=False) == "qwen3:8b (só processador)"


# ---------- Regime: placa cheia (médio) x jogo (leve) ----------

PLACA = "placa cheia (1.3 GB do cérebro na RAM comum)"


def test_controlador_placa_cheia_usa_regime_placa():
    ctrl, cerebro, _ = _controlador([PLACA])
    ctrl.passo()
    assert cerebro.trocas == [(True, False)] and ctrl.ativo and not ctrl.jogando


def test_controlador_jogo_durante_placa_cheia_troca_na_hora():
    sinal = [PLACA]
    ctrl, cerebro, mudancas = _controlador(sinal, outros=4 * GB)
    ctrl.passo()
    sinal[0] = "jogo aberto: javaw"
    ctrl.passo()
    assert cerebro.trocas[-1] == (True, True) and ctrl.jogando and ctrl.motivo == "jogo aberto: javaw"
    assert len(mudancas) == 2
    ctrl.passo()  # segue o jogo: nada muda
    assert len(cerebro.trocas) == 2


def test_controlador_fim_do_jogo_volta_ao_medio_depois_de_2_checagens():
    # Placa já cheia (3 GB de outros programas), o jogo abre (4,5 GB) e depois fecha (volta a 3,1 GB).
    sinal, outros = [PLACA], [3 * GB]
    ctrl, cerebro, _ = _controlador(sinal, outros=outros)
    ctrl.passo()
    sinal[0], outros[0] = "jogo aberto: javaw", int(4.5 * GB)
    ctrl.passo()
    ctrl.passo()
    assert cerebro.trocas == [(True, False), (True, True)]
    cerebro.trocas = cerebro.trocas[1:]
    sinal[0], outros[0] = "", int(3.1 * GB)  # o jogo soltou a memória, mas o grande ainda não cabe
    ctrl.passo()
    assert len(cerebro.trocas) == 1
    ctrl.passo()
    assert cerebro.trocas[-1] == (True, False) and ctrl.ativo
    assert ctrl.motivo.startswith("placa cheia") and not ctrl.jogando


def test_controlador_tela_cheia_piscando_nao_troca():
    sinal = ["app em tela cheia"]
    ctrl, cerebro, _ = _controlador(sinal, outros=4 * GB)
    ctrl.passo()
    for i in range(6):
        sinal[0] = "" if i % 2 == 0 else "app em tela cheia"
        ctrl.passo()
    assert cerebro.trocas == [(True, True)]


def test_controlador_pedido_e_regime_jogo():
    ctrl, cerebro, _ = _controlador([PLACA], outros=4 * GB)
    ctrl.passo()
    ctrl.ligar_manual()
    assert cerebro.trocas[-1] == (True, True) and ctrl.motivo == "pedido" and ctrl.jogando


@pytest.mark.parametrize("sinal, esperado", [
    ([""], ["grande", "qwen3:8b"]),
    ([PLACA], ["médio", "qwen3:4b", "placa de vídeo está cheia"]),
    (["jogo aberto: javaw"], ["leve", "qwen3:1.7b", "jogando", "javaw"]),
])
def test_explicar(sinal, esperado):
    ctrl, _, _ = _controlador(sinal, outros=4 * GB)
    ctrl.passo()
    texto = ctrl.explicar()
    assert all(e in texto for e in esperado), texto


def test_explicar_grande_no_processador():
    ctrl, cerebro, _ = _controlador(["jogo aberto: javaw"], outros=4 * GB)
    ctrl.passo()
    cerebro.modelo, cerebro.so_processador = "qwen3:8b", True
    assert "grande" in ctrl.explicar() and "processador" in ctrl.explicar()


def _morrigan_na_placa_cheia(tmp_path):
    from tests.falsos import montar_morrigan
    m = montar_morrigan(Config(), tmp_path)
    m.jogo.modo.ativo, m.jogo.modo.motivo = True, PLACA
    m.cerebro.modelo = m.cfg.ollama_modelo_medio
    return m


def test_diagnostico_diz_o_cerebro(tmp_path, monkeypatch):
    import httpx

    def sem_internet(*a, **k):
        raise httpx.ConnectError("teste")
    monkeypatch.setattr(httpx, "get", sem_internet)
    m = _morrigan_na_placa_cheia(tmp_path)
    m.mic.funcionando, m.mic.dispositivo = True, "teste"
    texto = m.diagnostico()
    assert "Cérebro em uso: médio (qwen3:4b), porque a placa de vídeo está cheia" in texto


def test_painel_diz_o_cerebro(tmp_path, monkeypatch):
    from morrigan.painel_atendente import Atendente
    monkeypatch.setattr(Atendente, "_ollama", lambda self: True)
    a = Atendente(_morrigan_na_placa_cheia(tmp_path))
    texto = a.atender({"pedido": "diagnostico", "id": 1})["dados"]["servicos"]["ollama"]["texto"]
    assert "médio (qwen3:4b)" in texto


def test_controlador_alt_tab_no_jogo_nao_volta_ao_medio():
    # Jogo em tela cheia fora da lista: sai para o Discord 30 s e volta, várias vezes.
    # O jogo segue segurando a memória da placa: fica no leve.
    sinal = ["app em tela cheia"]
    ctrl, cerebro, _ = _controlador(sinal, outros=4 * GB)
    ctrl.passo()
    for s in ["", "", "app em tela cheia"] * 4:
        sinal[0] = s
        ctrl.passo()
    assert cerebro.trocas == [(True, True)] and ctrl.jogando


def test_controlador_nao_volta_ao_medio_na_espera_do_modo_jogo():
    agora, sinal, outros = [1000.0], ["jogo aberto: javaw"], [4 * GB]
    ctrl, cerebro, _ = _controlador(sinal, agora, outros)
    ctrl.passo()
    ctrl.modo._sem_sair_ate = agora[0] + 600  # voltou ao jogo logo depois de sair: espera
    sinal[0], outros[0] = "", int(2.5 * GB)
    for _ in range(4):
        agora[0] += 15
        ctrl.passo()
    assert cerebro.trocas == [(True, True)]


def test_controlador_medio_transbordando_desce_para_o_leve():
    # Jogo em janela fora da lista só aparece como "placa cheia": se o médio também não couber, leve.
    na_ram = [0]
    ctrl, cerebro, _ = _controlador([PLACA], outros=4 * GB, na_ram=na_ram)
    ctrl.passo()
    assert cerebro.trocas == [(True, False)] and cerebro.modelo == "qwen3:4b"
    na_ram[0] = GB
    ctrl.passo()
    assert cerebro.trocas[-1] == (True, True) and not ctrl.jogando
    for _ in range(4):
        ctrl.passo()
    assert len(cerebro.trocas) == 2
    assert "leve" in ctrl.explicar() and "placa de vídeo está cheia" in ctrl.explicar()


def test_explicar_medio_igual_ao_leve():
    cfg = Config()
    cfg.ollama_modelo_medio = cfg.jogo_modelo_leve
    ctrl, cerebro, _ = _controlador(["jogo aberto: javaw"], outros=4 * GB)
    ctrl.cfg = cfg
    ctrl.passo()
    assert "leve" in ctrl.explicar()


# ---------- Sobras do cérebro médio ----------

def test_ligar_manual_espera_a_checagem_em_andamento():
    """'Modo jogo' no meio de uma checagem que volta ao médio: termina no leve (pedido), não no médio."""
    import threading
    agora, sinal, outros = [1000.0], [PLACA], [3 * GB]
    ctrl, cerebro, _ = _controlador(sinal, agora, outros)
    ctrl.passo()
    sinal[0], outros[0] = "jogo aberto: javaw", int(4.5 * GB)
    ctrl.passo()
    sinal[0], outros[0] = "", int(3.1 * GB)
    ctrl.passo()  # 1ª checagem sem jogo; a próxima volta ao médio
    dentro, soltar = threading.Event(), threading.Event()

    def verificar_devagar(lista):
        dentro.set()
        soltar.wait(5)
        return ""
    ctrl._verificar = verificar_devagar
    t = threading.Thread(target=ctrl.passo)
    t.start()
    assert dentro.wait(5)
    voz = threading.Thread(target=ctrl.ligar_manual)
    voz.start()
    voz.join(0.2)
    soltar.set()
    t.join(5)
    voz.join(5)
    assert ctrl.forcado and ctrl.motivo == "pedido" and cerebro.trocas[-1] == (True, True)


def test_troca_de_regime_nao_republica_modo_jogo_ligado():
    from morrigan import eventos
    recebidos = []
    eventos.canal.assinar(recebidos.append)
    try:
        sinal = [PLACA]
        ctrl, cerebro, _ = _controlador(sinal, outros=4 * GB)
        ctrl.passo()
        sinal[0] = "jogo aberto: javaw"
        ctrl.passo()
    finally:
        eventos.canal.cancelar(recebidos.append)
    ligados = [r for r in recebidos if r.get("evento") == "assistant.game_mode_changed"]
    assert len(cerebro.trocas) == 2 and ligados == [{"evento": "assistant.game_mode_changed", "ligado": True}]


def test_ollama_volta_e_sai_do_grande_no_processador():
    """Ollama fora do ar na entrada: grande só no processador. Quando o leve aparece, troca."""
    ctrl, cerebro, _ = _controlador(["jogo aberto: javaw"], outros=4 * GB)
    ctrl.passo()
    cerebro.modelo, cerebro.so_processador = Config().ollama_modelo, True  # o que o modo_jogo fez sem Ollama
    cerebro.instalados = lambda: [Config().ollama_modelo, Config().jogo_modelo_leve]
    ctrl.passo()
    assert cerebro.trocas[-1] == (True, True) and len(cerebro.trocas) == 2
    cerebro.so_processador = False
    ctrl.passo()
    assert len(cerebro.trocas) == 2


def test_ollama_volta_sem_leve_nem_medio_nao_fica_trocando():
    ctrl, cerebro, _ = _controlador(["jogo aberto: javaw"], outros=4 * GB)
    ctrl.passo()
    cerebro.modelo, cerebro.so_processador = Config().ollama_modelo, True
    cerebro.instalados = lambda: [Config().ollama_modelo]
    for _ in range(3):
        ctrl.passo()
    assert len(cerebro.trocas) == 1


def test_aquecer_descarrega_se_trocou_no_meio(monkeypatch):
    """O médio ainda carregando quando ela troca para o leve: tira o médio de novo ao terminar."""
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config())
    c.modelo = "qwen3:4b"
    tirados = []
    monkeypatch.setattr(c, "descarregar", tirados.append)

    class Http:
        def post(self, url, json):
            c.modelo = "qwen3:1.7b"  # a troca aconteceu durante a carga
    c.http = Http()
    c.aquecer()
    assert tirados == ["qwen3:4b"]
    c.http = type("H", (), {"post": lambda self, url, json: None})()
    c.aquecer()
    assert tirados == ["qwen3:4b"]


def test_aquecer_descarrega_se_mudou_de_lugar_no_meio(monkeypatch):
    """Mesmo modelo, mas passou para só o processador durante a carga na placa: tira a cópia da placa."""
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config())
    tirados = []
    monkeypatch.setattr(c, "descarregar", tirados.append)

    class Http:
        def post(self, url, json):
            c.so_processador = True
    c.http = Http()
    c.aquecer()
    assert tirados == [c.modelo]
