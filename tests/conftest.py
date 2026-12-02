"""Comum a todos os testes."""

import pytest

from morrigan.config import Config

_init_original = Config.__init__


def _init_sobrio(self, *a, **k):
    _init_original(self, *a, **k)
    self.personalidade = "sobria"


@pytest.fixture(autouse=True)
def _personalidade_sobria(monkeypatch):
    # A suíte confere as frases exatas de sempre: roda na intensidade sóbria.
    # test_persona.py muda cfg.personalidade à mão.
    monkeypatch.setattr(Config, "__init__", _init_sobrio)
    monkeypatch.setenv("MORRIGAN_PERSONALIDADE", "sobria")  # para quem usa carregar()
