"""Compara modelos do Ollama nas mesmas frases: tempo, comando escolhido e resposta.

Uso: python ferramentas/teste_cerebro.py qwen3.5:2b qwen3.5:9b"""

from __future__ import annotations

import sys
import time

from morrigan.cerebro import Cerebro
from morrigan.config import carregar

FRASES = [
    "qual é a capital da França?",
    "bota uma música animada no youtube",
    "deixa o som mais baixinho",
    "me conta uma curiosidade curta sobre o espaço",
    "abre aquele programa de mandar mensagem, o discord",
    "quanto é 17 vezes 23?",
    "estou cansado, me dá uma dica rápida pra relaxar",
    "qual a previsão do tempo pra amanhã?",
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    modelos = sys.argv[1:] or [carregar().ollama_modelo]
    for modelo in modelos:
        cfg = carregar()
        cfg.ollama_modelo = modelo
        c = Cerebro(cfg)
        t0 = time.monotonic()
        c.aquecer()
        print(f"\n=== {modelo} (carregou em {time.monotonic() - t0:.1f}s) ===")
        ps = c.http.get("/api/ps").json().get("models", [])
        for m in ps:
            if m.get("name") == modelo:
                tot, vram = m.get("size", 0), m.get("size_vram", 0)
                print(f"memória: {tot / 1e9:.1f} GB, na placa: {100 * vram / tot if tot else 0:.0f}%")
        tempos = []
        for frase in FRASES:
            c.historico.clear()  # cada frase isolada
            t0 = time.monotonic()
            cmd, resp = c.pensar(frase)
            dt = time.monotonic() - t0
            tempos.append(dt)
            print(f"{dt:4.1f}s  {frase}\n       -> {cmd} | {resp}")
        print(f"média: {sum(tempos) / len(tempos):.1f}s")
        c.http.post("/api/generate", json={"model": modelo, "keep_alive": 0})  # libera a placa
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
