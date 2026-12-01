"""Mede as pausas dentro das suas frases (gravações do teste da sua voz) para escolher
quanto silêncio a Morrigan deve esperar antes de considerar que você terminou de falar.

Uso: python ferramentas/analisar_pausas.py [pasta das gravações]  (padrão: a mais recente real)"""

from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

import numpy as np

from morrigan.config import RAIZ, carregar
from morrigan.ouvido import QUADRO, TAXA

PASTA = RAIZ / ".cache" / "teste-voz"


def pasta_real_mais_recente() -> Path:
    for rel in sorted(PASTA.glob("relatorio-*.json"), reverse=True):
        if not json.loads(rel.read_text(encoding="utf-8"))["resumo"]["simulado"]:
            return PASTA / rel.stem.replace("relatorio-", "")
    raise SystemExit("Nenhum teste com a voz real encontrado (rode ferramentas\\testar_minha_voz.bat).")


def pausas(arq: Path, limiar: float) -> tuple[list[float], float, float]:
    """(pausas internas em s, duração da fala em s, silêncio no fim em s)."""
    with wave.open(str(arq)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    quadros = [a[i:i + QUADRO] for i in range(0, len(a) - QUADRO + 1, QUADRO)]
    fala = np.array([np.sqrt(np.mean(q ** 2)) >= limiar for q in quadros])
    if not fala.any():
        return [], 0.0, 0.0
    ini, fim = int(np.argmax(fala)), len(fala) - int(np.argmax(fala[::-1]))
    seq, atual = [], 0
    for f in fala[ini:fim]:
        if f:
            if atual:
                seq.append(atual * QUADRO / TAXA)
            atual = 0
        else:
            atual += 1
    return seq, (fim - ini) * QUADRO / TAXA, (len(fala) - fim) * QUADRO / TAXA


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else pasta_real_mais_recente()
    rel = json.loads((PASTA / f"relatorio-{pasta.name}.json").read_text(encoding="utf-8"))
    cfg = carregar()
    ruido = rel["resumo"].get("ruido_ambiente") or 150
    limiar_fala = cfg.limiar_fala or max(350.0, ruido * 3.0)
    limiar_fim = limiar_fala * 0.7  # o mesmo critério do Cortador para "silêncio"
    print(f"Gravações: {pasta.name} | ruído {ruido} | silêncio = abaixo de {limiar_fim:.0f}\n")
    todas = []
    frases = {i + 1: r["frase"] for i, r in enumerate(rel["resultados"])}
    for arq in sorted(pasta.glob("*.wav")):
        p, dur, fim = pausas(arq, limiar_fim)
        todas += p
        maior = max(p, default=0.0)
        print(f"{arq.stem}  fala {dur:4.1f}s  maior pausa {maior:4.2f}s  ({len(p)} pausas)  {frases.get(int(arq.stem), '')}")
    if not todas:
        print("Nenhuma pausa encontrada.")
        return 1
    v = np.array(todas)
    print(f"\nPausas dentro das frases: {len(v)}")
    for q in (50, 90, 95, 99, 100):
        print(f"  {q:3d}% das pausas são menores que {np.percentile(v, q):.2f}s")
    print(f"\nHoje a Morrigan espera {cfg.silencio_fim:.2f}s de silêncio para encerrar a fala.")

    # Prova de verdade: passa cada gravação pelo corte de falas e conta em quantos pedaços sai.
    from morrigan.ouvido import Cortador, FonteArquivo
    print("\nFrases inteiras com cada tempo de silêncio (1 pedaço = não cortou no meio):")
    menor_seguro = None
    for silencio in (0.8, 0.7, 0.6, 0.5, 0.45, 0.4, 0.35, 0.3):
        cfg.silencio_fim = silencio
        inteiras = 0
        arqs = sorted(pasta.glob("*.wav"))
        for arq in arqs:
            with wave.open(str(arq)) as w:
                a = np.frombuffer(w.readframes(w.getnframes()), np.int16)
            c = Cortador(cfg)
            c.ruido = ruido
            fonte, pedacos = FonteArquivo(a), 0
            while c.proxima_fala(fonte) is not None:
                pedacos += 1
            inteiras += pedacos == 1
        print(f"  {silencio:.2f}s: {inteiras}/{len(arqs)}")
        if inteiras == len(arqs):
            menor_seguro = silencio
    if menor_seguro:
        sugestao = round(menor_seguro + 0.15, 2)  # folga para hesitações da fala de improviso
        print(f"\nSugestão: silencio_fim = {sugestao} (menor tempo sem cortes + 0,15 s de folga)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
