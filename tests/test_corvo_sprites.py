"""Sprites do corvo: folhas PNG dos quadros desenhados, redução sem borrar a borda (E5a)."""

from PIL import Image

from morrigan.corvo.sprites import ALTURA, ANIMACOES, COR_CHAVE, LARGURA, PE, arquivo, fator, quadros, reduzir


def _originais(nome):
    img = Image.open(arquivo(nome)).convert("RGBA")
    return [img.crop((i * LARGURA, 0, (i + 1) * LARGURA, ALTURA)) for i in range(ANIMACOES[nome])]


def test_todas_as_animacoes_existem():
    for nome, n in ANIMACOES.items():
        assert Image.open(arquivo(nome)).size == (LARGURA * n, ALTURA), nome


def test_cada_quadro_tem_corvo_e_alfa_sem_meio_termo():
    for nome in ANIMACOES:
        for i, q in enumerate(_originais(nome)):
            h = q.getchannel("A").histogram()
            assert sum(h[1:255]) == 0, (nome, i)
            assert h[255] >= 5000, (nome, i)


def test_pousado_com_os_pes_na_mesma_linha():
    # trocar de animação pousada não pode fazer o corvo "pular"
    fundos = {q.getchannel("A").getbbox()[3]
              for nome in ("parado", "cabeca", "falando", "ouvindo")
              for q in _originais(nome)}
    assert fundos == {PE}


def test_reduzir_sem_borrar_nem_furar():
    q = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    q.paste((*COR_CHAVE, 255), (20, 20, 80, 80))
    r = reduzir(q, 0.3)
    assert r.size == (30, 30)
    h = r.getchannel("A").histogram()
    assert sum(h[1:255]) == 0
    px = r.load()
    assert all(px[x, y][:3] != COR_CHAVE for x in range(30) for y in range(30) if px[x, y][3])


def test_quadros_reduzidos_e_espelhados():
    a = quadros("parado", 0.3)
    b = quadros("parado", 0.3, espelhar=True)
    assert len(a) == 4 and a[0].size == (round(LARGURA * 0.3), round(ALTURA * 0.3))
    assert a[0].transpose(Image.FLIP_LEFT_RIGHT).tobytes() == b[0].tobytes()


def test_fator():
    assert fator(2, 1.0) == 0.3 and fator(1, 1.5) == 0.2 * 1.5
    assert fator(9, 1.0) == 0.3 and fator(3, 0.5) == 0.4  # tamanho inválido e escala < 1
