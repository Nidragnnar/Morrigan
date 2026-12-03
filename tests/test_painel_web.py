"""Painel (E5b): os arquivos da página (fontes, licenças, HTML, CSS, JS) estão no lugar."""

from morrigan.painel.janela import PAGINA

WEB = PAGINA.parent
FONTES = ("IMFellEnglish-Regular.ttf", "IMFellEnglish-Italic.ttf", "Alegreya[wght].ttf",
          "Alegreya-Italic[wght].ttf", "AlegreyaSans-Regular.ttf", "AlegreyaSans-Medium.ttf")
LICENCAS = ("OFL-IMFellEnglish.txt", "OFL-Alegreya.txt", "OFL-AlegreyaSans.txt")


def test_fontes_e_licencas_presentes():
    pasta = WEB / "fontes"
    for nome in FONTES:
        dados = (pasta / nome).read_bytes()
        assert dados[:4] in (b"\x00\x01\x00\x00", b"true"), nome  # TTF de verdade, não uma página de erro
    for nome in LICENCAS:
        assert "SIL OPEN FONT LICENSE" in (pasta / nome).read_text(encoding="utf-8").upper(), nome
