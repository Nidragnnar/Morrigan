"""E1: bateria de diálogos de 2 a 3 falas, pela Morrigan inteira (regras, contexto, segurança e cérebro).

As habilidades são trocadas por uma que só anota o comando: nada abre, fecha nem desliga de verdade."""

from __future__ import annotations

import pytest

from morrigan import habilidades
from morrigan.config import Config
from morrigan.contexto import EXPIRA, Recente
from morrigan.habilidades.base import Habilidade
from morrigan.texto import normalizar

from falsos import CerebroFalso, montar_morrigan


class Relogio:
    def __init__(self) -> None:
        self.t = 5000.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def feitos(monkeypatch):
    lista = []
    todas = habilidades.acoes()

    def executar(c, ctx):
        lista.append(c)
        return "Feito."
    falsas = {a: Habilidade("falsa", (a,), executar=executar) for a in todas}
    monkeypatch.setattr(habilidades, "por_acao", lambda: falsas)
    return lista


def _montar(tmp_path, respostas=(), cerebro=None, cfg=None):
    m = montar_morrigan(cfg or Config(), tmp_path, respostas_usuario=respostas,
                        cerebro=cerebro or CerebroFalso([(None, "Hum.")] * 5))
    m.recente = Recente(Relogio())
    return m


def _resumo(feitos):
    return [(c.acao, normalizar(c.alvo), c.valor) for c in feitos]


# (falas, respostas quando ela pergunta, comandos executados)
DIALOGOS = [
    # Os 7 exemplos do pedido (e o do Spotify).
    (["abre o Spotify", "coloca Legião Urbana"], ["Toca Tempo Perdido."],
     [("abrir", "spotify", None), ("spotify", "tempo perdido legiao urbana", None)]),
    (["fecha o Chrome", "abre ele"], [], [("fechar", "chrome", None), ("abrir", "chrome", None)]),
    (["abre o Spotify", "fecha ele"], [], [("abrir", "spotify", None), ("fechar", "spotify", None)]),
    (["aumenta o volume", "faz novamente"], [], [("volume_subir", "", 10), ("volume_subir", "", 10)]),
    (["vai chover hoje?", "e amanhã?"], [], [("clima", "hoje", None), ("clima", "amanha", None)]),
    (["pesquisa iPhone 15", "quanto custa isso?"], [], [("pesquisar", "iphone 15", None), ("pesquisar", "preco iphone 15", None)]),
    (["aumenta o volume", "agora faz o contrário"], [], [("volume_subir", "", 10), ("volume_descer", "", 10)]),
    # Spotify.
    (["abre o Spotify", "coloca Legião Urbana"], ["não"], [("abrir", "spotify", None), ("spotify", "legiao urbana", None)]),
    (["abre o Spotify", "bota Legião Urbana"], ["sim", "Faroeste Caboclo"],
     [("abrir", "spotify", None), ("spotify", "faroeste caboclo legiao urbana", None)]),
    (["toca Coldplay", "coloca Legião Urbana"], [""], [("spotify", "coldplay", None), ("spotify", "legiao urbana", None)]),
    (["abre o Spotify", "toca Tempo Perdido"], [], [("abrir", "spotify", None), ("spotify", "tempo perdido", None)]),
    # De novo.
    (["aumenta o volume em 20", "faz isso de novo"], [], [("volume_subir", "", 20), ("volume_subir", "", 20)]),
    (["volta o som", "de novo"], [], [("som", "", None), ("som", "", None)]),
    (["abre o Chrome", "outra vez"], [], [("abrir", "chrome", None), ("abrir", "chrome", None)]),
    (["próxima música", "mais uma vez"], [], [("midia_proxima", "", None), ("midia_proxima", "", None)]),
    (["vai chover hoje?", "de novo"], [], [("clima", "hoje", None), ("clima", "hoje", None)]),
    # O contrário.
    (["muta", "o contrário"], [], [("mudo", "", None), ("som", "", None)]),
    (["abre o Chrome", "faz o contrário"], [], [("abrir", "chrome", None), ("fechar", "chrome", None)]),
    (["fecha o Chrome", "o contrário"], [], [("fechar", "chrome", None), ("abrir", "chrome", None)]),
    (["próxima música", "ao contrário"], [], [("midia_proxima", "", None), ("midia_anterior", "", None)]),
    (["liga o modo jogo", "agora faz o contrário"], [], [("modo_jogo", "", 1), ("modo_jogo", "", 0)]),
    (["pode voltar", "o contrário"], [], [("nao_perturbe", "", 0), ("nao_perturbe", "", 3600)]),
    (["abaixa o volume em 30", "o contrário"], [], [("volume_descer", "", 30), ("volume_subir", "", 30)]),
    # Mais / menos.
    (["deixa o volume em 30", "mais um pouco"], [], [("volume_definir", "", 30), ("volume_subir", "", 10)]),
    (["abaixa o volume", "mais"], [], [("volume_descer", "", 10), ("volume_descer", "", 10)]),
    (["aumenta o volume", "menos"], [], [("volume_subir", "", 10), ("volume_descer", "", 10)]),
    (["volume no máximo", "abaixa um pouco"], [], [("volume_definir", "", 100), ("volume_descer", "", 10)]),
    (["aumenta o volume", "mais", "mais"], [], [("volume_subir", "", 10)] * 3),
    # Ele / ela.
    (["vai pro Spotify", "fecha ela"], [], [("focar", "spotify", None), ("fechar", "spotify", None)]),
    (["abre o Chrome", "abre o Spotify", "fecha ele"], ["o chrome"],
     [("abrir", "chrome", None), ("abrir", "spotify", None), ("fechar", "chrome", None)]),
    (["abre o Chrome", "fecha o Chrome", "abre ele de novo"], [],
     [("abrir", "chrome", None), ("fechar", "chrome", None), ("abrir", "chrome", None)]),
    (["abre o bloco de notas", "fecha ele"], [], [("abrir", "bloco de notas", None), ("fechar", "bloco de notas", None)]),
    (["que horas são?", "fecha ele"], ["o bloco de notas"], [("hora", "", None), ("fechar", "bloco de notas", None)]),
    # E ...?
    (["vai chover hoje?", "e no sábado?"], [], [("clima", "hoje", None), ("clima", "sabado", None)]),
    (["vai chover amanhã?", "e depois de amanhã?"], [], [("clima", "amanha", None), ("clima", "depois", None)]),
    (["quanto está o dólar?", "e o euro?"], [], [("cotacao", "usd", None), ("cotacao", "eur", None)]),
    (["quanto está o dólar?", "e o euro?", "e o bitcoin?"], [],
     [("cotacao", "usd", None), ("cotacao", "eur", None), ("cotacao", "btc", None)]),
    # Continua igual.
    (["abre o Spotify", "fecha isso"], [], [("abrir", "spotify", None), ("janela", "fechar", None)]),
    (["abre o Chrome", "fecha o Spotify"], [], [("abrir", "chrome", None), ("fechar", "spotify", None)]),
    (["aumenta o volume", "que horas são?"], [], [("volume_subir", "", 10), ("hora", "", None)]),
]


@pytest.mark.parametrize("falas, respostas, esperado", DIALOGOS, ids=[" / ".join(d[0]) for d in DIALOGOS])
def test_dialogo(tmp_path, feitos, falas, respostas, esperado):
    m = _montar(tmp_path, respostas)
    for f in falas:
        m.processar(f)
    assert _resumo(feitos) == esperado


def test_a_bateria_tem_pelo_menos_40_dialogos():
    assert len(DIALOGOS) + len(SENSIVEIS) + len(AMBIGUOS) >= 40


# ----- (c) nada sensível por referência sem confirmar -----

SENSIVEIS = [
    (["desliga o computador", "faz de novo"], ["sim", "não"], ["desligar"]),
    (["bloqueia o PC", "de novo"], ["não"], ["bloquear"]),
    (["fecha isso", "de novo"], ["não"], ["janela"]),
    (["bloqueia o PC", "de novo"], ["sim"], ["bloquear", "bloquear"]),
]


@pytest.mark.parametrize("falas, respostas, esperado", SENSIVEIS, ids=[" / ".join(d[0]) + " " + d[1][-1] for d in SENSIVEIS])
def test_sensivel_por_referencia_confirma(tmp_path, feitos, falas, respostas, esperado):
    m = _montar(tmp_path, respostas)
    for f in falas:
        m.processar(f)
    assert [c.acao for c in feitos] == esperado
    assert m.respostas_usuario == []  # perguntou (e gastou a resposta)


# ----- (b) ambíguo pergunta; sem nada recente, ela diz -----

AMBIGUOS = [
    (["abre o Chrome", "abre o Spotify", "fecha ele"], ["sei lá"], "não fechei", 2),
    (["faz de novo"], [], "Não fiz nada", 0),
    (["agora faz o contrário"], [], "Não fiz nada", 0),
    (["que horas são?", "o contrário"], [], "não tenho como desfazer", 1),
    (["que horas são?", "fecha ele"], [""], None, 1),
]


@pytest.mark.parametrize("falas, respostas, fala, n", AMBIGUOS, ids=[" / ".join(d[0]) for d in AMBIGUOS])
def test_ambiguo_ou_sem_nada_nao_adivinha(tmp_path, feitos, falas, respostas, fala, n):
    m = _montar(tmp_path, respostas)
    for f in falas:
        m.processar(f)
    assert len(feitos) == n
    if fala:
        assert fala in m.voz.falas[-1]
    assert m.cerebro.frases == []  # não foi adivinhar no cérebro


def test_referencia_vencida_nao_vale(tmp_path, feitos):
    m = _montar(tmp_path, [""])
    m.processar("abre o Chrome")
    m.recente.relogio.t += EXPIRA + 1
    m.processar("fecha ele")
    assert _resumo(feitos) == [("abrir", "chrome", None)]
    assert m.voz.falas[-1] == "Fechar qual programa?"


# ----- o cérebro recebe uma linha, não a conversa -----

def test_cerebro_recebe_a_linha_das_ultimas_acoes(tmp_path, feitos):
    m = _montar(tmp_path)
    m.processar("abre o Chrome")
    m.recente.relogio.t += 20
    m.processar("me explica melhor")
    assert m.cerebro.frases == ["me explica melhor"]
    assert "abriu Chrome" in m.cerebro.contexto and "há 20 s" in m.cerebro.contexto


def test_cerebro_sem_acao_recente_nao_recebe_linha(tmp_path, feitos):
    m = _montar(tmp_path)
    m.processar("me explica melhor")
    assert m.cerebro.contexto == ""


def test_coloca_sem_spotify_vai_para_o_cerebro(tmp_path, feitos):
    m = _montar(tmp_path)
    m.processar("abre o Chrome")
    m.processar("coloca Legião Urbana")
    assert m.cerebro.frases == ["coloca Legião Urbana"] and len(feitos) == 1


def test_comando_do_cerebro_entra_no_contexto(tmp_path, feitos):
    from morrigan.comandos import Comando
    m = _montar(tmp_path, cerebro=CerebroFalso([(Comando("abrir", "spotify"), "")]))
    m.processar("quero ouvir música no aplicativo verde")
    m.processar("fecha ele")
    assert _resumo(feitos) == [("abrir", "spotify", None), ("fechar", "spotify", None)]


# ----- continuação depois de comando, sem dizer o nome -----

def test_depois_de_abrir_escuta_a_continuacao_sem_o_nome(tmp_path, feitos):
    # As respostas: a continuação ("coloca Legião Urbana"), a resposta da pergunta e o silêncio que fecha.
    m = _montar(tmp_path, ["coloca Legião Urbana", "Toca Tempo Perdido", ""])
    m._atender("abre o Spotify")
    assert _resumo(feitos) == [("abrir", "spotify", None), ("spotify", "tempo perdido legiao urbana", None)]


def test_continuacao_de_comando_ignora_o_que_nao_entende(tmp_path, feitos):
    m = _montar(tmp_path, ["que dia lindo lá fora", "abaixa o volume"])
    m._atender("abre o Spotify")
    assert _resumo(feitos) == [("abrir", "spotify", None)]
    assert m.cerebro.frases == []  # conversa da sala não vai para o cérebro
    assert m.respostas_usuario == ["abaixa o volume"]  # e a janela fechou


def test_continuacao_depois_de_comando_que_nao_abre_janela(tmp_path, feitos):
    m = _montar(tmp_path, ["abaixa o volume"])
    m._atender("que horas são?")
    assert _resumo(feitos) == [("hora", "", None)] and m.respostas_usuario == ["abaixa o volume"]


def test_sem_continuacao_no_modo_jogo(tmp_path, feitos):
    from types import SimpleNamespace
    m = _montar(tmp_path, ["fecha ele"])
    m.jogo = SimpleNamespace(jogando=True, ativo=True)
    m._atender("abre o Spotify")
    assert len(feitos) == 1 and m.respostas_usuario == ["fecha ele"]


def test_sem_continuacao_com_a_chave_desligada(tmp_path, feitos):
    cfg = Config()
    cfg.continuar_comando = False
    m = _montar(tmp_path, ["fecha ele"], cfg=cfg)
    m._atender("abre o Spotify")
    assert len(feitos) == 1 and m.respostas_usuario == ["fecha ele"]


def test_config_continuar_depois_de_comando(tmp_path):
    from morrigan.config import carregar
    assert Config().continuar_comando is True
    arq = tmp_path / "config.toml"
    arq.write_text("[escuta]\ncontinuar_depois_de_comando = false\n", encoding="utf-8")
    assert carregar(arq).continuar_comando is False
