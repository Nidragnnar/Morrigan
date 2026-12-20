"""Lista branca do que o painel pode mudar na configuração, e como conferir cada valor.

Tudo vai para o config.local.toml por salvar_valor. "na_hora": vale sem reiniciar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

_CONTROLE = re.compile(r'["\\\x00-\x1f\x7f]')


def texto_seguro(v: Any, maximo: int) -> bool:
    """Texto que pode ir cru para o TOML: sem aspas, barra invertida, quebra de linha nem controle."""
    return isinstance(v, str) and len(v) <= maximo and not _CONTROLE.search(v)


def _uma_de(*validos) -> Callable[[Any], bool]:
    return lambda v: isinstance(v, str) and v in validos


def _sim_ou_nao(v: Any) -> bool:
    return isinstance(v, bool)


def _numero(minimo: float, maximo: float, inteiro: bool = False) -> Callable[[Any], bool]:
    tipos = (int,) if inteiro else (int, float)
    return lambda v: isinstance(v, tipos) and not isinstance(v, bool) and minimo <= v <= maximo


def _atalho(v: Any) -> bool:
    return texto_seguro(v, 40) and bool(re.fullmatch(r"[a-z0-9]+(?:\+[a-z0-9]+)*", v))


def _modelo(v: Any) -> bool:
    return texto_seguro(v, 60) and bool(re.fullmatch(r"[\w.:-]+", v))


def _voz_piper(v: Any) -> bool:
    # só um arquivo .onnx direto na pasta vozes (o atendente confere se ele existe)
    return texto_seguro(v, 120) and bool(re.fullmatch(r"vozes/[\w.-]+\.onnx", v)) and "kokoro" not in v


def _instrucoes(v: Any) -> bool:
    # aspas e barras podem (salvar_valor escapa); quebra de linha e controle não
    return isinstance(v, str) and len(v) <= 300 and not re.search(r"[\x00-\x1f\x7f]", v)


def _desligadas(v: Any) -> bool:
    from ..config import DESLIGAVEIS
    return isinstance(v, list) and len(v) == len(set(v)) and all(isinstance(m, str) and m in DESLIGAVEIS for m in v)


_JOGO = r'[^\\/:*?"<>|\x00-\x1f]{1,60}\.exe'  # nome de programa: sem pasta, aspas nem controle


def _jogos(v: Any) -> bool:
    # só nomes de programa .exe, sem pasta (o vigia compara com os processos abertos)
    return isinstance(v, list) and len(v) <= 30 and all(
        isinstance(p, str) and re.fullmatch(_JOGO, p, re.IGNORECASE)
        and not p.startswith(".") for p in v)


@dataclass(frozen=True)
class Opcao:
    secao: str
    chave: str
    atributo: str  # campo do Config
    valida: Callable[[Any], bool]
    na_hora: bool


def _o(nome: str, atributo: str, valida, na_hora: bool) -> tuple[str, Opcao]:
    secao, chave = nome.split(".")
    return nome, Opcao(secao, chave, atributo, valida, na_hora)


OPCOES: dict[str, Opcao] = dict([
    _o("escuta.modo", "modo", _uma_de("ambos", "palavra", "atalho"), False),
    _o("escuta.atalho", "atalho", _atalho, False),
    _o("escuta.silencio_fim", "silencio_fim", _numero(0.3, 2.0), False),
    _o("escuta.limiar_fala", "limiar_fala", _numero(0, 5000, inteiro=True), False),
    _o("escuta.abaixar_ao_ouvir", "abaixar_ao_ouvir", _sim_ou_nao, True),
    _o("ouvido.microfone", "microfone", lambda v: texto_seguro(v, 80), False),
    _o("ouvido.interromper_com_voz", "interromper_com_voz", _sim_ou_nao, True),
    _o("voz_dono.ligado", "voz_dono_ligado", _sim_ou_nao, True),
    _o("voz_dono.limite", "voz_dono_limite", _numero(0.1, 0.8), True),
    _o("voz.motor", "motor_voz", _uma_de("piper", "kokoro", "windows"), False),
    _o("voz.piper_modelo", "piper_modelo", _voz_piper, False),
    _o("voz.kokoro_voz", "kokoro_voz", _uma_de("pf_dora", "pm_alex", "pm_santa"), False),
    _o("voz.piper_lentidao", "piper_lentidao", _numero(0.5, 2.0), False),
    _o("voz.kokoro_velocidade", "kokoro_velocidade", _numero(0.5, 2.0), False),
    _o("cerebro.modelo", "ollama_modelo", _modelo, False),
    _o("clima.cidade", "cidade", lambda v: texto_seguro(v, 60), True),
    _o("jogo.automatico", "jogo_automatico", _sim_ou_nao, True),
    _o("jogo.modelo_leve", "jogo_modelo_leve", _modelo, False),
    _o("jogo.processos", "jogo_processos", _jogos, True),
    _o("personalidade.intensidade", "personalidade", _uma_de("sobria", "discreta", "afiada", "personalizada"), True),
    _o("personalidade.sarcasmo", "sarcasmo", _numero(0, 4, inteiro=True), True),
    _o("personalidade.formalidade", "formalidade", _numero(0, 4, inteiro=True), True),
    _o("personalidade.humor", "humor", _numero(0, 4, inteiro=True), True),
    _o("personalidade.objetividade", "objetividade", _numero(0, 4, inteiro=True), True),
    _o("personalidade.instrucoes", "instrucoes", _instrucoes, True),
    _o("habilidades.desligadas", "habilidades_desligadas", _desligadas, True),
    _o("historico.gravar", "historico_gravar", _sim_ou_nao, True),
    _o("atualizacao.procurar", "procurar_versao", _sim_ou_nao, True),
    _o("voz.volume", "voz_volume", _numero(0.25, 2.0), True),
    _o("corvo.mostrar", "corvo_mostrar", _sim_ou_nao, True),
    _o("corvo.tamanho", "corvo_tamanho", _numero(1, 3, inteiro=True), True),
    _o("corvo.velocidade", "corvo_velocidade", _uma_de("devagar", "normal", "rapido"), True),
    _o("corvo.frequencia", "corvo_frequencia", _uma_de("calmo", "normal", "agitado"), True),
    _o("corvo.no_jogo", "corvo_no_jogo", _uma_de("canto", "esconder"), True),
    _o("corvo.tela", "corvo_tela", _uma_de("todas", "principal", "ativa"), True),
    _o("corvo.olhar_cursor", "corvo_olhar_cursor", _sim_ou_nao, True),
])
