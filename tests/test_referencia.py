"""Foto de referência: o entendimento de frases não pode mudar sem querer.

Se uma mudança for intencional, gere de novo: python ferramentas/gerar_referencia.py
"""

import json
from dataclasses import asdict
from pathlib import Path

from morrigan.comandos import remover_ativacao
from morrigan.roteador import interpretar
from morrigan.config import Config

DADOS = Path(__file__).parent / "dados" / "referencia_interpretar.json"


def _como_dict(cmd):
    if cmd is None:
        return None
    d = asdict(cmd)
    assert d.pop("origem", "regra") == "regra"
    return d


def test_interpretar_igual_a_referencia():
    palavras = Config().palavras_ativacao
    diferentes = []
    for item in json.loads(DADOS.read_text(encoding="utf-8")):
        _, resto = remover_ativacao(item["frase"], palavras)
        obtido = _como_dict(interpretar(resto))
        if obtido != item["comando"]:
            diferentes.append(f'{item["frase"]!r}: era {item["comando"]}, agora {obtido}')
    assert not diferentes, f"{len(diferentes)} frases mudaram:\n" + "\n".join(diferentes[:10])
