"""E6: os documentos que vão para os amigos conferidos por teste."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_versao_040():
    from morrigan import DATA_VERSAO, __version__
    assert __version__ == "0.4.0" and DATA_VERSAO == "2026-12-03"
    leia = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "Versão atual: **0.4.0**" in leia and "## Novidades da 0.4.0" in leia
    assert "0.4.0" in (RAIZ / "LEIA-ME.txt").read_text(encoding="utf-8")
