"""Interpreta a frase falada em um comando. Sem efeitos colaterais."""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass, replace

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

NUMEROS = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5,
    "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12,
    "quinze": 15, "vinte": 20,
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
    # Só para "agendar": hora "H:MM", dia ("hoje", "amanha", "depois", "sexta"...),
    # repetir ("diario"/"semanal") e período falado ("manha", "tarde", "noite", "madrugada").
    hora: str = ""
    dia: str = ""
    repetir: str = ""
    periodo: str = ""


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos e sem pontuação."""
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^\w\s%]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _resto_original(original: str, resto_norm: str) -> str:
    """Devolve o resto da frase com acentos e maiúsculas originais."""
    if not resto_norm:
        return ""
    palavras = original.split()
    for i in range(len(palavras)):
        candidato = " ".join(palavras[i:])
        if normalizar(candidato) == resto_norm:
            return candidato.lstrip(" ,.;:!?-")
    return resto_norm


def _trecho_original(original: str, trecho_norm: str) -> str:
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


def remover_ativacao(texto: str, palavras: list[str]) -> tuple[bool, str]:
    """Diz se a frase começa chamando a Morrigan e devolve o resto (texto original)."""
    n = normalizar(texto)
    # "Ei, Morrigan" costuma sair escrito "E Morrigan".
    sem_saudacao = re.sub(r"^(?:oi|ei|e|em|e ai|ola|hey|ok)\s+", "", n)
    alvos = [normalizar(x) for x in palavras]
    for p in sorted(alvos, key=len, reverse=True):
        m = re.match(rf"^{re.escape(p)}\b\s*(.*)$", sem_saudacao)
        if m:
            return True, _resto_original(texto, m.group(1).strip())
    # Tolerância: primeira palavra parecida com o nome ("morridao", "moriga").
    primeira, _, resto = sem_saudacao.partition(" ")
    if primeira.startswith("mo") and len(primeira) >= 6:
        if difflib.SequenceMatcher(None, primeira, "morrigan").ratio() >= 0.72:
            return True, _resto_original(texto, resto.strip())
    return False, texto.strip()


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
    rf"\b(?:as|a|para as|pras|pra)\s+(?P<h>{_NUM_HORA})"
    r"(?:\s*h\s*(?P<m1>\d{2})?|\s+horas?(?:\s+e\s+(?P<m2>\d{1,2}|meia))?|\s+e\s+(?P<m3>\d{1,2}|meia)|\s+(?P<m4>\d{2})\b)?"
    r"(?:\s+minutos?)?"
    r"(?:\s+(?:da|de|na)\s+(?P<p>manha|tarde|noite|madrugada))?\b"
)
_RE_MEIO = re.compile(r"\b(?:ao |a |as )?(?P<x>meio dia|meia noite)(?:\s+e\s+(?P<m>\d{1,2}|meia))?\b")
_RE_REPETIR = re.compile(rf"\b(?:todo dia|todos os dias|diariamente)\b|\b(?:toda|todas as|todo|todos os)\s+(?P<d>{_DIAS})s?(?: feiras?)?\b")
_RE_DIA = re.compile(rf"\b(?P<d>depois de amanha|amanha|hoje)\b|\b(?:na |no |nesta |neste |proxima |proximo )?(?P<s>{_DIAS})(?: feira)?\b")
_RE_VERBO = re.compile(r"\b(?:me )?(?:lembr\w*|avis\w*|acord\w*|despert\w*)(?: me)?\b|\b(?:coloc\w*|bot\w*|poe|cria\w*|marc\w*)?\s*(?:um )?(?:alarme|despertador)\b(?: para| pra)?")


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


V_ABRIR = r"(?:abr[ae]|abrir|inici[ae]|iniciar|execut[ae]|executar|ligu[ae] o|rod[ae]|rodar|entr[ae] n[oa])"
V_FECHAR = r"(?:fech[aeo]|fechar|encerr[ae] o|encerr[ae] a|sai[ar]? d[oa]|mat[ae]|matar)"


def interpretar(texto: str) -> Comando | None:
    """Tenta entender a frase com regras fixas. None = deixa para o cérebro."""
    c = _interpretar(texto)
    # Devolve acentos ao termo de busca/programa: a Morrigan fala "música", não "musica".
    if c and c.alvo and c.acao in ("pesquisar", "youtube", "spotify", "abrir", "fechar", "focar"):
        c = replace(c, alvo=_trecho_original(texto, c.alvo))
    return c


def _interpretar(texto: str) -> Comando | None:
    texto_original = texto
    t = normalizar(texto)
    t = re.sub(r"\bpresquis", "pesquis", t)  # erro comum do reconhecimento
    t = re.sub(r"^(?:por favor|pfv|voce pode|pode|consegue|quero que voce|queria que voce)\s+", "", t)
    t = re.sub(r"\s+por favor$", "", t)
    if not t:
        return None

    # Encerrar a própria Morrigan.
    if re.fullmatch(r"(?:pode )?(?:encerrar|desligar|fechar|dormir|descansar)(?: a)?(?: morrigan| voce)?|tchau(?: morrigan)?|ate mais", t):
        return Comando("encerrar")

    # Contas: resolvidas aqui, exatas (o cérebro às vezes erra matemática).
    from .calc import extrair
    expr = extrair(texto_original)
    if expr:
        return Comando("calcular", expr)
    # Conversões: "10 milhas em quilômetros", "converte 100 dólares em reais".
    from .conversao import extrair as extrair_conversao
    conv = extrair_conversao(texto_original)
    if conv:
        valor, de, para = conv
        return Comando("converter", f"{valor}|{de}|{para}")

    # Pomodoro.
    m = re.search(r"\b(?:comec\w*|inici\w*|lig\w*|faz\w*|bot\w*|poe|coloc\w*)?\s*(?:um |o )?pomodoro\b(?:\s+de\s+(.+))?", t)
    if m and not re.search(r"\b(?:cancel\w*|para|parar|desliga\w*)\b", t):
        return Comando("pomodoro", valor=(duracao(m.group(1)) if m.group(1) else None) or 1500)

    # Cotações e notícias.
    m = re.search(r"\b(dolar|euro|bitcoin|libra|peso argentino)\b", t)
    if m and re.search(r"\b(?:quanto|cotacao|preco|valor|como (?:esta|ta))\b", t):
        return Comando("cotacao", {"dolar": "USD", "euro": "EUR", "bitcoin": "BTC", "libra": "GBP",
                                   "peso argentino": "ARS"}[m.group(1)])
    if re.search(r"\bcotac\w*\b|\bcomo (?:esta|ta)o? (?:o )?cambio\b", t):
        return Comando("cotacao")
    if re.search(r"\bnoticias?\b|\bmanchetes?\b|\bo que (?:esta )?acontec\w* (?:no mundo|no brasil|hoje)\b", t) \
            and not re.match(r"^(?:pesquis|procur|busc)", t):
        return Comando("noticias")

    # Resumo do dia: saudação sozinha ou pedido de resumo.
    if re.fullmatch(r"(?:(?:oi|ola|e ai)\s+)?(?:bom dia|boa tarde|boa noite)(?: morrigan)?", t) \
            or re.search(r"\bresumo do (?:dia|meu dia)\b|\bo que (?:eu )?tenho (?:pra|para) hoje\b|\bcomo (?:esta|e|vai ser) (?:o )?meu dia\b", t):
        return Comando("resumo")
    t = re.sub(r"^(?:bom dia|boa tarde|boa noite)\s+(?=\S)", "", t)  # "bom dia, abre o Chrome"

    # Memória: "lembra que eu ...", "meu nome é ...", "o que você sabe sobre mim", "esquece que ...".
    # "lembra que" às vezes sai "lembrei que" no reconhecimento.
    m = re.match(r"^(?:lembr(?:a|e|ei)|guard[ae]|anot[ae]|grav[ae]|memoriz[ae])(?: (?:se|ai|isso))?\s+(?:que|isso|disso)\s+(.+)$", t)
    if m:
        return Comando("memorizar", _trecho_original(texto_original, m.group(1)))
    m = re.match(r"^(?:o )?meu nome (?:e|eh)\s+(.+)$", t)
    if m:
        return Comando("memorizar", "Meu nome é " + _trecho_original(texto_original, m.group(1)))
    if re.search(r"\bo que (?:voce|vc) (?:sabe|lembra|guardou) (?:sobre|de) mim\b|\bo que (?:voce|vc) sabe de mim\b", t):
        return Comando("memoria_listar")
    m = re.match(r"^esquec\w*\s+(?:(tudo)(?: (?:sobre|de) mim)?|(?:que|o que|isso de|sobre)\s+(.+))$", t)
    if m:
        return Comando("memoria_esquecer", "tudo" if m.group(1) else _trecho_original(texto_original, m.group(2)))

    # Timers e lembretes.
    if re.search(r"\b(?:cancel\w*|para|parar|desliga\w*|encerr\w*) (?:o )?pomodoro\b", t):
        return Comando("timer_cancelar", "pomodoro")
    m = re.search(r"\bcancel\w* (?:o |os |a |as |todos os |todas as )?(timers?|lembretes?|alarmes?|cronometros?|tudo)\b"
                  r"(?:\s+(?:de|da|do|para|pra|pro|que)\s+(.+))?", t)
    if m:
        tipo, texto = m.group(1), (m.group(2) or "").strip()
        if texto:
            return Comando("timer_cancelar", _trecho_original(texto_original, texto))
        if tipo in ("lembretes", "tudo") or "todos" in t or "todas" in t:
            return Comando("timer_cancelar", "todos")
        return Comando("timer_cancelar", "proximo" if tipo == "lembrete" else "timers")
    if re.search(r"\bquanto (?:tempo )?falta\b", t):
        return Comando("timer_restante")
    if re.search(r"\b(?:quais|que) (?:sao )?(?:os |meus )?lembretes\b|\blist\w* (?:os |meus )?lembretes\b"
                 r"|\bo que (?:eu )?tenho (?:agendado|marcado)\b|^(?:meus )?lembretes$", t):
        return Comando("lembretes_listar")
    m = re.match(r"^(?:me )?(?:lembr\w*|avis\w*)(?: me)?\s+(?:daqui a|daqui|em|dentro de)\s+(.+)$", t)
    if m:
        seg = duracao(m.group(1))
        if seg:
            texto = re.split(r"\b(?:segundos?|minutos?|horas?|meia)\b", m.group(1))[-1]
            texto = re.sub(r"^\s*(?:e meia\s*)?(?:de|da|do|para|pra|que|pro)?\s*", "", texto).strip()
            return Comando("lembrete", _resto_original(texto_original, texto) if texto else "", seg)
    # Soneca logo depois de um aviso.
    m = re.fullmatch(r"(?:soneca|mais (.+)|adi\w*(?: (?:o|a|esse|essa|isso))?(?: (?:lembrete|alarme|aviso))?(?: (?:por|em|para daqui a|pra daqui a))?(?: (.+))?"
                     r"|(?:me )?(?:lembr\w*|avis\w*)(?: me)? de novo(?: (?:em|daqui a|daqui))?(?: (.+))?)", t)
    if m:
        resto = next((g for g in m.groups() if g), "")
        seg = duracao(resto) if resto else 300
        if seg or not resto:
            return Comando("soneca", valor=seg or 300)

    agendado = _agendar(t, texto_original)
    if agendado:
        return agendado
    # "time de 5 minutos": o reconhecimento costuma cortar o "r" de "timer".
    if re.search(r"\b(?:timer|time|temporizador|cronometro|alarme)\b", t) or re.match(r"^(?:marc\w*|cont\w*)\s", t):
        seg = duracao(t)
        if seg:
            # Nome opcional: "timer do arroz de 10 minutos" / "timer de 10 minutos pro bolo".
            prep = r"(?:d[oa]s?|pr[oa]s?|para (?:o|a)|pra (?:o|a))"
            m = re.search(rf"\b(?:timer|time|temporizador|cronometro|alarme)\s+({prep}\s+(?!\d)[a-z ]+?)\s+de\s+(?:\d|{_NUM})", t) \
                or re.search(rf"\b(?:segundos?|minutos?|horas?|meia)\s+({prep}\s+[a-z ]+)$", t)
            nome = _trecho_original(texto_original, m.group(1).strip()) if m else ""
            return Comando("timer", nome, seg)

    # Datas: "quantos dias faltam para o Natal", "que dia da semana cai 15 de dezembro".
    data = _data_falada(t)
    if data and re.search(r"\bquantos dias\b|\bfalta\w*\b", t):
        return Comando("datas", "dias", hora=data)
    if data and re.search(r"\bdia da semana\b|\bque dia cai\b|\bcai (?:numa|em que|que dia)\b", t):
        return Comando("datas", "semana", hora=data)

    # Não me perturbe.
    if re.fullmatch(r"(?:pode )?volt(?:a|ar)", t) or re.search(r"\b(?:pode voltar|desativ\w* o (?:nao perturbe|modo silencioso)|sai\w* do (?:nao perturbe|modo silencioso)|volta a me ouvir)\b", t):
        return Comando("nao_perturbe", valor=0)
    if re.search(r"\bnao (?:me )?perturb\w*\b|\bmodo silencioso\b|\bfica quiet\w*\b|\bsilencio total\b", t):
        return Comando("nao_perturbe", valor=duracao(t) or 3600)

    # Ditado: digita o texto falado (com acentos) na janela em foco.
    m = re.match(r"^(?:digit[ae]|digitar|escrev[ae]|escrever)\b\s*(.*)$", t)
    if m and m.group(1):
        return Comando("digitar", _resto_original(texto_original, m.group(1)))

    # Print e clima.
    if re.search(r"\b(?:tir\w*|faz\w*|bat\w*) (?:um |uma )?(?:print|captura|screenshot|foto da tela)\b|^print(?: da tela)?$", t):
        return Comando("print")
    if re.search(r"\b(?:clima|previsao do tempo|temperatura|vai chover|esta chovendo|como (?:esta|ta) o tempo|tempo (?:hoje|amanha|agora))\b", t):
        return Comando("clima", "amanha" if "amanha" in t else "hoje")

    # Texto selecionado: ler, traduzir, resumir.
    if re.fullmatch(r"(?:le|leia|ler|le pra mim|leia pra mim|le em voz alta)(?: (?:isso|isto|o texto(?: selecionado)?|o que (?:esta|ta) selecionado|esse texto|pra mim))*", t):
        return Comando("ler_selecao")
    m = re.match(r"^(?:traduz\w*|traduza)(?: (?:isso|isto|esse texto|o texto(?: selecionado)?))?(?: (?:para|pro|pra|em) (?:o )?(\w+))?$", t)
    if m:
        idioma = IDIOMAS.get(m.group(1) or "", "")
        if m.group(1) and not idioma:
            return None
        return Comando("traduzir", idioma)
    if re.fullmatch(r"(?:resum\w*|faz um resumo|faca um resumo)(?: (?:disso|isso|isto|desse texto|do texto(?: selecionado)?|pra mim))*", t):
        return Comando("resumir")

    # Teclas faladas ("aperta enter", "copia", "nova aba").
    tecla = re.sub(r"^(?:aperta|aperte|clica|pressiona)\s+(?:o |a |no |na )?(?:tecla )?(?=\S)", "aperta ", t)
    if tecla in TECLAS:
        return Comando("tecla", TECLAS[tecla])
    if tecla.startswith("aperta ") and tecla[7:] in TECLAS:
        return Comando("tecla", TECLAS[tecla[7:]])

    # Sobre a própria Morrigan: repetir, ajustar a voz, diagnóstico, reiniciar.
    if re.fullmatch(r"(?:repet\w*|repita|fala de novo|diz de novo|o que (?:voce )?(?:disse|falou)|nao entendi|como)(?: (?:por favor|de novo|isso|o que (?:voce )?disse))?", t):
        return Comando("repetir")
    m = re.search(r"\b(?:fal\w*|voz|fale)\b.*\bmais (devagar|lento|rapido|depressa|baixo|alto|baixinho)\b", t)
    if m:
        return Comando("voz_ajuste", {"lento": "devagar", "depressa": "rapido", "baixinho": "baixo"}.get(m.group(1), m.group(1)))
    if re.search(r"\b(?:sai\w*|desativ\w*|deslig\w*|tira\w*|acab\w*) (?:do |o |a )?modo (?:de )?jogo\b|\bacabei de jogar\b|\bparei de jogar\b", t):
        return Comando("modo_jogo", valor=0)
    if re.search(r"\bmodo (?:de )?jogo\b|\bvou jogar\b|\bvou comecar a jogar\b", t):
        return Comando("modo_jogo", valor=1)
    if re.search(r"\b(?:qual|que) (?:e )?(?:a )?(?:sua )?versao\b|\bversao da morrigan\b", t):
        return Comando("versao")
    if re.search(r"\bdiagnostic\w*\b|\bta tudo (?:bem|funcionando) com voce\b|\bteste (?:do|de) sistema\b|\bverific\w* (?:o )?sistema\b", t):
        return Comando("diagnostico")
    if re.fullmatch(r"(?:se )?reinici\w*(?: (?:voce|a morrigan|morrigan|se))?|recarreg\w* (?:a )?configurac\w*", t):
        return Comando("reiniciar_morrigan")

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

    # Janelas: a que está em foco, trocar e trazer um programa para a frente.
    m = re.fullmatch(r"(maximiz\w*|minimiz\w*|fech\w*)(?: (?:essa|esta|a|aquela) janela| isso| a janela| essa| esta)?", t)
    if m and (m.group(0) != m.group(1) or not m.group(1).startswith("fech")):
        modo = "maximizar" if m.group(1).startswith("maxim") else ("minimizar" if m.group(1).startswith("minim") else "fechar")
        return Comando("janela", modo)
    if re.search(r"\b(?:troc\w*|alter\w*|mud\w*) de janela\b|\bjanela anterior\b|^alt tab$", t):
        return Comando("alternar_janela")
    m = re.match(r"^(?:mud\w*|vai|v[aá]|volt\w*|troc\w*|alterna\w*|mostr\w*|traz\w*)\s+(?:para|pra|pro|no|na)\s+(?:o |a )?(.+)$", t)
    if m:
        return Comando("focar", _limpar_alvo(m.group(1)))

    # O que está tocando e Spotify.
    if re.search(r"\b(?:que|qual) (?:e )?(?:o nome (?:da|dessa|desta) |essa |esta )?musica(?: (?:e essa|e esta|esta tocando|ta tocando|tocando))?\b"
                 r"|\bo que (?:esta|ta) tocando\b|\bquem (?:canta|e o artista)\b", t) and not t.startswith(("toc", "pesquis", "procur")):
        return Comando("tocando")
    m = re.match(r"^(?:toc\w*|coloc\w*|bot\w*|pesquis\w*|procur\w*|busc\w*)\s+(.+?)\s+no spotify$", t)
    if m:
        return Comando("spotify", _limpar_alvo(m.group(1)))

    # YouTube e pesquisa.
    # O "no" às vezes some no reconhecimento: "toca lofi youtube".
    m = re.match(r"^(?:pesquis\w*|procur\w*|busc\w*|toc\w*|coloc\w*|bot\w*)\s+(.+?)\s+(?:no |na )?youtube$", t)
    if m and m.group(1) not in ("no", "na"):  # "pesquisa no youtube" sem termo: regra de baixo pergunta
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
