"""Interpreta a frase falada em um comando. Sem efeitos colaterais."""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass

# Ações conhecidas (as mesmas que o cérebro pode escolher).
ACOES = (
    "abrir", "fechar", "pasta", "volume_subir", "volume_descer", "volume_definir",
    "mudo", "som", "midia_pausar", "midia_proxima", "midia_anterior", "hora", "data",
    "pesquisar", "youtube", "bloquear", "desligar", "reiniciar", "cancelar_desligar",
    "area_de_trabalho", "encerrar",
)

NUMEROS = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5,
    "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "quinze": 15, "vinte": 20,
    "vinte e cinco": 25, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60,
    "setenta": 70, "setenta e cinco": 75, "oitenta": 80, "noventa": 90, "cem": 100,
}

PASTAS = {
    "downloads": "Downloads", "download": "Downloads", "documentos": "Documents",
    "area de trabalho": "Desktop", "imagens": "Pictures", "fotos": "Pictures",
    "videos": "Videos", "musicas": "Music", "musica": "Music",
}


@dataclass(frozen=True)
class Comando:
    acao: str
    alvo: str = ""
    valor: int | None = None


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos e sem pontuação."""
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^\w\s%]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def remover_ativacao(texto: str, palavras: list[str]) -> tuple[bool, str]:
    """Diz se a frase começa chamando a Morrigan e devolve o resto."""
    n = normalizar(texto)
    sem_saudacao = re.sub(r"^(?:oi|ei|e ai|ola|hey|ok)\s+", "", n)
    alvos = [normalizar(x) for x in palavras]
    for p in sorted(alvos, key=len, reverse=True):
        m = re.match(rf"^{re.escape(p)}\b\s*(.*)$", sem_saudacao)
        if m:
            return True, m.group(1).strip()
    # Tolerância: primeira palavra parecida com o nome ("morridao", "moriga").
    primeira, _, resto = sem_saudacao.partition(" ")
    if primeira.startswith("mo") and len(primeira) >= 6:
        if difflib.SequenceMatcher(None, primeira, "morrigan").ratio() >= 0.72:
            return True, resto.strip()
    return False, n


def _numero(t: str) -> int | None:
    m = re.search(r"(\d{1,3})", t)
    if m:
        return max(0, min(100, int(m.group(1))))
    for nome in sorted(NUMEROS, key=len, reverse=True):
        if re.search(rf"\b{nome}\b", t):
            return NUMEROS[nome]
    return None


def _limpar_alvo(t: str) -> str:
    t = re.sub(r"^(?:o|a|os|as|um|uma|meu|minha|pra mim|para mim)\s+", "", t.strip())
    t = re.sub(r"\s+(?:pra mim|para mim|por favor|agora)$", "", t)
    return t.strip()


V_ABRIR = r"(?:abr[ae]|abrir|inici[ae]|iniciar|execut[ae]|executar|ligu[ae] o|rod[ae]|rodar|entr[ae] n[oa])"
V_FECHAR = r"(?:fech[aeo]|fechar|encerr[ae] o|encerr[ae] a|sai[ar]? d[oa]|mat[ae]|matar)"


def interpretar(texto: str) -> Comando | None:
    """Tenta entender a frase com regras fixas. None = deixa para o cérebro."""
    t = normalizar(texto)
    t = re.sub(r"\bpresquis", "pesquis", t)  # erro comum do reconhecimento
    t = re.sub(r"^(?:por favor|pfv|voce pode|pode|consegue|quero que voce|queria que voce)\s+", "", t)
    t = re.sub(r"\s+por favor$", "", t)
    if not t:
        return None

    # Encerrar a própria Morrigan.
    if re.fullmatch(r"(?:pode )?(?:encerrar|desligar|fechar|dormir|descansar)(?: a)?(?: morrigan| voce)?|tchau(?: morrigan)?|ate mais", t):
        return Comando("encerrar")

    # Desligar / reiniciar o PC (exigem confirmação no app).
    if re.search(r"cancel\w* (?:o )?(?:desligamento|reinicio|desligar)", t):
        return Comando("cancelar_desligar")
    if re.search(r"\b(?:deslig\w*|apag\w*)\b.*\b(?:pc|computador|maquina)\b", t):
        return Comando("desligar")
    if re.search(r"\breinici\w*\b.*\b(?:pc|computador|maquina)\b", t):
        return Comando("reiniciar")
    if re.search(r"\bbloque\w*\b.*\b(?:pc|computador|tela|maquina)\b", t):
        return Comando("bloquear")

    # Volume.
    if re.search(r"\b(?:tir[ae]|tirar) o som\b|\bmut\w*\b|\bsilenci\w*\b|\bsem som\b", t) and "desmut" not in t:
        return Comando("mudo")
    if re.search(r"\bdesmut\w*|\bvolt[ae] o som\b|\bativ\w* o som\b|\bliga o som\b", t):
        return Comando("som")
    if "volume" in t or re.search(r"\b(?:mais|menos) alto\b", t):
        n = _numero(t)
        if re.search(r"\b(?:aument\w*|sub\w*|mais alto|mais)\b", t):
            return Comando("volume_subir", valor=n or 10)
        if re.search(r"\b(?:diminu\w*|abaix\w*|baix\w*|reduz\w*|menos alto|menos)\b", t):
            return Comando("volume_descer", valor=n or 10)
        if n is not None:
            return Comando("volume_definir", valor=n)

    # Mídia.
    if re.search(r"\bproxima (?:musica|faixa|video)\b", t) or re.fullmatch(r"(?:proxima|pul\w*|avanc\w*)(?: (?:essa|esta|a|o)? ?(?:musica|faixa|video)?)?", t):
        return Comando("midia_proxima")
    if re.search(r"\b(?:musica|faixa) anterior\b|\bvolt[ae] a musica\b|\banterior\b", t):
        return Comando("midia_anterior")
    if re.fullmatch(r"(?:paus\w*|para|parar|continu\w*|play|toc\w*|retom\w*|despaus\w*)(?: (?:a|o)? ?(?:musica|video|som|midia|spotify))?", t):
        return Comando("midia_pausar")

    # Hora e data.
    if re.search(r"\bque horas\b|\bhoras sao\b|\bhora agora\b|\bme diz a hora\b", t):
        return Comando("hora")
    if re.search(r"\bque dia\b|\bdata de hoje\b|\bqual a data\b|\bdia e hoje\b", t):
        return Comando("data")

    # Área de trabalho.
    if re.search(r"\bminimiz\w* tudo\b|\bmostr\w* a area de trabalho\b", t):
        return Comando("area_de_trabalho")

    # YouTube e pesquisa.
    m = re.match(r"^(?:pesquis\w*|procur\w*|busc\w*|toc\w*|coloc\w*|bot\w*)\s+(.+?)\s+no youtube$", t)
    if m:
        return Comando("youtube", _limpar_alvo(m.group(1)))
    # "pesquisa no youtube [por] X" (X pode faltar: o app pergunta).
    m = re.match(r"^(?:pesquis\w*|procur\w*|busc\w*)\s+no youtube(?:\s+(?:por|sobre))?\s*(.*)$", t)
    if m:
        return Comando("youtube", _limpar_alvo(m.group(1)))
    if t in ("pesquisa", "pesquisar", "pesquisa no google", "faz uma pesquisa"):
        return Comando("pesquisar")
    m = re.match(r"^(?:pesquis\w*|procur\w*|busc\w*)(?: (?:no|na) (?:google|internet|web))?(?: (?:sobre|por))?\s+(.+?)(?: no google| na internet)?$", t)
    if m:
        return Comando("pesquisar", _limpar_alvo(m.group(1)))

    # Abrir pasta ou programa.
    m = re.match(rf"^{V_ABRIR}\s+(.+)$", t)
    if m:
        alvo = _limpar_alvo(m.group(1))
        alvo_pasta = re.sub(r"^(?:a )?pasta (?:de |do |da |dos |das )?", "", alvo)
        if alvo_pasta in PASTAS:
            return Comando("pasta", PASTAS[alvo_pasta])
        return Comando("abrir", alvo) if alvo else None
    m = re.match(rf"^{V_FECHAR}\s+(.+)$", t)
    if m:
        alvo = _limpar_alvo(m.group(1))
        return Comando("fechar", alvo) if alvo else None

    return None
