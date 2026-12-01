"""Gera a foto de referência do entendimento de frases (tests/dados/referencia_interpretar.json).

Rode só quando uma mudança no entendimento for intencional; o teste test_referencia compara com ela.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from morrigan.comandos import remover_ativacao  # noqa: E402
from morrigan.roteador import interpretar  # noqa: E402
from morrigan.config import Config  # noqa: E402

DADOS = Path(__file__).resolve().parent.parent / "tests" / "dados"


def main() -> int:
    palavras = Config().palavras_ativacao
    frases = (DADOS / "frases_referencia.txt").read_text(encoding="utf-8").splitlines()
    saida = []
    for frase in frases:
        _, resto = remover_ativacao(frase, palavras)
        cmd = interpretar(resto)
        d = None if cmd is None else asdict(cmd)
        if d is not None:
            d.pop("origem", None)
        saida.append({"frase": frase, "comando": d})
    (DADOS / "referencia_interpretar.json").write_text(
        json.dumps(saida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(saida)} frases gravadas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
