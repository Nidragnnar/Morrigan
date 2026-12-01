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

    def modo_jogo(self, ligar, leve):
        self.trocas.append(ligar)
        self.modelo = leve if ligar else Config().ollama_modelo
        return self.modelo

    def aquecer(self):
        self.aquecidas += 1


def _controlador(sinal, agora=None):
    import threading

    from morrigan.jogo import ControladorJogo, MemoriaPlaca
    cerebro, mudancas = _CerebroDoJogo(), []
    ctrl = ControladorJogo(Config(), cerebro, threading.Lock(), ao_mudar=lambda lig, mod: mudancas.append(lig),
                           verificar=lambda lista: sinal[0], memoria=lambda: MemoriaPlaca(outros_na_placa=GB),
                           total=lambda: 8 * GB, relogio=lambda: agora[0] if agora else 0.0,
                           em_fundo=lambda f: f())
    return ctrl, cerebro, mudancas


def test_controlador_entra_com_placa_cheia():
    ctrl, cerebro, mudancas = _controlador(["placa cheia"])
    ctrl.passo()
    assert ctrl.ativo and ctrl.motivo == "placa cheia"
    assert cerebro.trocas == [True] and mudancas == [True]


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
