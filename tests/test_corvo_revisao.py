"""Correções da revisão final do corvo (E5a): gravação do 'mostrar', entradas estranhas, ponte que não trava."""

import io
import threading

from morrigan import config
from morrigan.config import Config
from morrigan.corvo.mensagens import validar
from morrigan.corvo_ponte import PonteCorvo


def test_salvar_bool_ida_e_volta(tmp_path):
    (tmp_path / "config.toml").write_text("[corvo]\nmostrar = true\n", encoding="utf-8")
    config.salvar_valor("corvo", "mostrar", False, tmp_path / "config.local.toml")
    assert "mostrar = false" in (tmp_path / "config.local.toml").read_text(encoding="utf-8")
    assert config.carregar(tmp_path / "config.toml").corvo_mostrar is False
    config.salvar_valor("corvo", "mostrar", True, tmp_path / "config.local.toml")
    assert config.carregar(tmp_path / "config.toml").corvo_mostrar is True


def test_mostrar_gravado_como_texto_antigo(tmp_path):
    (tmp_path / "config.toml").write_text("[corvo]\nmostrar = true\n", encoding="utf-8")
    (tmp_path / "config.local.toml").write_text('[corvo]\nmostrar = "False"\n', encoding="utf-8")
    assert config.carregar(tmp_path / "config.toml").corvo_mostrar is False


def test_validar_valores_estranhos():
    assert validar('{"evento": ["x"]}') is None
    assert validar('{"evento": {"a": 1}}') is None
    assert validar('{"evento": "assistant.state_changed", "estado": {}}') is None
    assert validar('{"evento": "assistant.state_changed", "estado": ["ouvindo"]}') is None
    assert validar('{"evento": "assistant.game_mode_changed"}') is None  # falta "ligado"


def test_corvo_le_ate_o_fim_mesmo_com_erro(monkeypatch):
    import queue

    from morrigan.corvo import janela
    chamadas = []

    def valida(linha):
        chamadas.append(linha)
        if len(chamadas) == 1:
            raise RuntimeError("quebrou")
        return {"evento": "assistant.listening"}
    monkeypatch.setattr(janela, "validar", valida)
    c = janela.Corvo.__new__(janela.Corvo)
    c.fila = queue.Queue()
    janela.Corvo._ler(c, io.StringIO("lixo\nbom\n"))
    itens = [c.fila.get_nowait() for _ in range(c.fila.qsize())]
    assert itens == [{"evento": "assistant.listening"}, None]  # e o fim da entrada chega


class Proc:
    def __init__(self, saida=b"", trava=None):
        self.stdout = io.BytesIO(saida)
        self.stdin = self
        self.trava = trava
        self.escrito = []

    def write(self, b):
        if self.trava:
            self.trava.wait()  # corvo pendurado: não lê mais a entrada
        self.escrito.append(b)

    def flush(self):
        pass

    def close(self):
        pass

    def poll(self):
        return None

    def wait(self, timeout=None):
        return 0


def test_ponte_continua_ouvindo_depois_de_lixo():
    pedidos = []
    proc = Proc(saida=b'{"pedido": ["x"]}\n{"pedido": {}}\n{"pedido": "ouvir"}\n')
    p = PonteCorvo(Config(), pedidos.append, abrir=lambda cmd, **k: proc)
    p.iniciar()
    p.esperar_leitura(2)
    assert pedidos == ["ouvir"]


def test_corvo_pendurado_nao_trava_a_morrigan():
    trava = threading.Event()
    proc = Proc(trava=trava)
    p = PonteCorvo(Config(), lambda x: None, abrir=lambda cmd, **k: proc)
    p.iniciar()
    def publicar():
        for _ in range(500):
            p.receber({"evento": "assistant.listening"})
    t = threading.Thread(target=publicar, daemon=True)
    t.start()
    t.join(1)
    trava.set()
    assert not t.is_alive()  # quem publica não fica preso no corvo
    p.parar()
