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


def test_tempo_eventos(tmp_path):
    from datetime import datetime

    from morrigan.agenda import Agenda
    from morrigan.habilidades import tempo
    agora = datetime(2026, 12, 1, 15, 0)
    ag = Agenda(None, lambda f: None, lambda: agora)
    ag.parar()
    ctx = Contexto(Config(), [], ag, None, lambda p: "", lambda p: False, lambda f: None, lambda: agora)
    assert tempo.executar(Comando("timer", "", 300), ctx) == \
        Evento("timer.iniciado", "Timer de 5 minutos começando agora.", {"duracao": "5 minutos"})
    assert tempo.executar(Comando("timer", "arroz", 600), ctx) == \
        Evento("timer.nomeado", "Timer arroz de 10 minutos começando agora.", {"duracao": "10 minutos", "nome": "arroz"})
    assert tempo.executar(Comando("lembrete", "tirar o bolo", 600), ctx) == \
        Evento("lembrete.relativo", "Certo, te lembro em 10 minutos.", {"duracao": "10 minutos"})
    ev = tempo.executar(Comando("agendar", "pagar a conta", hora="9:00", dia="amanha"), ctx)
    assert ev.chave == "lembrete.agendado" and ev.padrao == f"Certo, te lembro {ev.dados['quando']}."
    assert tempo.executar(Comando("hora"), ctx).conteudo
    assert tempo.executar(Comando("timer_cancelar", "nada-disso"), ctx).direto


def test_erro_em_conteudo_vira_direto():
    from morrigan.habilidades import contas
    ev = contas.executar(Comando("calcular", "1/0"), _ctx())
    assert ev.direto and not ev.conteudo


def test_esquecer_varias_mantem_a_contagem(tmp_path):
    import random

    from morrigan.memoria import Memoria
    from morrigan.persona import Persona
    from morrigan.habilidades import memoria
    mem = Memoria(None)
    for f in ("Eu gosto de café", "Eu gosto de chá", "Eu gosto de bolo"):
        mem.adicionar(f)
    ctx = Contexto(Config(), [], None, mem, lambda p: "", lambda p: True, lambda f: None)
    ev = memoria.executar(Comando("memoria_esquecer", "gosto"), ctx)
    cfg = Config()
    cfg.personalidade = "discreta"
    assert Persona(cfg, aleatorio=random.Random(1)).falar(ev) == "Esqueci 3 coisas."


def test_timer_com_nome_tem_chave_propria(tmp_path):
    from datetime import datetime

    from morrigan.agenda import Agenda
    from morrigan.habilidades import tempo
    agora = datetime(2026, 12, 1, 15, 0)
    ag = Agenda(None, lambda f: None, lambda: agora)
    ag.parar()
    ctx = Contexto(Config(), [], ag, None, lambda p: "", lambda p: False, lambda f: None, lambda: agora)
    assert tempo.executar(Comando("timer", "arroz", 600), ctx).chave == "timer.nomeado"
