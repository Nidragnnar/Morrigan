"""Interpreta a frase falada em um comando. Sem efeitos colaterais."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

from .texto import NUMEROS, normalizar  # noqa: F401 (reexportados)
from .texto import resto_original as _resto_original
from .texto import trecho_original as _trecho_original

# Ações conhecidas (as mesmas que o cérebro pode escolher).
ACOES = (
    "abrir", "fechar", "pasta", "volume_subir", "volume_descer", "volume_definir",
    "mudo", "som", "midia_pausar", "midia_proxima", "midia_anterior", "hora", "data",
    "pesquisar", "youtube", "bloquear", "desligar", "reiniciar", "cancelar_desligar",
    "area_de_trabalho", "encerrar", "lembrete", "timer_restante", "timer_cancelar",
    "digitar", "print", "clima", "agendar", "lembretes_listar",
    "memorizar", "memoria_listar", "memoria_esquecer", "tocando", "spotify", "resumo",
    "focar", "janela", "alternar_janela", "calcular", "cotacao", "noticias",
    "repetir", "voz_ajuste", "diagnostico", "reiniciar_morrigan", "tecla",
    "timer", "soneca", "datas", "nao_perturbe", "versao",
    "ler_selecao", "traduzir", "resumir", "converter", "pomodoro", "modo_jogo",
)

IDIOMAS = {"ingles": "inglês", "espanhol": "espanhol", "portugues": "português", "frances": "francês",
           "italiano": "italiano", "alemao": "alemão", "japones": "japonês", "chines": "chinês"}

# Teclas faladas: frase (sem acento) -> combinação para o keyboard.send.
TECLAS = {
    "enter": "enter", "da enter": "enter", "aperta enter": "enter", "envia": "enter", "manda": "enter",
    "esc": "esc", "aperta esc": "esc", "escape": "esc", "tab": "tab", "aperta tab": "tab",
    "espaco": "space", "aperta espaco": "space", "apaga": "backspace", "apaga isso": "backspace",
    "copia": "ctrl+c", "copiar": "ctrl+c", "cola": "ctrl+v", "colar": "ctrl+v",
    "recorta": "ctrl+x", "recortar": "ctrl+x", "desfaz": "ctrl+z", "desfazer": "ctrl+z",
    "refaz": "ctrl+y", "refazer": "ctrl+y", "salva": "ctrl+s", "salvar": "ctrl+s", "salva isso": "ctrl+s",
    "seleciona tudo": "ctrl+a", "selecionar tudo": "ctrl+a",
    "nova aba": "ctrl+t", "abre uma nova aba": "ctrl+t", "fecha a aba": "ctrl+w", "fecha essa aba": "ctrl+w",
    "proxima aba": "ctrl+tab", "aba anterior": "ctrl+shift+tab",
    "atualiza": "f5", "atualiza a pagina": "f5", "recarrega a pagina": "f5",
    "tela cheia": "f11", "volta a pagina": "alt+left", "pagina anterior": "alt+left",
    "rola pra baixo": "page down", "desce": "page down", "rola pra cima": "page up", "sobe": "page up",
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
    # Só para "agendar": hora "H:MM", dia ("hoje", "amanha", "depois", "sexta"...),
    # repetir ("diario"/"semanal") e período falado ("manha", "tarde", "noite", "madrugada").
    hora: str = ""
    dia: str = ""
    repetir: str = ""
    periodo: str = ""
    # De onde veio: "regra" (frase entendida aqui), "cerebro" ou "rotina".
    origem: str = "regra"


def remover_ativacao(texto: str, palavras: list[str]) -> tuple[bool, str]:
    """Diz se a frase começa chamando a Morrigan e devolve o resto (texto original)."""
    chamou, resto, _ = ativacao(texto, palavras)
    return chamou, resto


# O nome escrito certo (as outras grafias da config, como "morgan", são só "parecidas").
NOMES_CERTOS = frozenset({"morrigan", "morriga", "morrigao"})


def ativacao(texto: str, palavras: list[str]) -> tuple[bool, str, bool]:
    """(chamou, resto, o nome veio escrito certo)."""
    n = normalizar(texto)
    # "Ei, Morrigan" costuma sair escrito "E Morrigan".
    sem_saudacao = re.sub(r"^(?:oi|ei|e|em|e ai|ola|hey|ok)\s+", "", n)
    alvos = [normalizar(x) for x in palavras]
    for p in sorted(alvos, key=len, reverse=True):
        m = re.match(rf"^{re.escape(p)}\b\s*(.*)$", sem_saudacao)
        if m:
            return True, _resto_original(texto, m.group(1).strip()), p in NOMES_CERTOS
    # Tolerância: primeira palavra parecida com o nome ("morridao", "moriga").
    primeira, _, resto = sem_saudacao.partition(" ")
    if primeira.startswith("mo") and len(primeira) >= 6:
        if difflib.SequenceMatcher(None, primeira, "morrigan").ratio() >= 0.72:
            return True, _resto_original(texto, resto.strip()), primeira in NOMES_CERTOS
    return False, texto.strip(), False


def _numero(t: str) -> int | None:
    m = re.search(r"(\d{1,3})", t)
    if m:
        return max(0, min(100, int(m.group(1))))
    for nome in sorted(NUMEROS, key=len, reverse=True):
        if re.search(rf"\b{nome}\b", t):
            return NUMEROS[nome]
    return None


_UNIDADE = {"segundo": 1, "segundos": 1, "minuto": 60, "minutos": 60, "hora": 3600, "horas": 3600}
_NUM = r"\d+|" + "|".join(sorted(NUMEROS, key=len, reverse=True))


def duracao(t: str) -> int | None:
    """'1 hora e 30 minutos' -> 5400; 'meia hora' -> 1800. None se não houver."""
    total = 0
    for n, u in re.findall(rf"\b({_NUM})\s+(segundos?|minutos?|horas?)\b", t):
        total += (int(n) if n.isdigit() else NUMEROS[n]) * _UNIDADE[u]
    if re.search(r"\bmeia hora\b", t):
        total += 1800
    elif re.search(r"\bhoras? e meia\b", t):
        total += 1800
    return total or None


_DIAS = r"segunda|terca|quarta|quinta|sexta|sabado|domingo"
_NUM_HORA = r"\d{1,2}|" + "|".join(sorted((k for k, v in NUMEROS.items() if 0 < v <= 12), key=len, reverse=True))
_RE_HORA = re.compile(
    rf"(?<!daqui )\b(?:as|a|para as|pras|pra)\s+(?P<h>{_NUM_HORA})"  # "daqui a 20 minutos" não é hora
    r"(?:\s*h\s*(?P<m1>\d{2})?|\s+horas?(?:\s+e\s+(?P<m2>\d{1,2}|meia))?|\s+e\s+(?P<m3>\d{1,2}|meia)|\s+(?P<m4>\d{2})\b)?"
    r"(?:\s+minutos?)?"
    r"(?:\s+(?:da|de|na)\s+(?P<p>manha|tarde|noite|madrugada))?\b"
)
_RE_MEIO = re.compile(r"\b(?:ao |a |as )?(?P<x>meio dia|meia noite)(?:\s+e\s+(?P<m>\d{1,2}|meia))?\b")
_RE_REPETIR = re.compile(rf"\b(?:todo dia|todos os dias|diariamente)\b|\b(?:toda|todas as|todo|todos os)\s+(?P<d>{_DIAS})s?(?: feiras?)?\b")
_RE_DIA = re.compile(rf"\b(?P<d>depois de amanha|amanha|hoje)\b|\b(?:na |no |nesta |neste |proxima |proximo )?(?P<s>{_DIAS})(?: feira)?\b")
# "daqui a 2 dias", "em 3 dias", "dentro de uma semana": dia contado a partir de hoje.
_RE_DAQUI = re.compile(rf"\b(?:daqui a|daqui|em|dentro de)\s+(?P<n>{_NUM})\s+(?P<u>dias?|semanas?)\b")
_RE_VERBO = re.compile(r"\b(?:me )?(?:lembr\w*|avis\w*|acord\w*|despert\w*)(?: me)?\b|\b(?:coloc\w*|bot\w*|poe|cria\w*|marc\w*)?\s*(?:um |o meu |o |meu )?(?:alarme|despertador)\b(?: para| pra)?"
                        r"|\bnao me deix\w* esquecer\b")


MESES_NOMES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto",
               "setembro", "outubro", "novembro", "dezembro"]
FERIADOS = {
    "natal": "12-25", "vespera de natal": "12-24", "ano novo": "01-01", "reveillon": "12-31",
    "dia das criancas": "10-12", "independencia": "09-07", "tiradentes": "04-21", "finados": "11-02",
    "proclamacao da republica": "11-15", "dia do trabalho": "05-01", "dia dos namorados": "06-12",
    "halloween": "10-31", "dia de reis": "01-06",
}


def _data_falada(t: str) -> str:
    """'25 de dezembro' / 'natal' / 'primeiro de janeiro' -> 'MM-DD' ('' se não achar)."""
    for nome in sorted(FERIADOS, key=len, reverse=True):
        if re.search(rf"\b{nome}\b", t):
            return FERIADOS[nome]
    m = re.search(rf"\b(\d{{1,2}}|primeiro|{_NUM_HORA})\s+de\s+({'|'.join(MESES_NOMES)})\b", t)
    if m:
        dia = 1 if m.group(1) == "primeiro" else _num(m.group(1))
        mes = MESES_NOMES.index(m.group(2)) + 1
        if 1 <= dia <= 31:
            return f"{mes:02d}-{dia:02d}"
    m = re.search(r"\b(\d{1,2})/(\d{1,2})\b", t)
    if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(1)) <= 31:
        return f"{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return ""


def _prazo_do_lembrete(resto: str, d: re.Match) -> bool:
    """'daqui a 2 dias' é a data só no começo do pedido ou, com 'daqui'/'dentro de', no fim;
    no meio é parte do texto ('tomar o remédio em 3 dias seguidos')."""
    if not _RE_VERBO.sub(" ", resto[:d.start()]).split():
        return True
    return not resto[d.end():].split() and not d.group(0).startswith("em")


def _num(x: str | None) -> int:
    if not x:
        return 0
    if x == "meia":
        return 30
    return int(x) if x.isdigit() else NUMEROS[x]


def _agendar(t: str, original: str) -> Comando | None:
    """Lembretes e alarmes com hora marcada: 'me lembra amanhã às 9 de pagar a conta'."""
    if not _RE_VERBO.search(t):
        return None
    m = _RE_HORA.search(t)
    periodo = ""
    if m:
        h = _num(m.group("h"))
        mi = _num(m.group("m1") or m.group("m2") or m.group("m3") or m.group("m4"))
        periodo = m.group("p") or ""
        if periodo in ("tarde", "noite") and h < 12:
            h += 12
    else:
        m = _RE_MEIO.search(t)
        if not m:
            return None
        h = 12 if m.group("x") == "meio dia" else 0
        mi = _num(m.group("m"))
        periodo = "fixo"  # meio-dia/meia-noite não leva +12
    if h > 23 or mi > 59:
        return None
    resto = t[:m.start()] + " " + t[m.end():]
    repetir, dia = "", ""
    r = _RE_REPETIR.search(resto)
    if r:
        repetir = "semanal" if r.group("d") else "diario"
        dia = r.group("d") or ""
        resto = resto[:r.start()] + " " + resto[r.end():]
    elif (d := _RE_DAQUI.search(resto)) and not _RE_DIA.search(resto) and _prazo_do_lembrete(resto, d):
        dia = f"+{_num(d.group('n')) * (7 if d.group('u').startswith('semana') else 1)}"
        resto = resto[:d.start()] + " " + resto[d.end():]
    else:
        d = _RE_DIA.search(resto)
        if d:
            dia = {"depois de amanha": "depois", "amanha": "amanha", "hoje": "hoje"}.get(d.group("d") or "", d.group("s") or "")
            resto = resto[:d.start()] + " " + resto[d.end():]
    resto = _RE_VERBO.sub(" ", resto)
    resto = re.sub(r"\s+", " ", resto).strip()
    resto = re.sub(r"^(?:(?:de|da|do|para|pra|pro|que|e|o|a)\s+)+", "", resto)
    resto = re.sub(r"(?:\s+(?:de|da|do|para|pra|e))+$", "", resto).strip()
    texto = _trecho_original(original, resto) if resto else ""
    # periodo preenchido = hora já é exata (não supor "às 5" = 17h).
    return Comando("agendar", texto, hora=f"{h}:{mi:02d}", dia=dia, repetir=repetir, periodo=periodo)


def _limpar_alvo(t: str) -> str:
    t = re.sub(r"^(?:o|a|os|as|um|uma|meu|minha|pra mim|para mim)\s+", "", t.strip())
    t = re.sub(r"\s+(?:pra mim|para mim|por favor|agora)$", "", t)
    return t.strip()


V_ABRIR = r"(?:abr[ae]|abrir|inici[ae]|iniciar|execut[ae]|executar|lig(?:u[ae]|a) [oa]|rod[ae]|rodar|entr[ae] n[oa])"
V_FECHAR = r"(?:fech[aeo]|fechar|encerr[ae] o|encerr[ae] a|sai[ar]? d[oa]|mat[ae]|matar)"
