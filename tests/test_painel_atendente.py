"""Painel (E5b): o atendente é o lado da Morrigan que lê e muda os dados que o painel pede."""

import json
import threading
import time
from datetime import datetime, timedelta

import pytest

from morrigan import config, eventos
from morrigan.config import Config
from morrigan.painel_atendente import Atendente

from falsos import montar_morrigan


@pytest.fixture
def m(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ", tmp_path)  # salvar_valor grava em tmp_path/config.local.toml
    mor = montar_morrigan(Config(), tmp_path)
    eventos.canal.assinar(mor.registro.evento)  # como no __init__ de verdade
    yield mor
    eventos.canal.cancelar(mor.registro.evento)


def _at(m, **k) -> Atendente:
    return Atendente(m, **k)


def _pede(a: Atendente, _pedido: str, **campos) -> dict:
    return a.atender({"pedido": _pedido, "id": 1, **campos})


def _espera(cond, segundos: float = 2.0) -> None:
    fim = time.monotonic() + segundos
    while not cond() and time.monotonic() < fim:
        time.sleep(0.01)


def test_resumo_tem_as_chaves_da_tela(m):
    r = _pede(_at(m), "resumo")
    assert r["ok"]
    assert {"estado", "modelo", "ollama", "voz", "jogo", "microfone", "saida", "corvo", "acordou",
            "lembretes", "feito", "processador", "memoria_mb", "ultima_resposta"} <= set(r["dados"])
    assert r["dados"]["voz"] == "Piper, faber"


def test_memorias_lista_e_conta(m):
    m.executor.memoria.adicionar("Você gosta de café", "preferencias")
    d = _pede(_at(m), "memorias")["dados"]
    assert d["itens"][0]["texto"] == "Você gosta de café" and d["itens"][0]["assunto"] == "preferencias"
    assert d["contagem"]["preferencias"] == 1 and d["limite"] == 300


def test_editar_e_esquecer_memoria(m):
    mem = m.executor.memoria
    mem.adicionar("Você gosta de chá")
    mem.adicionar("Você gosta de chá verde")
    a = _at(m)
    assert _pede(a, "memoria_editar", antigo="Você gosta de chá", novo="Você gosta de café")["ok"]
    assert "Você gosta de café" in mem.textos() and "Você gosta de chá" not in mem.textos()
    assert _pede(a, "memoria_esquecer", texto="Você gosta de café")["ok"]
    assert mem.textos() == ["Você gosta de chá verde"]  # só o texto exato sai
    assert not _pede(a, "memoria_esquecer", texto="não existe")["ok"]


def test_editar_memoria_com_texto_vazio_recusa(m):
    m.executor.memoria.adicionar("Você gosta de chá")
    assert not _pede(_at(m), "memoria_editar", antigo="Você gosta de chá", novo="  ")["ok"]


def test_esquecer_tudo(m):
    m.executor.memoria.adicionar("Você gosta de chá")
    assert _pede(_at(m), "memoria_esquecer_tudo")["ok"]
    assert m.executor.memoria.textos() == []


def test_editar_memoria_e_voz_ao_mesmo_tempo(m):
    mem = m.executor.memoria
    mem.adicionar("Fato base")
    a = _at(m)

    def painel():
        for i in range(50):
            atual = "Fato base" if i == 0 else f"Fato base {i - 1}"
            _pede(a, "memoria_editar", antigo=atual, novo=f"Fato base {i}")

    def voz():
        for i in range(50):
            mem.adicionar(f"Coisa nova número {i}")
    ts = [threading.Thread(target=painel), threading.Thread(target=voz)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    textos = mem.textos()
    assert all(f"Coisa nova número {i}" in textos for i in range(50))
    assert "Fato base 49" in textos


def test_criar_e_cancelar_lembrete(m):
    a = _at(m)
    assert _pede(a, "lembrete_criar", texto="tirar a roupa", quando="amanhã às 9")["ok"]
    assert _pede(a, "lembrete_criar", texto="pagar a luz", quando="daqui a 10 minutos")["ok"]
    itens = _pede(a, "lembretes")["dados"]
    roupa = next(i for i in itens if i["texto"] == "tirar a roupa")
    item = next(i for i in m.executor.agenda.listar() if i.texto == "tirar a roupa")
    amanha = (datetime.now() + timedelta(days=1)).date()
    assert item.dt.date() == amanha and item.dt.hour == 9
    assert _pede(a, "lembrete_cancelar", item=roupa["item"])["ok"]
    assert [i.texto for i in m.executor.agenda.listar()] == ["pagar a luz"]
    assert not _pede(a, "lembrete_cancelar", item=999)["ok"]


def test_lembrete_quando_sem_sentido(m):
    r = _pede(_at(m), "lembrete_criar", texto="x", quando="quando der")
    assert not r["ok"] and r["erro"] == "Não entendi quando."
    assert m.executor.agenda.listar() == []


def test_config_fora_da_lista_recusada(m, tmp_path):
    assert not _pede(_at(m), "config_mudar", chave="cerebro.url", valor="http://mal")["ok"]
    assert not (tmp_path / "config.local.toml").exists()


def test_config_valor_invalido_recusado(m, tmp_path):
    assert not _pede(_at(m), "config_mudar", chave="corvo.tamanho", valor=7)["ok"]
    assert not (tmp_path / "config.local.toml").exists()


def test_config_texto_com_aspas_recusado(m, tmp_path):
    r = _pede(_at(m), "config_mudar", chave="clima.cidade", valor='Tole"do')
    assert not r["ok"]
    assert not (tmp_path / "config.local.toml").exists()


def test_config_na_hora_muda_cfg(m, tmp_path):
    r = _pede(_at(m), "config_mudar", chave="personalidade.intensidade", valor="afiada")
    assert r["ok"] and r["dados"]["reiniciar"] is False
    assert m.cfg.personalidade == "afiada"
    assert 'intensidade = "afiada"' in (tmp_path / "config.local.toml").read_text(encoding="utf-8")


def test_config_ao_reiniciar_so_grava(m, tmp_path):
    r = _pede(_at(m), "config_mudar", chave="voz.motor", valor="kokoro")
    assert r["ok"] and r["dados"]["reiniciar"] is True
    assert m.cfg.motor_voz == "piper"
    assert 'motor = "kokoro"' in (tmp_path / "config.local.toml").read_text(encoding="utf-8")


def test_config_numero_inteiro_vira_numero_no_toml(m, tmp_path):
    assert _pede(_at(m), "config_mudar", chave="corvo.tamanho", valor=3)["ok"]
    assert "tamanho = 3\n" in (tmp_path / "config.local.toml").read_text(encoding="utf-8")
    assert config.carregar(tmp_path / "config.toml").corvo_tamanho == 3


def test_config_decimal_aceita_inteiro(m, tmp_path):
    assert _pede(_at(m), "config_mudar", chave="voz.piper_lentidao", valor=1)["ok"]
    assert "lentidao = 1.0" in (tmp_path / "config.local.toml").read_text(encoding="utf-8")


def test_config_voz_piper_precisa_existir(m):
    assert not _pede(_at(m), "config_mudar", chave="voz.piper_modelo", valor="vozes/nao_existe.onnx")["ok"]


def test_config_le_valores_atuais(m):
    d = _pede(_at(m), "config")["dados"]
    assert d["corvo.tamanho"] == 2 and d["voz.motor"] == "piper"
    assert d["voz.piper_modelo"] == "vozes/pt_BR-faber-medium.onnx"
    assert "inicio_windows" in d


def test_diagnostico_sem_texto_falado(m):
    m.processar("abre o bloco de notas MARCA123")
    m.registro.evento({"evento": "assistant.error", "tipo": "OSError"})
    a = _at(m)
    assert "MARCA123" not in json.dumps(_pede(a, "diagnostico"), ensure_ascii=False)
    assert "MARCA123" not in json.dumps(_pede(a, "resumo")["dados"]["feito"], ensure_ascii=False)
    d = _pede(a, "diagnostico")["dados"]
    assert d["erros"] and d["comandos"] and "nao_entendi" in d and "servicos" in d


def test_conversas_vem_do_registro(m):
    m.processar("que horas são")
    c = _pede(_at(m), "conversas")["dados"]
    assert c[-1]["voce"] == "que horas são" and c[-1]["acao"] == "hora" and c[-1]["hora"]


def test_habilidades_sao_12(m):  # E5: + computador; 0.5.2: + tela
    assert len(_pede(_at(m), "habilidades")["dados"]) == 12


def test_rotina_roda_so_as_do_config(m):
    m.cfg.rotinas = {"modo teste": ["que horas são"]}
    a = _at(m)
    assert not _pede(a, "rotina_rodar", nome="outra")["ok"]
    assert _pede(a, "rotina_rodar", nome="modo teste")["ok"]
    assert _pede(a, "rotinas")["dados"] == [{"nome": "modo teste", "passos": ["que horas são"]}]


def test_voz_testar_recusa_enquanto_fala(m):
    m.voz.falando.set()
    r = _pede(_at(m), "voz_testar", motor="piper", voz="vozes/pt_BR-faber-medium.onnx", velocidade=0.95)
    assert not r["ok"] and r["erro"] == "Espere ela terminar de falar."


def test_voz_testar_mesma_voz_usa_a_dela(m):
    _pede(_at(m, voz_teste=lambda c, f: pytest.fail("não devia criar outra voz")),
          "voz_testar", motor="piper", voz="vozes/pt_BR-faber-medium.onnx", velocidade=0.95)
    m._dar_avisos()  # o laço principal fala
    assert m.voz.falas


def test_voz_testar_outra_voz_usa_motor_temporario(m):
    pedidos = []
    _pede(_at(m, voz_teste=lambda c, f: pedidos.append(c)), "voz_testar", motor="kokoro", voz="pm_alex",
          velocidade=1.2)
    _espera(lambda: pedidos)
    assert pedidos[0].motor_voz == "kokoro" and pedidos[0].kokoro_voz == "pm_alex"
    assert pedidos[0].kokoro_velocidade == 1.2
    assert m.cfg.motor_voz == "piper"  # a dela não muda


def test_personalidade_exemplo_fala(m):
    r = _pede(_at(m), "personalidade_exemplo", jeito="sobria")
    assert r["ok"] and r["dados"]["frase"]
    m._dar_avisos()
    assert m.voz.falas == [r["dados"]["frase"]]


def test_pedido_que_quebra_vira_erro(m, monkeypatch):
    def quebra():
        raise RuntimeError("x")
    monkeypatch.setattr(m.executor.memoria, "listar", quebra)
    r = _pede(_at(m), "memorias")
    assert r == {"ok": False, "erro": "Não consegui fazer isso agora."}


def test_reiniciar_pede_o_painel_de_volta(m):
    chamadas = []
    m.reiniciar = lambda abrir_painel=False: chamadas.append(abrir_painel)
    assert _pede(_at(m), "reiniciar")["ok"]
    _espera(lambda: chamadas)
    assert chamadas == [True]
