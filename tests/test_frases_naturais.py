"""Frases naturais, do jeito que amigos pedem, entendidas pelas regras (sem gastar o cérebro)."""

import pytest

from morrigan.comandos import Comando
from morrigan.roteador import interpretar


@pytest.mark.parametrize("frase, esperado", [
    # Volume sem a palavra "volume".
    ("abaixa o som", Comando("volume_descer", valor=10)),
    ("diminui o som", Comando("volume_descer", valor=10)),
    ("baixa o som em 20", Comando("volume_descer", valor=20)),
    ("aumenta o som", Comando("volume_subir", valor=10)),
    ("sobe o volume", Comando("volume_subir", valor=10)),
    ("sobe o som", Comando("volume_subir", valor=10)),
    ("põe o volume no máximo", Comando("volume_definir", valor=100)),
    ("volume no máximo", Comando("volume_definir", valor=100)),
    # Mídia.
    ("passa a música", Comando("midia_proxima")),
    ("passa essa música", Comando("midia_proxima")),
    ("passa pra próxima", Comando("midia_proxima")),
    ("bota uma música", Comando("spotify")),
    ("toca alguma coisa", Comando("spotify")),
    ("toca Legião Urbana", Comando("spotify", "Legião Urbana")),
    # Hora e data.
    ("que hora é agora", Comando("hora")),
    ("me diz as horas", Comando("hora")),
    ("me fala a hora", Comando("hora")),
    ("tem horas", Comando("hora")),
    ("você tem horas?", Comando("hora")),
    ("em que mês estamos", Comando("data")),
    ("que ano é hoje", Comando("data")),
    # Clima.
    ("tá frio lá fora", Comando("clima", "hoje")),
    ("vai fazer sol amanhã", Comando("clima", "amanha")),
    ("vai fazer frio hoje", Comando("clima", "hoje")),
    ("preciso levar guarda-chuva", Comando("clima", "hoje")),
    # Abrir, pastas, pesquisa.
    ("liga o spotify", Comando("abrir", "spotify")),
    ("me abre a calculadora", Comando("abrir", "calculadora")),
    ("abre meus documentos", Comando("pasta", "Documents")),
    ("abre minhas imagens", Comando("pasta", "Pictures")),
    ("joga no google horário do jogo", Comando("pesquisar", "horário do jogo")),
    ("joga horário do jogo no google", Comando("pesquisar", "horário do jogo")),
    # Print, notícias, painel.
    ("printa a tela", Comando("print")),
    ("printa", Comando("print")),
    ("captura a tela", Comando("print")),
    ("o que tá acontecendo no mundo", Comando("noticias")),
    ("abre suas configurações", Comando("painel")),
    ("mostra seus ajustes", Comando("painel")),
    # Texto selecionado.
    ("lê o que eu selecionei", Comando("ler_selecao")),
    ("resume esse texto", Comando("resumir")),
    ("resume o que eu selecionei", Comando("resumir")),
])
def test_frase_natural(frase, esperado):
    assert interpretar(frase) == esperado


def test_alarme_daqui_a_minutos_vira_timer():
    # Antes virava alarme às 20:00 com o texto "daqui".
    assert interpretar("põe um alarme para daqui a 20 minutos") == Comando("timer", "", 1200)
    assert interpretar("bota um despertador pra daqui a 1 hora") == Comando("timer", "", 3600)


def test_nao_me_deixa_esquecer_com_hora_vira_lembrete():
    c = interpretar("não me deixa esquecer de pagar a conta amanhã às 9")
    assert (c.acao, c.alvo, c.hora, c.dia) == ("agendar", "pagar a conta", "9:00", "amanha")


@pytest.mark.parametrize("frase, acao", [
    # O que já funcionava continua igual.
    ("liga o som", "som"),
    ("liga o corvo", "corvo"),
    ("liga o modo jogo", "modo_jogo"),
    ("toca música", "midia_pausar"),
    ("toca o próximo vídeo no youtube", "youtube"),
    ("põe um alarme para as 7", "agendar"),
    ("guarda que eu preciso levar guarda-chuva", "memorizar"),
    ("pesquisa no google receita de bolo", "pesquisar"),
])
def test_o_que_ja_funcionava(frase, acao):
    assert interpretar(frase).acao == acao


@pytest.mark.parametrize("frase, acao", [
    ("que hora é a reunião", "hora"),  # não é a hora de agora
    ("liga pra minha mãe", "abrir"),
    ("toca de novo", "spotify"),
    ("abre as configurações do windows", "painel"),  # é o Windows, não o painel dela
    ("toca no youtube um vídeo de gato", "spotify"),
    ("me fala sobre o som do violão", "volume_subir"),
])
def test_nao_inventa(frase, acao):
    c = interpretar(frase)
    assert c is None or c.acao != acao
