"""Estado comunicativo do turno (E3): como ela fala agora, por sinais fixos (sem gastar o cérebro).

Não são emoções, são estilos. Reservada > Atenta > Objetiva > Analítica > Descontraída (o de sempre)."""

from __future__ import annotations

import re

from .texto import normalizar

RESERVADA, ATENTA, OBJETIVA, ANALITICA, DESCONTRAIDA = "reservada", "atenta", "objetiva", "analitica", "descontraida"

# Quanto da chance de comentário das falas sobra em cada estado.
FATOR = {RESERVADA: 0.0, ATENTA: 0.0, OBJETIVA: 0.5, ANALITICA: 1.0, DESCONTRAIDA: 1.0}

# Uma linha no pedido ao cérebro (Descontraída não acrescenta nada: igual a antes).
LINHA = {
    RESERVADA: ("Assunto sério: responda curta e gentil, sem ironia nem humor, mesmo que seu jeito peça; "
                "acolha antes de aconselhar. Se houver risco à vida, sugira ligar 188 (CVV, de graça, 24 horas)."),
    ATENTA: "O pedido anterior não deu certo: seja clara e prática, sem piada; diga o que dá para fazer.",
    OBJETIVA: "Seja breve: uma frase, só o essencial.",
    ANALITICA: "Pergunta técnica: responda com precisão e em ordem, sem ironia; até 3 frases.",
    DESCONTRAIDA: "",
}

# Assunto sério (frase já normalizada: sem acento, minúscula). Na dúvida, gentileza.
_SERIO = re.compile(
    r"\b(?:morreu|morreram|morte|faleceu|faleceram|falecimento|luto|velorio|enterro|funeral"
    r"|doenca|doente|cancer|tumor|hospital|internad[oa]|uti|diagnostico de|quimioterapia"
    r"|ansiedade|ansios[oa]|depressao|deprimid[oa]|panico|crise de|terapia|psicolog[oa]"
    r"|suicid\w*|me matar|quero morrer|queria morrer|nao quero mais viver|me machucar|nao aguento mais"
    r"|briguei|brigamos|briga feia|me separei|separacao|divorcio|terminaram comigo|terminou comigo|termin(?:ei|amos)"
    r"|demitid[oa]|desempregad[oa]|perdi o emprego|acidente|violencia|abus\w*|assedi\w*|agredid[oa]"
    r"|muito triste|to triste|estou triste|chorando|chorei|sozinh[oa]|solidao|to mal|estou mal|me sentindo mal)\b")

_FRUSTRADO = re.compile(r"\b(?:nao funcionou|nao deu certo|errado de novo|de novo nao|nao era isso|errou"
                        r"|voce nao entendeu|nao foi isso|ta errado|esta errado|nao e isso)\b")

_TECNICO = re.compile(
    r"\b(?:por que|como funciona|como (?:eu )?(?:faco|configuro|instalo|resolvo|conserto|arrumo)|explica"
    r"|erro|bug|driver|placa de video|processador|memoria ram|ram|ssd|hd|disco|windows|roteador|wifi|internet lenta"
    r"|codigo|programa(?:r|cao)|python|script|diagnostico|lento|travando|travou|configura\w*|instala\w*)\b")


def escolher(frase: str, no_jogo: bool = False, objetividade: int = 2, falhou_antes: bool = False) -> str:
    t = normalizar(frase)
    if _SERIO.search(t):  # "morri nesse chefe" e "mata o processo" não estão na lista
        return RESERVADA
    if falhou_antes or _FRUSTRADO.search(t):
        return ATENTA
    if no_jogo or objetividade >= 3:
        return OBJETIVA
    if _TECNICO.search(t):
        return ANALITICA
    return DESCONTRAIDA


def linha(e: str) -> str:
    return LINHA.get(e, "")
