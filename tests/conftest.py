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
