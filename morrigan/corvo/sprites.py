"""Folhas de sprites do corvo: nomes, tamanhos e redução para a tela.

Os PNG vêm dos quadros desenhados para a Morrigan (ferramentas/montar_corvo.py
junta cada animação numa folha). Quadros lado a lado, corvo virado para a
direita, fundo transparente sem meio-termo (alfa 0 ou 255).
"""

from pathlib import Path

from PIL import Image

LARGURA, ALTURA = 380, 438          # quadro original (recorte comum a todos)
PE = 373                            # linha dos pés nas poses pousadas (abaixo é transparente)
COR_CHAVE = (255, 0, 255)           # magenta: vira transparente na janela
FATOR = {1: 0.2, 2: 0.3, 3: 0.4}    # tamanho pequeno/médio/grande a 100% de escala

# nome -> número de quadros
ANIMACOES = {
    "parado": 4,     # respira e pisca
    "cabeca": 4,     # vira a cabeça para trás e volta
    "voando": 6,     # bater de asas
    "decolando": 3,
    "pousando": 3,
    "ouvindo": 2,    # cabeça erguida, atento
    "falando": 3,    # bico abre e fecha
    "saindo": 4,     # sobe e vai embora
}

PASTA = Path(__file__).with_name("sprites")


def arquivo(nome: str) -> Path:
    return PASTA / f"{nome}.png"


def fator(tamanho: int, escala: float) -> float:
    """Quanto reduzir o quadro original: tamanho escolhido × escala do monitor."""
    return FATOR.get(tamanho, FATOR[2]) * max(escala, 1.0)


def reduzir(img: Image.Image, f: float) -> Image.Image:
    """Reduz sem borrar a borda: cor suavizada, alfa só 0 ou 255."""
    img = img.convert("RGBA")
    tam = (max(1, round(img.width * f)), max(1, round(img.height * f)))
    cor = img.resize(tam, Image.LANCZOS)
    alfa = img.getchannel("A").resize(tam, Image.BOX).point(lambda v: 255 if v >= 128 else 0)
    cor.putalpha(alfa)
    # nenhum pixel do corvo pode cair exatamente na cor-chave (viraria furo)
    px = cor.load()
    for y in range(tam[1]):
        for x in range(tam[0]):
            r, g, b, a = px[x, y]
            if a and (r, g, b) == COR_CHAVE:
                px[x, y] = (254, 0, 254, 255)
    return cor


def quadros(nome: str, f: float, espelhar: bool = False) -> list[Image.Image]:
    """Quadros de uma animação, reduzidos (e virados para a esquerda se pedido)."""
    folha = Image.open(arquivo(nome))
    lista = []
    for i in range(ANIMACOES[nome]):
        q = reduzir(folha.crop((i * LARGURA, 0, (i + 1) * LARGURA, ALTURA)), f)
        lista.append(q.transpose(Image.FLIP_LEFT_RIGHT) if espelhar else q)
    return lista
