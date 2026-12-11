"""Memória da Morrigan: o que você contou (salvo em memoria.json, só no seu PC).

Cada lembrança tem um assunto. Para cada pergunta, só as relevantes vão para o cérebro
(busca por palavras em comum, sem acento, e todas as do projeto ou pessoa citado). Formato v3:
{"versao": 3, "fatos": [{texto, assunto, quando, origem: {via, frase, quando}, tipo, validade?, entidades}],
 "recusados": [...], "sugestoes_pausadas_ate": "AAAA-MM-DD", "sugestoes": {"dia": "AAAA-MM-DD", "n": 0}}
A v3 só acrescenta campos (a v2 lê o arquivo novo). Formatos antigos são convertidos ao abrir, com cópia
em memoria.json.v2.bak."""

from __future__ import annotations

import json
import logging
import re
import threading
from functools import lru_cache
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from .texto import normalizar

log = logging.getLogger(__name__)

LIMITE = 300          # lembranças duradouras guardadas (só as relevantes vão para o cérebro)
LIMITE_TEMPORARIAS = 50  # "esta semana estou de férias": vencem sozinhas e não contam no LIMITE
POR_ENTIDADE = 15     # lembranças de um projeto ou pessoa citado na pergunta
VIAS = ("voz", "sugestao", "painel", "correcao", "antes")
LIMITE_RECUSADOS = 200
SUGESTOES_POR_DIA = 3
ASSUNTOS = ("voce", "preferencias", "projetos", "pessoas", "rotina")

# Palavras (sem acento; início da palavra) que indicam o assunto. Sem nenhuma: "voce".
_PALAVRAS_ASSUNTO = {
    "preferencias": r"gost\w*|prefir\w*|prefer\w*|odei\w*|odeio|favorit\w*|ador\w*|detest\w*|curt\w*",
    "projetos": r"projet\w*|trabalh\w*|fazendo|desenvolv\w*|estud\w*|curso|faculdade|program\w*|lancar|jogo em|aprendendo",
    "pessoas": r"mae|pai|irma\w*|filh\w*|esposa|marido|namorad\w*|amig\w*|avo|avos|tia|tio|prim[oa]s?|chefe|colega\w*",
    "rotina": r"acord\w*|durm\w*|dormir|academia|todo dia|todos os dias|toda (?:segunda|terca|quarta|quinta|sexta)|segunda|domingo|sabado|almoc\w*|janta\w*",
}
_SENSIVEIS = re.compile(
    r"\b(?:senhas?|cpf|rg|cartao|cartoes|cvv|conta bancaria|agencia|pix|banco|salario|divida\w*|"
    r"doenca\w*|remedio\w*|diagnostic\w*|exame\w*|cancer|depressao|ansiedade|terapia)\b")
_VAZIAS = set("""de da do das dos o a os as um uma uns umas e eu meu minha meus minhas que qual quais como se
em no na nos nas para pra pro por com sem voce vc sabe sobre mim me mais muito tenho ter tem sou esta estou
isso esse essa este esta ao aos eh onde quando quem algum alguma lhe te ja nao sim seu sua chama chamado
chamada vai vou foi fala diz dizer coisa coisas""".split())


_DIAS = ("segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo")
_NUMEROS = {"dois": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "dez": 10, "quinze": 15}


# Hábito, começo de algo ou fato que já aconteceu: duradoura mesmo com "hoje" ou "até sexta" (revisão do E2).
_DURADOURA = re.compile(
    r"\b(?:tod[oa]s? (?:a |o |as |os )?(?:semanas?|dias?|mes|meses|anos?|" + "|".join(_DIAS) + r")"
    r"|de (?:" + "|".join(_DIAS) + r") (?:ate|a)|desde|a partir de|nasce\w*|nasci|comec\w*|parei|parou|terminei"
    r"|casei|casou|mudei|mudou|virei|decidi|resolvi|entrei|adotei|comprei)\b")


def validade_de(texto: str, hoje: date) -> str:
    """Até quando vale uma lembrança temporária ("esta semana estou de férias"); "" se é duradoura."""
    t = normalizar(texto)
    if _DURADOURA.search(t):  # "toda semana", "de segunda até sexta", "desde hoje", "nasceu hoje"
        return ""
    if re.search(r"\bhoje\b(?! em dia)", t):
        fim = hoje
    elif re.search(r"\bamanha\b", t):
        fim = hoje + timedelta(days=1)
    elif re.search(r"\b(?:esta|essa|nesta|nessa) semana\b", t):
        fim = hoje + timedelta(days=6 - hoje.weekday())  # até domingo
    elif re.search(r"\b(?:este|esse|neste|nesse) mes\b", t):
        proximo = (hoje.replace(day=28) + timedelta(days=4)).replace(day=1)
        fim = proximo - timedelta(days=1)
    elif m := re.search(r"\bate (?:a |o )?(" + "|".join(_DIAS) + r")\b(?! serie)", t):
        fim = hoje + timedelta(days=(_DIAS.index(m.group(1)) - hoje.weekday()) % 7)
    elif m := re.search(r"\b(?:nos|pelos) proximos (\d+|" + "|".join(_NUMEROS) + r") dias\b", t):
        n = m.group(1)
        fim = hoje + timedelta(days=int(n) if n.isdigit() else _NUMEROS[n])
    else:
        return ""
    return fim.isoformat()


# Nome depois de projeto/jogo/livro... ("meu projeto Kingdom of Ashes", "um jogo chamado X"): começa com maiúscula.
_NOME = r"[A-ZÀ-Ý][\wÀ-ÿ'’-]*(?:\s+(?:of|the|and|de|da|do|dos|das|e|[A-ZÀ-Ý0-9][\wÀ-ÿ'’-]*))*"
_ENT_COISA = re.compile(r"\b(?i:projeto|jogo|livro|app|aplicativo|canal|empresa|banda|s[eé]rie|site|mod)"
                        r"(?:\s+(?i:chamad[oa]|que se chama|se chama|de nome))?\s+(" + _NOME + ")")
# Pessoa (ou bicho) com nome: "minha irmã Ana", "meu amigo se chama João".
_ENT_PESSOA = re.compile(r"\b(?i:irm[aã]o?|m[aã]e|pai|filh[oa]|esposa|marido|namorad[oa]|amig[oa]|av[oóô]|tia|tio"
                         r"|prim[oa]|chefe|colega|cachorr[oa]|gat[oa])(?:\s+(?i:se chama|chamad[oa]))?\s+"
                         r"([A-ZÀ-Ý][a-zà-ÿ]+)\b")
_MEU = re.compile(r"\b(?:meu|minha|no meu|na minha|do meu|da minha) (projeto|jogo|livro|app|aplicativo|canal|empresa"
                  r"|banda|serie|site|mod)\b")
_CONECTORES_FIM = {"of", "the", "and", "de", "da", "do", "dos", "das", "e"}


_COMUNS = set("""o a os as e um uma uns umas ele ela eles elas eu voce que se ja nao sim mas faz tem mora gosta joga
trabalha vai foi esta era sou e ta""".split())


def _limpar(nome: str) -> str:
    """Tira o conector do fim ("Kingdom of" -> "Kingdom") e a pontuação; "" se não parece nome ("O", "Ele", "2")."""
    palavras = nome.split()
    while palavras and palavras[-1].lower() in _CONECTORES_FIM:
        palavras.pop()
    nome = " ".join(palavras).strip(".,;:!?")
    if len(nome) < 2 or normalizar(palavras[0] if palavras else "") in _COMUNS:
        return ""
    return nome


def entidades_de(texto: str, conhecidas=()) -> list[str]:
    """Projetos e pessoas citados pelo nome; também os nomes que já conhece e aparecem no texto."""
    achadas = [n for m in [*_ENT_COISA.finditer(texto), *_ENT_PESSOA.finditer(texto)] if (n := _limpar(m.group(1)))]
    t = f" {normalizar(texto)} "
    achadas += [e for e in conhecidas if f" {normalizar(e)} " in t]
    return list({normalizar(e): e for e in reversed(achadas) if e}.values())[::-1]


def assunto_de(texto: str) -> str:
    t = normalizar(texto)
    if re.match(r"(?:o )?meu nome (?:e|eh)\b", t):
        return "voce"
    for assunto, padrao in _PALAVRAS_ASSUNTO.items():
        if re.search(rf"\b(?:{padrao})\b", t):
            return assunto
    return "voce"


def sensivel(texto: str) -> bool:
    """Coisas que ela nunca oferece guardar (senha, documento, dinheiro, saúde)."""
    return bool(_SENSIVEIS.search(normalizar(texto)))


@lru_cache(maxsize=4096)  # cada lembrança é processada uma vez só
def _palavras(texto: str) -> frozenset[str]:
    """Palavras de conteúdo, cortadas em 5 letras ("projetos" ~ "projeto")."""
    return frozenset(p[:5] for p in normalizar(texto).split() if p not in _VAZIAS and len(p) > 1)


_norm = lru_cache(maxsize=8192)(normalizar)  # nomes de projetos e pessoas se repetem a cada busca


def _inteiras(texto: str) -> set[str]:
    return {p for p in normalizar(texto).split() if p not in _VAZIAS}


def _e_nome(texto: str) -> bool:
    return bool(re.match(r"meu nome (?:e|eh)\b", normalizar(texto)))


# Contradição: gosto que virou desgosto; atributo de valor único ("eu moro em ...").
_GOSTA = re.compile(r"\b(?:gost\w*|ador\w*|amo|curt\w*|prefir\w*|prefer\w*)\b")
_DESGOSTA = re.compile(r"\b(?:odi\w*|odei\w*|detest\w*|nao (?:gost|curt|suport)\w*|enjoei\w*)\b")
# Atributo de valor único: a chave diz qual ("me mudei pra X" troca "eu moro em Y").
_UNICO = (("moro", re.compile(r"^(?:eu )?(?:moro|vivo) (?:em|no|na|nos|nas)\b|^(?:eu )?(?:me )?mudei (?:para|pra|pro)\b")),
          ("trabalho_em", re.compile(r"^(?:eu )?trabalho (?:na|no|em)\b")),
          ("trabalho_como", re.compile(r"^(?:eu )?trabalho como\b")),
          ("idade", re.compile(r"^(?:eu )?tenho \d+ anos|^(?:a )?minha idade\b")),
          ("aniversario", re.compile(r"^(?:o )?meu aniversario\b|^(?:eu )?faco aniversario\b")),
          ("nasci_ano", re.compile(r"^(?:eu )?nasci em \d")),
          ("nasci_lugar", re.compile(r"^(?:eu )?nasci (?:em|no|na) (?!\d)")))
# Palavras que não distinguem uma lembrança de outra da mesma entidade ("Ana tem 2 filhos" x "Ana tem um gato").
_GENERICAS = {p[:5] for p in """irma irmao mae pai filho filhos filha esposa marido namorado namorada amigo amiga avo tia
tio primo prima chefe colega tem projeto jogo livro app canal empresa banda serie site mod""".split()}
_SUFIXO = re.compile(r" \(vale até \d\d/\d\d\)$")


def _raizes(texto: str) -> set[str]:
    """Palavras de conteúdo cortadas em 4 letras ("gosto" ~ "gosta"), para achar a lembrança numa resposta."""
    return {p[:4] for p in _palavras(texto)}


def _chave_unica(t: str) -> str:
    t = re.sub(r"^(?:agora|hoje|atualmente) ", "", t)
    return next((chave for chave, r in _UNICO if r.search(t)), "")


def resposta_troca(resposta: str) -> str:
    """Resposta a "Troco por ..., ou guardo as duas?": "trocar", "duas", "nao" ou "" (outra coisa)."""
    r = normalizar(resposta)
    if re.search(r"\b(?:as duas|ambas|os dois|guarda tudo|as 2)\b", r):
        return "duas"
    if re.fullmatch(r"(?:sim|s|isso|claro|ok|beleza|pode|troca\w*|pode trocar|substitui\w*)(?: .*)?", r):
        return "trocar"
    if re.fullmatch(r"(?:nao|n|deixa|nenhuma|nem precisa)(?: .*)?", r):
        return "nao"
    return ""


def _polaridade(t: str) -> int:
    return -1 if _DESGOSTA.search(t) else (1 if _GOSTA.search(t) else 0)


def _sem_gosto(t: str) -> set[str]:
    return {p[:5] for p in _inteiras(_DESGOSTA.sub(" ", _GOSTA.sub(" ", t)))}


class Memoria:
    def __init__(self, arquivo: Path | None, relogio: Callable[[], datetime] = datetime.now) -> None:
        self.arquivo = arquivo
        self.relogio = relogio
        self.fatos: list[dict] = []
        self.recusados: list[str] = []
        self.pausada_ate = ""
        self.sugestoes = {"dia": "", "n": 0}
        self.removido_por_limite: str | None = None
        self.semantica = None  # busca por significado (vetores.Vetores), ligada pelo app
        self._uso: tuple[list[str], str, str] = ([], "", "")  # o que foi ao cérebro, a resposta e a pergunta
        self._trava = threading.Lock()
        if arquivo and arquivo.exists():
            try:
                bruto = arquivo.read_bytes()
                dados = json.loads(bruto.decode("utf-8"))
                self._carregar(dados)
            except Exception as e:
                log.warning("memoria.json ilegível (%s); começando vazia.", e)
                # Nome com data: um segundo arquivo ruim não pode impedir a Morrigan de abrir.
                arquivo.replace(arquivo.with_suffix(f".json.ruim-{datetime.now():%Y%m%d-%H%M%S}"))
                return
            try:
                antiga = not isinstance(dados, dict) or int(dados.get("versao") or 1) < 3
            except (TypeError, ValueError):
                antiga = True
            if antiga:  # v1/v2 -> v3: cópia byte a byte antes de gravar (a volta é renomear)
                copia = arquivo.with_name(arquivo.name + ".v2.bak")
                if not copia.exists():
                    try:
                        tmp = copia.with_name(copia.name + ".tmp")  # inteira ou nada
                        tmp.write_bytes(bruto)
                        tmp.replace(copia)
                    except OSError as e:
                        log.warning("não consegui copiar a memória antiga (%s); sigo sem converter o arquivo.", e)
                        return
                log.info("memória convertida para a v3 (%d lembranças; cópia em %s)", len(self.fatos), copia.name)
            if self._vencer() or antiga:
                try:
                    self._salvar()
                except OSError as e:
                    log.warning("não consegui gravar a memória (%s); sigo só com o que foi lido.", e)

    def _carregar(self, dados) -> None:
        if isinstance(dados, list):  # formato antigo
            dados = {"fatos": dados}
        for f in dados.get("fatos", []):
            texto = str(f.get("texto", "")).strip()
            if not texto:
                continue
            assunto = f.get("assunto") if f.get("assunto") in ASSUNTOS else assunto_de(texto)
            quando = str(f.get("quando") or "")
            o = f.get("origem") if isinstance(f.get("origem"), dict) else {}
            origem = {"via": o.get("via") if o.get("via") in VIAS else "antes", "frase": str(o.get("frase") or ""),
                      "quando": str(o.get("quando") or quando)}
            fato = {"texto": texto, "assunto": assunto, "quando": quando, "origem": origem, "tipo": "duradoura",
                    "entidades": [str(e) for e in f.get("entidades", []) if str(e).strip()]
                    if isinstance(f.get("entidades"), list) else entidades_de(texto)}
            if f.get("tipo") == "temporaria" and re.fullmatch(r"\d{4}-\d\d-\d\d", str(f.get("validade", ""))):
                fato["tipo"], fato["validade"] = "temporaria", f["validade"]  # da v2 ficam todas duradouras
            self.fatos.append(fato)
        self._marcar_conhecidas()
        self.recusados = [str(r) for r in dados.get("recusados", [])][-LIMITE_RECUSADOS:]
        self.pausada_ate = str(dados.get("sugestoes_pausadas_ate", ""))
        s = dados.get("sugestoes", {})
        if isinstance(s, dict):
            try:
                self.sugestoes = {"dia": str(s.get("dia", "")), "n": int(s.get("n", 0) or 0)}
            except (TypeError, ValueError):
                pass  # contador estranho: recomeça

    def _salvar(self) -> None:
        if not self.arquivo:
            return
        dados = {"versao": 3, "fatos": self.fatos, "recusados": self.recusados,
                 "sugestoes_pausadas_ate": self.pausada_ate, "sugestoes": self.sugestoes}
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.arquivo)
        if self.semantica is not None:  # lembranças mudaram: os vetores acompanham (em segundo plano)
            try:
                self.semantica.preparar([f["texto"] for f in self.fatos])
            except Exception as e:
                log.warning("vetores da memória: %s", e)

    # ----- entidades e validade -----

    def _conhecidas(self) -> list[str]:
        return list({_norm(e): e for f in self.fatos for e in f["entidades"]}.values())

    def _marcar_conhecidas(self, nomes: list[str] | None = None) -> None:
        """Lembranças que citam um nome conhecido ganham a entidade ("Kingdom of Ashes usa Godot").

        nomes: só estes (os que acabaram de aparecer); None = todos."""
        nomes = self._conhecidas() if nomes is None else nomes
        alvos = [(e, f" {normalizar(e)} ") for e in nomes]
        for f in self.fatos:
            t = f" {normalizar(f['texto'])} "
            ja = {normalizar(x) for x in f["entidades"]}
            f["entidades"] += [e for e, n in alvos if n in t and n.strip() not in ja]

    def _vencer(self) -> bool:
        """Tira as temporárias vencidas. True se tirou alguma (o chamador grava)."""
        hoje = self.relogio().date().isoformat()
        antes = len(self.fatos)
        self.fatos = [f for f in self.fatos if f["tipo"] != "temporaria" or f.get("validade", "") >= hoje]
        return len(self.fatos) != antes

    def _vencer_e_salvar(self) -> None:
        if self._vencer():
            self._salvar()

    @staticmethod
    def _para_cerebro(f: dict) -> str:
        if f["tipo"] == "temporaria":
            d = f["validade"]
            return f"{f['texto']} (vale até {d[8:10]}/{d[5:7]})"
        return f["texto"]

    # ----- guardar e esquecer -----

    def textos(self) -> list[str]:
        with self._trava:
            self._vencer_e_salvar()
            return [f["texto"] for f in self.fatos]

    def _origem(self, origem: dict | None) -> dict:
        o = origem or {}
        return {"via": o.get("via") if o.get("via") in VIAS else "voz", "frase": str(o.get("frase") or ""),
                "quando": self.relogio().isoformat(timespec="seconds")}

    def adicionar(self, texto: str, assunto: str | None = None, origem: dict | None = None) -> bool:
        """Guarda o fato. False se já existia igual. Passando do limite, esquece o mais antigo.

        origem: {"via": "voz" | "sugestao" | ..., "frase": o que você disse}."""
        texto = texto.strip().rstrip(".")
        self.removido_por_limite = None
        if not texto:
            return False
        texto = texto[0].upper() + texto[1:]
        with self._trava:
            self._vencer()
            if any(normalizar(f["texto"]) == normalizar(texto) for f in self.fatos):
                return False
            if _e_nome(texto):  # "Meu nome é X" substitui o nome anterior
                self.fatos = [f for f in self.fatos if not _e_nome(f["texto"])]
            agora = self.relogio()
            conhecidas = self._conhecidas()
            fato = {"texto": texto, "assunto": assunto if assunto in ASSUNTOS else assunto_de(texto),
                    "quando": agora.isoformat(timespec="seconds"), "origem": self._origem(origem),
                    "tipo": "duradoura", "entidades": entidades_de(texto, conhecidas)}
            validade = validade_de(texto, agora.date())
            if validade:
                fato["tipo"], fato["validade"] = "temporaria", validade
            self.fatos.append(fato)
            velhas = {normalizar(e) for e in conhecidas}
            novas = [e for e in fato["entidades"] if normalizar(e) not in velhas]
            if novas:
                self._marcar_conhecidas(novas)
            tipo = fato["tipo"]
            mesmos = [f for f in self.fatos if f["tipo"] == tipo]
            if len(mesmos) > (LIMITE if tipo == "duradoura" else LIMITE_TEMPORARIAS):
                velho = next(f for f in mesmos if not _e_nome(f["texto"]))
                self.fatos.remove(velho)
                self.removido_por_limite = velho["texto"]
            self._salvar()
            return True

    def esquecer(self, filtro: str) -> list[str]:
        """filtro 'tudo' apaga todos; senão apaga os fatos que contêm o filtro."""
        f = normalizar(filtro)
        with self._trava:
            fora = self.fatos if f == "tudo" else [x for x in self.fatos if f and f in normalizar(x["texto"])]
            self.fatos = [x for x in self.fatos if x not in fora]
            self._salvar()
            return [x["texto"] for x in fora]

    def esquecer_exato(self, texto: str) -> bool:
        """Apaga só o fato com exatamente este texto (painel). False se não havia."""
        with self._trava:
            fora = [x for x in self.fatos if x["texto"] == texto]
            if not fora:
                return False
            self.fatos = [x for x in self.fatos if x not in fora]
            self._salvar()
            return True

    def listar(self) -> list[dict]:
        """Cópia dos fatos (texto, assunto, quando, origem, tipo, entidades), na ordem em que foram guardados."""
        with self._trava:
            self._vencer_e_salvar()
            return [json.loads(json.dumps(f)) for f in self.fatos]

    def esquecer_ultima(self, minutos: int = 10) -> str | None:
        """Apaga a lembrança guardada nos últimos minutos (None se não houver)."""
        limite = (self.relogio() - timedelta(minutes=minutos)).isoformat(timespec="seconds")
        with self._trava:
            recentes = [f for f in self.fatos if f.get("quando", "") >= limite]
            if not recentes:
                return None
            ultima = max(recentes, key=lambda f: f["quando"])
            self.fatos.remove(ultima)
            self._salvar()
            return ultima["texto"]

    def substituir(self, antigo: str, novo: str, via: str = "correcao", frase: str = "") -> None:
        novo = novo.strip().rstrip(".")
        novo = novo[:1].upper() + novo[1:]
        with self._trava:
            for f in self.fatos:
                if f["texto"] == antigo:
                    agora = self.relogio()
                    f["texto"], f["quando"] = novo, agora.isoformat(timespec="seconds")
                    f["origem"] = self._origem({"via": via, "frase": frase})
                    f["entidades"] = entidades_de(novo, self._conhecidas())
                    if via == "painel":
                        break  # editar o texto no painel não muda o tipo
                    validade = validade_de(novo, agora.date())
                    f["tipo"] = "temporaria" if validade else "duradoura"
                    f.pop("validade", None)
                    if validade:
                        f["validade"] = validade
                    break
            self._salvar()

    # ----- buscar -----

    def nome(self) -> str:
        """Nome do usuário, se ele disse 'meu nome é ...'."""
        for t in self.textos():
            m = re.match(r"(?i)meu nome (?:é|e)\s+(.+)$", t.strip())
            if m:
                return m.group(1).strip(" .!")
        return ""

    def _notas(self, pergunta: str) -> list[tuple[float, int, dict]]:
        alvo = _palavras(pergunta)
        bonus = assunto_de(pergunta)
        bonus = "" if bonus == "voce" else bonus
        notas = []
        for i, f in enumerate(self.fatos):
            nota = len(alvo & _palavras(f["texto"])) + (0.5 if bonus and f["assunto"] == bonus else 0)
            notas.append((nota, i, f))
        return notas

    def _da_entidade(self, pergunta: str) -> list[dict]:
        """Todas as lembranças dos projetos e pessoas citados pelo nome (comparação exata, sem acento)."""
        t = f" {normalizar(pergunta)} "
        citadas = {n for n in {_norm(e) for f in self.fatos for e in f["entidades"]} if f" {n} " in t}
        tipos = _MEU.findall(t)
        if not citadas and tipos:  # "meu jogo", sem o nome: o último projeto desse tipo (senão, o último)
            achados = [(_norm(m.group(0)).split()[0], _norm(_limpar(m.group(1)))) for f in self.fatos
                       for m in _ENT_COISA.finditer(f["texto"])]

            def do_tipo(tipo: str, nome: str) -> bool:  # "meu jogo": registrado como jogo ou "é um jogo de..."
                return tipo in tipos or any(f" {x} " in f" {_norm(f['texto'])} " for x in tipos for f in self.fatos
                                            if nome in {_norm(e) for e in f["entidades"]})
            mesmo = [nome for tipo, nome in achados if do_tipo(tipo, nome)]
            if mesmo:
                citadas.add(mesmo[-1])
        if not citadas:
            return []
        return [f for f in self.fatos if citadas & {_norm(e) for e in f["entidades"]}][-POR_ENTIDADE:]

    def relevantes(self, pergunta: str, n: int = 8) -> list[str]:
        """O que vai para o cérebro: o nome, as do projeto ou pessoa citado, as n mais parecidas com a
        pergunta e as 2 mais recentes. Temporárias vão com a validade."""
        with self._trava:
            self._vencer_e_salvar()
            fatos = list(self.fatos)
            notas = self._notas(pergunta)
            entidade = self._da_entidade(pergunta)
        saida = [f for f in fatos if _e_nome(f["texto"])] + entidade
        melhores = sorted((x for x in notas if x[0] >= 1), key=lambda x: (-x[0], -x[1]))[:n]
        saida += [f for _, _, f in melhores]
        saida += self._por_sentido(pergunta, fatos)
        saida += fatos[-2:]
        return list(dict.fromkeys(self._para_cerebro(f) for f in saida))  # sem repetir, na ordem

    def _por_sentido(self, pergunta: str, fatos: list[dict]) -> list[dict]:
        """As mais parecidas no sentido ("bichinho" acha "gato"), se a busca por significado estiver ligada."""
        if self.semantica is None or not fatos:
            return []
        try:
            textos = self.semantica.parecidas(pergunta, [f["texto"] for f in fatos], n=4)
        except Exception as e:
            log.warning("busca por significado falhou (%s); só palavras.", e)
            return []
        por_texto = {f["texto"]: f for f in fatos}
        return [por_texto[t] for t in textos if t in por_texto]

    def por_assunto(self, assunto: str) -> list[str]:
        with self._trava:
            self._vencer_e_salvar()
            return [f["texto"] for f in self.fatos if f["assunto"] == assunto]

    def buscar(self, termo: str) -> list[str]:
        with self._trava:
            self._vencer_e_salvar()
            notas = self._notas(termo)
            entidade = self._da_entidade(termo)
        achados = [f["texto"] for f in entidade]
        achados += [f["texto"] for nota, _, f in sorted(notas, key=lambda x: (-x[0], -x[1])) if nota >= 1]
        return list(dict.fromkeys(achados))

    def achar(self, termo: str) -> dict | None:
        """A lembrança mais parecida com o termo (cópia), ou None."""
        textos = self.buscar(termo)
        alvo = _palavras(termo)
        if not textos or not alvo or len(alvo & _palavras(textos[0])) * 2 <= len(alvo):
            return None  # "moro em Lima" não é "moro em Toledo"
        with self._trava:
            return next((dict(f) for f in self.fatos if f["texto"] == textos[0]), None)

    def tem_igual(self, texto: str) -> bool:
        t = normalizar(texto.strip().rstrip("."))
        with self._trava:
            return any(normalizar(f["texto"]) == t for f in self.fatos)

    def contagem(self) -> dict[str, int]:
        with self._trava:
            self._vencer_e_salvar()
            return {a: sum(f["assunto"] == a for f in self.fatos) for a in ASSUNTOS}

    def candidata(self, novo: str) -> str | None:
        """Qual lembrança uma correção troca: a de mais palavras em comum; senão a mais recente
        do mesmo assunto; senão None."""
        with self._trava:
            notas = [x for x in self._notas(novo) if len(_palavras(novo) & _palavras(x[2]["texto"])) >= 1]
            if notas:
                return max(notas, key=lambda x: (x[0], x[1]))[2]["texto"]
            assunto = assunto_de(novo)
            mesmos = [f for f in self.fatos if f["assunto"] == assunto and not _e_nome(f["texto"])]
            return mesmos[-1]["texto"] if mesmos else None

    def quase_igual(self, texto: str) -> bool:
        alvo = _inteiras(texto)
        with self._trava:
            return any(_inteiras(f["texto"]) == alvo for f in self.fatos)

    @staticmethod
    def sem_validade(texto: str) -> str:
        """Tira o "(vale até 13/12)" que o cérebro às vezes copia da lembrança."""
        return _SUFIXO.sub("", texto.strip().rstrip("."))

    def ja_sabe(self, texto: str) -> bool:
        """A sugestão já está guardada, igual ou quase (2/3 das palavras numa lembrança só)."""
        texto = self.sem_validade(texto)
        if self.quase_igual(texto):
            return True
        novas = _palavras(texto)
        if len(novas) < 3:
            return False
        with self._trava:
            return any(len(novas & _palavras(f["texto"])) * 3 >= len(novas) * 2 for f in self.fatos)

    def conflito(self, novo: str) -> str | None:
        """Lembrança que a nova contradiz (a mais recente), ou None.

        Contradiz: só um "não" de diferença; gosto que virou desgosto da mesma coisa; o mesmo atributo de
        valor único (moro, trabalho, estudo, idade, aniversário); ou a mesma entidade com metade das
        palavras em comum e o resto diferente ("Kingdom of Ashes usa Godot" -> "... usa Unity")."""
        t = normalizar(novo.strip().rstrip("."))
        if validade_de(novo, self.relogio().date()):
            return None  # "hoje trabalho de casa" não troca "trabalho na Petrobras"
        with self._trava:
            ents = {normalizar(e) for e in entidades_de(novo, self._conhecidas())}
            for f in reversed(self.fatos):
                ft = normalizar(f["texto"])
                if ft == t or _e_nome(f["texto"]):
                    continue
                if _inteiras(ft) == _inteiras(t) and (" nao " in f" {ft} ") != (" nao " in f" {t} "):
                    return f["texto"]
                p1, p2 = _polaridade(ft), _polaridade(t)
                if p1 and p2 and p1 != p2 and _sem_gosto(ft) & _sem_gosto(t):
                    return f["texto"]
                chave = _chave_unica(t)
                if chave and chave == _chave_unica(ft):
                    return f["texto"]
                comuns = ents & {normalizar(e) for e in f["entidades"]}
                if comuns:
                    tira = set().union(*(_palavras(e) for e in comuns)) | _GENERICAS
                    a, b = _palavras(ft) - tira, _palavras(t) - tira
                    if a and b and a != b and len(a & b) / min(len(a), len(b)) >= 0.5:
                        return f["texto"]
        return None

    # ----- de onde veio -----

    def anotar_uso(self, enviadas: list[str], resposta: str, pergunta: str = "") -> None:
        """O que foi ao cérebro no último pedido e o que ele respondeu ("de onde você tirou isso?")."""
        self._uso = ([_SUFIXO.sub("", t) for t in enviadas], resposta or "", pergunta or "")

    def usadas_na_resposta(self) -> list[dict]:
        """Lembranças enviadas que aparecem na última resposta (cópias), da que mais aparece para a que menos."""
        enviadas, resposta, pergunta = self._uso
        ditos = {_norm(p.strip(".,;:!?")) for p in pergunta.split()}  # nome que você disse não veio da memória
        r = _raizes(resposta) - _raizes(pergunta)  # palavra que veio da pergunta não prova uso da memória
        notas = []
        with self._trava:
            for f in self.fatos:
                if f["texto"] not in enviadas:
                    continue
                raizes = _raizes(f["texto"])
                comuns = len(raizes & r)
                # Nome próprio da lembrança ("Morvain") na resposta também conta.
                proprio = {_norm(p.strip(".,;:!?")) for p in f["texto"].split()[1:] if p[:1].isupper()}
                if (proprio - ditos) & {_norm(p.strip(".,;:!?")) for p in resposta.split()}:
                    comuns += 2
                if comuns >= 2 or (comuns and comuns / len(raizes) >= 0.5):
                    notas.append((comuns / len(raizes), dict(f)))
        return [f for _, f in sorted(notas, key=lambda x: -x[0])]

    # ----- sugestões -----

    def recusar(self, texto: str) -> None:
        with self._trava:
            self.recusados = [*self.recusados, normalizar(texto)][-LIMITE_RECUSADOS:]
            self._salvar()

    def recusado(self, texto: str) -> bool:
        return normalizar(texto) in self.recusados

    def pausar(self, dias: int) -> None:
        """Sem sugestões até amanhã (dias=1); dias=0 volta a sugerir."""
        with self._trava:
            self.pausada_ate = (self.relogio().date() + timedelta(days=dias)).isoformat() if dias else ""
            self._salvar()

    def pausada(self) -> bool:
        try:
            return bool(self.pausada_ate) and self.relogio().date() < date.fromisoformat(self.pausada_ate)
        except ValueError:
            return False  # data estranha no arquivo: não pausa

    def pode_sugerir_hoje(self) -> bool:
        hoje = self.relogio().date().isoformat()
        return self.sugestoes["dia"] != hoje or self.sugestoes["n"] < SUGESTOES_POR_DIA

    def contar_sugestao(self) -> None:
        hoje = self.relogio().date().isoformat()
        with self._trava:
            n = self.sugestoes["n"] + 1 if self.sugestoes["dia"] == hoje else 1
            self.sugestoes = {"dia": hoje, "n": n}
            self._salvar()
