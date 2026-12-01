import pytest

from morrigan.comandos import Comando


def _alimentar_aos_pedacos(texto: str, tamanho: int):
    from morrigan.cerebro import LeitorResposta
    leitor, frases = LeitorResposta(), []
    for i in range(0, len(texto), tamanho):
        frases += leitor.alimentar(texto[i:i + tamanho])
    return leitor, frases + leitor.terminar()


@pytest.mark.parametrize("tamanho", [1, 2, 3, 7, 1000])
def test_leitor_resposta_em_pedacos(tamanho):
    import json as js
    resposta = 'Sabia que a Lua se afasta 3,8 cm por ano? Isso é "lento". E o Sol é enorme!\nFim'
    bruto = js.dumps({"acao": "conversa", "alvo": "", "resposta": resposta}, ensure_ascii=False)
    leitor, frases = _alimentar_aos_pedacos(bruto, tamanho)
    assert frases == ["Sabia que a Lua se afasta 3,8 cm por ano?", 'Isso é "lento".', "E o Sol é enorme!", "Fim"]
    assert leitor.acao == "conversa" and leitor.bruto == bruto


@pytest.mark.parametrize("tamanho", [1, 4, 1000])
def test_leitor_primeiro_trecho_na_virgula(tamanho):
    import json as js
    resposta = "Tente manter uma rotina de sono regular, evite telas antes de dormir, e relaxe."
    bruto = js.dumps({"acao": "conversa", "resposta": resposta}, ensure_ascii=False)
    _, frases = _alimentar_aos_pedacos(bruto, tamanho)
    if tamanho == 1000:  # chegou tudo de uma vez: a frase já está completa, sem cortar
        assert frases == [resposta]
    else:
        assert frases == ["Tente manter uma rotina de sono regular,", "evite telas antes de dormir, e relaxe."]
    # Frase curta: não corta (vírgula antes de 30 caracteres).
    _, frases = _alimentar_aos_pedacos(js.dumps({"acao": "conversa", "resposta": "Oi, tudo bem? Sim."}), 1)
    assert frases == ["Oi, tudo bem?", "Sim."]


def test_corrigir_comando_do_cerebro():
    from morrigan.app import corrigir_comando_do_cerebro as corrigir
    assert corrigir(Comando("pesquisar", "música animada youtube"), "x", "bota música no youtube") == \
        (Comando("youtube", "música animada"), "x")
    assert corrigir(Comando("youtube", ""), "x", "bota uma música animada no youtube") == \
        (Comando("youtube", "musica animada"), "x")
    assert corrigir(Comando("calcular", ""), "17 vezes 23 é 391.", "quanto é 17 vezes 23") == \
        (None, "17 vezes 23 é 391.")
    assert corrigir(Comando("calcular", "17*23"), "", "") == (Comando("calcular", "17*23"), "")
    assert corrigir(Comando("abrir", "discord"), "", "") == (Comando("abrir", "discord"), "")
    assert corrigir(None, "oi", "oi") == (None, "oi")


def test_leitor_resposta_escapes_unicode_e_comando():
    import json as js
    bruto = js.dumps({"acao": "conversa", "resposta": "Ação concluída. Até já!"})  # ç etc.
    _, frases = _alimentar_aos_pedacos(bruto, 1)
    assert frases == ["Ação concluída.", "Até já!"]
    # Comando: nada é falado pelo leitor (o executor fala o resultado).
    bruto = js.dumps({"acao": "abrir", "alvo": "discord", "resposta": "Abrindo o Discord. Pronto."})
    leitor, frases = _alimentar_aos_pedacos(bruto, 2)
    assert frases == [] and leitor.acao == "abrir"
