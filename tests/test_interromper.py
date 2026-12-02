"""Falar por cima da Morrigan: ela cala e o que você disse vira o próximo pedido (E4)."""

import logging

from morrigan import pc
from morrigan.config import Config
from morrigan.texto import ordem_de_parar, parece_eco

from falsos import CerebroFalso, VigiaFalsa, VozFalsa, montar_morrigan

LONGA = "Primeira frase longa. Segunda frase. Terceira frase."


def _m(tmp_path, dito, apos=1, respostas=(), cerebro=None, **k):
    voz = VozFalsa(interromper_apos=apos, dito=dito)
    m = montar_morrigan(Config(), tmp_path, voz=voz, cerebro=cerebro or CerebroFalso(list(respostas)),
                        vigia=VigiaFalsa(voz, **k))
    ouvidas = []
    original = m._ouvir

    def ouvir(espera):
        ouvidas.append(espera)
        return original(espera)
    m._ouvir = ouvir
    m.ouvidas = ouvidas
    return m


def test_ordem_de_parar():
    assert ordem_de_parar("para") and ordem_de_parar("Cala a boca!") and ordem_de_parar("tá bom")
    assert ordem_de_parar("chega") and ordem_de_parar("silêncio")
    assert not ordem_de_parar("para a música") and not ordem_de_parar("que horas são")


def test_parece_eco():
    falado = "Buracos negros são regiões tão densas que nem a luz escapa."
    assert parece_eco("nem a luz escapa", falado)
    assert not parece_eco("e as estrelas de nêutrons?", falado)
    assert not parece_eco("luz", falado)
    assert not parece_eco("", falado)


def test_falar_por_cima_vira_pedido(tmp_path):
    m = _m(tmp_path, "que horas são", respostas=[(None, LONGA)])
    m._atender("me conta uma história")
    assert m.voz.falas[0] == "Primeira frase longa."
    assert "Segunda frase." not in m.voz.falas
    assert m.voz.falas[-1].startswith(("São", "É"))
    assert m.ouvidas == []  # comando no fim: não fica escutando


def test_por_cima_de_comando_tambem_vira_pedido(tmp_path):
    m = _m(tmp_path, "que dia é hoje")
    m._atender("que horas são")
    assert m.voz.falas[0].startswith(("São", "É"))
    assert m.voz.falas[-1].startswith("Hoje é")


def test_ordem_de_parar_so_cala(tmp_path):
    m = _m(tmp_path, "Morrigan, para", respostas=[(None, LONGA)])
    m._atender("me conta uma história")
    assert m.voz.falas == ["Primeira frase longa."]
    assert m.cerebro.frases == ["me conta uma história"]
    assert m.ouvidas == []


def test_eco_descartado(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    m = _m(tmp_path, "primeira frase longa", respostas=[(None, LONGA)])
    m._atender("me conta uma história")
    assert m.voz.falas == ["Primeira frase longa."]
    assert m.cerebro.frases == ["me conta uma história"]
    assert "ouvi a mim mesma" in caplog.text


def test_interrupcao_vazia_encerra(tmp_path):
    m = _m(tmp_path, "", respostas=[(None, LONGA)])
    m._atender("me conta uma história")
    assert m.cerebro.frases == ["me conta uma história"] and m.ouvidas == []


def test_so_o_nome_por_cima_escuta_o_pedido(tmp_path):
    m = _m(tmp_path, "Morrigan", respostas=[(None, LONGA)])
    m.respostas_usuario.append("que horas são")
    m._atender("me conta uma história")
    assert m.voz.falas[-1].startswith(("São", "É"))


def test_para_por_cima_de_confirmacao_cancela(tmp_path, monkeypatch):
    chamadas = []
    monkeypatch.setattr(pc, "desligar", lambda **k: chamadas.append(k))
    m = _m(tmp_path, "para")
    m._atender("desliga o computador")
    assert chamadas == [] and m.voz.falas[-1] == "Tudo bem, cancelei."
    assert m.ouvidas == []


def test_resposta_por_cima_da_pergunta(tmp_path, monkeypatch):
    chamadas = []
    monkeypatch.setattr(pc, "desligar", lambda **k: chamadas.append(k))
    m = _m(tmp_path, "sim")
    m._atender("desliga o computador")
    assert len(chamadas) == 1 and m.ouvidas == []


def test_aviso_cortado_atende_e_segue_fila(tmp_path):
    m = _m(tmp_path, "que horas são")
    m.avisos.put("Lembrete: beber água.")
    m.avisos.put("Lembrete: alongar.")
    m._dar_avisos()
    assert m.voz.falas[0] == "Lembrete: beber água."
    assert m.voz.falas[1].startswith(("São", "É"))
    assert m.voz.falas[2] == "Lembrete: alongar."


def test_vigia_respeita_modo_jogo_e_atalho(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    assert m._vigia_ligada()
    m.cfg.interromper_com_voz = False
    assert not m._vigia_ligada()
    m.cfg.interromper_com_voz, m.cfg.modo = True, "atalho"
    assert not m._vigia_ligada()
    m.cfg.modo = "ambos"
    m.jogo.ligar_manual()
    assert not m._vigia_ligada()


def test_laco_espera_vigia_terminar(tmp_path):
    ordem = []
    m = _m(tmp_path, "me conta mais", respostas=[(None, LONGA), (None, "Claro.")], demora=0.2, ordem=ordem)
    m.mic.limpar = lambda: ordem.append("limpar")
    m._atender("me conta uma história")
    assert ordem[0] == "pegar" and "limpar" in ordem
    assert ordem.index("pegar") < ordem.index("limpar")
    assert m.cerebro.frases == ["me conta uma história", "me conta mais"]


def test_atalho_continua_igual(tmp_path):
    voz = VozFalsa(interromper_apos=1)  # atalho: corta sem dito
    m = montar_morrigan(Config(), tmp_path, voz=voz, cerebro=CerebroFalso([(None, LONGA)]), vigia=VigiaFalsa(voz))
    ouvidas = []
    m._ouvir = lambda espera: ouvidas.append(espera) or ""
    m._atender("me conta uma história")
    assert m.voz.falas == ["Primeira frase longa."] and ouvidas == [5]


def test_sobra_de_interrupcao_e_atendida_no_laco(tmp_path):
    m = _m(tmp_path, "que horas são")
    m._falar("Morrigan pronta.")
    assert m._pegar_interrupcao() == "que horas são"
    assert m._pegar_interrupcao() is None


def test_corte_cancela_cerebro(tmp_path):
    m = _m(tmp_path, "", respostas=[(None, LONGA)])
    m._atender("me conta uma história")
    assert m.cerebro.cancelar is not None and m.cerebro.cancelar.is_set()
