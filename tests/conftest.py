"""Comum a todos os testes."""

import pytest

from morrigan.config import Config


@pytest.fixture(autouse=True)
def _personalidade_sobria(monkeypatch):
    # A suíte confere as frases exatas de sempre: roda na intensidade sóbria.
    # test_persona.py muda cfg.personalidade à mão.
    monkeypatch.setattr(Config, "personalidade", "sobria", raising=False)
