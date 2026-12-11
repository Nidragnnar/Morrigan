"""E2b: busca por significado (embeddings). O Ollama é falso: nada de rede nos testes."""

import json
import math
import threading
from datetime import datetime

import httpx
import pytest

from morrigan.config import Config, carregar
from morrigan.memoria import Memoria
from morrigan.vetores import Vetores

# Vetores "de sentido" de brinquedo: cada palavra-chave é uma dimensão.
EIXOS = ["gato", "bicho", "comer", "carro", "veiculo", "cafe", "musica", "violao", "instrumento"]
SINONIMOS = {"bichinho": "bicho", "gato": "bicho", "veiculo": "carro", "violao": "instrumento"}


def _vetor(texto: str) -> list[float]:
    from morrigan.texto import normalizar
    t = normalizar(texto)
    v = [float(e in t) for e in EIXOS]
    for palavra, eixo in SINONIMOS.items():
        if palavra in t:
            v[EIXOS.index(eixo)] += 1
    return v + [0.0 if any(v) else 1.0]  # sem nada a ver: uma dimensão só dela


class OllamaFalso:
    def __init__(self, falhar=None, demora=0.0):
        self.chamadas = []
        self.falhar = falhar
        self.demora = demora

    def __call__(self, request: httpx.Request) -> httpx.Response:
        corpo = json.loads(request.content)
        self.chamadas.append(corpo)
        if self.demora:
            raise httpx.ReadTimeout("devagar", request=request)
        if self.falhar == "sem_modelo":
            return httpx.Response(404, json={"error": "model not found"})
        if self.falhar == "fora":
            raise httpx.ConnectError("recusado", request=request)
        return httpx.Response(200, json={"embeddings": [_vetor(t) for t in corpo["input"]]})


def _vetores(tmp_path, ollama=None, **kw):
    ollama = ollama or OllamaFalso()
    http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(ollama))
    return Vetores("qwen3-embedding:0.6b", tmp_path / "memoria.json.vetores", http=http, em_fundo=lambda f: f(),
                   **kw), ollama


FATOS = ["Eu tenho um gato chamado Thor", "Meu carro é um Gol 2012", "Eu toco violão desde os 15 anos",
         "Eu prefiro café sem açúcar"]


def test_acha_pelo_sentido(tmp_path):
    v, _ = _vetores(tmp_path)
    v.preparar(FATOS)
    assert v.parecidas("o que eu dou de comer pro meu bichinho?", FATOS)[0] == "Eu tenho um gato chamado Thor"
    assert v.parecidas("qual veículo eu tenho?", FATOS)[0] == "Meu carro é um Gol 2012"


def test_nota_minima_e_limite(tmp_path):
    v, _ = _vetores(tmp_path)
    v.preparar(FATOS)
    assert v.parecidas("qual a capital da França?", FATOS) == []
    assert v.parecidas("meu gato bichinho", FATOS, n=1) == ["Eu tenho um gato chamado Thor"]


def test_so_processador_e_mantem_carregado(tmp_path):
    v, ollama = _vetores(tmp_path)
    v.preparar(FATOS)
    v.parecidas("meu gato", FATOS)
    assert all(c["options"]["num_gpu"] == 0 and c["keep_alive"] == "30m" for c in ollama.chamadas)
    assert all(c["model"] == "qwen3-embedding:0.6b" for c in ollama.chamadas)


def test_guarda_os_vetores_e_nao_recalcula(tmp_path):
    v, ollama = _vetores(tmp_path)
    v.preparar(FATOS)
    n = len(ollama.chamadas)
    v.preparar(FATOS)
    assert len(ollama.chamadas) == n
    v2, ollama2 = _vetores(tmp_path)
    v2.preparar(FATOS)
    assert ollama2.chamadas == []  # leu do arquivo
    assert v2.parecidas("meu gato", FATOS)[0] == "Eu tenho um gato chamado Thor"


def test_esquece_vetor_de_lembranca_apagada(tmp_path):
    v, _ = _vetores(tmp_path)
    v.preparar(FATOS)
    v.preparar(FATOS[:2])
    dados = json.loads((tmp_path / "memoria.json.vetores").read_text(encoding="utf-8"))
    assert set(dados["vetores"]) == set(FATOS[:2])


def test_outro_modelo_recalcula(tmp_path):
    v, _ = _vetores(tmp_path)
    v.preparar(FATOS)
    dados = json.loads((tmp_path / "memoria.json.vetores").read_text(encoding="utf-8"))
    dados["modelo"] = "outro"
    (tmp_path / "memoria.json.vetores").write_text(json.dumps(dados), encoding="utf-8")
    v2, ollama2 = _vetores(tmp_path)
    v2.preparar(FATOS)
    assert ollama2.chamadas


def test_lembranca_nova_ganha_vetor_depois(tmp_path):
    v, _ = _vetores(tmp_path)
    v.preparar(FATOS[:1])
    todos = FATOS[:1] + ["Meu carro é um Gol 2012"]
    assert v.parecidas("qual veículo eu tenho?", todos) == []  # ainda sem vetor: calcula para a próxima
    assert v.parecidas("qual veículo eu tenho?", todos) == ["Meu carro é um Gol 2012"]


@pytest.mark.parametrize("falha", ["sem_modelo", "fora"])
def test_sem_modelo_ou_ollama_parado_so_palavras(tmp_path, falha):
    v, _ = _vetores(tmp_path, OllamaFalso(falhar=falha))
    v.preparar(FATOS)
    assert v.parecidas("meu gato", FATOS) == []


def test_sem_modelo_para_de_tentar_por_um_tempo(tmp_path):
    agora = [0.0]
    v, ollama = _vetores(tmp_path, OllamaFalso(falhar="sem_modelo"), relogio=lambda: agora[0])
    v.parecidas("meu gato", FATOS)
    n = len(ollama.chamadas)
    v.parecidas("meu gato", FATOS)
    assert len(ollama.chamadas) == n
    agora[0] = 601
    v.parecidas("meu gato", FATOS)
    assert len(ollama.chamadas) > n


def test_lento_nao_trava(tmp_path):
    v, _ = _vetores(tmp_path)
    v.preparar(FATOS)
    v.http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(OllamaFalso(demora=1)))
    assert v.parecidas("meu gato", FATOS) == []


def test_desligado_no_jogo(tmp_path):
    v, ollama = _vetores(tmp_path, pausado=lambda: True)
    v.preparar(FATOS)
    assert v.parecidas("meu gato", FATOS) == [] and ollama.chamadas == []


def test_arquivo_ruim_recomeca(tmp_path):
    (tmp_path / "memoria.json.vetores").write_text("{lixo", encoding="utf-8")
    v, _ = _vetores(tmp_path)
    v.preparar(FATOS)
    assert v.parecidas("meu gato", FATOS)[0] == "Eu tenho um gato chamado Thor"


# ----- na memória -----

def test_memoria_acrescenta_as_parecidas(tmp_path):
    v, _ = _vetores(tmp_path)
    m = Memoria(tmp_path / "memoria.json", lambda: datetime(2026, 12, 10, 15))
    for f in FATOS + [f"Eu gosto da banda número {i}" for i in range(10)]:
        m.adicionar(f)
    m.semantica = v
    v.preparar(m.textos())
    r = m.relevantes("o que eu dou de comer pro meu bichinho?")
    assert "Eu tenho um gato chamado Thor" in r


def test_memoria_sem_semantica_igual_a_antes(tmp_path):
    m = Memoria(tmp_path / "memoria.json", lambda: datetime(2026, 12, 10, 15))
    for f in FATOS + [f"Eu gosto da banda número {i}" for i in range(10)]:
        m.adicionar(f)
    assert "Eu tenho um gato chamado Thor" not in m.relevantes("o que eu dou de comer pro meu bichinho?")


def test_memoria_semantica_com_erro_nao_quebra(tmp_path):
    class Quebrada:
        def parecidas(self, *a, **k):
            raise RuntimeError("x")
    m = Memoria(tmp_path / "memoria.json", lambda: datetime(2026, 12, 10, 15))
    m.adicionar("Eu tenho um gato chamado Thor")
    m.semantica = Quebrada()
    assert m.relevantes("bichinho") == ["Eu tenho um gato chamado Thor"]


def test_vetor_guardado_e_normalizado(tmp_path):
    v, _ = _vetores(tmp_path)
    v.preparar(["gato carro"])
    vet = v._vetores["gato carro"]
    assert math.isclose(sum(x * x for x in vet), 1.0, rel_tol=1e-4)


# ----- config -----

def test_config_padrao_desligado_e_config_toml_liga(tmp_path):
    assert Config().memoria_embeddings == ""
    arq = tmp_path / "c.toml"
    arq.write_text('[memoria]\nembeddings = "qwen3-embedding:0.6b"\n', encoding="utf-8")
    assert carregar(arq).memoria_embeddings == "qwen3-embedding:0.6b"
    from morrigan.config import RAIZ
    assert 'embeddings = "qwen3-embedding:0.6b"' in (RAIZ / "config.toml").read_text(encoding="utf-8")


def test_preparar_em_fundo_nao_bloqueia(tmp_path):
    feito = threading.Event()
    ollama = OllamaFalso()
    http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(ollama))
    v = Vetores("m", tmp_path / "v", http=http, em_fundo=lambda f: threading.Thread(target=lambda: (f(), feito.set())).start())
    v.preparar(FATOS)
    assert feito.wait(5)
    assert set(v._vetores) == set(FATOS)


def test_app_liga_os_vetores_so_com_o_config(tmp_path):
    from falsos import montar_morrigan
    m = montar_morrigan(Config(), tmp_path)
    m._ligar_vetores(tmp_path / "memoria.json.vetores")
    assert m.executor.memoria.semantica is None
    cfg = Config()
    cfg.memoria_embeddings = "qwen3-embedding:0.6b"
    m = montar_morrigan(cfg, tmp_path)
    m._ligar_vetores(tmp_path / "memoria.json.vetores", em_fundo=lambda f: None)
    v = m.executor.memoria.semantica
    assert v is not None and v.modelo == "qwen3-embedding:0.6b"
    m.jogo = type("J", (), {"jogando": True})()
    assert v.pausado()


# ----- achados da revisão -----

class FundoGuardado:
    """Segundo plano que só roda quando o teste manda (simula um cálculo em andamento)."""
    def __init__(self):
        self.fila = []

    def __call__(self, f):
        self.fila.append(f)

    def rodar(self):
        while self.fila:
            self.fila.pop(0)()


def test_esquecer_tira_os_textos_do_disco_na_hora(tmp_path):
    fundo = FundoGuardado()
    v, _ = _vetores(tmp_path)
    v.em_fundo = fundo
    v.preparar(FATOS)
    fundo.rodar()
    v.preparar(FATOS + ["Eu jogo Elden Ring"])  # cálculo em andamento (ainda na fila)
    v.preparar([])                               # "esquece tudo"
    assert not (tmp_path / "memoria.json.vetores").exists()
    fundo.rodar()                                # o cálculo antigo termina depois
    arq = tmp_path / "memoria.json.vetores"
    assert not arq.exists() or json.loads(arq.read_text(encoding="utf-8"))["vetores"] == {}
    assert v._vetores == {}


def test_apagar_uma_durante_o_calculo(tmp_path):
    fundo = FundoGuardado()
    v, _ = _vetores(tmp_path)
    v.em_fundo = fundo
    v.preparar(FATOS)
    v.preparar(FATOS[1:])
    fundo.rodar()
    dados = json.loads((tmp_path / "memoria.json.vetores").read_text(encoding="utf-8"))
    assert FATOS[0] not in dados["vetores"] and set(dados["vetores"]) == set(FATOS[1:])


def test_tempo_esgotado_tambem_espera(tmp_path):
    agora = [0.0]
    v, _ = _vetores(tmp_path, relogio=lambda: agora[0])
    v.preparar(FATOS)
    lento = OllamaFalso(demora=1)
    v.http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(lento))
    v.parecidas("gato carro", FATOS)
    v.parecidas("gato carro", FATOS)
    assert len(lento.chamadas) == 1  # a segunda nem tentou


def test_durante_o_calculo_so_palavras(tmp_path):
    fundo = FundoGuardado()
    v, ollama = _vetores(tmp_path)
    v.em_fundo = fundo
    v.preparar(FATOS)
    fundo.rodar()
    v.preparar(FATOS + ["Eu jogo Elden Ring"])
    n = len(ollama.chamadas)
    assert v.parecidas("meu gato", FATOS) == [] and len(ollama.chamadas) == n


def test_frase_de_uma_palavra_nao_usa(tmp_path):
    v, ollama = _vetores(tmp_path)
    v.preparar(FATOS)
    n = len(ollama.chamadas)
    assert v.parecidas("oi", FATOS) == [] and v.parecidas("obrigado!", FATOS) == []
    assert len(ollama.chamadas) == n


def test_corte_relativo_ignora_o_que_so_parece_um_pouco(tmp_path):
    v, _ = _vetores(tmp_path)
    muitos = FATOS + [f"Eu gosto de {x}" for x in ("cafe com leite", "cafe gelado", "cafe forte", "musica alta",
                                                   "musica calma", "musica boa")]
    v.preparar(muitos)
    r = v.parecidas("meu bichinho de estimação", muitos)
    assert r == ["Eu tenho um gato chamado Thor"]


def test_resposta_vazia_espera(tmp_path):
    agora = [0.0]

    class Vazio(OllamaFalso):
        def __call__(self, request):
            self.chamadas.append(1)
            return httpx.Response(200, json={"embeddings": []})
    v, _ = _vetores(tmp_path, relogio=lambda: agora[0])
    v._vetores = {"Eu tenho um gato chamado Thor": [1.0] + [0.0] * 9}
    vazio = Vazio()
    v.http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(vazio))
    assert v.parecidas("gato bichinho", ["Eu tenho um gato chamado Thor"]) == []
    v.parecidas("gato bichinho", ["Eu tenho um gato chamado Thor"])
    assert len(vazio.chamadas) == 1


def test_dimensao_diferente_recalcula(tmp_path):
    v, ollama = _vetores(tmp_path)
    v.preparar(FATOS)
    v._vetores[FATOS[0]] = [1.0, 0.0]  # de outro modelo com o mesmo nome
    v._salvar()
    v2, ollama2 = _vetores(tmp_path)
    v2.preparar(FATOS)
    assert all(len(x) == len(EIXOS) + 1 for x in v2._vetores.values())


def test_fundo_que_falha_nao_trava_para_sempre(tmp_path):
    v, _ = _vetores(tmp_path)

    def quebra(f):
        raise RuntimeError("sem thread")
    v.em_fundo = quebra
    v.preparar(FATOS)
    v.em_fundo = lambda f: f()
    v.preparar(FATOS)
    assert set(v._vetores) == set(FATOS)


def test_no_jogo_descarrega_o_modelo(tmp_path):
    jogando = [False]
    v, ollama = _vetores(tmp_path, pausado=lambda: jogando[0])
    v.preparar(FATOS)
    v.parecidas("gato carro", FATOS)
    jogando[0] = True
    v.parecidas("gato carro", FATOS)
    assert ollama.chamadas[-1]["keep_alive"] == 0
    n = len(ollama.chamadas)
    v.parecidas("gato carro", FATOS)
    assert len(ollama.chamadas) == n  # descarrega uma vez só
