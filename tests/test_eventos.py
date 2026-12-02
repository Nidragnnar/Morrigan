"""As habilidades devolvem eventos (com a frase de sempre em padrao) para a persona."""

from morrigan import pc
from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.habilidades import navegacao
from morrigan.habilidades.base import Contexto, Evento
from morrigan.pc import App

APPS = [App("Google Chrome", "Chrome")]


def _ctx(respostas=(), apps=APPS):
    r = list(respostas)
    return Contexto(Config(), list(apps), None, None, lambda p: r.pop(0) if r else "",
                    lambda p: bool(r) and r.pop(0) == "sim", lambda f: None)


def test_navegacao_eventos(monkeypatch):
    for nome in ("abrir_app", "abrir_site", "pesquisar", "youtube", "abrir_pasta"):
        monkeypatch.setattr(pc, nome, lambda *a, **k: None)
    monkeypatch.setattr(pc, "fechar", lambda alvo, apps, apelidos: 0)
    ev = navegacao.executar(Comando("abrir", "Chrome"), _ctx())
    assert ev == Evento("abrir.app", "Abrindo Google Chrome.", {"nome": "Google Chrome"})
    assert navegacao.executar(Comando("abrir", "youtube"), _ctx()).chave == "abrir.site"
    assert navegacao.executar(Comando("pesquisar", "bolo"), _ctx()) == \
        Evento("pesquisa.google", "Pesquisando bolo.", {"termo": "bolo"})
    assert navegacao.executar(Comando("youtube", "lofi"), _ctx()).chave == "pesquisa.youtube"
    assert navegacao.executar(Comando("fechar", "Chrome"), _ctx()) == \
        Evento("fechar.nao_aberto", "Não encontrei Chrome aberto.", {"nome": "Chrome"}, direto=True)
    assert navegacao.executar(Comando("pasta", "Downloads"), _ctx()).chave == "pasta.abrindo"


def test_midia_eventos(monkeypatch):
    from morrigan.habilidades import midia
    monkeypatch.setattr(pc, "volume_atual", lambda: 20)
    monkeypatch.setattr(pc, "volume_definir", lambda v: v)
    monkeypatch.setattr(pc, "volume_mudo", lambda m: None)
    assert midia.executar(Comando("volume_subir", valor=10), _ctx()) == \
        Evento("volume.definido", "Volume em 30 por cento.", {"valor": 30})
    assert midia.executar(Comando("som"), _ctx()) == Evento("som.voltou", "Som de volta.")
    assert midia.executar(Comando("mudo"), _ctx()) == ""
