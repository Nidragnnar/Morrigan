"""Segurança: cada ação executa direto, pede confirmação ou é bloqueada, conforme de onde veio."""

import pytest

from morrigan import habilidades, pc
from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.executor import Encerrar, Executor
from morrigan.pc import App
from morrigan.seguranca import Risco, avaliar, pergunta

LIVRE, CONFIRMAR, BLOQUEADO = Risco.LIVRE, Risco.CONFIRMAR, Risco.BLOQUEADO
CONHECIDAS = set(habilidades.acoes())


@pytest.mark.parametrize("cmd, regra, cerebro, rotina", [
    (Comando("desligar"), CONFIRMAR, CONFIRMAR, CONFIRMAR),  # E4: rotina confirma uma vez no início
    (Comando("reiniciar"), CONFIRMAR, CONFIRMAR, CONFIRMAR),
    (Comando("fechar", "Chrome"), LIVRE, CONFIRMAR, LIVRE),
    (Comando("janela", "fechar"), LIVRE, CONFIRMAR, LIVRE),
    (Comando("janela", "minimizar"), LIVRE, LIVRE, LIVRE),
    (Comando("digitar", "olá"), LIVRE, CONFIRMAR, LIVRE),
    (Comando("tecla", "ctrl+c"), LIVRE, CONFIRMAR, LIVRE),
    (Comando("memoria_esquecer", "tudo"), CONFIRMAR, CONFIRMAR, BLOQUEADO),
    (Comando("memoria_esquecer", "café"), LIVRE, LIVRE, BLOQUEADO),  # E4: memória não muda em rotina
    (Comando("timer_cancelar", "todos"), LIVRE, CONFIRMAR, CONFIRMAR),
    (Comando("timer_cancelar", "timers"), LIVRE, LIVRE, LIVRE),
    (Comando("encerrar"), LIVRE, BLOQUEADO, BLOQUEADO),
    (Comando("abrir", "Chrome"), LIVRE, LIVRE, LIVRE),
    (Comando("hora"), LIVRE, LIVRE, LIVRE),
])
def test_tabela_de_risco(cmd, regra, cerebro, rotina):
    from dataclasses import replace
    assert avaliar(replace(cmd, origem="regra"), CONHECIDAS) == regra
    assert avaliar(replace(cmd, origem="cerebro"), CONHECIDAS) == cerebro
    assert avaliar(replace(cmd, origem="rotina"), CONHECIDAS) == rotina


def test_perguntas_de_desligar_iguais_as_de_antes():
    assert pergunta(Comando("desligar")) == "Quer mesmo desligar o computador?"
    assert pergunta(Comando("reiniciar")) == "Quer mesmo reiniciar o computador?"
    assert pergunta(Comando("memoria_esquecer", "tudo")) == "Quer que eu esqueça tudo o que sei sobre você?"


APPS = [App("Google Chrome", "Chrome")]


def _executor(respostas, monkeypatch=None):
    perguntas = []

    def perguntar(p):
        perguntas.append(p)
        return respostas.pop(0) if respostas else ""
    ex = Executor(Config(), list(APPS), perguntar)
    ex.agenda.parar()
    return ex, perguntas


def test_acao_desconhecida_bloqueada():
    ex, perguntas = _executor([])
    assert ex.executar(Comando("formatar_disco", "C:", origem="cerebro")) == "Isso eu não faço por aqui."
    assert perguntas == []


@pytest.mark.parametrize("resposta", ["", "hã?", "não sei", "talvez"])
def test_confirmacao_vazia_ou_duvidosa_nao_executa(resposta, monkeypatch):
    chamadas = []
    monkeypatch.setattr(pc, "desligar", lambda **k: chamadas.append(k))
    ex, perguntas = _executor([resposta])
    assert ex.executar(Comando("desligar")) == "Tudo bem, cancelei."
    assert perguntas == ["Quer mesmo desligar o computador?"] and chamadas == []


def test_cerebro_fecha_pede_confirmacao(monkeypatch):
    fechados = []
    monkeypatch.setattr(pc, "fechar", lambda alvo, apps, apelidos: fechados.append(alvo) or 1)
    ex, perguntas = _executor(["não"])
    assert ex.executar(Comando("fechar", "Chrome", origem="cerebro")) == "Tudo bem, cancelei."
    assert perguntas == ["Quer mesmo que eu feche Chrome?"] and fechados == []
    ex, perguntas = _executor(["sim"])
    assert ex.executar(Comando("fechar", "Chrome", origem="cerebro")) == "Fechando Chrome."


def test_regra_fecha_direto(monkeypatch):
    fechados = []
    monkeypatch.setattr(pc, "fechar", lambda alvo, apps, apelidos: fechados.append(alvo) or 1)
    ex, perguntas = _executor([])
    assert ex.executar(Comando("fechar", "Chrome")) == "Fechando Chrome."
    assert perguntas == [] and fechados == ["Chrome"]


def test_cerebro_digitando_pede_confirmacao(monkeypatch):
    digitado = []
    monkeypatch.setattr(pc, "digitar", digitado.append)
    ex, perguntas = _executor(["não"])
    ex.executar(Comando("digitar", "rm -rf", origem="cerebro"))
    assert perguntas == ["Quer que eu digite isso?"] and digitado == []


def test_cerebro_nao_encerra_a_morrigan():
    ex, _ = _executor([])
    assert ex.executar(Comando("encerrar", origem="cerebro")) == "Isso eu não faço por aqui."
    with pytest.raises(Encerrar):
        ex.executar(Comando("encerrar"))


def test_rotina_nao_encerra_e_desligar_pergunta_uma_vez_no_inicio(monkeypatch):
    # E4: desligar numa rotina pergunta uma vez antes de começar; encerrar e esquecer tudo continuam bloqueados.
    monkeypatch.setattr("morrigan.rotinas.PAUSA", 0.0)
    chamadas = []
    monkeypatch.setattr(pc, "desligar", lambda **k: chamadas.append(k))
    ex, perguntas = _executor(["não", "sim"])
    ex.cfg.rotinas = {"tchau geral": ["desliga o PC", "tchau Morrigan", "esquece tudo sobre mim"]}
    assert ex.personalizado("tchau geral") == "Tudo bem, não fiz nada."
    assert chamadas == [] and perguntas == ["A rotina tchau geral vai desligar o computador. Posso seguir?"]
    assert ex.personalizado("tchau geral") == ("Fiz 1 de 3. \"tchau Morrigan\" eu não faço numa rotina. "
                                              "\"esquece tudo sobre mim\" eu não faço numa rotina."
                                              " Vou desligar em um minuto. Se mudar de ideia, diga: cancelar desligamento.")
    assert len(chamadas) == 1 and len(perguntas) == 2


def test_esquecer_tudo_pergunta_uma_vez_so():
    ex, perguntas = _executor(["sim"])
    ex.memoria.adicionar("Eu gosto de café")
    assert ex.executar(Comando("memoria_esquecer", "tudo")) == "Esqueci."
    assert perguntas == ["Quer que eu esqueça tudo o que sei sobre você?"]


@pytest.mark.parametrize("cmd", [Comando("memoria_esquecer", "Tudo", origem="cerebro"),
                                 Comando("memoria_esquecer", " tudo ", origem="cerebro"),
                                 Comando("timer_cancelar", "Todos", origem="cerebro")])
def test_tudo_e_todos_com_maiuscula_ainda_confirmam(cmd):
    assert avaliar(cmd, CONHECIDAS) == CONFIRMAR


@pytest.mark.parametrize("acao, na_rotina", [("repetir", BLOQUEADO), ("voz_ajuste", LIVRE), ("modo_jogo", LIVRE),
                                             ("nao_perturbe", LIVRE), ("diagnostico", LIVRE),
                                             ("reiniciar_morrigan", BLOQUEADO), ("primeiros_passos", BLOQUEADO)])
def test_cerebro_nao_mexe_no_nucleo(acao, na_rotina):
    # Antes da E1 o cérebro não conseguia essas ações; só pedidos diretos (regras).
    # E4: a rotina (escrita por você) pode ligar o modo jogo, o não perturbe etc.; reiniciar a Morrigan não.
    assert avaliar(Comando(acao, origem="regra"), CONHECIDAS) == LIVRE
    assert avaliar(Comando(acao, origem="cerebro"), CONHECIDAS) == BLOQUEADO
    assert avaliar(Comando(acao, origem="rotina"), CONHECIDAS) == na_rotina


def test_versao_continua_livre_para_o_cerebro():
    assert avaliar(Comando("versao", origem="cerebro"), CONHECIDAS) == LIVRE


def test_voz_ajuste_com_alvo_estranho_nao_mexe_na_voz():
    from morrigan.habilidades import morrigan as hab
    from morrigan.habilidades.base import Contexto
    ajustes = []

    class Nucleo:
        class voz:
            ajustar = staticmethod(ajustes.append)
    ctx = Contexto(Config(), [], None, None, lambda p: "", lambda p: False, lambda f: None, nucleo=Nucleo())
    assert hab.executar(Comando("voz_ajuste", "mais devagar"), ctx).padrao == "Não entendi como mudar a voz."
    assert ajustes == []


@pytest.mark.parametrize("cmd, regra, cerebro, rotina", [
    (Comando("memorizar", "eu gosto de café"), LIVRE, CONFIRMAR, BLOQUEADO),
    (Comando("memoria_corrigir", "eu prefiro chá"), LIVRE, LIVRE, BLOQUEADO),  # a habilidade sempre confirma
    (Comando("memoria_esquecer", "ultima"), LIVRE, CONFIRMAR, BLOQUEADO),
    (Comando("memoria_pausar", valor=1), LIVRE, LIVRE, BLOQUEADO),
])
def test_tabela_de_risco_memoria(cmd, regra, cerebro, rotina):
    from dataclasses import replace
    assert avaliar(replace(cmd, origem="regra"), CONHECIDAS) == regra
    assert avaliar(replace(cmd, origem="cerebro"), CONHECIDAS) == cerebro
    assert avaliar(replace(cmd, origem="rotina"), CONHECIDAS) == rotina


def test_cerebro_memorizar_pede_confirmacao():
    ex, perguntas = _executor(["não"])
    assert ex.executar(Comando("memorizar", "eu gosto de café", origem="cerebro")) == "Tudo bem, cancelei."
    assert perguntas == ["Quer que eu guarde que você gosta de café?"] and ex.memoria.textos() == []


def test_cerebro_nao_oferece_guardar_coisa_sensivel():
    ex, perguntas = _executor(["sim"])
    assert ex.executar(Comando("memorizar", "minha senha do wifi é 1234", origem="cerebro")) == \
        "Isso eu não faço por aqui."
    assert perguntas == [] and ex.memoria.textos() == []
    # Pedido direto ("lembra que...") continua valendo: é escolha sua.
    assert avaliar(Comando("memorizar", "minha senha do wifi é 1234"), CONHECIDAS) == LIVRE


def test_cerebro_corrigir_com_coisa_sensivel_bloqueado():
    assert avaliar(Comando("memoria_corrigir", "minha senha do wifi é 1234", origem="cerebro"), CONHECIDAS) == BLOQUEADO


def test_pergunta_de_memorizar_na_segunda_pessoa():
    assert pergunta(Comando("memorizar", "eu gosto de café")) == "Quer que eu guarde que você gosta de café?"
