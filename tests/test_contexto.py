"""E1: memória de curto prazo e referências ("fecha ele", "de novo", "e amanhã?", "o contrário")."""

from __future__ import annotations

import time

import pytest

from morrigan.comandos import Comando
from morrigan.contexto import EXPIRA, Recente, resolver
from morrigan.roteador import interpretar


class Relogio:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def _recente(*frases_ou_cmds, relogio=None):
    r = Recente(relogio or Relogio())
    for f in frases_ou_cmds:
        r.anotar(f if isinstance(f, Comando) else interpretar(f))
    return r


def _nada(pergunta):
    raise AssertionError(f"não devia perguntar: {pergunta}")


def _resp(*respostas):
    perguntas = []
    fila = list(respostas)

    def perguntar(p):
        perguntas.append(p)
        return fila.pop(0) if fila else ""
    perguntar.perguntas = perguntas
    return perguntar


def _ctx(acao, alvo="", valor=None):
    return Comando(acao, alvo, valor, origem="contexto")


# ----- memória de curto prazo -----

def test_recente_guarda_o_mais_novo_primeiro_e_expira():
    rel = Relogio()
    r = _recente("abre o spotify", "aumenta o volume", relogio=rel)
    assert [c.acao for c in r.recentes()] == ["volume_subir", "abrir"]
    rel.t += EXPIRA + 1
    assert r.recentes() == [] and r.linha() == ""


def test_expira_em_dois_minutos():
    assert EXPIRA == 120


def test_linha_para_o_cerebro_curta():
    rel = Relogio()
    r = Recente(rel)
    r.anotar(Comando("abrir", "Spotify"))
    rel.t += 20
    r.anotar(Comando("pesquisar", "iPhone 15"))
    rel.t += 5
    linha = r.linha()
    assert "abriu Spotify" in linha and "pesquisou iPhone 15" in linha and "há 25 s" in linha and "há 5 s" in linha
    assert linha.index("pesquisou") < linha.index("abriu")  # mais nova primeiro
    for i in range(10):
        r.anotar(Comando("volume_subir", valor=10))
    assert len(r.linha()) < 200  # no máximo 3 ações


# ----- não é referência: segue o caminho de sempre -----

@pytest.mark.parametrize("frase", ["abre o chrome", "que horas são", "fecha isso", "repete", "repete isso",
                                   "desfaz", "toca tempo perdido", "me explica melhor", "fecha o spotify"])
def test_frase_comum_nao_e_referencia(frase):
    assert resolver(frase, _recente("abre o spotify"), _nada) is None


# ----- de novo -----

@pytest.mark.parametrize("frase", ["faz de novo", "de novo", "faz novamente", "novamente", "outra vez",
                                   "mais uma vez", "faz isso de novo", "Morrigan, de novo por favor"])
def test_de_novo_repete_a_ultima_acao(frase):
    r = _recente("abre o spotify", "aumenta o volume em 20")
    assert resolver(frase, r, _nada) == _ctx("volume_subir", valor=20)


def test_de_novo_sem_nada_recente_avisa():
    fala = resolver("faz de novo", Recente(Relogio()), _nada)
    assert isinstance(fala, str) and "não fiz nada" in fala.lower()


def test_de_novo_pula_o_que_nao_se_repete():
    r = _recente("abre o chrome", Comando("repetir"))
    assert resolver("de novo", r, _nada) == _ctx("abrir", "chrome")


# ----- o contrário -----

@pytest.mark.parametrize("antes, depois", [
    ("aumenta o volume", _ctx("volume_descer", valor=10)),
    ("abaixa o volume em 30", _ctx("volume_subir", valor=30)),
    ("muta", _ctx("som")),
    ("volta o som", _ctx("mudo")),
    ("abre o chrome", _ctx("fechar", "chrome")),
    ("fecha o chrome", _ctx("abrir", "chrome")),
    ("próxima música", _ctx("midia_anterior")),
    ("música anterior", _ctx("midia_proxima")),
    ("liga o modo jogo", _ctx("modo_jogo", valor=0)),
    ("desliga o modo jogo", _ctx("modo_jogo", valor=1)),
    ("não perturbe", _ctx("nao_perturbe", valor=0)),
])
@pytest.mark.parametrize("frase", ["agora faz o contrário", "faz o contrário", "o contrário", "ao contrário"])
def test_o_contrario(antes, depois, frase):
    assert resolver(frase, _recente(antes), _nada) == depois


def test_contrario_sem_inverso_avisa():
    fala = resolver("o contrário", _recente("que horas são"), _nada)
    assert isinstance(fala, str) and "desfazer" in fala


def test_contrario_sem_nada_recente_avisa():
    assert isinstance(resolver("faz o contrário", Recente(Relogio()), _nada), str)


# ----- mais / menos no volume -----

@pytest.mark.parametrize("antes, frase, depois", [
    ("aumenta o volume", "mais", _ctx("volume_subir", valor=10)),
    ("aumenta o volume", "mais um pouco", _ctx("volume_subir", valor=10)),
    ("abaixa o volume", "mais um pouquinho", _ctx("volume_descer", valor=10)),
    ("aumenta o volume", "menos", _ctx("volume_descer", valor=10)),
    ("deixa o volume em 30", "aumenta", _ctx("volume_subir", valor=10)),
    ("deixa o volume em 30", "abaixa um pouco", _ctx("volume_descer", valor=10)),
    ("volume no máximo", "sobe mais", _ctx("volume_subir", valor=10)),
])
def test_mais_e_menos_depois_do_volume(antes, frase, depois):
    assert resolver(frase, _recente(antes), _nada) == depois


@pytest.mark.parametrize("frase", ["mais", "aumenta", "abaixa um pouco", "menos"])
def test_mais_sem_volume_recente_nao_e_referencia(frase):
    assert resolver(frase, _recente("abre o chrome"), _nada) is None


# ----- ele / ela -----

@pytest.mark.parametrize("antes, frase, depois", [
    (["abre o spotify"], "fecha ele", _ctx("fechar", "spotify")),
    (["vai pro spotify"], "fecha ela", _ctx("fechar", "spotify")),
    (["fecha o chrome"], "abre ele", _ctx("abrir", "chrome")),
    (["fecha o chrome"], "abre de novo", _ctx("abrir", "chrome")),
    (["abre o chrome", "fecha o chrome"], "abre ele de novo", _ctx("abrir", "chrome")),
    (["abre o chrome", "fecha o chrome", "abre o spotify"], "fecha ele", _ctx("fechar", "spotify")),
])
def test_ele_e_o_programa_recente(antes, frase, depois):
    assert resolver(frase, _recente(*antes), _nada) == depois


def test_fecha_ele_com_dois_programas_pergunta():
    p = _resp("o chrome")
    assert resolver("fecha ele", _recente("abre o chrome", "abre o spotify"), p) == _ctx("fechar", "chrome")
    assert p.perguntas == ["Fecho o spotify ou o chrome?"]


def test_fecha_ele_com_dois_programas_sem_resposta_nao_fecha():
    fala = resolver("fecha ele", _recente("abre o chrome", "abre o spotify"), _resp(""))
    assert isinstance(fala, str) and "não fechei" in fala


def test_fecha_ele_sem_programa_recente_pergunta_qual():
    p = _resp("o bloco de notas")
    assert resolver("fecha ele", _recente("que horas são"), p) == Comando("fechar", "bloco de notas")
    assert p.perguntas == ["Fechar qual programa?"]


# ----- e amanhã? / e o euro? / quanto custa isso? -----

@pytest.mark.parametrize("frase, dia", [("e amanhã?", "amanha"), ("e pra amanhã?", "amanha"),
                                        ("e no sábado?", "sabado"), ("e depois de amanhã?", "depois"),
                                        ("e hoje?", "hoje"), ("e na sexta-feira?", "sexta")])
def test_e_outro_dia_depois_do_clima(frase, dia):
    assert resolver(frase, _recente("vai chover hoje?"), _nada) == _ctx("clima", dia)


def test_e_amanha_sem_clima_vai_para_o_cerebro():
    assert resolver("e amanhã?", _recente("abre o chrome"), _nada) is None


@pytest.mark.parametrize("frase, moeda", [("e o euro?", "EUR"), ("e o bitcoin", "BTC"), ("e a libra?", "GBP")])
def test_e_outra_moeda_depois_da_cotacao(frase, moeda):
    assert resolver(frase, _recente("quanto está o dólar"), _nada) == _ctx("cotacao", moeda)


@pytest.mark.parametrize("frase", ["quanto custa isso?", "quanto custa ele", "qual o preço disso"])
def test_quanto_custa_depois_da_pesquisa(frase):
    r = _recente(Comando("pesquisar", "iPhone 15"))
    assert resolver(frase, r, _nada) == _ctx("pesquisar", "preço iPhone 15")


def test_quanto_custa_sem_pesquisa_vai_para_o_cerebro():
    assert resolver("quanto custa isso?", _recente("abre o chrome"), _nada) is None


# ----- Spotify: "coloca Legião Urbana" -----

def test_coloca_artista_pergunta_a_musica_e_busca_os_dois():
    p = _resp("Toca Tempo Perdido.")
    r = _recente("abre o spotify")
    assert resolver("Coloca Legião Urbana.", r, p) == _ctx("spotify", "Tempo Perdido Legião Urbana")
    assert p.perguntas == ["Quer ouvir alguma música específica de Legião Urbana?"]


@pytest.mark.parametrize("resposta", ["", "não", "qualquer uma", "tanto faz", "não, pode ser qualquer uma"])
def test_coloca_artista_sem_musica_busca_o_artista(resposta):
    assert resolver("coloca Legião Urbana", _recente("abre o spotify"), _resp(resposta)) == _ctx("spotify", "Legião Urbana")


def test_coloca_artista_sim_pergunta_qual():
    p = _resp("sim", "Faroeste Caboclo")
    assert resolver("bota Legião Urbana", _recente(Comando("spotify", "Coldplay")), p) == \
        _ctx("spotify", "Faroeste Caboclo Legião Urbana")
    assert p.perguntas[1] == "Qual música?"


@pytest.mark.parametrize("frase", ["coloca Legião Urbana", "põe Legião Urbana"])
def test_coloca_sem_spotify_recente_nao_e_referencia(frase):
    assert resolver(frase, _recente("abre o chrome"), _nada) is None


def test_coloca_algo_que_as_regras_entendem_nao_pergunta():
    assert resolver("coloca o volume em 30", _recente("abre o spotify"), _nada) is None


# ----- velocidade -----

def test_resolver_e_rapido():
    r = _recente("abre o spotify", "aumenta o volume", "vai chover hoje?")
    frases = ["que horas são", "fecha ele", "e amanhã?", "o contrário", "abre o chrome", "mais"] * 50
    t0 = time.perf_counter()
    for f in frases:
        resolver(f, r, lambda p: "")
    assert (time.perf_counter() - t0) / len(frases) < 0.005


# ----- segurança: ação por referência -----

@pytest.mark.parametrize("cmd", [Comando("desligar"), Comando("reiniciar"), Comando("bloquear"),
                                 Comando("janela", "fechar"), Comando("digitar", "oi"), Comando("tecla", "enter"),
                                 Comando("memorizar", "eu gosto de café"), Comando("memoria_esquecer", "tudo"),
                                 Comando("memoria_esquecer", "ultima"), Comando("timer_cancelar", "todos"),
                                 Comando("memoria_corrigir", "x")])
def test_acao_sensivel_por_referencia_sempre_confirma(cmd):
    from dataclasses import replace

    from morrigan import habilidades, seguranca
    assert seguranca.avaliar(replace(cmd, origem="contexto"), set(habilidades.acoes())) is seguranca.Risco.CONFIRMAR


def test_fechar_a_morrigan_por_referencia_e_bloqueado():
    from morrigan import habilidades, seguranca
    c = Comando("encerrar", origem="contexto")
    assert seguranca.avaliar(c, set(habilidades.acoes())) is seguranca.Risco.BLOQUEADO


@pytest.mark.parametrize("cmd", [Comando("volume_subir", valor=10), Comando("abrir", "chrome"), Comando("fechar", "chrome"),
                                 Comando("clima", "amanha"), Comando("spotify", "x"), Comando("modo_jogo", valor=0)])
def test_acao_comum_por_referencia_segue_direto(cmd):
    from dataclasses import replace

    from morrigan import habilidades, seguranca
    assert seguranca.avaliar(replace(cmd, origem="contexto"), set(habilidades.acoes())) is seguranca.Risco.LIVRE


# A escuta sem o nome atende o que as regras entendem: conversa da sala não pode virar comando.
@pytest.mark.parametrize("frase", ["que dia lindo lá fora", "que dia cansativo", "que dia mais quente"])
def test_que_dia_de_conversa_nao_e_data(frase):
    assert interpretar(frase) is None


@pytest.mark.parametrize("frase", ["que dia é hoje", "que dia é hoje?", "me diz que dia é hoje", "em que dia estamos",
                                   "que dia", "que dia é amanhã", "Morrigan, que dia é hoje"])
def test_que_dia_pergunta_a_data(frase):
    assert interpretar(frase) == Comando("data")
