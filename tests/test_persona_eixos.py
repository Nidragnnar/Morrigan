"""Persona pelos eixos na personalidade personalizada (E5c)."""

import hashlib
import random
from datetime import datetime

import pytest

from morrigan.config import RAIZ, Config
from morrigan.habilidades.base import Evento
from morrigan.persona import Persona, multiplicador

EVS = [Evento("abrir.app", "Abrindo o Chrome.", {"nome": "o Chrome"}),
       Evento("pesquisa.google", "Pesquisando gatos.", {"termo": "gatos"}),
       Evento("memoria.guardou", "Guardado."), Evento("corvo.mostrado", "Pronto, o corvo voltou.")]


def _cfg(intensidade="personalizada", eixos=None):
    c = Config()
    c.personalidade = intensidade
    if eixos:
        c.sarcasmo, c.formalidade, c.humor, c.objetividade = eixos
    return c


# Falas congeladas (as de antes do E3): o teste confere a lógica dos atalhos e eixos, não o texto das falas,
# que ganha variações novas com o tempo.
REFERENCIA = RAIZ / "tests" / "dados" / "falas_referencia.toml"


def _falas(cfg, n=200, eventos=EVS):
    p = Persona(cfg, relogio=lambda: datetime(2026, 12, 3, 15, 0), aleatorio=random.Random(7), arquivo=REFERENCIA)
    return [p.falar(eventos[i % len(eventos)]) for i in range(n)]


# Gravado com o código de antes da E5c: os atalhos não podem mudar nada.
@pytest.mark.parametrize("jeito, esperado", [("sobria", "21e1d95955a1b361"), ("discreta", "5a4d40794e95ea95"),
                                            ("afiada", "f3f976f61fcf79ec")])
def test_atalhos_iguais_ao_de_hoje(jeito, esperado):
    # Eixos mexidos não podem vazar para o atalho.
    falas = _falas(_cfg(jeito, (4, 0, 4, 0)))
    assert hashlib.sha256("|".join(falas).encode()).hexdigest()[:16] == esperado


def test_objetividade_4_e_sobria():
    falas = _falas(_cfg(eixos=(4, 2, 4, 4)), eventos=EVS[:1])
    assert set(falas) == {"Abrindo o Chrome."}


def test_sem_sarcasmo_nem_humor_sem_comentario_mas_varia_base():
    falas = _falas(_cfg(eixos=(0, 2, 0, 2)), eventos=EVS[:1])
    bases = {"Abrindo o Chrome.", "Pronto: o Chrome.", "Abrindo o Chrome, um instante."}
    repetida = "O Chrome outra vez. Já está ficando íntimo."  # repetida segue a regra de sempre
    assert set(falas) <= bases | {repetida} and len(set(falas) & bases) > 1


def test_sarcasmo_alto_libera_afiada():
    falas = _falas(_cfg(eixos=(4, 2, 4, 2)), eventos=EVS[:1])
    assert "Abrindo o Chrome. Tente não se distrair, por favor." in falas


def test_sarcasmo_baixo_nao_libera_afiada():
    falas = _falas(_cfg(eixos=(2, 2, 4, 2)), eventos=EVS[:1])
    assert "Abrindo o Chrome. Tente não se distrair, por favor." not in falas


def test_multiplicador():
    assert multiplicador(_cfg("discreta")) is None
    assert multiplicador(_cfg(eixos=(4, 2, 4, 0))) == pytest.approx(8 / 3)
    assert multiplicador(_cfg(eixos=(3, 2, 3, 3))) == pytest.approx(1.0)
    assert multiplicador(_cfg(eixos=(4, 2, 4, 4))) == 0
