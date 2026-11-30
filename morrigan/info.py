"""Informações da internet: cotações (AwesomeAPI) e manchetes (RSS do g1). Sem chave, sem conta."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET

import httpx

MOEDAS = {"USD": ("o dólar", "o"), "EUR": ("o euro", "o"), "BTC": ("o bitcoin", "o"),
          "GBP": ("a libra", "a"), "ARS": ("o peso argentino", "o")}
RSS_NOTICIAS = "https://g1.globo.com/rss/g1/"


def reais_falado(v: float) -> str:
    """5.5582 -> '5 reais e 56 centavos'; 331696 -> '331 mil e 696 reais'."""
    if v >= 1000:
        mil, resto = divmod(round(v), 1000)
        return f"{mil} mil" + (f" e {resto} reais" if resto else " reais")
    reais, cent = int(v), round((v - int(v)) * 100)
    if cent == 100:
        reais, cent = reais + 1, 0
    texto = f"{reais} rea{'l' if reais == 1 else 'is'}"
    return texto + (f" e {cent} centavo{'s' if cent != 1 else ''}" if cent else "")


def cotacao(moeda: str = "") -> str:
    """moeda: 'USD', 'EUR', 'BTC'... ou '' para dólar e euro."""
    codigos = [moeda] if moeda else ["USD", "EUR"]
    pares = ",".join(f"{c}-BRL" for c in codigos)
    r = httpx.get(f"https://economia.awesomeapi.com.br/json/last/{pares}", timeout=10)
    r.raise_for_status()
    dados = r.json()
    frases = []
    for c in codigos:
        d = dados[f"{c}BRL"]
        nome = MOEDAS.get(c, (c, "o"))[0]
        var = float(d.get("pctChange") or 0)
        pct = f"{abs(var):.1f}".replace(".", ",")
        tend = "" if abs(var) < 0.1 else (f", subindo {pct}% hoje" if var > 0 else f", caindo {pct}% hoje")
        frases.append(f"{nome[0].upper() + nome[1:]} está em {reais_falado(float(d['bid']))}{tend}.")
    return " ".join(frases)


def preco_em_reais(codigo: str) -> float:
    """Quanto 1 unidade da moeda vale em reais ('USD' -> 5.55)."""
    r = httpx.get(f"https://economia.awesomeapi.com.br/json/last/{codigo}-BRL", timeout=10)
    r.raise_for_status()
    return float(r.json()[f"{codigo}BRL"]["bid"])


def manchetes(n: int = 3) -> list[str]:
    r = httpx.get(RSS_NOTICIAS, timeout=10, follow_redirects=True)
    r.raise_for_status()
    raiz = ET.fromstring(r.content)
    titulos = []
    for item in raiz.iter("item"):
        t = html.unescape((item.findtext("title") or "").strip())
        t = re.sub(r"\s+", " ", t)
        if t:
            titulos.append(t)
        if len(titulos) >= n:
            break
    return titulos


def noticias(n: int = 3) -> str:
    tit = manchetes(n)
    if not tit:
        return "Não achei notícias agora."
    return "Principais notícias do g1: " + " ".join(f"{t.rstrip('.')}." for t in tit)
