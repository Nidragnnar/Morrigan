"""Rotinas v2: uma frase faz várias coisas, na ordem, com cancelar, pular o que já está feito e resumo.

Cada passo é uma frase do config que passa só pelas regras (nunca pelo cérebro) e vira uma ação
conhecida. O que é sensível confirma uma vez no início; o que é bloqueado em rotina não roda."""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass, field, replace
from typing import Callable

from . import seguranca
from .comandos import Comando
from .texto import normalizar

log = logging.getLogger(__name__)

PAUSA = 0.3  # entre um passo e outro: dá tempo de cada programa abrir
PROFUNDIDADE = 2  # rotina dentro de rotina

# Ações que informam algo: o resultado é falado depois do resumo.
INFORMA = frozenset({"lembretes_listar", "computador", "clima", "hora", "data", "resumo", "cotacao", "noticias",
                     "tocando", "timer_restante", "datas", "memoria_listar", "diagnostico", "versao",
                     "calcular", "converter", "traduzir", "resumir", "ler_selecao",
                     "desligar", "reiniciar"})  # "vou desligar em 1 minuto": dá tempo de cancelar
COMANDO = "personalizado"  # passo que é um comando seu ([comandos]): abre o que você configurou
_DIZ_O_NOME = {"abrir", "fechar", "focar", COMANDO}  # a falha já diz o programa ("Não achei Steam.")

_PEDIDO = re.compile(r"^(?:(?:ativ|lig|inici|fa[zc]|execut|rod|comec)\w*\s+)?(?:(?:a|o) )?(?:rotina\s+)?")
_SOBRA = {"o", "a", "os", "as", "meu", "minha", "meus", "minhas", "seu", "sua"}


_IGUAIS = {"pra": "para", "pro": "para", "computador": "pc", "maquina": "pc"}  # como a fala sai transcrita


def _chave(t: str) -> str:
    """Nome sem pedido ("ativa a rotina"), artigos e possessivos: "prepara o ambiente" = "prepara meu ambiente"."""
    t = _PEDIDO.sub("", normalizar(t))
    return " ".join(_IGUAIS.get(p, p) for p in t.split() if p not in _SOBRA) or t


_GENERICAS = {"modo", "rotina", "prepara", "para", "ativa", "liga", "deixa", "tudo"}  # não dizem qual rotina


def parecida(alvo: str, rotinas: dict[str, list[str]]) -> str | None:
    """Nome que o cérebro errou ("modo jogar"): a única rotina com uma palavra forte em comum, ou None."""
    fortes = {p.rstrip("s") for p in _chave(alvo).split() if len(p) >= 4} - _GENERICAS
    if not fortes:
        return None
    achadas = [n for n in rotinas if fortes & {p.rstrip("s") for p in _chave(n).split()}]
    return achadas[0] if len(achadas) == 1 else None


_PEDIDO_ROTINA = re.compile(r"^(?:(?:ativ|lig|inici|fa[zc]|execut|rod|comec)\w*\s+)?(?:a\s+)?rotina\b\s*(.*)$")


def pedido_de_rotina(frase: str) -> str | None:
    """ "roda a rotina de trabalho" -> "de trabalho" (o resto, para achar a parecida); None se não é pedido de rotina."""
    m = _PEDIDO_ROTINA.match(normalizar(frase))
    return m.group(1) if m else None


def achar(frase: str, rotinas: dict[str, list[str]]) -> str | None:
    """Nome da rotina pedida na frase (inteira), ou None."""
    chave = _chave(frase)
    if not chave:
        return None
    for nome in rotinas:
        if _chave(nome) == chave or normalizar(nome) == normalizar(frase):
            return nome
    return None


def interpretar_passo(frase: str) -> Comando | None:
    from .roteador import interpretar
    cmd = interpretar(frase)
    return replace(cmd, origem="rotina") if cmd is not None else None


@dataclass
class Passo:
    frase: str
    cmd: Comando | None  # None: as regras não entendem (não roda)


@dataclass
class Plano:
    nome: str
    passos: list[Passo]

    def _com_risco(self, conhecidas: set[str], risco) -> list[Passo]:
        return [p for p in self.passos if p.cmd is not None and p.cmd.acao != COMANDO
                and seguranca.avaliar(p.cmd, conhecidas) is risco]

    def sensiveis(self, conhecidas: set[str]) -> list[Passo]:
        return self._com_risco(conhecidas, seguranca.Risco.CONFIRMAR)

    def bloqueados(self, conhecidas: set[str]) -> list[Passo]:
        return self._com_risco(conhecidas, seguranca.Risco.BLOQUEADO)


def planejar(nome: str, rotinas: dict[str, list[str]], profundidade: int = 0,
             comandos: dict[str, str] | None = None) -> Plano:
    """A rotina em passos; rotina dentro de rotina se expande (até 2 níveis, como antes); [comandos] valem."""
    passos: list[Passo] = []
    seus = {normalizar(k): v for k, v in (comandos or {}).items()}
    for frase in rotinas.get(nome, []):
        sub = achar(frase, rotinas)
        if sub is not None and profundidade + 1 < PROFUNDIDADE and sub != nome:
            passos.extend(planejar(sub, rotinas, profundidade + 1, comandos).passos)
        elif sub is not None:
            continue  # laço ("laço" chama "laço"): ignora
        elif normalizar(frase) in seus:
            passos.append(Passo(frase, Comando(COMANDO, seus[normalizar(frase)], origem="rotina")))
        else:
            passos.append(Passo(frase, interpretar_passo(frase)))
    return Plano(nome, passos)


_DIZER = {"desligar": "desligar o computador", "reiniciar": "reiniciar o computador",
          "cancelar_todos": "cancelar todos os lembretes"}


def pergunta_inicio(plano: Plano, sensiveis: list[Passo]) -> str:
    """Uma pergunta só, antes de começar, para todos os passos que pedem confirmação."""
    coisas = []
    for p in sensiveis:
        d = _DIZER.get(seguranca._chave(p.cmd), f"fazer \"{p.frase}\"")
        if d not in coisas:
            coisas.append(d)
    return f"A rotina {plano.nome} vai {' e '.join(coisas)}. Posso seguir?"


# ---------- Execução ----------

@dataclass
class Resultado:
    feitos: int = 0
    pulados: list[str] = field(default_factory=list)
    falhas: list[str] = field(default_factory=list)
    infos: list[str] = field(default_factory=list)
    cancelado: bool = False


def _ponto(t: str) -> str:
    t = t.strip()
    return t if t.endswith((".", "!", "?")) else t + "."


class Execucao:
    """Roda um plano (em qualquer linha). cancelar() para entre um passo e outro na hora.

    rodar_passo(cmd) -> (deu certo, texto); ja_feito(cmd) -> pula o passo."""

    def __init__(self, plano: Plano, rodar_passo: Callable[[Comando], tuple[bool, str]],
                 ja_feito: Callable[[Comando], bool], conhecidas: set[str], pausa: float = PAUSA) -> None:
        self.plano = plano
        self._rodar_passo, self._ja_feito = rodar_passo, ja_feito
        self._bloqueados = {id(p) for p in plano.bloqueados(conhecidas)}
        self._pausa = pausa
        self._parar = threading.Event()
        self.resultado = Resultado()

    def cancelar(self) -> None:
        self._parar.set()

    @property
    def cancelada(self) -> bool:
        return self._parar.is_set()

    def rodar(self) -> Resultado:
        r = self.resultado
        for i, p in enumerate(self.plano.passos):
            if i and self._pausa:
                self._parar.wait(self._pausa)
            if self._parar.is_set():
                r.cancelado = True
                break
            if p.cmd is None:
                r.falhas.append(f"Não entendi \"{p.frase}\".")
                continue
            if id(p) in self._bloqueados:
                r.falhas.append(f"\"{p.frase}\" eu não faço numa rotina.")
                continue
            try:
                if self._ja_feito(p.cmd):
                    r.feitos += 1
                    r.pulados.append(p.frase)
                    continue
                ok, texto = self._rodar_passo(p.cmd)
            except Exception:
                log.exception("rotina %s, passo %r", self.plano.nome, p.frase)
                ok, texto = False, ""
            if ok:
                r.feitos += 1
                if p.cmd.acao in INFORMA and texto:
                    r.infos.append(_ponto(texto))
            elif not texto:
                r.falhas.append(f"\"{p.frase}\" não deu certo.")
            elif p.cmd.acao in _DIZ_O_NOME:
                r.falhas.append(_ponto(texto))
            else:  # "Essa habilidade está desligada": diz de qual passo
                r.falhas.append(f"\"{p.frase}\": {texto[0].lower()}{_ponto(texto)[1:]}")
        return r


def resumo(plano: Plano, r: Resultado) -> str:
    total = len(plano.passos)
    if not total:
        return f"A rotina {plano.nome} não tem passos."
    if r.cancelado:
        return f"Parei a rotina {plano.nome}: fiz {r.feitos} de {total}."
    if r.falhas:
        partes = [f"Fiz {r.feitos} de {total}.", *r.falhas]
    else:
        partes = [f"Rotina {plano.nome} pronta."]
        if len(r.pulados) == 1:
            partes.append("Uma coisa já estava feita.")
        elif r.pulados:
            partes.append(f"{len(r.pulados)} coisas já estavam feitas.")
    return " ".join(partes + r.infos)


def ja_feito(cmd: Comando, apps: list, apelidos: dict) -> bool:
    """Pular se já está feito: programa com janela aberta, volume já no valor. Na dúvida, não pula."""
    from . import pc
    try:
        if cmd.acao == "abrir" and cmd.alvo:
            return bool(pc.janelas_do(cmd.alvo, apps, apelidos))
        if cmd.acao == "volume_definir" and cmd.valor is not None:
            return pc.volume_atual() == cmd.valor and not pc.esta_mudo()  # mudo: o volume_definir tira
    except Exception:
        log.debug("não deu para saber se já estava feito: %s", cmd, exc_info=True)
    return False
