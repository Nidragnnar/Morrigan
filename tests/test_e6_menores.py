"""E6: problemas menores que um amigo veria, cada um preso por um teste."""

import ctypes
import json
import threading
import time

import pytest

from morrigan.config import Config
from morrigan.historico import Historico
from morrigan.painel import janela
from morrigan.painel.mensagens import validar_pedido
from morrigan.painel_atendente import Atendente
from morrigan.painel_ponte import AVISO_SEM_PAINEL, PontePainel

from falsos import montar_morrigan
from test_painel_ponte import AtendenteFalso, ProcFalso


class _Clip:
    """user32/kernel32 falsos: guardam o que iria para a área de transferência."""

    def __init__(self):
        self.dados, self.formato, self.aberta = None, None, False
        self._mem = {}

    # user32
    def OpenClipboard(self, _):
        self.aberta = True
        return 1

    def EmptyClipboard(self):
        return 1

    def SetClipboardData(self, formato, h):
        self.formato, self.dados = formato, self._mem[h]
        return h

    def CloseClipboard(self):
        self.aberta = False
        return 1

    # kernel32
    def GlobalAlloc(self, _flags, tamanho):
        buf = ctypes.create_string_buffer(tamanho)
        h = ctypes.addressof(buf)
        self._mem[h] = buf
        return h

    def GlobalLock(self, h):
        return h

    def GlobalUnlock(self, h):
        return 1

    def GlobalFree(self, h):
        return 0


def test_copiar_usa_area_de_transferencia(monkeypatch):
    c = _Clip()
    monkeypatch.setattr(janela, "_cb", lambda: (c, c))
    assert janela.Api(None).copiar("Relatório — ação ✓") is True
    assert c.formato == 13 and not c.aberta  # CF_UNICODETEXT, e devolvida ao Windows
    assert c.dados.raw == "Relatório — ação ✓\0".encode("utf-16-le")


def test_copiar_falha_sem_travar(monkeypatch):
    c = _Clip()
    c.OpenClipboard = lambda _: 0  # outro programa segurando a área de transferência
    monkeypatch.setattr(janela, "_cb", lambda: (c, c))
    assert janela.Api(None).copiar("x") is False
    assert janela.Api(None).copiar(123) is False


def test_copiar_corta_texto_gigante(monkeypatch):
    c = _Clip()
    monkeypatch.setattr(janela, "_cb", lambda: (c, c))
    assert janela.Api(None).copiar("a" * 50_000)
    assert len(c.dados.raw) == (20_000 + 1) * 2


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")  # o TypeError de propósito
def test_reiniciar_pelo_painel_uma_vez(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    chamadas, feito = [], threading.Event()

    def reiniciar(abrir_painel=False):
        chamadas.append(abrir_painel)
        feito.set()
        raise TypeError("erro lá dentro")
    m.reiniciar = reiniciar
    assert Atendente(m).atender({"pedido": "reiniciar", "id": 1})["ok"]
    feito.wait(2)
    time.sleep(0.2)
    assert chamadas == [True]


def test_memoria_longa_editavel():
    def linha(n):
        return json.dumps({"pedido": "memoria_editar", "id": 1, "antigo": "a" * n, "novo": "b"})
    assert validar_pedido(linha(1500)) is not None
    assert validar_pedido(linha(1501)) is None
    assert validar_pedido(json.dumps({"pedido": "memoria_esquecer", "id": 1, "texto": "c" * 1500}))


def _ponte_com(proc, avisos, agora):
    p = PontePainel(Config(), AtendenteFalso(), abrir=lambda cmd, **k: proc, avisar=avisos.append,
                    relogio=lambda: agora[0])
    return p


def _espera(cond, s=2.0):
    fim = time.monotonic() + s
    while not cond() and time.monotonic() < fim:
        time.sleep(0.01)


def test_aviso_quando_painel_morre_sem_responder():
    avisos, agora = [], [100.0]
    p = _ponte_com(ProcComCodigo(1), avisos, agora)  # quebrou (saída diferente de 0)
    p.abrir()
    _espera(lambda: avisos)
    assert avisos == [AVISO_SEM_PAINEL]


def test_sem_aviso_quando_painel_respondeu():
    avisos, agora = [], [100.0]
    saida = (json.dumps({"pedido": "resumo", "id": 1}) + "\n").encode()
    p = _ponte_com(ProcFalso(vivo=False, saida=saida), avisos, agora)
    p.abrir()
    time.sleep(0.3)
    assert avisos == []


def test_sem_aviso_quando_painel_viveu_muito():
    avisos, agora = [], [100.0]
    proc = ProcFalso(vivo=False, saida=b"")
    lida = threading.Event()
    original = proc.stdout

    class Devagar:
        def __iter__(self):
            agora[0] += 30  # ficou aberto 30 s sem pedir nada
            lida.set()
            return iter(original)
    proc.stdout = Devagar()
    p = _ponte_com(proc, avisos, agora)
    p.abrir()
    lida.wait(2)
    time.sleep(0.3)
    assert avisos == []


def test_historico_hora_com_fuso(tmp_path):
    arq = tmp_path / "h.jsonl"
    arq.write_text(json.dumps({"hora": "2026-12-03T21:00:00-03:00", "voce": "oi", "ela": "olá"}) + "\n"
                   + json.dumps({"hora": "2026-12-03T21:05:00", "voce": "tudo bem", "ela": "sim"}) + "\n",
                   encoding="utf-8")
    from datetime import datetime
    h = Historico(arq, relogio=lambda: datetime(2026, 12, 3, 21, 10))
    trocas = [t.voce for d in h.buscar()["dias"] for t in d["trocas"]]
    assert sorted(trocas) == ["oi", "tudo bem"]
    assert h.esquecer_ultima() is True


def test_pagina_copia_pelo_python():
    from pathlib import Path
    js = (Path(janela.__file__).with_name("web") / "painel.js").read_text(encoding="utf-8")
    assert "pywebview.api.copiar(" in js
    assert "navigator.clipboard" not in js and "execCommand" not in js


# ----- revisão final -----

class ProcComCodigo(ProcFalso):
    def __init__(self, codigo, saida=b""):
        super().__init__(vivo=False, saida=saida)
        self.codigo = codigo

    def wait(self, timeout=None):
        return self.codigo

    def poll(self):
        return self.codigo


def test_aviso_quando_painel_sai_sem_webview2_mesmo_depois_de_muito_tempo():
    from morrigan.painel.mensagens import CODIGO_SEM_WEBVIEW2
    avisos, agora = [], [100.0]
    proc = ProcComCodigo(CODIGO_SEM_WEBVIEW2)
    original = proc.stdout

    class Devagar:
        def __iter__(self):
            agora[0] += 60  # a pessoa olhou a janela um minuto
            return iter(original)
    proc.stdout = Devagar()
    _ponte_com(proc, avisos, agora).abrir()
    _espera(lambda: avisos)
    assert avisos == [AVISO_SEM_PAINEL]


def test_sem_aviso_quando_painel_sai_bem_sem_pedir_nada():
    # fechou antes da página pedir, ou "já tem um painel aberto": saída 0 nunca avisa
    avisos, agora = [], [100.0]
    _ponte_com(ProcComCodigo(0), avisos, agora).abrir()
    time.sleep(0.3)
    assert avisos == []


def test_aviso_quando_painel_quebra_logo():
    avisos, agora = [], [100.0]
    _ponte_com(ProcComCodigo(1), avisos, agora).abrir()
    _espera(lambda: avisos)
    assert avisos == [AVISO_SEM_PAINEL]


def test_tem_webview2_pela_chave_pv():
    assert janela.tem_webview2(lambda: ["120.0.2210.91"]) is True
    assert janela.tem_webview2(lambda: [None, "0.0.0.0"]) is False
    assert janela.tem_webview2(lambda: [None, None]) is False
    assert janela.tem_webview2(lambda: [None, "121.0.1"]) is True


def test_processo_do_painel_sem_webview2_sai_com_o_codigo(tmp_path, monkeypatch):
    import morrigan.painel.__main__ as principal
    from morrigan.painel.mensagens import CODIGO_SEM_WEBVIEW2
    monkeypatch.setattr(principal, "RAIZ", tmp_path)  # painel.log de teste
    monkeypatch.setattr(principal.sys, "stdin", None)  # não embrulha a entrada e a saída do pytest
    monkeypatch.setattr(principal.sys, "stdout", None)
    monkeypatch.setattr(janela, "tem_webview2", lambda *a: False)
    criou = []
    monkeypatch.setattr(janela, "_criar_janela", lambda *a, **k: criou.append(1))
    codigo = principal.main(["--trava", f"Local\\MorriganPainelTeste{time.time_ns()}", "--espera", "0"])
    assert codigo == CODIGO_SEM_WEBVIEW2 and criou == []


def test_copiar_tenta_de_novo_se_a_area_estiver_ocupada(monkeypatch):
    c = _Clip()
    tentativas = []
    c.OpenClipboard = lambda _: tentativas.append(1) or (1 if len(tentativas) >= 3 else 0)
    monkeypatch.setattr(janela, "_cb", lambda: (c, c))
    monkeypatch.setattr(janela.time, "sleep", lambda s: None)
    assert janela.Api(None).copiar("oi") is True and len(tentativas) == 3


def test_instalador_nao_espera_filhos_do_webview2():
    from pathlib import Path
    s = (Path(janela.__file__).parents[2] / "ferramentas" / "instalar.ps1").read_text(encoding="utf-8-sig")
    bloco = s.split("Conferindo o WebView2", 1)[1].split("\nPasso ", 1)[0]
    assert "-Wait" not in bloco and "WaitForExit(" in bloco


# ----- menores depois da 0.4.0 -----

def test_copiar_sem_memoria_nao_apaga_o_que_voce_tinha(monkeypatch):
    c = _Clip()
    vazias, liberadas = [], []
    c.EmptyClipboard = lambda: vazias.append(1) or 1
    c.GlobalLock = lambda h: 0  # o Windows não deu a memória
    c.GlobalFree = lambda h: liberadas.append(h) or 0
    monkeypatch.setattr(janela, "_cb", lambda: (c, c))
    assert janela.Api(None).copiar("relatório") is False
    assert vazias == [] and len(liberadas) == 1 and not c.aberta


def test_copiar_texto_quebrado_da_pagina_nao_estoura():
    assert janela.Api(None).copiar("abc\ud800def") is False  # surrogate solto


def test_erro_ao_reiniciar_pelo_painel_vai_para_o_registro(tmp_path, caplog):
    import logging
    m = montar_morrigan(Config(), tmp_path)
    feito = threading.Event()

    def reiniciar(abrir_painel=False):
        feito.set()
        raise OSError("não achei o python")
    m.reiniciar = reiniciar
    with caplog.at_level(logging.ERROR):
        Atendente(m).atender({"pedido": "reiniciar", "id": 1})
        feito.wait(2)
        time.sleep(0.2)
    assert any("reiniciar" in r.getMessage() and r.exc_info for r in caplog.records)
