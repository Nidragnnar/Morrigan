"""Os módulos da Morrigan não podem depender uns dos outros em círculo (nem com import tardio)."""

import re
from pathlib import Path

PACOTE = Path(__file__).resolve().parent.parent / "morrigan"


def _grafo() -> dict[str, set[str]]:
    grafo = {}
    for arq in PACOTE.rglob("*.py"):
        nome = arq.relative_to(PACOTE).with_suffix("").as_posix().replace("/", ".")
        texto = arq.read_text(encoding="utf-8")
        usados = set(re.findall(r"^\s*from \.+([\w.]+) import", texto, re.M))
        usados |= {m for linha in re.findall(r"^\s*from \.+ import ([\w, ]+)", texto, re.M)
                   for m in (x.strip() for x in linha.split(",")) if (PACOTE / f"{m}.py").exists()}
        grafo[nome] = {u for u in usados if u != nome and u != "__init__"}
    return grafo


def _ciclo(grafo):
    estado = {}

    def visitar(n, caminho):
        estado[n] = 1
        for v in sorted(grafo.get(n, ())):
            if estado.get(v) == 1:
                return caminho + [n, v]
            if v not in estado:
                achado = visitar(v, caminho + [n])
                if achado:
                    return achado
        estado[n] = 2
        return None

    for n in sorted(grafo):
        if n not in estado:
            achado = visitar(n, [])
            if achado:
                return achado
    return None


def test_sem_import_circular():
    ciclo = _ciclo(_grafo())
    assert ciclo is None, " -> ".join(ciclo)


def test_agenda_nao_importa_executor():
    assert "executor" not in _grafo()["agenda"]
