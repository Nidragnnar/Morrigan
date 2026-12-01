from datetime import datetime

import pytest

from morrigan import app as app_mod
from morrigan.config import Config


def test_ajustar_voz_tem_limites(tmp_path, monkeypatch):
    from morrigan import config as config_mod
    from morrigan.voz import Voz
    arq = tmp_path / "config.toml"
    arq.write_text("[voz]\n", encoding="utf-8")
    monkeypatch.setattr(config_mod, "RAIZ", tmp_path)
    v = Voz.__new__(Voz)  # sem carregar modelo de voz
    v.cfg, v._sapi = Config(), None
    for _ in range(10):
        v.ajustar("rapido")
        v.ajustar("baixo")
    assert (v.cfg.voz_velocidade, v.cfg.voz_volume) == (1.6, 0.25)
    assert config_mod.carregar(arq).voz_velocidade == 1.6


def test_limpar_para_fala():
    from morrigan.voz import limpar_para_fala
    assert limpar_para_fala("O oceano é enorme! 🌊🐳") == "O oceano é enorme!"
    assert limpar_para_fala("🌊") == ""
    assert limpar_para_fala("São 20 horas, 25°C e 50% de chance — ok?") == "São 20 horas, 25°C e 50% de chance — ok?"


def test_vocabulario_personalizado():
    from morrigan.ouvido import VOCABULARIO, vocabulario
    cfg = Config()
    assert vocabulario(cfg) == VOCABULARIO
    cfg.apelidos = {"chrome": "Google Chrome", "nidra": "NidraRealm"}
    cfg.rotinas = {"modo trabalho": ["abre o VS Code"]}
    cfg.cidade = "Rondon"
    v = vocabulario(cfg)
    assert v.startswith("Morrigan.") and "nidra" in v and "modo trabalho" in v and "Rondon" in v
    assert v.lower().count("chrome") == 1  # não repete o que já está na dica fixa
    cfg.apelidos = {f"programa numero {i}": "x" for i in range(100)}
    assert len(vocabulario(cfg)) <= 240


def test_escolher_microfone():
    from morrigan.ouvido import escolher_microfone
    devs = [{"name": "Alto-falantes (fifine)", "max_input_channels": 0},
            {"name": "Microfone (fifine Headset)", "max_input_channels": 1},
            {"name": "Microfone (Webcam)", "max_input_channels": 2}]
    assert escolher_microfone(devs, "fifine") == 1  # pula a saída de som com o mesmo nome
    assert escolher_microfone(devs, "WEBCAM") == 2
    assert escolher_microfone(devs, "") is None
    assert escolher_microfone(devs, "inexistente") is None


@pytest.mark.parametrize("h, m, texto", [
    (0, 0, "É meia-noite em ponto."),
    (1, 1, "É uma hora e 1 minuto."),
    (12, 30, "É meio-dia e 30 minutos."),
    (13, 5, "São 13 horas e 5 minutos."),
    (21, 0, "São 21 horas em ponto."),
])
def test_hora_falada(h, m, texto):
    assert app_mod.hora_falada(datetime(2026, 11, 29, h, m)) == texto


def test_data_falada():
    assert app_mod.data_falada(datetime(2026, 11, 29)) == "Hoje é domingo, 29 de novembro."


@pytest.mark.parametrize("seg, texto", [
    (30, "30 segundos"), (60, "1 minuto"), (300, "5 minutos"),
    (5400, "1 hora e 30 minutos"), (7261, "2 horas e 1 minuto e 1 segundo"),
])
def test_duracao_falada(seg, texto):
    assert app_mod.duracao_falada(seg) == texto


def test_dividir_frases():
    from morrigan.voz import dividir_frases
    assert dividir_frases("Ok. A capital é Paris. Quer mais alguma coisa?") == [
        "Ok. A capital é Paris.", "Quer mais alguma coisa?"]
