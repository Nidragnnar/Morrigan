"""Painel (E5b): achados da revisão final, cada um preso por um teste."""

import threading
import time
import tomllib

from morrigan import config
from morrigan.config import Config, salvar_valor
from morrigan.painel_atendente import Atendente

from falsos import montar_morrigan


def test_apostrofo_na_cidade_nao_quebra_o_toml(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ", tmp_path)
    m = montar_morrigan(Config(), tmp_path)
    a = Atendente(m)
    for chave, valor in (("clima.cidade", "Santa Bárbara d'Oeste"), ("ouvido.microfone", "Fulano's AirPods")):
        assert a.atender({"pedido": "config_mudar", "id": 1, "chave": chave, "valor": valor})["ok"]
    c = config.carregar(tmp_path / "config.toml")
    assert c.cidade == "Santa Bárbara d'Oeste" and c.microfone == "Fulano's AirPods"


def test_salvar_valor_com_barra_e_aspas_continua_toml_valido(tmp_path):
    arq = tmp_path / "x.toml"
    salvar_valor("a", "b", r'C:\pasta "x"', arq)
    salvar_valor("a", "b", r'C:\outra', arq)  # troca a linha que já existe
    assert tomllib.loads(arq.read_text(encoding="utf-8"))["a"]["b"] == r"C:\outra"


def test_salvar_valor_ao_mesmo_tempo_nao_perde_nada(tmp_path):
    arq = tmp_path / "x.toml"
    erros = []

    def gravar(sec):
        try:
            for i in range(40):
                salvar_valor(sec, f"k{i}", i, arq)
        except Exception as e:
            erros.append(e)
    ts = [threading.Thread(target=gravar, args=(s,)) for s in ("um", "dois")]
    [t.start() for t in ts]
    [t.join() for t in ts]
    d = tomllib.loads(arq.read_text(encoding="utf-8"))
    assert not erros and len(d["um"]) == 40 and len(d["dois"]) == 40


def test_amostras_falam_pelo_laco_principal(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    falou_em = []
    m.voz.falar = lambda t: falou_em.append(threading.current_thread())
    a = Atendente(m)
    assert a.atender({"pedido": "personalidade_exemplo", "id": 1, "jeito": "sobria"})["ok"]
    assert a.atender({"pedido": "voz_testar", "id": 2, "motor": "piper",
                      "voz": "vozes/pt_BR-faber-medium.onnx", "velocidade": 0.95})["ok"]
    time.sleep(0.2)
    assert falou_em == [] and m.acordar.is_set()  # nada de thread solta: fica para o laço
    m._dar_avisos()
    assert falou_em == [threading.current_thread()] * 2


def test_voz_temporaria_um_carregamento_por_vez(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    solta = threading.Event()
    a = Atendente(m, voz_teste=lambda c, f: solta.wait(2))
    pedido = {"pedido": "voz_testar", "id": 1, "motor": "kokoro", "voz": "pm_alex", "velocidade": 1.0}
    assert a.atender(pedido)["ok"]
    r = a.atender(pedido)
    assert not r["ok"] and r["erro"] == "Já estou preparando uma voz."
    solta.set()
    time.sleep(0.2)
    assert a.atender(pedido)["ok"]
    solta.set()


def test_ollama_travado_nao_prende_o_painel(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    pedidos = []

    class Http:
        def get(self, url, timeout=None):
            pedidos.append(timeout)
            raise __import__("httpx").ConnectError("x")
    m.cerebro.http = Http()
    a = Atendente(m)
    a.atender({"pedido": "diagnostico", "id": 1})
    a.atender({"pedido": "resumo", "id": 2})
    a.atender({"pedido": "config", "id": 3})
    assert pedidos and all(t is not None and t <= 3 for t in pedidos)
    assert len(pedidos) == 3  # o diagnóstico pergunta uma vez só


def test_abrir_painel_nao_segura_os_eventos():
    from morrigan.painel_ponte import PontePainel
    import io
    solta = threading.Event()

    class Proc:
        stdin, stdout = io.BytesIO(), io.BytesIO()

        def poll(self):
            return None

    def abrir(cmd, **k):
        solta.wait(2)  # Popen lento (antivírus)
        return Proc()
    p = PontePainel(Config(), None, abrir=abrir)
    threading.Thread(target=p.abrir, daemon=True).start()
    time.sleep(0.1)
    t0 = time.monotonic()
    p.receber({"evento": "assistant.listening"})  # chamado pelo laço da voz
    assert time.monotonic() - t0 < 0.2
    solta.set()


def test_sem_webview2_o_registro_diz_o_que_instalar(monkeypatch, caplog, tmp_path):
    import logging
    from morrigan.painel import __main__ as principal, janela
    monkeypatch.setattr(principal, "RAIZ", tmp_path)  # não mexe no seu painel.log
    import sys
    monkeypatch.setattr(sys, "stdin", None)  # sem embrulhar a entrada e a saída do pytest
    monkeypatch.setattr(sys, "stdout", None)
    from morrigan.corvo import win
    monkeypatch.setattr(win, "trava_unica", lambda nome, espera: True)

    def quebra(*a, **k):
        raise RuntimeError("sem webview")
    monkeypatch.setattr(janela, "abrir", quebra)
    caplog.set_level(logging.INFO)
    assert principal.main(["--trava", r"Local\TestePainel"]) == 1
    assert "WebView2" in caplog.text and "go.microsoft.com/fwlink" in caplog.text
