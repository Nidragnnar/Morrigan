"""Janela do corvo: posição salva, quadros na tela, saída pelo fim da entrada, uma instância (E5a)."""

import io
import json
import subprocess
import sys
import time
import tkinter as tk

import pytest

from morrigan.corvo.janela import Corvo, Opcoes, Posicao, carregar_quadros
from morrigan.corvo.sprites import ALTURA, LARGURA
from morrigan.corvo.voo import Monitor

TELA = [Monitor(0, 0, 1920, 1080, area=(0, 0, 1920, 1040), principal=True)]


@pytest.fixture(scope="module")
def _tk():
    r = tk.Tk()  # um Tk só: criar vários seguidos às vezes falha ao carregar o Tcl
    r.withdraw()
    yield r
    r.destroy()


@pytest.fixture
def raiz(_tk):
    j = tk.Toplevel(_tk)
    j.withdraw()
    yield j
    j.destroy()


def test_posicao_arquivo_quebrado(tmp_path):
    arq = tmp_path / "corvo.json"
    assert Posicao(arq).ler() == {}
    arq.write_text("{x", encoding="utf-8")
    assert Posicao(arq).ler() == {}
    arq.write_text('{"x": "a", "y": 2}', encoding="utf-8")
    assert Posicao(arq).ler() == {}
    Posicao(arq).gravar(10, 20, True)
    assert Posicao(arq).ler() == {"x": 10, "y": 20, "quieto": True}


def test_quadros_na_cor_chave_e_espelhados(raiz):
    qs = carregar_quadros(raiz, "parado", 0.3, False)
    esp = carregar_quadros(raiz, "parado", 0.3, True)
    w, h = round(LARGURA * 0.3), round(ALTURA * 0.3)
    assert len(qs) == 4 and (qs[0].width(), qs[0].height()) == (w, h)
    assert qs[0].get(0, 0) == (255, 0, 255)  # canto transparente = cor-chave
    linha = h // 2
    assert [qs[0].get(x, linha) for x in range(w)] == [esp[0].get(w - 1 - x, linha) for x in range(w)]


def _corvo(raiz, tmp_path, entrada=""):
    saida = io.StringIO()
    op = Opcoes(posicao=tmp_path / "corvo.json")
    c = Corvo(raiz, io.StringIO(entrada), saida, op, monitores=lambda: TELA, mostrar=False)
    return c, saida


class Clique:
    def __init__(self, x, y):
        self.x_root, self.y_root = x, y


def test_clique_pede_painel(raiz, tmp_path):
    c, saida = _corvo(raiz, tmp_path)
    c._apertar(Clique(500, 900))
    c._soltar(Clique(501, 900))
    assert json.loads(saida.getvalue()) == {"pedido": "painel"}


def test_menu_tem_ouvir_primeiro(raiz, tmp_path):
    c, saida = _corvo(raiz, tmp_path)
    assert c.menu.entrycget(0, "label") == "Ouvir"
    c.menu.invoke(0)
    assert json.loads(saida.getvalue()) == {"pedido": "ouvir"}


def test_arrastar_pousa_e_grava(raiz, tmp_path):
    c, saida = _corvo(raiz, tmp_path)
    c._apertar(Clique(500, 900))
    c._arrastar(Clique(300, 700))
    c._soltar(Clique(300, 700))
    assert saida.getvalue() == ""  # arrastar não é clique
    gravado = Posicao(tmp_path / "corvo.json").ler()
    assert gravado["quieto"] is True and (gravado["x"], gravado["y"]) == c.pos


def test_menu_esconder_avisa_e_sai(raiz, tmp_path):
    c, saida = _corvo(raiz, tmp_path)
    c._esconder()
    assert json.loads(saida.getvalue()) == {"pedido": "esconder"}
    assert c.maq.atual(time.monotonic()).name == "DISABLED"


def test_comeca_onde_ficou(raiz, tmp_path):
    Posicao(tmp_path / "corvo.json").gravar(700, 900, True)
    c, _ = _corvo(raiz, tmp_path)
    assert c.quieto and c.pos[0] == 700


def _abrir(*extra):
    return subprocess.Popen([sys.executable, "-m", "morrigan.corvo", "--trava", "Local\\MorriganCorvoTeste",
                             "--espera", "1", *extra], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def test_corvo_sai_quando_entrada_fecha():
    p = _abrir()
    try:
        time.sleep(2)
        assert p.poll() is None  # está vivo
        p.stdin.write(b'{"evento": "assistant.state_changed", "estado": "ouvindo"}\nlixo\n')
        p.stdin.flush()
        time.sleep(0.5)
        assert p.poll() is None  # lixo não derruba
        p.stdin.close()
        assert p.wait(timeout=6) == 0
    finally:
        p.kill()


def test_segunda_instancia_recusada():
    a = _abrir()
    try:
        time.sleep(2)
        b = _abrir()
        t0 = time.monotonic()
        assert b.wait(timeout=8) == 0 and time.monotonic() - t0 < 6
        assert a.poll() is None
    finally:
        a.kill()


def test_barra_oculta_descontada():
    from morrigan.corvo.win import descontar_barra, monitores
    mon = (0, 0, 1920, 1080)
    assert descontar_barra((0, 0, 1920, 1080), (0, 1032, 1920, 1080), mon) == (0, 0, 1920, 1032)
    assert descontar_barra((0, 0, 1920, 1032), (0, 1032, 1920, 1080), mon) == (0, 0, 1920, 1032)
    assert descontar_barra((0, 0, 1920, 1080), (0, 0, 1920, 48), mon) == (0, 0, 1920, 1080)  # barra em cima
    assert descontar_barra((0, 0, 1920, 1080), (-1280, 1032, 0, 1080), mon) == (0, 0, 1920, 1080)  # outro monitor
    assert descontar_barra((0, 0, 1920, 1080), None, mon) == (0, 0, 1920, 1080)
    assert descontar_barra((0, 0, 1920, 1080), (0, 1078, 1920, 1126), mon) == (0, 0, 1920, 1032)  # escondida
    assert monitores()  # lê os monitores de verdade sem erro


def test_nao_usa_topmost_do_tk():
    # o -topmost do Tk chama SetWindowPos sem SWP_NOACTIVATE e rouba o foco (medido no roteiro);
    # o "sempre por cima" vem de win.estilos_corvo, que não ativa
    import inspect

    from morrigan.corvo import janela
    assert '"-topmost"' not in inspect.getsource(janela)


# ----- correções da revisão final -----

DOIS = [Monitor(0, 0, 1920, 1080, area=(0, 0, 1920, 1040), escala=1.5, principal=True),
        Monitor(1920, 0, 1920, 1080, area=(1920, 0, 3840, 1040), escala=1.0)]


def test_evento_quebrado_nao_para_o_laco(raiz, tmp_path):
    c, _ = _corvo(raiz, tmp_path)
    c.fila.put({"evento": "assistant.game_mode_changed"})  # sem "ligado" (passou da validação)
    c._vigiar_fila()
    c.fila.put({"evento": "assistant.game_mode_changed"})
    c._tique()
    assert c._tique_id is not None  # reagendou


def test_pouso_em_monitor_de_outra_escala_mantem_os_pes(raiz, tmp_path):
    op = Opcoes(posicao=tmp_path / "corvo.json")
    c = Corvo(raiz, io.StringIO(""), io.StringIO(), op, monitores=lambda: DOIS, mostrar=False)
    pe_antigo = c.pe
    c.pos = (2500, 1040 - pe_antigo)  # chegou ao monitor de 100% com os pés do de 150%
    c._escalar_mantendo_pes()
    assert c.pe != pe_antigo and c.pos[1] + c.pe == 1040


def test_ouvir_no_meio_do_voo_pousa_perto(raiz, tmp_path):
    from morrigan.corvo.estados import Visual
    c, _ = _corvo(raiz, tmp_path)
    c.pos = (200, 1040 - c.pe)
    c._voar_para((1700, 1040 - c.pe))
    c.fase, c.anim = "voando", "voando"
    for _ in range(5):
        c._voar_passo()
    longe = len(c.trajeto)
    c._passo(Visual.LISTENING, time.monotonic())
    assert len(c.trajeto) < longe
    assert c.trajeto[-1][1] + c.pe == 1040 and abs(c.trajeto[-1][0] - c.pos[0]) < 200


def test_quieto_pensando_vira_a_cabeca_no_lugar(raiz, tmp_path):
    from morrigan.corvo.estados import Visual
    Posicao(tmp_path / "corvo.json").gravar(700, 900, True)
    c, _ = _corvo(raiz, tmp_path)
    pos = c.pos
    c._passo(Visual.THINKING, time.monotonic())
    assert c.fase is None and c.anim == "cabeca" and c.pos == pos


def test_falando_fica_mais_tempo_de_bico_aberto():
    # no tamanho médio o bico é pequeno: aberto (quadros 1 e 2) na maior parte da fala
    from morrigan.corvo.janela import SEQUENCIA
    seq = SEQUENCIA["falando"]
    assert sum(q != 0 for q in seq) / len(seq) >= 0.7
    assert seq.count(2) >= len(seq) // 2


def test_desenhar_segue_a_sequencia(raiz, tmp_path):
    from morrigan.corvo.janela import SEQUENCIA
    c, _ = _corvo(raiz, tmp_path)
    qs = c._quadros("falando")
    c.anim = "falando"
    for q, esperado in enumerate(SEQUENCIA["falando"]):
        c.q = q
        c._desenhar()
        assert c.rotulo.cget("image") == str(qs[esperado])


LADO_A_LADO = [Monitor(0, 0, 1920, 1080, area=(0, 0, 1920, 1040), principal=True),
        Monitor(1920, 0, 1920, 1080, area=(1920, 0, 3840, 1040))]


def test_tela_ativa_voa_para_o_monitor_da_janela(raiz, tmp_path):
    from morrigan.corvo.estados import Visual
    ativo = [(2900, 500)]
    op = Opcoes(posicao=tmp_path / "corvo.json", tela="ativa")
    c = Corvo(raiz, io.StringIO(""), io.StringIO(), op, monitores=lambda: LADO_A_LADO, mostrar=False,
              janela_ativa=lambda: ativo[0])
    c.pos = (200, 1040 - c.pe)
    c.proximo_voo = 1e12  # não é hora de passear: só a troca de monitor faz voar
    c._seguir_janela_ativa()
    c._passo(Visual.IDLE, 0.0)
    assert c.fase == "decolando" and c.trajeto[-1][0] >= 1920


def _corvo_em(raiz, tmp_path, tela, ativo):
    op = Opcoes(posicao=tmp_path / "corvo.json", tela=tela)
    c = Corvo(raiz, io.StringIO(""), io.StringIO(), op, monitores=lambda: LADO_A_LADO, mostrar=False,
              janela_ativa=lambda: ativo[0])
    c.pos = (200, 1040 - c.pe)
    c.proximo_voo = 1e12
    return c


class _Ev:
    def __init__(self, x, y):
        self.x_root, self.y_root = x, y


def test_arrastar_para_outro_monitor_nao_briga_com_a_tela(raiz, tmp_path):
    from morrigan.corvo.estados import Visual
    c = _corvo_em(raiz, tmp_path, "principal", [None])
    c._apertar(_Ev(250, 1000))
    c._arrastar(_Ev(2500, 1000))  # segurando em cima do monitor 2 (fora da casa)
    c._passo(Visual.IDLE, 0.0)
    assert c.fase is None  # não sai voando debaixo do mouse
    c.fase, c.trajeto = "voando", [(10, 10)]  # um tique que escapou entre o último movimento e o soltar
    c._soltar(_Ev(2500, 1000))
    assert c.fase is None and c.quieto and c.pos[0] >= 1920


def test_tela_ativa_so_muda_depois_de_3_segundos(raiz, tmp_path):
    ativo = [(2900, 500)]
    c = _corvo_em(raiz, tmp_path, "ativa", ativo)
    assert c.plan.ativo == (2900, 500)  # a primeira leitura vale na hora
    ativo[0] = (500, 500)
    c._ler_janela_ativa()
    c._ler_janela_ativa()
    assert c.plan.ativo == (2900, 500)  # alt-tab rápido: fica
    c._ler_janela_ativa()
    assert c.plan.ativo == (500, 500)


# ----- E7: olha para o cursor e volta para a tela depois de mudar a resolução -----

def _corvo_cursor(raiz, tmp_path, ponto, olhar=True):
    op = Opcoes(posicao=tmp_path / "corvo.json", olhar_cursor=olhar)
    estado = {"p": ponto}
    c = Corvo(raiz, io.StringIO(""), io.StringIO(), op, monitores=lambda: TELA, mostrar=False,
              cursor=lambda: estado["p"])
    c.pos, c.direita, c.quieto = (900, 1040 - c.pe), True, True
    return c, estado


def test_pousado_vira_para_o_cursor_perto(raiz, tmp_path):
    c, estado = _corvo_cursor(raiz, tmp_path, None)
    meio_y = c.pos[1] + c.h // 2
    estado["p"] = (c.pos[0] - c.w, meio_y)  # à esquerda, perto
    c._passo(c.maq.atual(c.relogio()), c.relogio())
    assert c.direita is False
    estado["p"] = (c.pos[0] + 2 * c.w, meio_y)  # à direita, perto
    c._passo(c.maq.atual(c.relogio()), c.relogio())
    assert c.direita is True


def test_cursor_longe_em_cima_ou_desligado_nao_mexe(raiz, tmp_path):
    c, estado = _corvo_cursor(raiz, tmp_path, None)
    meio_y = c.pos[1] + c.h // 2
    estado["p"] = (c.pos[0] - 6 * c.w, meio_y)  # longe
    c._passo(c.maq.atual(c.relogio()), c.relogio())
    assert c.direita is True
    estado["p"] = (c.pos[0] + c.w // 2 - 3, meio_y)  # em cima dele: não fica virando à toa
    c._passo(c.maq.atual(c.relogio()), c.relogio())
    assert c.direita is True
    d, estado2 = _corvo_cursor(raiz, tmp_path, None, olhar=False)
    estado2["p"] = (d.pos[0] - d.w, d.pos[1] + d.h // 2)
    d._passo(d.maq.atual(d.relogio()), d.relogio())
    assert d.direita is True


def test_voando_ou_arrastado_nao_olha(raiz, tmp_path):
    c, estado = _corvo_cursor(raiz, tmp_path, None)
    estado["p"] = (c.pos[0] - c.w, c.pos[1] + c.h // 2)
    c._apertado = (0, 0, 0, 0)
    c._passo(c.maq.atual(c.relogio()), c.relogio())
    assert c.direita is True
    c._apertado = None
    c.fase = "pousando"  # no ar quem manda é o trajeto
    c._olhar_cursor()
    assert c.direita is True
    c.fase = None
    c._olhar_cursor()
    assert c.direita is False  # pousado, agora sim


def test_cursor_ilegivel_nao_quebra(raiz, tmp_path):
    op = Opcoes(posicao=tmp_path / "corvo.json")

    def falha():
        raise OSError("sem cursor")
    c = Corvo(raiz, io.StringIO(""), io.StringIO(), op, monitores=lambda: TELA, mostrar=False, cursor=falha)
    c.quieto = True
    assert c._passo(c.maq.atual(c.relogio()), c.relogio()) is True


def test_volta_para_dentro_quando_a_resolucao_diminui(raiz, tmp_path):
    telas = {"m": TELA}
    op = Opcoes(posicao=tmp_path / "corvo.json")
    c = Corvo(raiz, io.StringIO(""), io.StringIO(), op, monitores=lambda: telas["m"], mostrar=False)
    c.raiz.after = lambda *a, **k: None  # sem reagendar no teste
    c.pos = (1920 - c.w - 10, 1040 - c.pe)
    telas["m"] = [Monitor(0, 0, 1280, 720, area=(0, 0, 1280, 680), principal=True)]
    c._reler_monitores()
    x, y = c.pos
    assert 0 <= x and x + c.w <= 1280 and y + c.pe <= 680


def test_comando_do_corvo_leva_olhar_cursor():
    from morrigan.config import Config
    from morrigan.corvo_ponte import PonteCorvo
    cfg = Config()
    cfg.corvo_olhar_cursor = False
    cmd = PonteCorvo(cfg, lambda x: None)._comando()
    assert cmd[cmd.index("--olhar-cursor") + 1] == "nao"
