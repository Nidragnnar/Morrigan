"""Checagem da Morrigan recém-instalada (roda dentro da Sandbox, sem microfone nem placa de vídeo).

Grava resultados.json na pasta passada como argumento."""

from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path

resultados: list[dict] = []


def etapa(nome: str):
    def deco(fn):
        t0 = time.monotonic()
        try:
            detalhe = fn()
            ok = True
        except Exception as e:  # registra e segue para a próxima
            detalhe = f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=3)}"
            ok = False
        resultados.append({"etapa": nome, "ok": ok, "segundos": round(time.monotonic() - t0, 2),
                           "detalhe": str(detalhe)[:800]})
        print(f"[{'ok' if ok else 'FALHA'}] {nome} ({time.monotonic() - t0:.1f}s): {str(detalhe)[:200]}")
        return fn
    return deco


@etapa("importar a Morrigan")
def _():
    import morrigan
    import morrigan.app  # noqa: F401
    return f"versão {morrigan.__version__}"


@etapa("ler configuração")
def _():
    from morrigan.config import carregar
    c = carregar()
    return f"modelo={c.ollama_modelo} voz={c.motor_voz} cidade={c.cidade!r}"


@etapa("voz Piper sintetiza")
def _():
    from morrigan.config import carregar
    from morrigan.voz import Voz
    c = carregar()
    c.motor_voz = "piper"
    audio, taxa = Voz(c).sintetizar("Oi, eu sou a Morrigan.")
    assert len(audio) > taxa * 0.5, "áudio curto demais"
    return f"{len(audio) / taxa:.1f}s de fala"


@etapa("voz Kokoro sintetiza")
def _():
    from morrigan.config import carregar
    from morrigan.voz import Voz
    c = carregar()
    c.motor_voz = "kokoro"
    v = Voz(c)
    assert v._kokoro is not None, "Kokoro não carregou (caiu para a Piper)"
    audio, taxa = v.sintetizar("Oi, eu sou a Morrigan.")
    return f"{len(audio) / taxa:.1f}s de fala"


@etapa("reconhecimento de fala entende a voz")
def _():
    import numpy as np
    from morrigan.config import carregar
    from morrigan.ouvido import Transcritor
    from morrigan.voz import Voz
    c = carregar()
    c.motor_voz = "piper"
    audio, taxa = Voz(c).sintetizar("Morrigan, que horas são?")
    n = int(len(audio) * 16000 / taxa)
    a16 = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio) / 32768.0
    texto = Transcritor(c).transcrever(a16.astype(np.float32))
    assert "horas" in texto.lower(), texto
    return texto


@etapa("cérebro responde (Ollama)")
def _():
    from morrigan.cerebro import Cerebro
    from morrigan.config import carregar
    c = Cerebro(carregar())
    assert c.disponivel(), "Ollama não respondeu"
    t0 = time.monotonic()
    cmd, resp = c.pensar("qual é a capital da França?")
    return f"{time.monotonic() - t0:.1f}s -> {resp}"


@etapa("comandos e agenda")
def _():
    from morrigan.roteador import interpretar
    from morrigan.config import Config
    from morrigan.executor import Executor
    cfg = Config()
    cfg.personalidade = "sobria"  # sem comentário sorteado ("Fácil. Dá 391.")
    ex = Executor(cfg, [], perguntar=lambda p: "")
    ex.agenda.parar()
    conta = ex.executar(interpretar("quanto é 17 vezes 23"))
    assert conta == "Dá 391.", conta
    timer = ex.executar(interpretar("timer de 5 minutos"))
    return f"{conta} | {timer}"


@etapa("programas do Menu Iniciar")
def _():
    from morrigan import pc
    apps = pc.listar_apps()
    assert apps, "lista vazia"
    return f"{len(apps)} programas"


@etapa("ícone na bandeja")
def _():
    from morrigan.bandeja import Bandeja
    b = Bandeja(lambda: None)
    time.sleep(1)
    b.parar()
    return "criado e fechado"


saida = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
(saida / "resultados.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
falhas = [r["etapa"] for r in resultados if not r["ok"]]
print("FALHAS:", falhas or "nenhuma")
sys.exit(1 if falhas else 0)
