"""E4: rotinas v2 (planejar, pular o que já está feito, cancelar, resumo)."""

import threading
import time

import pytest

from morrigan import habilidades, rotinas
from morrigan.comandos import Comando
from morrigan.rotinas import Execucao, Passo, Plano

CONHECIDAS = set(habilidades.acoes())
ROTINAS = {
    "modo trabalho": ["abre o Chrome", "volume em 30", "faz um bolo"],
    "prepara meu ambiente de trabalho": ["abre o google", "volume em 30"],
    "tudo": ["modo trabalho", "abre o Discord"],
    "laço": ["laço", "volume em 10"],
    "dormir": ["desliga o PC", "tchau Morrigan", "modo jogo"],
}


# ---------- Achar pelo nome ----------

@pytest.mark.parametrize("frase, nome", [
    ("modo trabalho", "modo trabalho"),
    ("Ativa o modo trabalho.", "modo trabalho"),
    ("roda a rotina modo trabalho", "modo trabalho"),
    ("prepara meu ambiente de trabalho", "prepara meu ambiente de trabalho"),
    ("prepara o ambiente de trabalho", "prepara meu ambiente de trabalho"),
    ("Prepara o meu ambiente de trabalho!", "prepara meu ambiente de trabalho"),
])
def test_achar(frase, nome):
    assert rotinas.achar(frase, ROTINAS) == nome


@pytest.mark.parametrize("frase", ["modo trabalho agora", "trabalho", "abre o Chrome", ""])
def test_nao_acha(frase):
    assert rotinas.achar(frase, ROTINAS) is None


# ---------- Planejar ----------

def test_planejar_cada_passo_vira_acao_conhecida_pelas_regras():
    p = rotinas.planejar("modo trabalho", ROTINAS)
    assert [x.frase for x in p.passos] == ["abre o Chrome", "volume em 30", "faz um bolo"]
    assert p.passos[0].cmd == Comando("abrir", "Chrome", origem="rotina")
    assert p.passos[1].cmd.acao == "volume_definir" and p.passos[1].cmd.valor == 30
    assert p.passos[2].cmd is None  # as regras não entendem: não vai para o cérebro


def test_rotina_dentro_de_rotina_se_expande_e_nao_entra_em_laco():
    assert [x.frase for x in rotinas.planejar("tudo", ROTINAS).passos] == [
        "abre o Chrome", "volume em 30", "faz um bolo", "abre o Discord"]
    assert [x.frase for x in rotinas.planejar("laço", ROTINAS).passos][-1] == "volume em 10"


def test_sensiveis_e_bloqueados():
    p = rotinas.planejar("dormir", ROTINAS)
    assert [x.frase for x in p.sensiveis(CONHECIDAS)] == ["desliga o PC"]
    assert [x.frase for x in p.bloqueados(CONHECIDAS)] == ["tchau Morrigan"]


def test_pergunta_do_inicio():
    p = rotinas.planejar("dormir", ROTINAS)
    assert rotinas.pergunta_inicio(p, p.sensiveis(CONHECIDAS)) == \
        "A rotina dormir vai desligar o computador. Posso seguir?"
    p2 = Plano("limpa", [Passo("cancela todos os lembretes", Comando("timer_cancelar", "todos", origem="rotina")),
                         Passo("reinicia o PC", Comando("reiniciar", origem="rotina"))])
    assert rotinas.pergunta_inicio(p2, p2.passos) == \
        "A rotina limpa vai cancelar todos os lembretes e reiniciar o computador. Posso seguir?"


# ---------- Execução ----------

def _plano(*frases):
    return Plano("teste", [Passo(f, rotinas.interpretar_passo(f)) for f in frases])


def _rodar(plano, resultados=None, feitos_antes=(), pausa=0.0):
    rodados = []
    resultados = dict(resultados or {})

    def rodar(cmd):
        rodados.append(cmd)
        return resultados.get(cmd.acao, (True, "ok."))
    ex = Execucao(plano, rodar, lambda cmd: cmd.acao in feitos_antes, CONHECIDAS, pausa=pausa)
    return ex, ex.rodar(), rodados


def test_tudo_certo():
    ex, r, rodados = _rodar(_plano("abre o Chrome", "volume em 30"))
    assert len(rodados) == 2 and r.feitos == 2 and not r.falhas and not r.cancelado
    assert rotinas.resumo(ex.plano, r) == "Rotina teste pronta."


def test_passo_que_falha_e_dito_pelo_motivo():
    ex, r, _ = _rodar(_plano("abre o Chrome", "abre o Steam", "volume em 30", "faz um bolo"),
                      {"abrir": (False, "Não achei Steam no Menu Iniciar.")})
    assert rotinas.resumo(ex.plano, r) == (
        "Fiz 1 de 4. Não achei Steam no Menu Iniciar. Não achei Steam no Menu Iniciar. Não entendi \"faz um bolo\".")


def test_motivo_por_passo():
    plano = _plano("abre o Chrome", "abre o Steam", "volume em 30")
    respostas = iter([(True, "Abrindo o Chrome."), (False, "Não achei Steam no Menu Iniciar."), (True, "Volume em 30.")])
    ex = Execucao(plano, lambda cmd: next(respostas), lambda cmd: False, CONHECIDAS, pausa=0)
    assert rotinas.resumo(plano, ex.rodar()) == "Fiz 2 de 3. Não achei Steam no Menu Iniciar."


def test_falha_sem_texto_diz_a_frase():
    plano = _plano("volume em 30")
    ex = Execucao(plano, lambda cmd: (False, ""), lambda cmd: False, CONHECIDAS, pausa=0)
    assert rotinas.resumo(plano, ex.rodar()) == "Fiz 0 de 1. \"volume em 30\" não deu certo."


def test_bloqueado_nao_roda_e_e_dito():
    ex, r, rodados = _rodar(_plano("tchau Morrigan", "volume em 30"))
    assert [c.acao for c in rodados] == ["volume_definir"]
    assert rotinas.resumo(ex.plano, r) == "Fiz 1 de 2. \"tchau Morrigan\" eu não faço numa rotina."


def test_pula_o_que_ja_esta_feito():
    ex, r, rodados = _rodar(_plano("abre o Chrome", "volume em 30"), feitos_antes={"abrir"})
    assert [c.acao for c in rodados] == ["volume_definir"]
    assert r.feitos == 2 and r.pulados == ["abre o Chrome"]
    assert rotinas.resumo(ex.plano, r) == "Rotina teste pronta. Uma coisa já estava feita."
    _, r2, _ = _rodar(_plano("abre o Chrome", "volume em 30"), feitos_antes={"abrir", "volume_definir"})
    assert rotinas.resumo(ex.plano, r2) == "Rotina teste pronta. 2 coisas já estavam feitas."


def test_passos_que_informam_falam_depois_do_resumo():
    plano = _plano("volume em 30", "quais são meus lembretes")
    respostas = iter([(True, "Volume em 30."), (True, "Você tem 1 lembrete: reunião às 9.")])
    ex = Execucao(plano, lambda cmd: next(respostas), lambda cmd: False, CONHECIDAS, pausa=0)
    assert rotinas.resumo(plano, ex.rodar()) == "Rotina teste pronta. Você tem 1 lembrete: reunião às 9."


def test_cancelar_entre_passos():
    plano = _plano("volume em 10", "volume em 20", "volume em 30")
    rodados = []
    ex = None

    def rodar(cmd):
        rodados.append(cmd.valor)
        if cmd.valor == 20:
            ex.cancelar()
        return True, "ok."
    ex = Execucao(plano, rodar, lambda cmd: False, CONHECIDAS, pausa=0)
    r = ex.rodar()
    assert rodados == [10, 20] and r.cancelado and r.feitos == 2
    assert rotinas.resumo(plano, r) == "Parei a rotina teste: fiz 2 de 3."


def test_cancelar_responde_em_menos_de_1_segundo_mesmo_na_pausa():
    plano = _plano("volume em 10", "volume em 20", "volume em 30")
    ex = Execucao(plano, lambda cmd: (True, "ok."), lambda cmd: False, CONHECIDAS, pausa=5.0)
    fio = threading.Thread(target=ex.rodar)
    fio.start()
    time.sleep(0.2)
    t = time.perf_counter()
    ex.cancelar()
    fio.join(2)
    assert not fio.is_alive() and time.perf_counter() - t < 1.0
    assert ex.resultado.cancelado and ex.resultado.feitos == 1


def test_erro_num_passo_nao_derruba_a_rotina():
    plano = _plano("volume em 10", "volume em 20")

    def rodar(cmd):
        if cmd.valor == 10:
            raise RuntimeError("quebrou")
        return True, "ok."
    ex = Execucao(plano, rodar, lambda cmd: False, CONHECIDAS, pausa=0)
    assert rotinas.resumo(plano, ex.rodar()) == "Fiz 1 de 2. \"volume em 10\" não deu certo."


def test_rotina_vazia():
    plano = Plano("nada", [])
    ex = Execucao(plano, lambda cmd: (True, ""), lambda cmd: False, CONHECIDAS, pausa=0)
    assert rotinas.resumo(plano, ex.rodar()) == "A rotina nada não tem passos."


# ---------- Já feito (programa aberto, volume no valor) ----------

def test_ja_feito_programa_aberto_e_volume(monkeypatch):
    from morrigan import pc
    from morrigan.pc import App
    apps = [App("Google Chrome", "chrome.exe")]
    monkeypatch.setattr(pc, "janelas_do", lambda falado, a, ap: [123] if "chrome" in falado.lower() else [])
    monkeypatch.setattr(pc, "volume_atual", lambda: 30)
    assert rotinas.ja_feito(Comando("abrir", "Chrome"), apps, {}) is True
    assert rotinas.ja_feito(Comando("abrir", "Discord"), apps, {}) is False
    assert rotinas.ja_feito(Comando("volume_definir", valor=30), apps, {}) is True
    assert rotinas.ja_feito(Comando("volume_definir", valor=50), apps, {}) is False
    assert rotinas.ja_feito(Comando("hora"), apps, {}) is False


def test_ja_feito_que_falha_nao_pula(monkeypatch):
    from morrigan import pc

    def quebra(*a):
        raise OSError("sem áudio")
    monkeypatch.setattr(pc, "volume_atual", quebra)
    assert rotinas.ja_feito(Comando("volume_definir", valor=30), [], {}) is False


def test_nome_curto_que_e_artigo_ainda_acha():
    assert rotinas.achar("a", {"a": ["volume em 10"]}) == "a"


@pytest.mark.parametrize("frase", ["prepara o PC pra jogar", "prepara o computador para jogar",
                                   "Prepara o PC para jogar.", "prepara meu PC pra jogar"])
def test_achar_com_pra_e_computador(frase):
    assert rotinas.achar(frase, {"prepara o PC para jogar": ["modo jogo"]}) == "prepara o PC para jogar"


def test_parecida_so_quando_uma_unica_rotina_combina():
    nomes = {"prepara o PC para jogar": [], "prepara meu ambiente de trabalho": [], "modo foco": []}
    assert rotinas.parecida("modo jogar", nomes) == "prepara o PC para jogar"
    assert rotinas.parecida("trabalho", nomes) == "prepara meu ambiente de trabalho"
    assert rotinas.parecida("limpar disco", nomes) is None
    assert rotinas.parecida("prepara", nomes) is None  # duas combinam: não chuta
    assert rotinas.parecida("", nomes) is None
