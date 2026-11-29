"""Leitura do config.toml com valores padrão."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


@dataclass
class Config:
    modo: str = "ambos"
    atalho: str = "ctrl+alt+m"
    palavras_ativacao: list[str] = field(default_factory=lambda: ["morrigan"])
    limiar_fala: int = 0
    silencio_fim: float = 0.8
    modelo_ouvido: str = "small"
    microfone: str = ""
    motor_voz: str = "piper"
    piper_modelo: Path = RAIZ / "vozes" / "pt_BR-faber-medium.onnx"
    piper_lentidao: float = 0.95
    windows_voz: str = "Maria"
    kokoro_modelo: Path = RAIZ / "vozes" / "kokoro-v1.0.int8.onnx"
    kokoro_vozes: Path = RAIZ / "vozes" / "voices-v1.0.bin"
    kokoro_voz: str = "pf_dora"
    kokoro_velocidade: float = 1.0
    # Ajustes falados ("fala mais devagar"): valem para todas as vozes.
    voz_velocidade: float = 1.0
    voz_volume: float = 1.0
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_modelo: str = "qwen3:8b"
    apelidos: dict[str, str] = field(default_factory=dict)
    cidade: str = ""


def salvar_valor(secao: str, chave: str, valor: float | str, caminho: Path | None = None) -> None:
    """Muda (ou cria) 'chave = valor' na [secao] do config.toml, sem mexer no resto nem nos comentários."""
    caminho = caminho or RAIZ / "config.toml"
    texto = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
    linha = f'{chave} = {valor!r}' if isinstance(valor, float) else f'{chave} = "{valor}"'
    linha = linha.replace("'", '"')
    m = re.search(rf"(?m)^\[{re.escape(secao)}\]\s*$", texto)
    if not m:
        texto = texto.rstrip("\n") + f"\n\n[{secao}]\n{linha}\n"
    else:
        prox = re.search(r"(?m)^\[", texto[m.end():])
        fim = m.end() + prox.start() if prox else len(texto)
        bloco = texto[m.end():fim]
        if re.search(rf"(?m)^{re.escape(chave)}\s*=", bloco):
            bloco = re.sub(rf"(?m)^{re.escape(chave)}\s*=.*$", linha, bloco)
        else:
            bloco = bloco.rstrip("\n") + f"\n{linha}\n\n"
        texto = texto[:m.end()] + bloco + texto[fim:]
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(texto, encoding="utf-8")
    tmp.replace(caminho)


def carregar(caminho: Path | None = None) -> Config:
    caminho = caminho or RAIZ / "config.toml"
    c = Config()
    if not caminho.exists():
        return c
    d = tomllib.loads(caminho.read_text(encoding="utf-8"))
    e, o, v, b = d.get("escuta", {}), d.get("ouvido", {}), d.get("voz", {}), d.get("cerebro", {})
    c.modo = e.get("modo", c.modo)
    c.atalho = e.get("atalho", c.atalho)
    c.palavras_ativacao = e.get("palavras_ativacao", c.palavras_ativacao)
    c.limiar_fala = int(e.get("limiar_fala", c.limiar_fala))
    c.silencio_fim = float(e.get("silencio_fim", c.silencio_fim))
    c.modelo_ouvido = o.get("modelo", c.modelo_ouvido)
    c.microfone = o.get("microfone", c.microfone)
    c.motor_voz = v.get("motor", c.motor_voz)
    if "piper_modelo" in v:
        p = Path(v["piper_modelo"])
        c.piper_modelo = p if p.is_absolute() else RAIZ / p
    c.piper_lentidao = float(v.get("piper_lentidao", c.piper_lentidao))
    c.windows_voz = v.get("windows_voz", c.windows_voz)
    for chave in ("kokoro_modelo", "kokoro_vozes"):
        if chave in v:
            p = Path(v[chave])
            setattr(c, chave, p if p.is_absolute() else RAIZ / p)
    c.kokoro_voz = v.get("kokoro_voz", c.kokoro_voz)
    c.kokoro_velocidade = float(v.get("kokoro_velocidade", c.kokoro_velocidade))
    c.voz_velocidade = float(v.get("velocidade", c.voz_velocidade))
    c.voz_volume = float(v.get("volume", c.voz_volume))
    c.ollama_url = b.get("url", c.ollama_url)
    c.ollama_modelo = b.get("modelo", c.ollama_modelo)
    c.apelidos = dict(d.get("apelidos", {}))
    c.cidade = d.get("clima", {}).get("cidade", c.cidade)
    return c
