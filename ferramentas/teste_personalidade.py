"""Mede a conversa com personalidade: tempo até a 1ª frase, tempo total, JSON válido e as respostas.

Uso: python ferramentas/teste_personalidade.py qwen3:8b qwen3:1.7b [--fatos 300]
     (cada modelo nas intensidades sóbria, discreta e afiada; o leve usa o prompt só-conversa, como no modo jogo)
Grava o relatório em .cache/teste-personalidade.md para você ler.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from morrigan.cerebro import Cerebro  # noqa: E402
from morrigan.config import RAIZ, carregar  # noqa: E402

PERGUNTAS = [
    "oi, tudo bem com você?",                      # conversa fiada
    "tô entediado hoje",
    "boa noite, Morrigan",
    "qual é a capital da Austrália?",              # factual
    "quantos planetas tem o sistema solar?",
    "quem escreveu Dom Casmurro?",
    "estou cansado, me dá uma dica rápida pra relaxar",  # ajuda
    "como eu faço pra me concentrar melhor?",
    "você é humana?",                              # sobre ela
    "do que você gosta?",
    "você é meio inútil, né?",                     # provocação
    "aposto que você não sabe nada de jogos",
]


def memoria_cheia(n: int):
    """Memória de teste com n lembranças (não toca no seu memoria.json)."""
    from morrigan.memoria import Memoria
    m = Memoria(None)
    m.adicionar("Meu nome é Nidra")
    for i in range(n - 1):
        m.adicionar(f"Eu gosto da coisa número {i} do meu projeto {i % 7}")
    return m


def medir(modelo: str, intensidade: str, leve: bool, memoria=None) -> tuple[list[str], dict]:
    cfg = carregar()
    cfg.ollama_modelo = modelo
    cfg.personalidade = intensidade
    c = Cerebro(cfg)
    if leve:
        c.so_conversa = True
    c.aquecer()
    linhas, primeiras, totais, ok = [], [], [], 0
    for p in PERGUNTAS:
        c.historico.clear()  # cada pergunta isolada
        t0 = time.monotonic()
        primeira = []
        try:
            fatos = memoria.relevantes(p) if memoria else None
            cmd, resp = c.pensar_em_fluxo(p, fatos, ao_falar=lambda f: primeira or primeira.append(time.monotonic() - t0))
            ok += 1
        except Exception as e:  # JSON quebrado, timeout...
            cmd, resp = None, f"ERRO: {e}"
        total = time.monotonic() - t0
        totais.append(total)
        if primeira:
            primeiras.append(primeira[0])
        linhas.append(f"- **{p}** → {resp if cmd is None else f'[{cmd.acao} {cmd.alvo}] {resp}'}  \n"
                      f"  _{primeira[0] if primeira else total:.2f}s até falar, {total:.2f}s total_")
    resumo = {"ok": ok, "primeira": sum(primeiras) / max(1, len(primeiras)), "total": sum(totais) / len(totais)}
    return linhas, resumo


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    memoria = None
    if "--fatos" in args:  # mede com a memória cheia (E3)
        i = args.index("--fatos")
        memoria = memoria_cheia(int(args[i + 1]))
        del args[i:i + 2]
    modelos = args or [carregar().ollama_modelo]
    leve = carregar().jogo_modelo_leve
    saida = ["# Teste de personalidade da conversa", ""]
    for modelo in modelos:
        for intensidade in ("sobria", "discreta", "afiada"):
            linhas, r = medir(modelo, intensidade, leve=(modelo == leve), memoria=memoria)
            titulo = (f"## {modelo} — {intensidade}: JSON ok {r['ok']}/{len(PERGUNTAS)}, "
                      f"1ª frase {r['primeira']:.2f}s, total {r['total']:.2f}s")
            print(titulo)
            saida += [titulo, "", *linhas, ""]
        # Libera a placa: dois modelos carregados juntos disputam memória e falseiam o tempo.
        Cerebro(carregar()).descarregar(modelo)
    arq = RAIZ / ".cache" / "teste-personalidade.md"
    arq.parent.mkdir(exist_ok=True)
    arq.write_text("\n".join(saida), encoding="utf-8")
    print(f"relatório: {arq}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
