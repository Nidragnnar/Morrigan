"""Ponte entre a Morrigan e o processo do corvo; configuração [corvo]; voz e bandeja (E5a)."""

import io
import json
import logging

from morrigan import config
from morrigan.config import Config
from morrigan.corvo_ponte import PonteCorvo
from morrigan.roteador import interpretar

from falsos import montar_morrigan


class ProcFalso:
    def __init__(self, vivo=True, saida=b""):
        self.stdin = io.BytesIO()
        self.stdin.close = lambda: setattr(self, "fechado", True)
        self.stdout = io.BytesIO(saida)
        self.vivo = vivo
        self.fechado = False

    def poll(self):
        return None if self.vivo else 1

    def wait(self, timeout=None):
        return 0

    def linhas(self):
        return [json.loads(x) for x in self.stdin.getvalue().decode().splitlines()]


def _ponte(cfg=None, procs=None, pedidos=None, relogio=lambda: 0.0):
    abertos = []

    def abrir(cmd, **k):
        p = procs.pop(0) if procs else ProcFalso()
        abertos.append((cmd, p))
        return p
    pedidos = [] if pedidos is None else pedidos
    return PonteCorvo(cfg or Config(), pedidos.append, abrir=abrir, relogio=relogio), abertos, pedidos


def test_config_corvo(tmp_path, caplog):
    c = Config()
    assert (c.corvo_mostrar, c.corvo_tamanho, c.corvo_velocidade, c.corvo_frequencia, c.corvo_no_jogo) == \
        (True, 2, "normal", "calmo", "canto")
    (tmp_path / "config.toml").write_text(
        '[corvo]\nmostrar = false\ntamanho = 9\nvelocidade = "rapido"\nfrequencia = "sempre"\nno_jogo = "esconder"\n',
        encoding="utf-8")
    c = config.carregar(tmp_path / "config.toml")
    assert (c.corvo_mostrar, c.corvo_tamanho, c.corvo_velocidade, c.corvo_frequencia, c.corvo_no_jogo) == \
        (False, 2, "rapido", "calmo", "esconder")
    assert "tamanho" in caplog.text and "frequencia" in caplog.text


def test_config_corvo_tela(tmp_path):
    assert Config().corvo_tela == "todas"
    for valor, esperado in (("ativa", "ativa"), ("principal", "principal"), ("tv", "todas")):
        (tmp_path / "config.toml").write_text(f'[corvo]\ntela = "{valor}"\n', encoding="utf-8")
        assert config.carregar(tmp_path / "config.toml").corvo_tela == esperado


def test_ponte_passa_a_tela():
    cfg = Config()
    cfg.corvo_tela = "ativa"
    p, abertos, _ = _ponte(cfg=cfg)
    p.iniciar()
    cmd = abertos[0][0]
    assert cmd[cmd.index("--tela") + 1] == "ativa"


def test_config_toml_do_projeto_tem_corvo():
    c = config.carregar(config.RAIZ / "config.toml")
    assert c.corvo_tamanho == 2 and c.corvo_mostrar


def test_ponte_envia_linhas_json():
    p, abertos, _ = _ponte()
    p.iniciar()
    cmd, proc = abertos[0]
    assert cmd[1:3] == ["-m", "morrigan.corvo"] and "--tamanho" in cmd
    p.receber({"evento": "assistant.state_changed", "estado": "ouvindo"})
    p.esperar_escrita(1)
    assert proc.linhas() == [{"evento": "assistant.state_changed", "estado": "ouvindo"}]


def test_ponte_so_aceita_pedidos_conhecidos():
    saida = b'{"pedido":"desligar"}\nlixo\n{"pedido":"ouvir","x":1}\n' + b"x" * 5000 + b'\n{"pedido":"ouvir"}\n{"pedido":"esconder"}\n'
    p, _, pedidos = _ponte(procs=[ProcFalso(saida=saida)])
    p.iniciar()
    p.esperar_leitura(2)
    assert pedidos == ["ouvir", "esconder"]


def test_ponte_desiste_depois_de_3_quedas(caplog):
    caplog.set_level(logging.INFO)
    p, abertos, _ = _ponte(procs=[ProcFalso(vivo=False) for _ in range(10)])
    p.iniciar()
    for _ in range(5):
        p.receber({"evento": "assistant.listening"})
    assert len(abertos) == 1 + 3
    assert "desisti do corvo" in caplog.text


def test_ponte_quedas_espacadas_reabrem():
    t = [0.0]
    p, abertos, _ = _ponte(procs=[ProcFalso(vivo=False) for _ in range(10)], relogio=lambda: t[0])
    p.iniciar()
    for _ in range(6):
        t[0] += 200  # uma queda a cada 200 s: nunca 4 em 5 min
        p.receber({"evento": "assistant.listening"})
    assert len(abertos) == 7


def test_ponte_reabre_e_repete_o_estado():
    morto = ProcFalso(vivo=False)
    novo = ProcFalso()
    p, _, _ = _ponte(procs=[morto, novo])
    p.iniciar()
    p.receber({"evento": "assistant.game_mode_changed", "ligado": True})  # morto: reabre
    p.esperar_escrita(1)
    assert {"evento": "assistant.game_mode_changed", "ligado": True} in novo.linhas()


def test_ponte_nao_abre_escondido():
    cfg = Config()
    cfg.corvo_mostrar = False
    p, abertos, _ = _ponte(cfg)
    p.iniciar()
    p.receber({"evento": "assistant.listening"})
    assert abertos == []


def test_ponte_mostrar_grava(monkeypatch):
    gravados = []
    monkeypatch.setattr("morrigan.corvo_ponte.salvar_valor", lambda *a: gravados.append(a))
    p, abertos, _ = _ponte()
    p.iniciar()
    proc = abertos[0][1]
    p.mostrar(False)
    assert gravados == [("corvo", "mostrar", False)] and proc.fechado  # fechar a entrada = ele vai embora
    p.receber({"evento": "assistant.listening"})
    assert len(abertos) == 1
    p.mostrar(True)
    assert gravados[-1] == ("corvo", "mostrar", True) and len(abertos) == 2


def test_ponte_parar_fecha_a_entrada():
    p, abertos, _ = _ponte()
    p.iniciar()
    p.parar()
    assert abertos[0][1].fechado


def test_ponte_sem_python_nao_derruba(caplog):
    def abrir(cmd, **k):
        raise OSError("não achei")
    p = PonteCorvo(Config(), lambda x: None, abrir=abrir)
    p.iniciar()
    p.receber({"evento": "assistant.listening"})
    assert "corvo não abriu" in caplog.text


def test_regra_corvo():
    assert interpretar("esconde o corvo").acao == "corvo"
    assert interpretar("esconde o corvo").valor == 0
    assert interpretar("some com o corvo").valor == 0
    assert interpretar("mostra o corvo").valor == 1
    assert interpretar("traz o corvo de volta").valor == 1
    assert interpretar("o corvo é bonito") is None or interpretar("o corvo é bonito").acao != "corvo"


def test_voz_esconde_e_mostra(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    chamadas = []
    m._mostrar_corvo = chamadas.append
    m.processar("esconde o corvo")
    m.processar("mostra o corvo")
    assert chamadas == [False, True]
    assert "corvo" in m.voz.falas[0].lower() and "corvo" in m.voz.falas[1].lower()


def test_app_pedido_ouvir(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    m._pedido_corvo("ouvir")
    assert m.pedido_atalho and m.acordar.is_set()


def test_app_pedido_esconder(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    chamadas = []
    m._mostrar_corvo = chamadas.append
    m._pedido_corvo("esconder")
    assert chamadas == [False]


def test_reabrir_fecha_o_antigo_e_abre_com_as_opcoes_novas():
    # painel mudou o tamanho: o corvo é reaberto e já recebe o estado lembrado
    cfg = Config()
    p, abertos, _ = _ponte(cfg)
    p.iniciar()
    p.receber({"evento": "assistant.state_changed", "estado": "pensando"})
    cfg.corvo_tamanho = 3
    p.reabrir()
    p.esperar_escrita(1)
    assert len(abertos) == 2 and abertos[0][1].fechado
    assert abertos[1][0][abertos[1][0].index("--tamanho") + 1] == "3"
    assert {"evento": "assistant.state_changed", "estado": "pensando"} in abertos[1][1].linhas()


def test_reabrir_sem_corvo_nao_abre():
    p, abertos, _ = _ponte(Config())
    p.reabrir()
    assert abertos == []
