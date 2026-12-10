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
    RESERVADA: ("Assunto sério: responda curta (até 2 frases) e gentil, sem ironia nem humor, mesmo que seu jeito "
                "peça; acolha antes de aconselhar. Você não faz ligações."),
    ATENTA: "O pedido anterior não deu certo: seja clara e prática, sem piada; diga o que dá para fazer.",
    OBJETIVA: "Seja breve: uma frase, só o essencial.",
    ANALITICA: ("Pergunta técnica: responda com precisão e em ordem, sem ironia; até 3 frases. Explicação de como "
                "as coisas funcionam em geral é \"conversa\": responda você mesma."),
    DESCONTRAIDA: "",
}

# Risco à vida: só aqui ela fala do CVV (no hospital ou no luto, o 188 não é o caminho).
RISCO = ("Há risco à vida: com carinho, diga para ligar 188 agora (CVV, de graça, 24 horas) ou procurar alguém "
         "de confiança.")
_RISCO = re.compile(r"\b(?:suicid\w*|me matar|quero morrer|queria morrer|vontade de morrer|nao quero mais viver"
                    r"|me machucar|tirar (?:a )?minha (?:propria )?vida|acabar com (?:a )?minha vida)\b")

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
    r"\b(?:por que|como funciona|como (?:eu )?(?:configuro|instalo|resolvo|conserto|arrumo)|explica"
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


def risco(frase: str) -> bool:
    return bool(_RISCO.search(normalizar(frase)))


def linha(e: str, risco: bool = False) -> str:
    texto = LINHA.get(e, "")
    return f"{texto} {RISCO}" if e == RESERVADA and risco else texto
