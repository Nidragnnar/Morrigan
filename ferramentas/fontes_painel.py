"""Baixa as fontes do painel (licença OFL) do repositório google/fonts para morrigan/painel/web/fontes.

Só precisa rodar de novo para trocar de fonte: os arquivos vão para o git.
Uso: uv run python ferramentas/fontes_painel.py
"""

from __future__ import annotations

import urllib.request

from morrigan.painel.janela import PAGINA

BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
DESTINO = PAGINA.parent / "fontes"
# arquivo no google/fonts -> nome aqui
ARQUIVOS = {
    "imfellenglish/IMFeENrm28P.ttf": "IMFellEnglish-Regular.ttf",
    "imfellenglish/IMFeENit28P.ttf": "IMFellEnglish-Italic.ttf",
    "imfellenglish/OFL.txt": "OFL-IMFellEnglish.txt",
    "alegreya/Alegreya[wght].ttf": "Alegreya[wght].ttf",
    "alegreya/Alegreya-Italic[wght].ttf": "Alegreya-Italic[wght].ttf",
    "alegreya/OFL.txt": "OFL-Alegreya.txt",
    "alegreyasans/AlegreyaSans-Regular.ttf": "AlegreyaSans-Regular.ttf",
    "alegreyasans/AlegreyaSans-Medium.ttf": "AlegreyaSans-Medium.ttf",
    "alegreyasans/OFL.txt": "OFL-AlegreyaSans.txt",
}


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    for origem, nome in ARQUIVOS.items():
        url = BASE + urllib.request.quote(origem)
        with urllib.request.urlopen(url, timeout=30) as r:
            dados = r.read()
        (DESTINO / nome).write_bytes(dados)
        print(f"{nome}: {len(dados) // 1024} KB")


if __name__ == "__main__":
    main()
