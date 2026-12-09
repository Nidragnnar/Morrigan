"""Comum a todos os testes."""

import pytest

from morrigan.config import Config

_init_original = Config.__init__


def _init_sobrio(self, *a, **k):
    _init_original(self, *a, **k)
    self.personalidade = "sobria"


def _nada(*a, **k):
    return None


@pytest.fixture(autouse=True)
def _sem_abrir_nada(monkeypatch):
    # Nenhum teste abre programa, site ou pasta de verdade (o "abre o bloco de notas" abria).
    import os
    import webbrowser

    from morrigan import pc
    monkeypatch.setattr(pc, "listar_apps", lambda: [])
    monkeypatch.setattr(pc, "abrir_app", _nada)
    monkeypatch.setattr(os, "startfile", _nada, raising=False)
    monkeypatch.setattr(webbrowser, "open", _nada)
    # E4: rotina pode desligar depois de confirmar; nenhum teste desliga, reinicia ou bloqueia o PC de verdade.
    monkeypatch.setattr(pc, "desligar", _nada)
    monkeypatch.setattr(pc, "bloquear", _nada)
    monkeypatch.setattr(pc, "cancelar_desligar", lambda: False)
    # Rotina pula o que já está feito: nenhum teste lê as janelas nem o volume de verdade.
    monkeypatch.setattr(pc, "janelas", lambda: [])
    monkeypatch.setattr(pc, "volume_atual", lambda: 50)


@pytest.fixture(autouse=True)
def _personalidade_sobria(monkeypatch):
    # A suíte confere as frases exatas de sempre: roda na intensidade sóbria.
    # test_persona.py muda cfg.personalidade à mão.
    monkeypatch.setattr(Config, "__init__", _init_sobrio)
    monkeypatch.setenv("MORRIGAN_PERSONALIDADE", "sobria")  # para quem usa carregar()


@pytest.fixture
def feitos(monkeypatch):
    """Troca todas as habilidades por uma que só anota o comando (E1: diálogos sem abrir nem desligar nada)."""
    from morrigan import habilidades
    from morrigan.habilidades.base import Habilidade
    lista = []
    todas = habilidades.acoes()

    def executar(c, ctx):
        lista.append(c)
        return "Feito."
    falsas = {a: Habilidade("falsa", (a,), executar=executar) for a in todas}
    monkeypatch.setattr(habilidades, "por_acao", lambda: falsas)
    return lista
