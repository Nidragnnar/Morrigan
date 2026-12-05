"""E1, achados da revisão independente: cada um reproduzido antes de corrigir."""

from __future__ import annotations

import pytest

from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.contexto import Recente, resolver
from morrigan.roteador import interpretar

from falsos import CerebroFalso, montar_morrigan
from test_contexto import Relogio, _ctx, _nada, _recente, _resp
from test_contexto_dialogos import _montar, _resumo


# 1. Na escuta sem o nome, ruído que virou "Tchau." ou a TV dizendo "Para." não viram comando.
@pytest.mark.parametrize("ouvido", ["Tchau.", "Para.", "tchau morrigan", "pausa", "desliga o computador",
                                    "bloqueia o pc", "Obrigado."])
def test_escuta_sem_nome_nao_aceita_comando_perigoso_ou_inventado(tmp_path, feitos, ouvido):
    m = _montar(tmp_path, [ouvido, "sim"])
    m._atender("aumenta o volume")
    assert _resumo(feitos) == [("volume_subir", "", 10)]


def test_escuta_sem_nome_descarta_frase_conhecida_sem_voz_no_audio(tmp_path, feitos):
    m = _montar(tmp_path, ["Obrigado. Obrigado."])
    m.ouvido.sem_fala = 0.9
    m._atender("aumenta o volume")
    assert len(feitos) == 1 and m.cerebro.frases == []


def test_escuta_sem_nome_continua_aceitando_o_que_e_continuacao(tmp_path, feitos):
    m = _montar(tmp_path, ["mais um pouco", "abre o chrome", ""])
    m._atender("aumenta o volume")
    assert _resumo(feitos) == [("volume_subir", "", 10), ("volume_subir", "", 10), ("abrir", "chrome", None)]


def test_escuta_sem_nome_para_depois_de_3_seguidas(tmp_path, feitos):
    # TV repetindo "mais uma vez" não pula faixas para sempre.
    m = _montar(tmp_path, ["mais uma vez"] * 6)
    m._atender("próxima música")
    assert len(feitos) == 4  # o pedido + 3 continuações


# 2. A escuta sem o nome depois de um comando não abaixa o volume (a música não afunda a cada pedido).
def test_escuta_depois_de_comando_nao_abaixa_o_som(tmp_path, feitos):
    m = _montar(tmp_path)
    vistos = []

    def ouvir(espera):
        vistos.append(getattr(m, "_nao_abaixar", False))
        return ""
    m._ouvir = ouvir
    m._atender("aumenta o volume")
    assert vistos == [True]
    assert m._nao_abaixar is False


def test_abaixar_som_respeita_a_escuta_de_continuacao(tmp_path, monkeypatch):
    from morrigan import pc
    m = _montar(tmp_path)
    mudou = []
    monkeypatch.setattr(pc, "volume_atual", lambda: 80)
    monkeypatch.setattr(pc, "esta_mudo", lambda: False)
    monkeypatch.setattr(pc, "volume_definir", lambda v: mudou.append(v) or v)
    m._nao_abaixar = True
    assert m._abaixar_som() is None and mudou == []


# 3. "coloca/bota X" com o Spotify aberto não rouba frases que não são música.
@pytest.mark.parametrize("frase", ["Botafogo ganhou ontem?", "botox faz mal?", "botão de ligar não funciona", "bota fé",
                                   "pode por favor me ajudar", "coloca no mudo", "coloca a próxima", "coloca no aleatório",
                                   "coloca em tela cheia", "coloca as legendas", "coloca isso na agenda",
                                   "coloca na minha agenda dentista amanhã", "coloca um podcast", "põe o filme",
                                   "coloca de novo", "botei a roupa pra lavar", "coloca mais alto"])
def test_coloca_nao_rouba_frase_comum(frase):
    assert resolver(frase, _recente("abre o spotify"), _nada) is None or interpretar(frase) is not None


def test_coloca_com_silencio_nao_busca_nada():
    assert resolver("coloca Legião Urbana", _recente("abre o spotify"), _resp("")) == ""


def test_spotify_fechado_depois_nao_conta():
    assert resolver("coloca Legião Urbana", _recente("abre o spotify", "fecha o spotify"), _nada) is None


# 4. "repete ..." é falar de novo, não refazer a ação.
@pytest.mark.parametrize("frase", ["repete de novo", "repete mais uma vez", "repete outra vez", "repete novamente",
                                   "repete isso de novo"])
def test_repete_continua_sendo_falar_de_novo(frase):
    assert resolver(frase, _recente("abre o spotify"), _nada) is None


def test_de_novo_nao_duplica_lembrete():
    r = _recente("abre o chrome", "me lembra às 9 de pagar a conta")
    assert resolver("faz de novo", r, _nada) == _ctx("abrir", "chrome")


# 5. Perguntas de data que a regra antiga entendia continuam entendidas.
@pytest.mark.parametrize("frase", ["que dia da semana é hoje", "em que dia da semana estamos", "que dia do mês é hoje",
                                   "que dia que é hoje", "que dia que é", "que dia vai ser amanhã"])
def test_data_continua(frase):
    assert interpretar(frase) == Comando("data")


# 6. Só entra no contexto o que foi feito de verdade (nem recusado, nem bloqueado, nem desligado).
def test_acao_bloqueada_nao_entra_no_contexto(tmp_path, feitos):
    m = _montar(tmp_path, cerebro=CerebroFalso([(Comando("modo_jogo", valor=1), "")]))
    m.processar("deixa o pc mais leve")
    m.processar("faz de novo")
    assert feitos == []


def test_acao_recusada_nao_entra_no_contexto(tmp_path, feitos):
    m = _montar(tmp_path, ["não"])
    m.processar("desliga o computador")
    assert m.recente.recentes() == []


def test_fechar_recusado_nao_conta_como_fechado(tmp_path, feitos):
    m = _montar(tmp_path, ["não"], cerebro=CerebroFalso([(Comando("fechar", "chrome"), "")]))
    m.processar("acho que não preciso mais do navegador")
    assert m.recente.recentes() == []


# 7. "Fechar qual programa?" entende recusa.
@pytest.mark.parametrize("resposta", ["não", "nenhum", "deixa pra lá", "esquece", "nada", "não, nenhum"])
@pytest.mark.parametrize("frase", ["fecha ele", "abre ele"])
def test_qual_programa_aceita_recusa(frase, resposta):
    fala = resolver(frase, Recente(Relogio()), _resp(resposta))
    assert isinstance(fala, str)


# 8. A escuta sem o nome não fica presa para um próximo pedido.
def test_continuacao_nao_fica_presa(tmp_path, feitos):
    m = _montar(tmp_path, ["", "fecha ele"])
    m._atender("abre o Spotify")  # e silêncio: a janela fechou
    m._atender("")  # atalho apertado sem falar nada
    assert _resumo(feitos) == [("abrir", "spotify", None)] and m.respostas_usuario == ["fecha ele"]


def test_sem_continuacao_com_o_modo_jogo_ativo_sem_jogo(tmp_path, feitos):
    from types import SimpleNamespace
    m = _montar(tmp_path, ["fecha ele"])
    m.jogo = SimpleNamespace(jogando=False, ativo=True)  # placa cheia: modo jogo ligado sem jogo aberto
    m._atender("abre o Spotify")
    assert len(feitos) == 1


# Menores.
@pytest.mark.parametrize("resposta, alvo", [("não o Chrome, o Spotify", "spotify"), ("o spotify, não o chrome", "spotify"),
                                            ("o chrome não", None)])
def test_escolha_entre_dois_programas_entende_o_nao(resposta, alvo):
    r = resolver("fecha ele", _recente("abre o chrome", "abre o spotify"), _resp(resposta))
    assert (r.alvo if isinstance(r, Comando) else None) == alvo


def test_linha_sem_alvo_nao_inventa_hoje():
    r = _recente("bota uma música", "cotação")
    linha = r.linha()
    assert "hoje" not in linha and "()" not in linha


@pytest.mark.parametrize("frase", ["sobe", "desce"])
def test_sobe_e_desce_sozinhos_rolam_a_pagina(frase):
    assert resolver(frase, _recente("aumenta o volume"), _nada) is None


def test_prompt_real_leva_a_linha_no_fim_sem_mexer_no_sistema():
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config())
    c.contexto = "Últimas ações suas: há 5 s abriu Chrome."
    msgs = c._pedido("fecha", None, fluxo=False)["messages"]
    assert "abriu Chrome" in msgs[-1]["content"] and msgs[-1]["content"].startswith("fecha")
    assert "abriu Chrome" not in msgs[0]["content"]  # o começo do texto fica igual (o Ollama reaproveita)
    c.contexto = ""
    assert c._pedido("fecha", None, fluxo=False)["messages"][-1]["content"] == "fecha"


def test_guia_continuacoes_executam_a_acao_certa():
    from test_documentos import CONTINUACAO
    esperado = {"fecha ele": "fechar", "abre ele de novo": "abrir", "faz de novo": "volume_subir",
                "agora faz o contrário": "volume_descer", "mais um pouco": "volume_subir", "e amanhã": "clima",
                "e o euro": "cotacao", "quanto custa isso": "pesquisar", "coloca Legião Urbana": "spotify"}
    for frase, antes in CONTINUACAO.items():
        r = Recente(Relogio())
        r.anotar(interpretar(antes))
        assert resolver(frase, r, _resp("não")).acao == esperado[frase], frase


def test_montar_morrigan_tem_contexto(tmp_path):
    assert isinstance(montar_morrigan(Config(), tmp_path).recente, Recente)
