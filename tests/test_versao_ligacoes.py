"""Aviso de versão nova ligado na bandeja, no painel e na Morrigan (sem internet nem janela de verdade)."""

from __future__ import annotations

import sys
import types
import webbrowser
from pathlib import Path

import pytest

from morrigan import config
from morrigan.config import Config
from morrigan.painel_atendente import Atendente

from falsos import montar_morrigan

RAIZ = Path(__file__).resolve().parent.parent
PAGINA = "https://github.com/Nidragnnar/Morrigan/releases/tag/v9.9.9"


class AvisoFalso:
    def __init__(self, nova=None):
        self.nova = nova


# ---------------------------------------------------------------- bandeja

@pytest.fixture
def pystray_falso(monkeypatch):
    """pystray de mentira: guarda os itens do menu para conferir (nenhum ícone aparece)."""
    itens = []

    class Item:
        def __init__(self, texto, acao, **k):
            self.texto, self.acao, self.k = texto, acao, k
            itens.append(self)

    class Menu:
        SEPARATOR = object()

        def __init__(self, *a):
            self.itens = a

    class Icon:
        def __init__(self, *a, **k):
            self.visible = True

        def run_detached(self):
            pass

        def stop(self):
            pass

    mod = types.ModuleType("pystray")
    mod.Icon, mod.Menu, mod.MenuItem = Icon, Menu, Item
    monkeypatch.setitem(sys.modules, "pystray", mod)
    return itens


def test_bandeja_mostra_baixar_so_com_versao_nova(pystray_falso, monkeypatch):
    from morrigan.bandeja import Bandeja
    nova = [None]
    abertos = []
    monkeypatch.setattr(webbrowser, "open", abertos.append)
    Bandeja(lambda: None, versao=lambda: nova[0])
    item = next(i for i in pystray_falso if callable(i.texto) and i.texto(None).startswith("Baixar"))
    assert item.k["visible"](item) is False
    nova[0] = ("9.9.9", PAGINA)
    assert item.k["visible"](item) is True and item.texto(None) == "Baixar a Morrigan 9.9.9"
    item.acao()
    assert abertos == [PAGINA]


# ---------------------------------------------------------------- painel

@pytest.fixture
def m(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ", tmp_path)
    return montar_morrigan(Config(), tmp_path)


def test_resumo_traz_a_versao_nova(m):
    a = Atendente(m)
    assert a.atender({"pedido": "resumo", "id": 1})["dados"]["versao_nova"] is None
    m.versao = AvisoFalso(("9.9.9", PAGINA))
    assert a.atender({"pedido": "resumo", "id": 1})["dados"]["versao_nova"] == {"versao": "9.9.9", "pagina": PAGINA}


def test_baixar_versao_abre_a_pagina(m, monkeypatch):
    abertos = []
    monkeypatch.setattr(webbrowser, "open", abertos.append)
    a = Atendente(m)
    r = a.atender({"pedido": "baixar_versao", "id": 1})
    assert not r["ok"] and abertos == []  # sem versão nova: recusa
    m.versao = AvisoFalso(("9.9.9", PAGINA))
    assert a.atender({"pedido": "baixar_versao", "id": 1})["ok"] and abertos == [PAGINA]


def test_pedido_e_opcao_conhecidos():
    from morrigan.painel.mensagens import validar_pedido
    from morrigan.painel.opcoes import OPCOES
    assert validar_pedido('{"pedido": "baixar_versao", "id": 3}') is not None
    assert validar_pedido('{"pedido": "baixar_versao", "id": 3, "url": "https://golpe.example"}') is None
    o = OPCOES["atualizacao.procurar"]
    assert (o.secao, o.chave, o.atributo, o.na_hora) == ("atualizacao", "procurar", "procurar_versao", True)
    assert o.valida(False) and not o.valida("sim")


def test_desligar_pelo_painel_vale_na_hora(m):
    a = Atendente(m)
    r = a.atender({"pedido": "config_mudar", "id": 1, "chave": "atualizacao.procurar", "valor": False})
    assert r["ok"] and r["dados"] == {"reiniciar": False} and m.cfg.procurar_versao is False


def test_pagina_tem_faixa_e_chave():
    html = (RAIZ / "morrigan/painel/web/index.html").read_text(encoding="utf-8")
    js = (RAIZ / "morrigan/painel/web/painel.js").read_text(encoding="utf-8")
    assert 'id="g-versao"' in html and 'data-chave="atualizacao.procurar"' in html
    assert "Avisar de versão nova" in html
    assert "pedir('baixar_versao')" in js and "versao_nova" in js


# ---------------------------------------------------------------- Morrigan, instalador e documentos

def test_app_liga_o_aviso():
    s = (RAIZ / "morrigan/app.py").read_text(encoding="utf-8")
    assert "AvisoVersao(" in s and 'RAIZ / "versao.json"' in s and "self.versao.iniciar()" in s
    sair = s.split("def _sair(self)", 1)[1].split("\n    def ", 1)[0]
    assert "versao" in sair and ".parar()" in sair


def test_config_toml_instalador_e_documentos():
    assert "[atualizacao]" in (RAIZ / "config.toml").read_text(encoding="utf-8")
    iss = (RAIZ / "ferramentas/morrigan.iss").read_text(encoding="utf-8-sig")
    assert r'Type: files; Name: "{app}\versao.json"' in iss
    leia = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "versão nova" in leia and "api.github.com" in leia
    assert "Avisar de versão nova" in (RAIZ / "GUIA.md").read_text(encoding="utf-8")


def test_bandeja_atualizar_menu(pystray_falso, monkeypatch):
    from morrigan.bandeja import Bandeja
    b = Bandeja(lambda: None, versao=lambda: None)
    chamadas = []
    b.icone.update_menu = lambda: chamadas.append(1)
    b.atualizar_menu()
    assert chamadas == [1]

    def quebra():
        raise RuntimeError("ícone sumiu")
    b.icone.update_menu = quebra
    b.atualizar_menu()  # bandeja com problema não derruba a Morrigan


def test_ligar_ou_desligar_pelo_painel_remonta_o_menu(m):
    class BandejaFalsa:
        n = 0

        def atualizar_menu(self):
            self.n += 1
    m.bandeja = BandejaFalsa()
    Atendente(m).atender({"pedido": "config_mudar", "id": 1, "chave": "atualizacao.procurar", "valor": False})
    assert m.bandeja.n == 1


def test_app_remonta_o_menu_da_versao():
    s = (RAIZ / "morrigan/app.py").read_text(encoding="utf-8")
    trecho = s.split("AvisoVersao(", 1)[1].split("self.versao.iniciar()", 1)[0]
    assert "ao_mudar=" in trecho and "atualizar_menu" in trecho


# ---------------------------------------------------------------- placa cheia não é jogo

@pytest.mark.parametrize("motivo, jogando", [
    ("jogo aberto: javaw", True), ("app em tela cheia", True), ("pedido", True),
    ("placa cheia (1.0 GB do cérebro na RAM comum)", False), ("", False),
])
def test_jogando_so_com_jogo_de_verdade(m, motivo, jogando):
    m.jogo.modo.ativo, m.jogo.modo.motivo = bool(motivo), motivo
    assert m.jogo.jogando is jogando


def test_aviso_de_versao_so_espera_jogo_de_verdade():
    s = (RAIZ / "morrigan" / "app.py").read_text(encoding="utf-8")
    assert "lambda: bool(self.jogo.jogando)" in s and "lambda: bool(self.jogo.ativo)," not in s
