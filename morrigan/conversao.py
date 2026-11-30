"""Conversão de unidades (exata, local) e de moedas (cotação da AwesomeAPI)."""

from __future__ import annotations

import re

from .comandos import normalizar

# nome falado (sem acento) -> (grandeza, fator para a unidade base, plural falado, singular falado)
UNIDADES: dict[str, tuple[str, float, str, str]] = {}


def _u(grandeza: str, fator: float, plural: str, singular: str, *nomes: str) -> None:
    for n in nomes:
        UNIDADES[n] = (grandeza, fator, plural, singular)


_u("comprimento", 1000, "quilômetros", "quilômetro", "quilometro", "quilometros", "km")
_u("comprimento", 1, "metros", "metro", "metro", "metros", "m")
_u("comprimento", 0.01, "centímetros", "centímetro", "centimetro", "centimetros", "cm")
_u("comprimento", 0.001, "milímetros", "milímetro", "milimetro", "milimetros", "mm")
_u("comprimento", 1609.344, "milhas", "milha", "milha", "milhas")
_u("comprimento", 0.3048, "pés", "pé", "pe", "pes")
_u("comprimento", 0.0254, "polegadas", "polegada", "polegada", "polegadas")
_u("comprimento", 0.9144, "jardas", "jarda", "jarda", "jardas")
_u("massa", 1000, "quilos", "quilo", "quilo", "quilos", "quilograma", "quilogramas", "kg")
_u("massa", 1, "gramas", "grama", "grama", "gramas", "g")
_u("massa", 453.59237, "libras", "libra", "libra", "libras", "lb")
_u("massa", 28.349523125, "onças", "onça", "onca", "oncas")
_u("massa", 1_000_000, "toneladas", "tonelada", "tonelada", "toneladas")
_u("volume", 1, "litros", "litro", "litro", "litros", "l")
_u("volume", 0.001, "mililitros", "mililitro", "mililitro", "mililitros", "ml")
_u("volume", 3.785411784, "galões", "galão", "galao", "galoes")
_u("volume", 0.24, "xícaras", "xícara", "xicara", "xicaras")
_u("velocidade", 1, "quilômetros por hora", "quilômetro por hora", "quilometros por hora", "quilometro por hora", "km h", "km por hora")
_u("velocidade", 1.609344, "milhas por hora", "milha por hora", "milhas por hora", "milha por hora", "mph")
_u("temperatura", 0, "graus Celsius", "grau Celsius", "celsius", "graus celsius", "grau celsius", "centigrados")
_u("temperatura", 0, "graus Fahrenheit", "grau Fahrenheit", "fahrenheit", "graus fahrenheit", "grau fahrenheit")

MOEDAS = {"real": "BRL", "reais": "BRL", "dolar": "USD", "dolares": "USD", "euro": "EUR", "euros": "EUR",
          "libra esterlina": "GBP", "libras esterlinas": "GBP", "bitcoin": "BTC", "bitcoins": "BTC",
          "peso argentino": "ARS", "pesos argentinos": "ARS"}
NOME_MOEDA = {"BRL": "reais", "USD": "dólares", "EUR": "euros", "GBP": "libras", "BTC": "bitcoins", "ARS": "pesos"}

_NOMES = sorted([*UNIDADES, *MOEDAS], key=len, reverse=True)
_RE_NOME = "|".join(re.escape(n) for n in _NOMES)
_NUMERO = r"\d+(?:virgula\d+)?"


def _num(s: str) -> float:
    return float(s.replace("virgula", "."))


def extrair(frase: str) -> tuple[float, str, str] | None:
    """'converte 10 milhas em quilômetros' -> (10.0, 'milhas', 'quilometros'). Só nomes conhecidos."""
    # A normalização apaga pontuação: protege a casa decimal ("2,5" e "2.5") com uma palavra.
    frase = re.sub(r"(\d),(\d)", r"\1virgula\2", frase)
    frase = re.sub(r"(\d)\.(\d{1,2})\b", r"\1virgula\2", frase)  # 3 dígitos depois do ponto = milhar
    t = normalizar(frase)
    t = re.sub(r"(\d) (\d{3})\b", r"\1\2", t)  # "1.000" virou "1 000" -> "1000"
    padroes = [
        rf"(?:convert\w*|quanto (?:e|da|sao|fica\w*|vale\w*|custa\w*))?\s*(?P<n>{_NUMERO})\s*(?P<a>{_RE_NOME})\s+(?:em|para|pra|pro|no|na|nos|nas)\s+(?P<b>{_RE_NOME})\b",
        rf"\bquant[oa]s?\s+(?P<b>{_RE_NOME})\s+(?:sao|tem|da|dao|cabem em|equivale\w* a|e|vale\w*)\s+(?P<n>{_NUMERO})\s*(?P<a>{_RE_NOME})\b",
    ]
    for p in padroes:
        m = re.search(p, t)
        if m and m.group("a") != m.group("b"):
            return _num(m.group("n")), m.group("a"), m.group("b")
    return None


def _falar(x: float) -> str:
    if abs(x) >= 100 or abs(x - round(x)) < 0.005:
        return f"{round(x):,}".replace(",", ".") if abs(x) >= 10000 else str(round(x))
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def converter(valor: float, de: str, para: str, cotacao=None) -> str:
    """Frase com o resultado. cotacao(codigo) -> preço em reais (só para moedas)."""
    if de in MOEDAS and para in MOEDAS:
        a, b = MOEDAS[de], MOEDAS[para]
        if cotacao is None:
            raise ValueError("sem cotação")
        em_reais = valor * (1.0 if a == "BRL" else cotacao(a))
        resultado = em_reais / (1.0 if b == "BRL" else cotacao(b))
        valor_txt = f"{valor:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        if b == "BRL":
            from .info import reais_falado
            destino = reais_falado(resultado)  # "555 reais e 82 centavos"
        else:
            destino = f"{_falar(resultado)} {NOME_MOEDA[b]}"
        return f"{valor_txt} {NOME_MOEDA[a]} dão {destino}, pela cotação de agora."
    if de not in UNIDADES or para not in UNIDADES:
        return "Não sei converter isso."
    (ga, fa, pl_a, sg_a), (gb, fb, pl_b, sg_b) = UNIDADES[de], UNIDADES[para]
    if ga != gb:
        return "Essas unidades não combinam."
    if ga == "temperatura":
        c = valor if "celsius" in de or "centigrado" in de else (valor - 32) * 5 / 9
        resultado = c if "celsius" in para or "centigrado" in para else c * 9 / 5 + 32
    else:
        resultado = valor * fa / fb
    res_txt = _falar(resultado)
    nome_a = sg_a if valor == 1 else pl_a
    nome_b = sg_b if res_txt == "1" else pl_b
    return f"{_falar(valor)} {nome_a} {'dá' if valor == 1 else 'dão'} {res_txt} {nome_b}."
