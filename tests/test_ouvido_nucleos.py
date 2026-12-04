"""Reconhecimento de fala usa todos os núcleos reais do processador (medido: 1,98 s -> 1,55 s, mesmo acerto)."""

import sys
import types

import pytest

from morrigan import ouvido
from morrigan.config import Config


@pytest.mark.parametrize("reais, logicos, esperado", [
    (6, 12, 6),        # Ryzen 5 5600G
    (None, 8, 4),      # o Windows não informou os reais: metade dos lógicos
    (None, None, 4),   # não sei nada: 4, como era antes
    (1, 2, 2),         # nunca menos que 2
])
def test_nucleos_reais(monkeypatch, reais, logicos, esperado):
    import psutil
    monkeypatch.setattr(psutil, "cpu_count", lambda logical=True: logicos if logical else reais)
    assert ouvido.nucleos_reais() == esperado


def test_transcritor_usa_os_nucleos(monkeypatch):
    criado = {}

    class ModeloFalso:
        def __init__(self, nome, **k):
            criado.update(k, nome=nome)
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=ModeloFalso))
    monkeypatch.setattr(ouvido, "nucleos_reais", lambda: 6)
    ouvido.Transcritor(Config())
    assert criado["cpu_threads"] == 6 and criado["nome"] == "small"
