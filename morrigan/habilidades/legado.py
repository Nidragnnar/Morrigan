"""Provisória: as regras antigas de comandos.py, enquanto migram para as habilidades."""

from ..comandos import ACOES, _interpretar_legado
from .base import Habilidade, Regra

HABILIDADE = Habilidade("legado", ACOES, (Regra(1000, _interpretar_legado),))
