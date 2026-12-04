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
    cfg.cidade = "Toledo"
    v = vocabulario(cfg)
    assert v.startswith("Morrigan.") and "nidra" in v and "modo trabalho" in v and "Toledo" in v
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


# ---------------------------------------------------------------- pasta com acento (espeak-ng)

def _copiar_dados(destino):
    import shutil
    import piper.phonemize_espeak as pe
    shutil.copytree(pe.ESPEAK_DATA_DIR, destino)
    return destino


def test_pasta_ascii_copia_para_programdata_so_com_acento(tmp_path, monkeypatch):
    from morrigan import voz
    pasta = tmp_path / "Ação" / "espeak-ng-data"
    (pasta / "voices").mkdir(parents=True)
    (pasta / "phontab").write_text("x", encoding="utf-8")
    (pasta / "voices" / "pt").write_text("v", encoding="utf-8")
    monkeypatch.setenv("ProgramData", str(tmp_path / "pd"))
    r = voz._pasta_ascii(pasta, "piper-1.0")
    # o nome "espeak-ng-data" fica no fim (o espeak procura por ele)
    assert r == str(tmp_path / "pd" / "Morrigan" / "espeak" / "piper-1.0" / "espeak-ng-data")
    assert (tmp_path / "pd" / "Morrigan" / "espeak" / "piper-1.0" / "espeak-ng-data" / "voices" / "pt").read_text(
        encoding="utf-8") == "v"
    assert voz._pasta_ascii(pasta, "piper-1.0") == r  # já copiada: usa a mesma
    assert not (tmp_path / "pd" / "Morrigan" / "espeak" / "piper-1.0.tmp").exists()
    simples = tmp_path / "simples"
    assert voz._pasta_ascii(simples, "piper-1.0") == str(simples)


def _rodar(codigo: str, programdata) -> str:
    import os
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", codigo], capture_output=True, encoding="utf-8",
                       errors="replace", timeout=60, creationflags=subprocess.CREATE_NO_WINDOW,
                       env={**os.environ, "ProgramData": str(programdata)})
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def test_piper_fala_com_os_dados_numa_pasta_com_acento(tmp_path):
    """O espeak-ng recebia a pasta com acento, caía num caminho de outra máquina e fechava a Morrigan."""
    dados = _copiar_dados(tmp_path / "Usuário João" / "espeak-ng-data")
    saida = _rodar("from pathlib import Path; from morrigan.voz import _pasta_ascii; "
                   "from piper.phonemize_espeak import EspeakPhonemizer; "
                   f"e = EspeakPhonemizer(_pasta_ascii(Path(r'{dados}'), 'piper-t')); print(e.phonemize('pt-br', 'olá'))",
                   tmp_path / "pd")
    assert "l" in saida


def test_kokoro_fala_com_os_dados_numa_pasta_com_acento(tmp_path):
    import shutil

    import espeakng_loader
    dados = tmp_path / "Usuário João" / "espeak-ng-data"
    shutil.copytree(espeakng_loader.get_data_path(), dados)
    saida = _rodar("from pathlib import Path; from morrigan.voz import _pasta_ascii; "
                   "from kokoro_onnx.tokenizer import Tokenizer; from kokoro_onnx.config import EspeakConfig; "
                   f"t = Tokenizer(EspeakConfig(data_path=_pasta_ascii(Path(r'{dados}'), 'kokoro-t'))); "
                   "print(t.phonemize('olá', 'pt-br'))", tmp_path / "pd")
    assert "l" in saida


def test_voz_passa_pasta_ascii_ao_piper_e_ao_kokoro():
    from pathlib import Path
    s = (Path(__file__).resolve().parent.parent / "morrigan" / "voz.py").read_text(encoding="utf-8")
    assert "espeak_data_dir=_pasta_ascii(" in s
    assert "EspeakConfig(data_path=_pasta_ascii(" in s
