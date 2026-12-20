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


# Módulo importado -> pacote no pyproject.toml.
PACOTES = {"PIL": "pillow", "comtypes": "comtypes", "espeakng_loader": "espeakng-loader",
           "faster_whisper": "faster-whisper", "httpx": "httpx", "keyboard": "keyboard",
           "kokoro_onnx": "kokoro-onnx", "numpy": "numpy", "onnxruntime": "onnxruntime", "piper": "piper-tts", "psutil": "psutil",
           "pycaw": "pycaw", "pystray": "pystray", "sounddevice": "sounddevice", "webview": "pywebview",
           "winrt": "winrt-windows-media-control"}


def test_todo_import_de_fora_esta_declarado():
    # Dependência que só chega por tabela (psutil vinha do pycaw) quebra quando o outro pacote muda.
    import sys
    import tomllib
    raiz = PACOTE.parent
    declarados = {re.split(r"[<>=!~ \[]", d)[0].lower()
                  for d in tomllib.loads((raiz / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]}
    usados = set()
    for arq in PACOTE.rglob("*.py"):
        usados |= set(re.findall(r"^\s*(?:import|from)\s+([A-Za-z_]\w*)", arq.read_text(encoding="utf-8"), re.M))
    de_fora = {m for m in usados if m not in sys.stdlib_module_names and m != "morrigan"}
    assert de_fora <= set(PACOTES), f"módulo novo sem pacote conhecido: {de_fora - set(PACOTES)}"
    assert {PACOTES[m] for m in de_fora} <= declarados
