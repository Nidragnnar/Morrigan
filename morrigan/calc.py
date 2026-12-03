"""Calculadora falada: 'quanto é 17 vezes 23', '15% de 230', 'raiz de 144'. Conta exata, sem o cérebro."""

from __future__ import annotations

import ast
import math
import operator
import re
import unicodedata

_PALAVRAS = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5,
    "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13,
    "quatorze": 14, "catorze": 14, "quinze": 15, "dezesseis": 16, "dezessete": 17, "dezoito": 18,
    "dezenove": 19, "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "cem": 100, "mil": 1000,
}
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def _sem_acento(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _numero_pt(m: re.Match) -> str:
    """'1.234,5' -> '1234.5'; '2,5' -> '2.5'; '1.000' -> '1000'; '2.5' -> '2.5'."""
    s = m.group(0)
    if "," in s:
        return s.replace(".", "").replace(",", ".")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        return s.replace(".", "")
    return s


def extrair(frase: str) -> str | None:
    """Converte a frase numa expressão ('17*23'). None se não for conta."""
    s = _sem_acento(frase).strip(" ?.!")
    # "vinte e três" costuma sair "20 e 3": junta (dezenas e centenas + unidade).
    s = re.sub(r"\b(\d*[1-9]0) e ([1-9])\b", lambda m: str(int(m.group(1)) + int(m.group(2))), s)
    s = re.sub(r"\b(\d*[1-9]00) e (\d{1,2})\b", lambda m: str(int(m.group(1)) + int(m.group(2))), s)
    # "quanto é" às vezes sai "conta": vale se vier conta + número.
    pede = re.search(r"\bquanto (?:e|da|fica|sao)\b|\bcalcul\w*\b|\bfaz (?:a|uma) conta\b|\bresultado de\b"
                     r"|\bconta\s+\d", s)
    tem_pct = re.search(r"\d+(?:[.,]\d+)?\s*(?:%|por cento) de\b", s)
    # Sem o "quanto é": só a frase inteira de raiz ou potência ("raiz de 144", "2 elevado a 10").
    # número em algarismos ou uma palavra só ("nove", "dezesseis")
    num = r"(?:\d+(?:[.,]\d+)?|" + "|".join(_PALAVRAS) + ")"
    so_conta = re.fullmatch(rf"raiz (?:quadrada )?de {num}|{num} (?:elevado (?:a|ao|na) {num}|ao quadrado|ao cubo)", s)
    if not (pede or tem_pct or so_conta):
        return None
    s = re.sub(r"^.*?\b(?:quanto (?:e|da|fica|sao)|calcul\w*|faz (?:a|uma) conta(?: de)?|resultado de|conta(?=\s+\d))\b", "", s)
    s = re.sub(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?", _numero_pt, s)
    for palavra, n in sorted(_PALAVRAS.items(), key=lambda x: -len(x[0])):
        s = re.sub(rf"\b{palavra}\b", str(n), s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|por cento) de\s*(\d+(?:\.\d+)?)", r"(\1/100*\2)", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|por cento)", r"(\1/100)", s)
    s = re.sub(r"\braiz (?:quadrada )?de\s*(\d+(?:\.\d+)?)", r"(\1**0.5)", s)
    s = re.sub(r"\bao quadrado\b", "**2", s)
    s = re.sub(r"\bao cubo\b", "**3", s)
    s = re.sub(r"\belevado (?:a|ao|na)\b", "**", s)
    s = re.sub(r"\bmultiplicado por\b|\bvezes\b|\bx\b|×", "*", s)
    s = re.sub(r"\bdividido por\b|\bsobre\b|÷", "/", s)
    s = re.sub(r"\bmais\b", "+", s)
    s = re.sub(r"\bmenos\b", "-", s)
    s = re.sub(r"\b(?:o|a|e|de|do|da)\b", " ", s)
    expr = re.sub(r"\s+", "", s)
    if not expr or re.search(r"[^\d.+\-*/()]", expr) or not re.search(r"\d", expr):
        return None
    return expr


def _avaliar(no):
    if isinstance(no, ast.Expression):
        return _avaliar(no.body)
    if isinstance(no, ast.Constant) and isinstance(no.value, (int, float)):
        return no.value
    if isinstance(no, ast.BinOp) and type(no.op) in _OPS:
        a, b = _avaliar(no.left), _avaliar(no.right)
        if isinstance(no.op, ast.Pow) and abs(b) > 100:
            raise ValueError("expoente grande demais")
        return _OPS[type(no.op)](a, b)
    if isinstance(no, ast.UnaryOp) and type(no.op) in _OPS:
        return _OPS[type(no.op)](_avaliar(no.operand))
    raise ValueError("expressão não permitida")


def calcular(expr: str) -> float:
    """Avalia só números e + - * / ** (sem eval)."""
    return _avaliar(ast.parse(expr, mode="eval"))


def falar_numero(x: float) -> str:
    """391.0 -> '391'; 34.5 -> '34,5'; 0.3333 -> '0,333'."""
    if isinstance(x, complex) or math.isnan(x) or math.isinf(x):
        raise ValueError("resultado inválido")
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    return f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def responder(expr: str) -> str:
    try:
        return f"Dá {falar_numero(calcular(expr))}."
    except ZeroDivisionError:
        return "Não dá para dividir por zero."
    except Exception:
        return "Não consegui fazer essa conta."
