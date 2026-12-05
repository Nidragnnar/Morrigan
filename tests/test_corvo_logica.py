"""Corvo sem janela: mensagens recebidas, estado visual e planejamento de voo (E5a)."""

import random

from morrigan.corvo.estados import Maquina, Visual
from morrigan.corvo.mensagens import validar
from morrigan.corvo.voo import Monitor, Planejador

# dois monitores: principal 1920×1080 a 100% e um à esquerda 1280×1024 a 150%, barra embaixo
PRINCIPAL = Monitor(0, 0, 1920, 1080, area=(0, 0, 1920, 1040), escala=1.0, principal=True)
ESQUERDA = Monitor(-1280, 56, 1280, 1024, area=(-1280, 56, 0, 1080), escala=1.5)
W, PE = 114, 112  # largura da janela do corvo médio e linha dos pés (o resto embaixo é transparente)


def _plan(monitores=(PRINCIPAL, ESQUERDA), velocidade="normal", frequencia="calmo", semente=1):
    return Planejador(list(monitores), random.Random(semente), velocidade, frequencia)


def _dentro(p, monitores=(PRINCIPAL, ESQUERDA)):
    x, y = p
    return any(m.area[0] <= x and x + W <= m.area[2] and m.area[1] <= y and y + PE <= m.area[3]
               for m in monitores)


# ----- mensagens -----

def test_mensagens_invalidas():
    assert validar("x" * 2000) is None and validar("{") is None and validar("[1]") is None
    assert validar('{"evento": "assistant.hack"}') is None
    assert validar('{"evento": "assistant.state_changed", "estado": "voando"}') is None
    assert validar('{"evento": "assistant.state_changed"}') is None
    assert validar('{"evento": "assistant.game_mode_changed", "ligado": "sim"}') is None
    assert validar('{"evento": "assistant.command_started", "acao": "' + "a" * 100 + '"}') is None
    assert validar('{"evento": "assistant.listening"}') == {"evento": "assistant.listening"}


def test_mensagens_validas_e_campos_extras_fora():
    assert validar('{"evento": "assistant.state_changed", "estado": "pensando", "x": 1}') == \
        {"evento": "assistant.state_changed", "estado": "pensando"}
    assert validar('{"evento": "assistant.command_finished", "acao": "hora", "ok": true}') == \
        {"evento": "assistant.command_finished", "acao": "hora", "ok": True}


# ----- estados -----

def _estado(m, nome, t):
    m.receber({"evento": "assistant.state_changed", "estado": nome}, t)


def test_prioridade_e_duracao_minima():
    m = Maquina()
    assert m.atual(0) is Visual.IDLE
    _estado(m, "ouvindo", 0)
    assert m.atual(0) is Visual.LISTENING
    _estado(m, "pensando", 0.1)
    assert m.atual(0.3) is Visual.LISTENING  # segura 0,6 s
    assert m.atual(0.7) is Visual.THINKING
    _estado(m, "falando", 0.75)
    assert m.atual(0.75) is Visual.SPEAKING  # falar ganha na hora


def test_executing_so_depois_de_1s():
    m = Maquina()
    m.receber({"evento": "assistant.command_started", "acao": "hora"}, 0)
    m.receber({"evento": "assistant.command_finished", "acao": "hora", "ok": True}, 0.5)
    assert all(m.atual(t / 10) is not Visual.EXECUTING for t in range(20))
    m.receber({"evento": "assistant.command_started", "acao": "abrir"}, 3)
    assert m.atual(3.5) is Visual.IDLE and m.atual(4.2) is Visual.EXECUTING
    _estado(m, "falando", 4.3)
    assert m.atual(4.3) is Visual.SPEAKING


def test_modo_jogo():
    m = Maquina()
    m.receber({"evento": "assistant.game_mode_changed", "ligado": True}, 0)
    _estado(m, "ouvindo", 1)
    assert m.atual(1) is Visual.GAME_MODE
    m.receber({"evento": "assistant.game_mode_changed", "ligado": False}, 2)
    _estado(m, "esperando", 2)
    assert m.atual(2.7) is Visual.IDLE


def test_esconder():
    m = Maquina()
    m.esconder()
    _estado(m, "falando", 1)
    assert m.atual(1) is Visual.DISABLED


# ----- voo -----

def test_poleiros_dentro_da_area():
    ps = _plan().poleiros(W, PE)
    assert len(ps) >= 6
    assert all(_dentro(p) for p in ps)
    # pés em cima da barra de tarefas: y + PE == base da área útil
    assert any(p[1] + PE == PRINCIPAL.area[3] for p in ps)
    assert any(p[0] < 0 for p in ps)  # usa o monitor da esquerda também


def test_trajeto_suave_e_dentro():
    pl = _plan()
    de, para = (100, 1040 - PE), (1700, 1040 - PE)
    pts = pl.trajeto(de, para, W, PE)
    assert pts[0] == de and pts[-1] == para
    assert all(_dentro(p) for p in pts)
    passos = [abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    assert max(passos) <= 2.5 * Planejador.VELOCIDADES["normal"] / 12
    assert passos[0] < max(passos) / 2 and passos[-1] < max(passos) / 2  # acelera e freia
    assert min(p[1] for p in pts) < de[1] - 20  # sobe em curva


def test_velocidade_muda_duracao():
    de, para = (100, 900), (1700, 900)
    assert len(_plan(velocidade="rapido").trajeto(de, para, W, PE)) < \
        len(_plan(velocidade="devagar").trajeto(de, para, W, PE))


def test_volta_no_lugar():
    pts = _plan().volta((900, 1040 - PE), W, PE)
    assert pts[0] == pts[-1] == (900, 1040 - PE)
    assert len(pts) >= 12 and all(_dentro(p) for p in pts)


def test_espera_por_frequencia():
    pl = _plan(frequencia="calmo")
    assert all(30 <= pl.espera_ocio() <= 120 for _ in range(200))
    pl = _plan(frequencia="agitado")
    assert all(10 <= pl.espera_ocio() <= 30 for _ in range(200))


def test_poleiro_fora_dos_monitores_volta():
    pl = _plan(monitores=(PRINCIPAL,))  # o da esquerda foi desconectado
    x, y = pl.dentro((-900, 700), W, PE)
    assert _dentro((x, y), (PRINCIPAL,))


def test_canto_jogo():
    x, y = _plan().canto_jogo(W, PE)
    assert y + PE == PRINCIPAL.area[3] and x + W <= PRINCIPAL.area[2] and x > 1920 - 2 * W


def test_valores_invalidos_viram_padrao():
    pl = Planejador([PRINCIPAL], random.Random(1), "turbo", "sempre")
    assert pl.velocidade == "normal" and pl.frequencia == "calmo"


# ----- em qual tela ele vive ([corvo] tela) -----

def _na(m, p):
    return m.area[0] <= p[0] <= m.area[2] and m.area[1] <= p[1] <= m.area[3]


def test_tela_todas_passeia_pelos_dois():
    ps = _plan().poleiros(W, PE)
    assert any(_na(PRINCIPAL, p) for p in ps) and any(_na(ESQUERDA, p) for p in ps)


def test_tela_principal_so_no_principal():
    pl = Planejador([PRINCIPAL, ESQUERDA], random.Random(1), tela="principal")
    assert all(_na(PRINCIPAL, p) for p in pl.poleiros(W, PE))
    assert pl.fora_de_casa((-900, 900)) and not pl.fora_de_casa((500, 900))


def test_tela_ativa_segue_a_janela_da_frente():
    pl = Planejador([PRINCIPAL, ESQUERDA], random.Random(1), tela="ativa")
    pl.ativo = (-640, 500)  # você está trabalhando no monitor da esquerda
    assert all(_na(ESQUERDA, p) for p in pl.poleiros(W, PE))
    assert _na(ESQUERDA, pl.canto_jogo(W, PE)) and pl.fora_de_casa((500, 900))
    pl.ativo = None  # não sei qual é: o principal
    assert all(_na(PRINCIPAL, p) for p in pl.poleiros(W, PE))


def test_tela_desconhecida_vira_todas():
    pl = Planejador([PRINCIPAL, ESQUERDA], random.Random(1), tela="tv")
    assert pl.tela == "todas" and not pl.fora_de_casa((-900, 900))


def test_ponto_da_janela_ativa_ignora_a_area_de_trabalho():
    from morrigan.corvo.win import escolher_ponto
    assert escolher_ponto("Progman", (0, 0, 3840, 1080)) is None
    assert escolher_ponto("WorkerW", (0, 0, 3840, 1080)) is None
    assert escolher_ponto("Chrome_WidgetWin_1", (1920, 0, 3840, 1080)) == (2880, 540)  # meio do monitor
    assert escolher_ponto("Notepad", None) is None
