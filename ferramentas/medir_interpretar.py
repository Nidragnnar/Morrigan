"""Mede quanto a Morrigan leva para entender uma frase (média sobre as frases de referência)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from morrigan.roteador import interpretar  # noqa: E402

FRASES = Path(__file__).resolve().parent.parent / "tests" / "dados" / "frases_referencia.txt"


def main() -> int:
    frases = FRASES.read_text(encoding="utf-8").splitlines()
    for f in frases:  # aquece (regex compiladas, imports tardios)
        interpretar(f)
    rodadas = []
    for _ in range(5):
        t0 = time.perf_counter()
        for f in frases:
            interpretar(f)
        rodadas.append((time.perf_counter() - t0) / len(frases) * 1000)
    print(f"{len(frases)} frases; média {min(rodadas):.3f} ms por frase (melhor de 5)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
