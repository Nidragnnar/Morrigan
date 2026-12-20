"""Voz do dono: impressão da voz, quem ela atende, aprender e esquecer (sem o modelo de verdade)."""

import hashlib
import json

import numpy as np
import pytest

from morrigan import voz_dono
from morrigan.config import Config

SR = 16000


def _cfg(**k) -> Config:
    c = Config()
    for nome, v in k.items():
        setattr(c, nome, v)
    return c


class ImpressorFalso:
    """A "voz" é o valor da primeira amostra: 1 = você, 2 = outra pessoa; o tamanho decide se dá para julgar."""

    disponivel = True

    def __init__(self) -> None:
        def vetor(*xs):
            v = np.zeros(voz_dono.DIMENSAO)
            v[:len(xs)] = xs
            return v / np.linalg.norm(v)
        self.base = {1: vetor(1.0, 0.1, 0.0), 2: vetor(0.0, 1.0, 0.2), 3: vetor(1.0, 0.0, 1.0)}

    def impressao(self, audio, minimo=voz_dono.VOZ_MINIMA):
        if len(audio) < minimo * SR:
            return None
        return self.base[int(round(float(audio[0])))]


def _fala(quem: int, segundos: float = 2.0) -> np.ndarray:
    a = np.zeros(int(segundos * SR), np.float32)
    a[0] = quem
    return a


def _dono(tmp_path, **k) -> voz_dono.VozDono:
    return voz_dono.VozDono(_cfg(**k), tmp_path, impressor=ImpressorFalso())


# ---------------------------------------------------------------- características e voz

def test_caracteristicas_80_bandas_centradas():
    rng = np.random.default_rng(0)
    f = voz_dono.caracteristicas(rng.standard_normal(SR).astype(np.float32) * 0.1)
    assert f.shape == (98, 80) and f.dtype == np.float32
    assert np.allclose(f.mean(axis=0), 0, atol=1e-4)


def test_so_voz_tira_silencio_pelo_detector():
    z = np.zeros(voz_dono.QUADRO * 30, np.float32)  # alinhado aos quadros
    a = np.concatenate([z, np.full(voz_dono.QUADRO * 33, 0.3, np.float32), z])
    def fabrica():
        return lambda q: 0.9 if np.abs(q).max() > 1000 else 0.0  # quadro em int16, como o Silero recebe
    v = voz_dono.so_voz(a, fabrica)
    assert len(v) == voz_dono.QUADRO * 33 and np.all(np.abs(v) > 0.2)


def test_so_voz_sem_detector_usa_o_volume():
    a = np.concatenate([np.zeros(SR, np.float32), np.full(SR, 0.3, np.float32)])
    v = voz_dono.so_voz(a, None)
    assert abs(len(v) - SR) <= voz_dono.QUADRO


def test_so_voz_corta_em_4_segundos():
    v = voz_dono.so_voz(np.full(10 * SR, 0.3, np.float32), None)
    assert len(v) <= voz_dono.MAXIMO * SR


# ---------------------------------------------------------------- quem ela atende

def test_sem_vozes_ouve_todo_mundo(tmp_path):
    d = _dono(tmp_path)
    assert not d.ativo
    j = d.julgar(_fala(2))
    assert j.aceita and j.nota is None


def test_aprende_e_reconhece(tmp_path):
    d = _dono(tmp_path)
    ok, coerencia, _ = d.aprender("Ana", [_fala(1), _fala(1), _fala(1)])
    assert ok and coerencia > 0.9 and d.ativo
    assert d.julgar(_fala(1)).aceita
    j = d.julgar(_fala(2))
    assert not j.aceita and j.nota < d.cfg.voz_dono_limite
    assert [v["nome"] for v in d.vozes()] == ["Ana"]
    # gravado no arquivo, lido de novo por outra instância
    assert _dono(tmp_path).julgar(_fala(2)).aceita is False


def test_fala_curta_nao_da_para_julgar(tmp_path):
    d = _dono(tmp_path)
    d.aprender("Ana", [_fala(1)] * 3)
    j = d.julgar(_fala(2, segundos=0.5))  # "sim", "para", "Morrigan" sozinho
    assert j.aceita and j.nota is None


def test_mais_de_uma_voz_vale_a_mais_parecida(tmp_path):
    d = _dono(tmp_path)
    d.aprender("Ana", [_fala(1)] * 3)
    d.aprender("Bia", [_fala(2)] * 3)
    j = d.julgar(_fala(2))
    assert j.aceita and j.nome == "Bia"
    assert len(d.vozes()) == 2
    d.aprender("Ana", [_fala(3)] * 3)  # aprender de novo com o mesmo nome troca
    assert [v["nome"] for v in d.vozes()] == ["Bia", "Ana"]


def test_gravacoes_diferentes_nao_gravam(tmp_path):
    d = _dono(tmp_path)
    ok, coerencia, motivo = d.aprender("Ana", [_fala(1), _fala(2), _fala(1)])
    assert not ok and coerencia < voz_dono.COERENCIA_MINIMA and "diferentes" in motivo
    assert not d.ativo and not (tmp_path / voz_dono.ARQUIVO).exists()


def test_gravacao_curta_nao_grava(tmp_path):
    d = _dono(tmp_path)
    ok, _, motivo = d.aprender("Ana", [_fala(1), _fala(1, segundos=1.0), _fala(1)])
    assert not ok and "curta" in motivo


def test_esquecer(tmp_path):
    d = _dono(tmp_path)
    d.aprender("Ana", [_fala(1)] * 3)
    d.aprender("Bia", [_fala(2)] * 3)
    assert d.esquecer("bia") == 1 and [v["nome"] for v in d.vozes()] == ["Ana"]
    assert d.esquecer() == 1 and not d.ativo
    assert d.esquecer() == 0


def test_desligada_na_config_ouve_todo_mundo(tmp_path):
    _dono(tmp_path).aprender("Ana", [_fala(1)] * 3)
    d = _dono(tmp_path, voz_dono_ligado=False)
    assert not d.ativo and d.julgar(_fala(2)).aceita


def test_sem_modelo_ouve_todo_mundo(tmp_path):
    _dono(tmp_path).aprender("Ana", [_fala(1)] * 3)
    imp = ImpressorFalso()
    imp.disponivel = False
    d = voz_dono.VozDono(_cfg(), tmp_path, impressor=imp)
    assert not d.ativo and d.julgar(_fala(2)).aceita


def test_modelo_quebrado_nunca_deixa_surda(tmp_path):
    d = _dono(tmp_path)
    d.aprender("Ana", [_fala(1)] * 3)
    def quebra(audio, minimo=1.0):
        raise RuntimeError("onnx")
    d.impressor.impressao = quebra
    j = d.julgar(_fala(2))
    assert j.aceita and j.nota is None


@pytest.mark.parametrize("conteudo", ["", "{", "[]", '{"vozes": "x"}',
                                      '{"vozes": [{"nome": "Ana", "vetor": [1, 2]}]}',
                                      '{"vozes": [{"nome": 5, "vetor": [1, 0, 0]}]}',
                                      '{"vozes": [{"nome": "Ana", "vetor": ["a", 0, 0]}]}'])
def test_arquivo_estranho_conta_como_vazio(tmp_path, conteudo):
    (tmp_path / voz_dono.ARQUIVO).write_text(conteudo, encoding="utf-8")
    d = _dono(tmp_path)
    assert d.vozes() == [] and d.julgar(_fala(2)).aceita


def test_arquivo_gravado_inteiro(tmp_path):
    d = _dono(tmp_path)
    d.aprender("Ana", [_fala(1)] * 3)
    dados = json.loads((tmp_path / voz_dono.ARQUIVO).read_text(encoding="utf-8"))
    v = dados["vozes"][0]
    assert v["nome"] == "Ana" and len(v["vetor"]) == voz_dono.DIMENSAO and "criada" in v and v["coerencia"] > 0.9
    assert not list(tmp_path.glob("*.tmp"))


def test_ultimas_conferencias(tmp_path):
    d = _dono(tmp_path)
    d.aprender("Ana", [_fala(1)] * 3)
    for i in range(12):
        d.julgar(_fala(1 if i % 2 else 2), onde="nome")
    u = d.ultimas()
    assert len(u) == 10 and u[-1]["aceita"] is True and u[-2]["aceita"] is False
    assert u[-1]["onde"] == "nome" and isinstance(u[-1]["nota"], float) and u[-1]["hora"]


def test_julgar_em_fundo(tmp_path):
    d = _dono(tmp_path)
    d.aprender("Ana", [_fala(1)] * 3)
    assert d.julgar_em_fundo(_fala(2)).result(timeout=5).aceita is False


def test_limite_na_config():
    assert Config().voz_dono_limite == 0.30 and Config().voz_dono_ligado is True


def test_limite_lido_e_limitado(tmp_path):
    from morrigan.config import carregar
    p = tmp_path / "config.toml"
    p.write_text("[voz_dono]\nligado = false\nlimite = 5\n", encoding="utf-8")
    c = carregar(p)
    assert c.voz_dono_ligado is False and c.voz_dono_limite == 0.8
    p.write_text("[voz_dono]\nlimite = \"x\"\n", encoding="utf-8")
    assert carregar(p).voz_dono_limite == 0.30


# ---------------------------------------------------------------- baixar o modelo

class _Resposta:
    def __init__(self, dados: bytes) -> None:
        self.dados = dados

    def read(self, n=-1):
        d, self.dados = (self.dados, b"") if n < 0 else (self.dados[:n], self.dados[n:])
        return d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_baixar_confere_a_assinatura(tmp_path):
    dados = b"modelo" * 100
    destino = tmp_path / "m.onnx"
    sha = hashlib.sha256(dados).hexdigest()
    assert voz_dono.baixar_modelo(destino, sha=sha, abrir=lambda url, timeout: _Resposta(dados))
    assert destino.read_bytes() == dados
    # já está certo: não baixa de novo
    assert voz_dono.baixar_modelo(destino, sha=sha, abrir=lambda url, timeout: 1 / 0)


def test_baixar_errado_nao_fica(tmp_path):
    destino = tmp_path / "m.onnx"
    assert not voz_dono.baixar_modelo(destino, sha="0" * 64, abrir=lambda url, timeout: _Resposta(b"x"))
    assert not destino.exists() and not list(tmp_path.iterdir())
    assert not voz_dono.baixar_modelo(destino, sha="0" * 64, abrir=lambda url, timeout: 1 / 0)


def test_baixar_troca_o_arquivo_estragado(tmp_path):
    dados = b"certo"
    destino = tmp_path / "m.onnx"
    destino.write_bytes(b"estragado")
    assert voz_dono.baixar_modelo(destino, sha=hashlib.sha256(dados).hexdigest(),
                                  abrir=lambda url, timeout: _Resposta(dados))
    assert destino.read_bytes() == dados


def test_url_e_assinatura_fixas():
    assert voz_dono.URL.startswith("https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM/")
    assert voz_dono.SHA256 == "7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068"


# ---------------------------------------------------------------- o modelo de verdade (se baixado)

@pytest.mark.skipif(not voz_dono.MODELO.exists(), reason="modelo da voz do dono não baixado")
def test_modelo_de_verdade_separa_duas_vozes():
    from morrigan.voz import Voz
    cfg = Config()
    cfg.motor_voz = "kokoro"
    if not (cfg.kokoro_modelo.exists() and cfg.kokoro_vozes.exists()):
        pytest.skip("vozes do Kokoro não baixadas")

    def falar(voz: str, texto: str) -> np.ndarray:
        cfg.kokoro_voz = voz
        a, taxa = Voz(cfg).sintetizar(texto)
        a = a.astype(np.float32) / 32768.0  # a voz devolve int16
        n = int(len(a) * SR / taxa)
        return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)

    imp = voz_dono.Impressor()
    alex = [imp.impressao(falar("pm_alex", t)) for t in voz_dono.FRASES]
    media = np.mean(alex, axis=0)
    media /= np.linalg.norm(media)
    mesma = float(imp.impressao(falar("pm_alex", "Morrigan, quanto está o dólar hoje?")) @ media)
    outra = float(imp.impressao(falar("pf_dora", "Morrigan, quanto está o dólar hoje?")) @ media)
    assert mesma > 0.5 > outra and mesma - outra > 0.3
