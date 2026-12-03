"""Memória da Morrigan: o que você contou (salvo em memoria.json, só no seu PC).

Cada lembrança tem um assunto. Para cada pergunta, só as relevantes vão para o cérebro
(busca por palavras em comum, sem acento). Formato v2:
{"versao": 2, "fatos": [{texto, assunto, quando}], "recusados": [...],
 "sugestoes_pausadas_ate": "AAAA-MM-DD", "sugestoes": {"dia": "AAAA-MM-DD", "n": 0}}
O formato antigo (lista de {texto, quando}) é lido e convertido na próxima gravação."""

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

LIMITE = 300          # lembranças guardadas (só as relevantes vão para o cérebro)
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


def _inteiras(texto: str) -> set[str]:
    return {p for p in normalizar(texto).split() if p not in _VAZIAS}


def _e_nome(texto: str) -> bool:
    return bool(re.match(r"meu nome (?:e|eh)\b", normalizar(texto)))


class Memoria:
    def __init__(self, arquivo: Path | None, relogio: Callable[[], datetime] = datetime.now) -> None:
        self.arquivo = arquivo
        self.relogio = relogio
        self.fatos: list[dict] = []
        self.recusados: list[str] = []
        self.pausada_ate = ""
        self.sugestoes = {"dia": "", "n": 0}
        self.removido_por_limite: str | None = None
        self._trava = threading.Lock()
        if arquivo and arquivo.exists():
            try:
                self._carregar(json.loads(arquivo.read_text(encoding="utf-8")))
            except Exception as e:
                log.warning("memoria.json ilegível (%s); começando vazia.", e)
                # Nome com data: um segundo arquivo ruim não pode impedir a Morrigan de abrir.
                arquivo.replace(arquivo.with_suffix(f".json.ruim-{datetime.now():%Y%m%d-%H%M%S}"))

    def _carregar(self, dados) -> None:
        if isinstance(dados, list):  # formato antigo
            dados = {"fatos": dados}
        for f in dados.get("fatos", []):
            texto = str(f.get("texto", "")).strip()
            if texto:
                assunto = f.get("assunto") if f.get("assunto") in ASSUNTOS else assunto_de(texto)
                self.fatos.append({"texto": texto, "assunto": assunto, "quando": str(f.get("quando") or "")})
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
        dados = {"versao": 2, "fatos": self.fatos, "recusados": self.recusados,
                 "sugestoes_pausadas_ate": self.pausada_ate, "sugestoes": self.sugestoes}
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.arquivo)

    # ----- guardar e esquecer -----

    def textos(self) -> list[str]:
        with self._trava:
            return [f["texto"] for f in self.fatos]

    def adicionar(self, texto: str, assunto: str | None = None) -> bool:
        """Guarda o fato. False se já existia igual. Passando do limite, esquece o mais antigo."""
        texto = texto.strip().rstrip(".")
        self.removido_por_limite = None
        if not texto:
            return False
        texto = texto[0].upper() + texto[1:]
        with self._trava:
            if any(normalizar(f["texto"]) == normalizar(texto) for f in self.fatos):
                return False
            if _e_nome(texto):  # "Meu nome é X" substitui o nome anterior
                self.fatos = [f for f in self.fatos if not _e_nome(f["texto"])]
            self.fatos.append({"texto": texto, "assunto": assunto if assunto in ASSUNTOS else assunto_de(texto),
                               "quando": self.relogio().isoformat(timespec="seconds")})
            if len(self.fatos) > LIMITE:
                velho = next(f for f in self.fatos if not _e_nome(f["texto"]))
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
        """Cópia dos fatos (texto, assunto, quando), na ordem em que foram guardados."""
        with self._trava:
            return [dict(f) for f in self.fatos]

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

    def substituir(self, antigo: str, novo: str) -> None:
        novo = novo.strip().rstrip(".")
        novo = novo[:1].upper() + novo[1:]
        with self._trava:
            for f in self.fatos:
                if f["texto"] == antigo:
                    f["texto"], f["quando"] = novo, self.relogio().isoformat(timespec="seconds")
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

    def relevantes(self, pergunta: str, n: int = 8) -> list[str]:
        """O que vai para o cérebro: o nome, as n mais parecidas com a pergunta e as 2 mais recentes."""
        with self._trava:
            fatos = list(self.fatos)
            notas = self._notas(pergunta)
        saida = [f["texto"] for f in fatos if _e_nome(f["texto"])]
        melhores = sorted((x for x in notas if x[0] >= 1), key=lambda x: (-x[0], -x[1]))[:n]
        saida += [f["texto"] for _, _, f in melhores]
        saida += [f["texto"] for f in fatos[-2:]]
        return list(dict.fromkeys(saida))  # sem repetir, na ordem

    def por_assunto(self, assunto: str) -> list[str]:
        with self._trava:
            return [f["texto"] for f in self.fatos if f["assunto"] == assunto]

    def buscar(self, termo: str) -> list[str]:
        with self._trava:
            notas = self._notas(termo)
        return [f["texto"] for nota, _, f in sorted(notas, key=lambda x: (-x[0], -x[1])) if nota >= 1]

    def contagem(self) -> dict[str, int]:
        with self._trava:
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
