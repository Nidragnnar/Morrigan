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


# ----- "Eu gosto de café" -> "você gosta de café" (perguntas sobre o que guardar) -----

_PRONOMES = {"eu": "você", "meu": "seu", "minha": "sua", "meus": "seus", "minhas": "suas",
             "comigo": "com você", "mim": "você"}
# Verbos que não seguem a troca simples "-o" -> "-a" (ou que aparecem sem o "eu" antes).
_VERBOS = {"estou": "está", "tenho": "tem", "sou": "é", "vou": "vai", "faço": "faz", "quero": "quer",
           "posso": "pode", "sei": "sabe", "durmo": "dorme", "como": "come", "bebo": "bebe", "leio": "lê",
           "escrevo": "escreve", "vivo": "vive", "assisto": "assiste", "corro": "corre", "aprendo": "aprende",
           "odeio": "odeia", "prefiro": "prefere", "gosto": "gosta", "moro": "mora", "acordo": "acorda",
           "estava": "estava", "fui": "foi", "tive": "teve", "fiz": "fez", "comecei": "começou"}


def _conjugar(verbo: str) -> str:
    v = verbo.lower()
    if v in _VERBOS:
        return _VERBOS[v]
    if v.endswith("ei") and len(v) > 3:   # mudei -> mudou
        return v[:-2] + "ou"
    if v.endswith("o") and len(v) > 2:     # adoro -> adora, trabalho -> trabalha
        return v[:-1] + "a"
    return verbo


def segunda_pessoa(texto: str) -> str:
    """Troca a 1ª pessoa pela 2ª: pronomes sempre; o verbo logo depois de "eu" (ou no começo)."""
    palavras = texto.strip().rstrip(".").split()
    saida, depois_de_eu = [], False
    for i, p in enumerate(palavras):
        baixa = p.lower()
        if baixa in _PRONOMES:
            saida.append(_PRONOMES[baixa])
            depois_de_eu = baixa == "eu"
            continue
        if depois_de_eu and baixa == "me":
            saida.append("se")  # "eu me chamo" -> "você se chama"
            continue
        if depois_de_eu and baixa == "não":
            saida.append(p)
            continue
        if depois_de_eu or (i == 0 and baixa in _VERBOS):
            saida.append(_conjugar(p))
        else:
            saida.append(p)
        depois_de_eu = False
    frase = " ".join(saida)
    return frase[:1].lower() + frase[1:]


# Ditas por cima da Morrigan: só calam (não viram pedido; "para" sozinho não pausa a música).
_PARAR = re.compile(r"(?:para|pare|para de falar|pode parar|chega|ja chega|chega de falar|cala|cala a boca|calada"
                    r"|quieta|fica quieta|silencio|ta bom|ok|beleza|entendi|obrigad[oa])")


def ordem_de_parar(frase: str) -> bool:
    return _PARAR.fullmatch(normalizar(frase)) is not None


def parece_eco(ouvido: str, falado: str) -> bool:
    """O microfone pegou a própria voz dela? (≥ 2 palavras e ≥ 80% delas no que ela falava)."""
    palavras = [p for p in normalizar(ouvido).split() if len(p) >= 3]
    if len(palavras) < 2:
        return False
    dela = set(normalizar(falado).split())
    return sum(p in dela for p in palavras) >= 0.8 * len(palavras)
