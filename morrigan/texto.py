"""Texto falado: normalização e números por extenso. Sem dependências da Morrigan."""

from __future__ import annotations

import re
import unicodedata

NUMEROS = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5,
    "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12,
    "quinze": 15, "vinte": 20,
    "vinte e cinco": 25, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60,
    "setenta": 70, "setenta e cinco": 75, "oitenta": 80, "noventa": 90, "cem": 100,
}


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos e sem pontuação."""
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^\w\s%]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def resto_original(original: str, resto_norm: str) -> str:
    """Devolve o resto da frase com acentos e maiúsculas originais."""
    if not resto_norm:
        return ""
    palavras = original.split()
    for i in range(len(palavras)):
        candidato = " ".join(palavras[i:])
        if normalizar(candidato) == resto_norm:
            return candidato.lstrip(" ,.;:!?-")
    return resto_norm


def trecho_original(original: str, trecho_norm: str) -> str:
    """Acha o trecho (normalizado) dentro da frase original e devolve com acentos."""
    alvo = trecho_norm.split()
    if not alvo:
        return ""
    palavras = original.split()
    norm = [normalizar(p) for p in palavras]
    n = len(alvo)
    for i in range(len(palavras)):
        # Junta palavras do original até cobrir o trecho (uma palavra pode virar duas).
        juntas, j = [], i
        while j < len(palavras) and len(juntas) < n:
            juntas += norm[j].split()
            j += 1
        if juntas == alvo:
            return " ".join(palavras[i:j]).strip(" ,.;:!?-")
    return trecho_norm


def termo_da_frase(frase: str) -> str:
    """'bota uma música animada no youtube' -> 'musica animada'."""
    t = normalizar(frase)
    t = re.sub(r"\s+(?:no|na) (?:youtube|google|internet)$", "", t)
    t = re.sub(r"^(?:\w+)\s+(?:(?:um|uma|o|a|uns|umas|algum|alguma)\s+)?", "", t)
    return t or normalizar(frase)
