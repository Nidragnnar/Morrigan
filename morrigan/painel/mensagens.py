"""Linhas JSON entre o painel e a Morrigan, conferidas nos dois sentidos.

Painel -> Morrigan: pedidos de uma lista fechada. Morrigan -> painel: eventos do canal e respostas.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any, Callable

from ..eventos import NOMES

MAXIMO = 8192               # bytes por pedido do painel
MAXIMO_RESPOSTA = 1 << 20   # respostas trazem listas (memórias, lembretes)
CODIGO_SEM_WEBVIEW2 = 3     # o processo do painel sai com isto quando falta o WebView2
SECOES = frozenset({"geral", "memorias", "conversas", "personalidade", "voz", "habilidades",
                    "lembretes", "computador", "config", "diag"})


def _texto(maximo: int) -> Callable[[Any], bool]:
    return lambda v: isinstance(v, str) and len(v) <= maximo


def _inteiro_positivo(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 1


def _uma_de(*validos) -> Callable[[Any], bool]:
    return lambda v: isinstance(v, str) and v in validos


def _simples(v: Any) -> bool:
    """Valor de config_mudar: número, sim/não, texto até 300 (instruções) ou lista curta de textos."""
    if isinstance(v, list):
        return len(v) <= 30 and all(isinstance(x, str) and len(x) <= 80 for x in v)
    return isinstance(v, (bool, int, float)) or (isinstance(v, str) and len(v) <= 300)


def _data_ou_vazio(v: Any) -> bool:
    if v == "":
        return True
    try:
        return isinstance(v, str) and len(v) == 10 and bool(date.fromisoformat(v))
    except ValueError:
        return False


def _velocidade(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0.5 <= v <= 2.0


_LEITURAS = ("resumo", "memorias", "conversas", "lembretes", "rotinas", "config",
             "dispositivos", "vozes", "diagnostico", "habilidades", "computador", "voz_dono")


def _acao(v: Any) -> bool:
    return isinstance(v, str) and re.fullmatch(r"[a-z_]{0,40}", v) is not None


def _passos(v: Any) -> bool:
    return isinstance(v, list) and len(v) <= 15 and all(_texto(120)(p) for p in v)  # 15 x 120 cabe em MAXIMO
# pedido -> campo -> conferência (todo pedido tem também "id")
PEDIDOS: dict[str, dict[str, Callable[[Any], bool]]] = {
    **{nome: {} for nome in _LEITURAS},
    "memoria_editar": {"antigo": _texto(1500), "novo": _texto(1500)},
    "memoria_esquecer": {"texto": _texto(1500)},
    "memoria_esquecer_tudo": {},
    "lembrete_criar": {"texto": _texto(200), "quando": _texto(60)},
    "lembrete_cancelar": {"item": _inteiro_positivo},
    "rotina_rodar": {"nome": _texto(80)},
    "config_mudar": {"chave": _texto(40), "valor": _simples},
    "voz_testar": {"motor": _uma_de("piper", "kokoro", "windows"), "voz": _texto(120), "velocidade": _velocidade},
    "personalidade_exemplo": {"jeito": _uma_de("sobria", "discreta", "afiada", "personalizada")},
    "historico": {"busca": _texto(100), "tipo": _uma_de("todos", "comandos", "conversas"), "antes": _data_ou_vazio,
                  "acao": _acao},
    "rotina_validar": {"passos": _passos, "nome": _texto(80)},
    "rotina_salvar": {"nome": _texto(80), "passos": _passos, "antigo": _texto(80)},
    "rotina_apagar": {"nome": _texto(80)},
    "historico_apagar": {},
    "memoria_pausar": {"ligar": lambda v: isinstance(v, bool)},
    "reiniciar": {},
    "inicio_windows": {"ligar": lambda v: isinstance(v, bool)},
    "baixar_versao": {},
    "primeiros_passos": {},
    "voz_dono_aprender": {},
    "voz_dono_esquecer": {"nome": _texto(40)},
}
# campos que podem faltar (pedido de antes do E7 continua valendo)
OPCIONAIS: dict[str, frozenset[str]] = {"historico": frozenset({"acao"}), "rotina_validar": frozenset({"nome"})}

_ESTADOS = frozenset({"esperando", "ouvindo", "pensando", "falando", "jogo"})
_CAMPOS_EVENTO = {
    "estado": lambda v: isinstance(v, str) and v in _ESTADOS,
    "ligado": lambda v: isinstance(v, bool),
    "ok": lambda v: isinstance(v, bool),
    "acao": _texto(64),
    "tipo": _texto(64),
    "secao": lambda v: isinstance(v, str) and v in SECOES,
}


def _json(linha: str, maximo: int) -> Any:
    if len(linha.encode("utf-8", "replace")) > maximo:
        return None
    try:
        return json.loads(linha)
    except ValueError:
        return None


def validar_pedido(linha: str) -> dict | None:
    """Pedido do painel conhecido, com exatamente os campos dele, nos tipos certos; senão None."""
    d = _json(linha, MAXIMO)
    if not isinstance(d, dict) or not isinstance(d.get("pedido"), str) or d["pedido"] not in PEDIDOS:
        return None
    campos = PEDIDOS[d["pedido"]]
    opcionais = OPCIONAIS.get(d["pedido"], frozenset())
    if not ({"pedido", "id", *campos} - opcionais <= set(d) <= {"pedido", "id", *campos}) or not _inteiro_positivo(d["id"]):
        return None
    if not all(ok(d[c]) for c, ok in campos.items() if c in d):
        return None
    return d


def validar_do_nucleo(linha: str) -> dict | None:
    """Evento do canal (ou "painel.frente") com campos conhecidos, ou resposta {"resposta": id, "dados": ...}."""
    d = _json(linha, MAXIMO_RESPOSTA)
    if not isinstance(d, dict):
        return None
    if "resposta" in d:
        return d if set(d) == {"resposta", "dados"} and _inteiro_positivo(d["resposta"]) else None
    nome = d.get("evento")
    if not isinstance(nome, str) or (nome not in NOMES and nome != "painel.frente"):
        return None
    limpo = {"evento": nome}
    for campo, ok in _CAMPOS_EVENTO.items():
        if campo in d:
            if not ok(d[campo]):
                return None
            limpo[campo] = d[campo]
    return limpo
