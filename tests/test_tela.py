"""'O que tem na minha tela?': print do monitor em foco + modelo de visão do Ollama (no PC)."""

import json
import threading
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image

from morrigan import visao
from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.habilidades import tela
from morrigan.habilidades.base import Contexto
from morrigan.roteador import interpretar
from morrigan.seguranca import Risco, avaliar

GB = 2**30


# ---------------------------------------------------------------- frases

@pytest.mark.parametrize("frase", [
    "o que tem na minha tela?", "o que tem na tela", "o que está na minha tela", "o que aparece na tela",
    "o que você está vendo?", "olha a minha tela", "dá uma olhada na minha tela", "olha minha tela",
    "o que diz esse erro?", "que erro é esse?", "explica esse erro", "me explica esse erro",
    "lê o que está escrito na tela", "lê o que está na tela", "que jogo é esse?", "que programa é esse?",
    "o que tem na minha tela agora?", "me diz o que tem na tela",
])
def test_frases_de_olhar(frase):
    c = interpretar(frase)
    assert c is not None and c.acao == "ver_tela", frase
    assert c.alvo == frase  # a pergunta vai inteira para o modelo de visão


@pytest.mark.parametrize("frase, acao", [
    ("tira um print", "print"), ("printa a tela", "print"), ("lê isso", "ler_selecao"),
    ("como está meu computador", "computador"),
])
def test_frases_parecidas_continuam(frase, acao):
    assert interpretar(frase).acao == acao


@pytest.mark.parametrize("frase", ["que música é essa", "tela azul do windows o que é", "limpa a tela"])
def test_nao_e_olhar(frase):
    c = interpretar(frase)
    assert c is None or c.acao != "ver_tela"


def test_so_pela_frase():
    conhecidas = {"ver_tela"}
    assert avaliar(Comando("ver_tela", origem="regra"), conhecidas) is Risco.LIVRE
    assert avaliar(Comando("ver_tela", origem="cerebro"), conhecidas) is Risco.BLOQUEADO
    assert avaliar(Comando("ver_tela", origem="rotina"), conhecidas) is Risco.BLOQUEADO


def test_pode_ser_desligada_no_painel():
    from morrigan.config import DESLIGAVEIS
    from morrigan.painel_atendente import HABILIDADES
    assert "tela" in DESLIGAVEIS and any(h["modulo"] == "tela" for h in HABILIDADES)


def test_config():
    c = Config()
    assert c.visao_ligado is True and c.visao_modelo == "qwen3-vl:4b"


def test_config_lida(tmp_path):
    from morrigan.config import carregar
    (tmp_path / "c.toml").write_text('[visao]\nligado = false\nmodelo = "qwen3-vl:8b"\n', encoding="utf-8")
    c = carregar(tmp_path / "c.toml")
    assert c.visao_ligado is False and c.visao_modelo == "qwen3-vl:8b"


# ---------------------------------------------------------------- partes do módulo visao

def test_cabe_na_placa():
    # medido: com o cliente do League aberto (3 GB de outros) a visão levou 100 a 150 s
    assert not visao.cabe_na_placa(int(3.05 * GB), int(7.98 * GB))
    assert visao.cabe_na_placa(int(1.5 * GB), int(7.98 * GB))
    assert visao.cabe_na_placa(int(3 * GB), 0)  # não sabe o total: tenta


@pytest.mark.parametrize("bruto, limpo", [
    ("Placar 3 x 1.", "Placar 3 x 1."),
    ("<think>pensando</think>\n**Placar** 3 x 1.", "Placar 3 x 1."),
    ("# Erro\n- arquivo `x.xlsx` em uso", "Erro arquivo x.xlsx em uso"),
    ("", ""), ("<think>só pensou", ""),
])
def test_resposta_limpa(bruto, limpo):
    assert visao.limpar(bruto) == limpo


def test_reduz_para_1280():
    img = Image.new("RGB", (3840, 2160))
    assert visao.reduzir(img).size == (1280, 720)
    assert visao.reduzir(Image.new("RGB", (1024, 768))).size == (1024, 768)


def _olhos(resposta: dict | None = None, erro: Exception | None = None, tags=("qwen3-vl:4b",)):
    pedidos = []

    def tratar(req: httpx.Request):
        if req.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": t} for t in tags]})
        pedidos.append(json.loads(req.content))
        if erro is not None:
            raise erro
        return httpx.Response(200, json=resposta or {"message": {"content": "Placar 3 x 1."}})
    http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(tratar))
    return visao.Olhos("http://ollama", "qwen3-vl:4b", http=http), pedidos


def test_olhar_manda_a_imagem_e_tira_o_modelo_da_placa_depois():
    olhos, pedidos = _olhos()
    assert olhos.olhar("o que tem na tela?", b"PNG") == "Placar 3 x 1."
    p, = pedidos
    assert p["model"] == "qwen3-vl:4b" and p["keep_alive"] == 0 and p["think"] is False and not p["stream"]
    assert p["options"]["num_predict"] <= 300  # nunca fica falando sem parar
    assert p["messages"][-1]["images"] == ["UE5H"] and p["messages"][-1]["content"] == "o que tem na tela?"
    assert "Não invente" in p["messages"][0]["content"]


def test_instalado():
    assert _olhos()[0].instalado()
    assert not _olhos(tags=("qwen3:8b",))[0].instalado()


# ---------------------------------------------------------------- a habilidade

class CerebroFalso:
    def __init__(self) -> None:
        self.modelo = "qwen3:8b"
        self.descarregados: list[str] = []
        self.aquecido = threading.Event()

    def descarregar(self, modelo):
        self.descarregados.append(modelo)

    def aquecer(self):
        self.aquecido.set()


class OlhosFalsos:
    def __init__(self, instalado=True, resposta="Placar 3 x 1.", erro=None) -> None:
        self._instalado, self.resposta, self.erro = instalado, resposta, erro
        self.baixando = False
        self.olhadas: list[tuple[str, bytes]] = []
        self.baixou = threading.Event()

    def instalado(self):
        return self._instalado

    def olhar(self, pergunta, png):
        self.olhadas.append((pergunta, png))
        if self.erro:
            raise self.erro
        return self.resposta

    def baixar(self):
        self.baixou.set()
        return True

    baixar_em_fundo = visao.Olhos.baixar_em_fundo  # o de verdade (thread + aviso)


class JogoFalso:
    def __init__(self, jogando=False, jogo_depois=False) -> None:
        self.jogando = jogando
        self.jogo_depois = jogo_depois  # o vigia acha um jogo logo depois de olhar
        self.pausas: list[float] = []
        self.pausa_ate = 7.0
        self.passos = 0

    def pausar(self, segundos):
        self.pausas.append(segundos)
        self.pausa_ate = 1000.0

    def passo(self):
        self.passos += 1
        self.jogando = self.jogando or self.jogo_depois


def _ctx(monkeypatch, olhos=None, jogando=False, confirma=True, cabe=True, cfg=None, jogo_depois=False):
    monkeypatch.setattr(tela.pc, "print_da_tela", lambda: b"PNG")
    monkeypatch.setattr(tela.visao, "placa_livre", lambda: cabe)
    avisos, perguntas = [], []
    n = SimpleNamespace(cerebro=CerebroFalso(), olhos=olhos if olhos is not None else OlhosFalsos(),
                        jogo=JogoFalso(jogando, jogo_depois), _trava_cerebro=threading.Lock(), tem_cerebro=True,
                        falas=[])
    n._falar = n.falas.append
    ctx = Contexto(cfg or Config(), [], None, None, lambda p: "", lambda p: perguntas.append(p) or confirma,
                   avisos.append, nucleo=n)
    return ctx, n, avisos, perguntas


def _rodar(ctx, frase="o que tem na minha tela?"):
    return tela.executar(Comando("ver_tela", frase), ctx)


def test_olha_e_responde(monkeypatch):
    ctx, n, _, _ = _ctx(monkeypatch)
    ev = _rodar(ctx)
    assert ev.padrao == "Placar 3 x 1." and ev.conteudo
    assert n.olhos.olhadas == [("o que tem na minha tela?", b"PNG")]
    assert n.cerebro.descarregados == ["qwen3:8b"]  # o cérebro sai da placa antes
    assert n.jogo.pausas  # o vigia do modo jogo não confunde a visão com um jogo
    assert n.cerebro.aquecido.wait(2)  # o cérebro volta em segundo plano


def test_sem_nucleo(monkeypatch):
    ctx, *_ = _ctx(monkeypatch)
    ctx.nucleo = None
    assert "Ollama" in _rodar(ctx).padrao


def test_desligada(monkeypatch):
    cfg = Config()
    cfg.visao_ligado = False
    ctx, n, *_ = _ctx(monkeypatch, cfg=cfg)
    assert "desligad" in _rodar(ctx).padrao and n.olhos.olhadas == []


def test_no_modo_jogo_nao_olha(monkeypatch):
    ctx, n, *_ = _ctx(monkeypatch, jogando=True)
    assert "modo jogo" in _rodar(ctx).padrao and n.olhos.olhadas == []


def test_placa_ocupada_nao_olha(monkeypatch):
    ctx, n, *_ = _ctx(monkeypatch, cabe=False)
    assert "placa de vídeo" in _rodar(ctx).padrao and n.olhos.olhadas == []
    assert n.cerebro.descarregados == []


def test_sem_modelo_pergunta_e_baixa(monkeypatch):
    olhos = OlhosFalsos(instalado=False)
    ctx, n, avisos, perguntas = _ctx(monkeypatch, olhos=olhos)
    ev = _rodar(ctx)
    assert "3 gigas" in perguntas[0] and "aviso" in ev.padrao
    assert olhos.baixou.wait(2)
    for _ in range(100):
        if avisos:
            break
        threading.Event().wait(0.02)
    assert avisos and "já posso olhar" in avisos[0] and not olhos.baixando


def test_sem_modelo_e_nao_quer(monkeypatch):
    olhos = OlhosFalsos(instalado=False)
    ctx, *_ = _ctx(monkeypatch, olhos=olhos, confirma=False)
    assert "Tudo bem" in _rodar(ctx).padrao and not olhos.baixou.is_set()


def test_ainda_baixando(monkeypatch):
    olhos = OlhosFalsos(instalado=False)
    olhos.baixando = True
    ctx, _, _, perguntas = _ctx(monkeypatch, olhos=olhos)
    assert "baixando" in _rodar(ctx).padrao and perguntas == []


def test_resposta_vazia(monkeypatch):
    ctx, n, *_ = _ctx(monkeypatch, olhos=OlhosFalsos(resposta=""))
    assert "Não consegui" in _rodar(ctx).padrao
    assert n.cerebro.aquecido.wait(2)


def test_demorou_demais(monkeypatch):
    ctx, n, *_ = _ctx(monkeypatch, olhos=OlhosFalsos(erro=httpx.ReadTimeout("x")))
    assert "Demorou" in _rodar(ctx).padrao
    assert n.cerebro.aquecido.wait(2)  # mesmo assim o cérebro volta


def test_ollama_fora(monkeypatch):
    ctx, *_ = _ctx(monkeypatch, olhos=OlhosFalsos(erro=httpx.ConnectError("x")))
    assert "Ollama" in _rodar(ctx).padrao


def test_jogo_pausar():
    from morrigan.jogo import ControladorJogo
    agora = [100.0]
    j = ControladorJogo(Config(), None, threading.Lock(), relogio=lambda: agora[0])
    j.pausar(90)
    assert j.pausa_ate == 190
    j.pausa_ate = 500
    j.pausar(10)  # nunca encurta uma pausa maior (o "sai do modo jogo" pausa 10 min)
    assert j.pausa_ate == 500


# ---------------------------------------------------------------- revisão independente

def test_ordem_e_trava(monkeypatch):
    ordem = []
    ctx, n, *_ = _ctx(monkeypatch)
    n.jogo.pausar = lambda s: ordem.append("pausar")
    n.cerebro.descarregar = lambda m: ordem.append(("descarregar", n._trava_cerebro.locked()))
    olhar = n.olhos.olhar
    n.olhos.olhar = lambda p, png: ordem.append(("olhar", n._trava_cerebro.locked())) or olhar(p, png)
    _rodar(ctx)
    assert ordem == ["pausar", ("descarregar", True), ("olhar", True)]
    assert n.falas == ["Deixa eu olhar."]  # avisa antes dos ~15 s calada


def test_pausa_do_vigia_volta_ao_que_era(monkeypatch):
    ctx, n, *_ = _ctx(monkeypatch)
    _rodar(ctx)
    assert n.jogo.pausa_ate == 7.0  # não deixa o vigia cego por 2 min depois de olhar
    assert n.cerebro.aquecido.wait(2) and n.jogo.passos == 1  # olha o PC antes de devolver o cérebro


def test_jogo_aberto_logo_depois_nao_carrega_o_cerebro_grande(monkeypatch):
    ctx, n, *_ = _ctx(monkeypatch, jogo_depois=True)
    _rodar(ctx)
    for _ in range(100):
        if n.jogo.passos:
            break
        threading.Event().wait(0.02)
    threading.Event().wait(0.1)
    assert n.jogo.passos == 1 and not n.cerebro.aquecido.is_set()


def test_print_falhou(monkeypatch):
    ctx, n, *_ = _ctx(monkeypatch)
    def falha():
        raise OSError("tela bloqueada")
    monkeypatch.setattr(tela.pc, "print_da_tela", falha)
    assert "print" in _rodar(ctx).padrao and n.cerebro.descarregados == []


@pytest.mark.parametrize("bruto, limpo", [
    ("O arquivo meu_arquivo_final.xlsx está aberto.", "O arquivo meu_arquivo_final.xlsx está aberto."),
    ("Okay, the user wants...</think>Placar 3 x 1.", "Placar 3 x 1."),
])
def test_limpar_revisao(bruto, limpo):
    assert visao.limpar(bruto) == limpo


@pytest.mark.parametrize("frase", ["pode me dizer o que tem na tela", "você pode olhar a minha tela", "lê a tela",
                                   "o que tem escrito na tela", "o que tem aí na minha tela"])
def test_frases_revisao(frase):
    c = interpretar(frase)
    assert c is not None and c.acao == "ver_tela", frase


def _olhos_pull(linhas, status=200):
    def tratar(req):
        return httpx.Response(status, content="\n".join(json.dumps(x) for x in linhas).encode())
    http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(tratar))
    return visao.Olhos("http://ollama", "qwen3-vl:4b", http=http)


def test_baixar_le_o_progresso_ate_o_fim():
    assert _olhos_pull([{"status": "pulling manifest"}, {"status": "downloading", "completed": 1}, {"status": "success"}]).baixar()
    assert not _olhos_pull([{"status": "pulling manifest"}, {"error": "sem rede"}]).baixar()
    assert not _olhos_pull([{"status": "pulling manifest"}]).baixar()  # parou no meio
    assert not _olhos_pull([], status=500).baixar()


def test_baixar_tem_limite_de_espera():
    import inspect
    fonte = inspect.getsource(visao.Olhos.baixar)
    assert "timeout=None" not in fonte and "stream" in fonte  # rede caída não prende o "baixando" para sempre
