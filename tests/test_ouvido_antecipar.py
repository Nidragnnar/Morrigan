"""Fim da fala mais cedo: numa pausa de 0,3 s ela já começa a reconhecer; se a fala acabar ali
(0,6 s de silêncio, como antes), o texto já está quase pronto. Se você voltar a falar, descarta."""

import sys
import threading
import types

import numpy as np
import pytest

from morrigan import ouvido
from morrigan.config import Config
from morrigan.ouvido import QUADRO, TAXA, Cortador, FonteArquivo


def _fala(*partes):
    """("voz", segundos) / ("pausa", segundos) em int16."""
    return np.concatenate([np.full(int(s * TAXA), 3000 if tipo == "voz" else 0, np.int16) for tipo, s in partes])


def _cortador():
    c = Cortador(Config())
    pausas, retomadas = [], []
    c.ao_pausar = pausas.append
    c.ao_retomar = lambda: retomadas.append(True)
    return c, pausas, retomadas


def test_pausa_no_fim_antecipa_o_comeco_do_audio():
    c, pausas, retomadas = _cortador()
    audio = c.proxima_fala(FonteArquivo(_fala(("voz", 1.0))))
    assert len(pausas) == 1 and not retomadas
    assert np.array_equal(audio[:len(pausas[0])], pausas[0])
    # Antecipou 0,3 s antes do fim (0,6 s de silêncio).
    assert len(audio) - len(pausas[0]) == 10 * QUADRO


def test_pausa_curta_no_meio_e_descartada():
    c, pausas, retomadas = _cortador()
    audio = c.proxima_fala(FonteArquivo(_fala(("voz", 1.0), ("pausa", 0.45), ("voz", 0.6))))
    assert len(pausas) == 2 and len(retomadas) == 1
    assert len(audio) > TAXA * 2.0  # a fala não foi cortada na pausa
    assert np.array_equal(audio[:len(pausas[-1])], pausas[-1])


def test_pausa_depois_do_nome_nao_antecipa():
    # "Morrigan… abre o Chrome": antecipar só o nome ocuparia o processador e atrasaria o pedido.
    c, pausas, retomadas = _cortador()
    audio = c.proxima_fala(FonteArquivo(_fala(("voz", 0.6), ("pausa", 0.45), ("voz", 1.0))))
    assert len(pausas) == 1 and not retomadas  # só a pausa do fim
    assert np.array_equal(audio[:len(pausas[0])], pausas[0])


def test_fala_curta_nao_antecipa():
    c, pausas, _ = _cortador()
    assert c.proxima_fala(FonteArquivo(_fala(("voz", 0.6)))) is not None
    assert not pausas


def test_sem_ganchos_funciona_como_antes():
    audio = Cortador(Config()).proxima_fala(FonteArquivo(_fala(("voz", 1.0))))
    assert audio is not None and len(audio) > TAXA


def test_gancho_que_falha_nao_derruba_a_escuta():
    c = Cortador(Config())

    def quebra(*_):
        raise RuntimeError("x")
    c.ao_pausar, c.ao_retomar = quebra, quebra
    assert c.proxima_fala(FonteArquivo(_fala(("voz", 0.6), ("pausa", 0.45), ("voz", 0.6)))) is not None


class _Seg:
    def __init__(self, texto):
        self.text = texto


@pytest.fixture
def transcritor(monkeypatch):
    class ModeloFalso:
        def __init__(self, nome, **k):
            self.vistos = []
            self.liberar = threading.Event()
            self.liberar.set()
            self.falhar = False

        def transcribe(self, audio, **k):
            self.liberar.wait(5)
            self.vistos.append(len(audio))
            if self.falhar:
                self.falhar = False
                raise RuntimeError("falhou")
            return iter([_Seg(f"{len(audio)}")]), None
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=ModeloFalso))
    t = ouvido.Transcritor(Config())
    yield t
    t.modelo.liberar.set()


def _ate(n, extra=0):
    a = np.linspace(-0.5, 0.5, n).astype(np.float32)
    return a, np.concatenate([a, np.zeros(extra, np.float32)])


def test_fala_que_acabou_na_pausa_usa_o_texto_antecipado(transcritor):
    a, final = _ate(8000, 4800)
    transcritor.antecipar(a)
    assert transcritor.transcrever(final) == "8000"
    assert transcritor.modelo.vistos == [8000]  # não reconheceu de novo


def test_fala_que_continuou_reconhece_tudo(transcritor):
    a, _ = _ate(8000)
    transcritor.antecipar(a)
    transcritor.descartar()
    final = np.concatenate([a, np.ones(8000, np.float32)])
    assert transcritor.transcrever(final) == "16000"


def test_audio_de_outra_fala_nao_usa_o_antecipado(transcritor):
    a, _ = _ate(8000)
    transcritor.antecipar(a)
    outro = np.ones(12000, np.float32)
    assert transcritor.transcrever(outro) == "12000"


def test_descartar_cancela_o_que_nem_comecou(transcritor):
    m = transcritor.modelo
    m.liberar.clear()  # o 1º antecipado fica preso reconhecendo
    a, _ = _ate(8000)
    b, _ = _ate(9000)
    transcritor.antecipar(a)
    transcritor.antecipar(b)  # entra na fila atrás do 1º
    transcritor.descartar()
    m.liberar.set()
    assert transcritor.transcrever(np.ones(5000, np.float32)) == "5000"
    assert 9000 not in m.vistos


def test_antecipado_que_falhou_reconhece_de_novo(transcritor):
    transcritor.modelo.falhar = True
    a, final = _ate(8000, 4800)
    transcritor.antecipar(a)
    assert transcritor.transcrever(final) == str(len(final))


def test_config_antecipar(tmp_path):
    from morrigan.config import carregar
    assert Config().antecipar_fala is True
    arq = tmp_path / "config.toml"
    arq.write_text("[escuta]\nantecipar = false\n", encoding="utf-8")
    assert carregar(arq).antecipar_fala is False


def test_app_liga_o_cortador_ao_transcritor():
    from pathlib import Path
    fonte = (Path(ouvido.__file__).parent / "app.py").read_text(encoding="utf-8")
    assert "if cfg.antecipar_fala:" in fonte
    assert "Cortador(cfg, ao_pausar=self.ouvido.antecipar, ao_retomar=self.ouvido.descartar)" in fonte
