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
                "peça; acolha antes de aconselhar. Sem bordões nem os exemplos do seu jeito; não finja ter vivido "
                "nada. Você não faz ligações."),
    ATENTA: "O pedido anterior não deu certo: seja clara e prática, sem piada; diga o que dá para fazer.",
    OBJETIVA: "Seja breve: uma frase, só o essencial.",
    ANALITICA: ("Pergunta técnica: responda com precisão e em ordem, sem ironia; até 3 frases. Explicação de como "
                "as coisas funcionam em geral é \"conversa\": responda você mesma."),
    DESCONTRAIDA: "",
}

# Risco à vida: só aqui ela fala do CVV (no hospital ou no luto, o 188 não é o caminho).
RISCO = ("Há risco à vida: com carinho, diga para ligar 188 agora (CVV, de graça, 24 horas) ou procurar alguém "
         "de confiança.")
# Rede fixa: se o cérebro não falou do 188 numa frase de risco, ela fala isto (não depende do modelo).
CVV = "Se puder, ligue 188, o CVV. É de graça e atende 24 horas."
# Ideação dita de vários jeitos; "morrer de rir", "me matar de estudar" e "Esquadrão Suicida" não contam.
_RISCO = re.compile(
    r"\b(?:suicidio|me suicidar|suicidar|(?:sou|estou|to|me sinto) suicida"
    r"|me matar(?! de)|(?:quero|queria|vontade de|melhor eu|to querendo|estou querendo|prefiro) morrer(?! de)"
    r"|nao quero mais viver|nao aguento mais viver|desisti de viver|sem vontade de viver|cansad[oa] de viver"
    r"|me machucar|me cortar|tirar (?:a )?minha (?:propria )?vida|acabar com (?:a )?minha vida|acabar com tudo"
    r"|(?:quero|queria) (?:sumir|desaparecer)|(?:nao vejo|sem) (?:mais )?sentido (?:em|na|no|pra|para)"
    r"|dormir e nao acordar|nao acordar mais|(?:se|que) eu nao existisse|melhor sem mim"
    r"|todos os remedios|os remedios todos|pular d[ao] (?:ponte|predio|janela|viaduto)|sentiria (?:a )?minha falta)\b")

_FAMILIA = r"(?:pai|mae|vo|avo|tio|tia|filh[oa]|irma[o]?|bebe|marido|esposa|mulher|namorad[oa]|amig[oa]|primo|prima)"
# Assunto sério (frase já normalizada: sem acento, minúscula). Na dúvida, gentileza (só perde o comentário).
_SERIO = re.compile(
    r"\b(?:morre[uo]|morreram|morte|faleceu|faleceram|falecimento|luto|velorio|enterro|enterr(?:aram|ar|amos)"
    r"|funeral|cemiterio|setimo dia"
    rf"|perdi (?:o|a|meu|minha) (?:{_FAMILIA}|emprego|trabalho|cachorr[oa]|gat[oa])|perdi o bebe|aborto"
    rf"|{_FAMILIA} (?:partiu|se foi)"
    r"|doenca|doente|cancer|tumor|hospital|internad[oa]|uti|diagnostico de|quimio\w*|biopsia|resultado do exame"
    r"|infarto|avc|derrame|passando mal|dor no peito"
    r"|ansiedade|ansios[oa]|depressao|deprimid[oa]|panico|crise de (?:panico|ansiedade|choro|depressao)"
    r"|terapia|psicolog[oa]|medo|gravida"
    r"|nao aguento mais|briguei|brigamos|briga feia|me separei|separacao|divorcio"
    r"|terminaram comigo|terminou comigo|terminei com|terminamos o (?:namoro|relacionamento|casamento)"
    r"|me largou|me deixou|demitid[oa]|desempregad[oa]|mandad[oa] embora|me mandaram embora"
    r"|acidente|violencia|abus\w*|assedi\w*|agredid[oa]|assalt\w*|roubad[oa]|me roubaram|me bateram|me bate"
    r"|apanhei|apanhando|bullying"
    r"|muito triste|to triste|estou triste|chor(?:ando|ei|ar|o)|(?:me sinto|me sentindo|estou|to|tao|muito) sozinh[oa]"
    r"|sinto (?:uma )?solidao|(?:to|ta|estou|esta) mal\b|me sentindo mal|na bad|arrasad[oa]|pessim[oa]|sofrendo)\b")

_FRUSTRADO = re.compile(r"\b(?:nao funcionou|nao deu certo|errado de novo|de novo nao|nao era isso|errou"
                        r"|voce nao entendeu|nao foi isso|ta errado|esta errado|nao e isso)\b")

_TECNICO = re.compile(
    r"\b(?:por que|como funciona|como (?:eu )?(?:configuro|instalo|resolvo|conserto|arrumo)|explica"
    r"|erro|bug|driver|placa de video|processador|memoria ram|ram|ssd|hd|disco|windows|roteador|wifi|internet lenta"
    r"|codigo|programa(?:r|cao)|python|script|diagnostico|lento|travando|travou|configura\w*|instala\w*)\b")


def escolher(frase: str, no_jogo: bool = False, objetividade: int = 2, falhou_antes: bool = False) -> str:
    t = normalizar(frase)
    if _SERIO.search(t) or _RISCO.search(t):  # "morri nesse chefe" e "mata o processo" não estão na lista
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
