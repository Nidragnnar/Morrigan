"""E6: fim da fala pelo Silero (além do volume) e menos ativação falsa. O Silero aqui é falso."""

import sys
import types

import numpy as np
import pytest

from morrigan import ouvido
from morrigan.config import Config, carregar
from morrigan.ouvido import TAXA, Cortador, FonteArquivo

VOZ, RUIDO = 3000, 2999  # mesmo volume; só o "Silero" sabe a diferença


def _som(*partes):
    nivel = {"voz": VOZ, "ruido": RUIDO, "pausa": 0, "baixo": 100}
    return np.concatenate([np.full(int(s * TAXA), nivel[tipo], np.int16) for tipo, s in partes])


def _detector(chamadas=None):
    def fabrica():
        if chamadas is not None:
            chamadas.append(1)
        return lambda q: 0.9 if int(q[0]) == VOZ else 0.05
    return fabrica


def test_ruido_alto_depois_da_fala_termina_na_hora():
    som = _som(("voz", 1.0), ("ruido", 5.0))
    sem = Cortador(Config()).proxima_fala(FonteArquivo(som))
    com = Cortador(Config(), detector=_detector()).proxima_fala(FonteArquivo(som))
    assert len(sem) / TAXA > 5.5          # só volume: o ventilador "continua a fala"
    assert len(com) / TAXA < 1.0 + 0.3 + 0.6 + 0.1  # fala + pré-áudio + 0,6 s de fim


def test_so_ruido_nao_vira_fala():
    fonte = FonteArquivo(_som(("ruido", 2.0)))
    assert Cortador(Config(), detector=_detector()).proxima_fala(fonte) is None


def test_sala_silenciosa_fica_igual():
    som = _som(("voz", 0.8), ("pausa", 0.3), ("voz", 1.2))
    sem = Cortador(Config()).proxima_fala(FonteArquivo(som))
    com = Cortador(Config(), detector=_detector()).proxima_fala(FonteArquivo(som))
    assert np.array_equal(sem, com)


def test_pausa_com_ruido_no_meio_nao_corta_cedo():
    # 0,4 s de ruído entre duas partes: menos que os 0,6 s de fim, a fala continua.
    som = _som(("voz", 0.8), ("ruido", 0.4), ("voz", 0.8))
    com = Cortador(Config(), detector=_detector()).proxima_fala(FonteArquivo(som))
    assert len(com) / TAXA > 2.0


def test_detector_novo_a_cada_fala():
    chamadas = []
    c = Cortador(Config(), detector=_detector(chamadas))
    c.proxima_fala(FonteArquivo(_som(("voz", 0.8))))
    c.proxima_fala(FonteArquivo(_som(("voz", 0.8))))
    assert len(chamadas) == 2


def test_detector_que_falha_volta_ao_volume():
    def quebra():
        def prob(q):
            raise RuntimeError("onnx")
        return prob
    som = _som(("voz", 1.0), ("pausa", 1.0))
    sem = Cortador(Config()).proxima_fala(FonteArquivo(som))
    com = Cortador(Config(), detector=quebra).proxima_fala(FonteArquivo(som))
    assert np.array_equal(sem, com)


def test_fala_curta_de_verdade_passa():
    # "Morrigan." sozinho: ~0,5 s de voz.
    a = Cortador(Config(), detector=_detector()).proxima_fala(FonteArquivo(_som(("voz", 0.5))))
    assert a is not None


def test_config_fim_pela_voz(tmp_path):
    assert Config().fim_pela_voz is True
    arq = tmp_path / "config.toml"
    arq.write_text("[escuta]\nfim_pela_voz = false\n", encoding="utf-8")
    assert carregar(arq).fim_pela_voz is False
    from morrigan.config import RAIZ
    assert "fim_pela_voz = true" in (RAIZ / "config.toml").read_text(encoding="utf-8")


def test_detector_da_config():
    assert ouvido.detector_da_config(Config()) is not None
    cfg = Config()
    cfg.fim_pela_voz = False
    assert ouvido.detector_da_config(cfg) is None


def test_app_usa_o_detector():
    from pathlib import Path
    fonte = (Path(ouvido.__file__).parent / "app.py").read_text(encoding="utf-8")
    assert "detector=detector_da_config(cfg)" in fonte


# ----- confiança do Whisper e ativação -----

class _Seg:
    def __init__(self, texto, logprob, sem_fala=0.01):
        self.text, self.avg_logprob, self.no_speech_prob = texto, logprob, sem_fala


@pytest.fixture
def transcritor(monkeypatch):
    class ModeloFalso:
        def __init__(self, nome, **k):
            self.segs = []

        def transcribe(self, audio, **k):
            return iter(self.segs), None
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=ModeloFalso))
    return ouvido.Transcritor(Config())


def test_transcritor_guarda_a_confianca(transcritor):
    transcritor.modelo.segs = [_Seg("Morrigan,", -0.2), _Seg(" abre o Chrome", -0.6)]
    assert transcritor.transcrever(np.zeros(TAXA, np.float32)) == "Morrigan, abre o Chrome"
    assert transcritor.confianca == pytest.approx(-0.4)
    transcritor.modelo.segs = []
    transcritor.transcrever(np.zeros(TAXA, np.float32))
    assert transcritor.confianca is None


@pytest.mark.parametrize("texto, confianca, esperado", [
    ("Morrigan, abre o Chrome", -2.5, True),     # o nome certo sempre vale
    ("Ei Morrigan, que horas são", None, True),
    ("Morigan, abre o Chrome", -0.3, True),      # parecido, mas o Whisper tinha certeza
    ("Morigan, abre o Chrome", -1.4, False),     # parecido e incerto: TV, música, outra pessoa
    ("Morigan, abre o Chrome", None, True),      # sem a medida: como antes
    ("Hoje fui ao mercado", -0.1, False),
    ("Morgana chegou atrasada na reunião.", -0.07, False),  # nome parecido sem vírgula, e não é pedido
    ("Moriria, que horas são?", -0.24, True),              # parecido, mas chamado (vírgula)
    ("Morigan abre o Chrome", -0.3, True),                 # sem vírgula, mas é um pedido que ela entende
    ("Morigan.", -0.3, True),                              # só o nome
])
def test_acordou(texto, confianca, esperado):
    from morrigan.roteador import acordou
    assert acordou(texto, ["morrigan"], confianca)[0] is esperado


def test_acordou_devolve_o_resto():
    from morrigan.roteador import acordou
    assert acordou("Morrigan, abre o Chrome", ["morrigan"], None) == (True, "abre o Chrome")


def test_teste_minha_voz_corta_a_mesma_gravacao_so_pelo_volume():
    import importlib.util
    from morrigan.config import RAIZ
    from morrigan.ouvido import QUADRO
    spec = importlib.util.spec_from_file_location("teste_minha_voz", RAIZ / "ferramentas" / "teste_minha_voz.py")
    t = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t)
    som = _som(("pausa", 0.5), ("voz", 1.0), ("ruido", 3.0))
    quadros = [som[i:i + QUADRO] for i in range(0, len(som) - QUADRO + 1, QUADRO)]
    audio, lidos = t.cortar_so_volume(quadros, 150.0, Config())
    assert audio is not None and lidos == len(quadros)  # só volume: o ruído não deixa terminar
    novo = Cortador(Config(), detector=_detector())
    g = t.Gravador(t.Lista(quadros))
    assert novo.proxima_fala(g) is not None and len(g.quadros) < len(quadros) - 50


def test_aquece_o_detector_na_abertura(monkeypatch):
    import faster_whisper.vad as vad
    chamadas = []
    monkeypatch.setattr(vad, "get_vad_model", lambda: chamadas.append(1))
    assert ouvido.aquecer_detector() is True and chamadas == [1]

    def quebra():
        raise RuntimeError("sem onnx")
    monkeypatch.setattr(vad, "get_vad_model", quebra)
    assert ouvido.aquecer_detector() is False
    from pathlib import Path
    fonte = (Path(ouvido.__file__).parent / "app.py").read_text(encoding="utf-8")
    assert "aquecer_detector" in fonte
