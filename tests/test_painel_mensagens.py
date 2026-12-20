"""Painel (E5b): tudo o que passa entre o painel e a Morrigan é conferido."""

import json

from morrigan.painel.mensagens import PEDIDOS, validar_do_nucleo, validar_pedido
from morrigan.painel.opcoes import OPCOES, texto_seguro


def _linha(**d) -> str:
    return json.dumps(d, ensure_ascii=False)


def test_pedido_desconhecido_vira_none():
    assert validar_pedido(_linha(pedido="formatar_disco", id=1)) is None


def test_campo_extra_vira_none():
    assert validar_pedido(_linha(pedido="memorias", id=1, extra=2)) is None


def test_tipo_errado_vira_none():
    assert validar_pedido(_linha(pedido="lembrete_cancelar", id=1, item="3")) is None
    assert validar_pedido(_linha(pedido="memorias", id=True)) is None
    assert validar_pedido(_linha(pedido="lembrete_cancelar", id=1, item=True)) is None
    assert validar_pedido(_linha(pedido="lembrete_cancelar", id=1, item=0)) is None


def test_falta_campo_vira_none():
    assert validar_pedido(_linha(pedido="memoria_editar", id=1, antigo="a")) is None
    assert validar_pedido(_linha(pedido="memorias")) is None


def test_linha_grande_vira_none():
    assert validar_pedido(_linha(pedido="memoria_esquecer", id=1, texto="x" * 9000)) is None


def test_json_quebrado_vira_none():
    assert validar_pedido("{pedido") is None
    assert validar_pedido("[1, 2]") is None


def test_pedido_bom_passa():
    d = {"pedido": "memoria_editar", "id": 7, "antigo": "Você gosta de chá", "novo": "Você gosta de café"}
    assert validar_pedido(json.dumps(d)) == d
    v = {"pedido": "voz_testar", "id": 2, "motor": "kokoro", "voz": "pf_dora", "velocidade": 1}
    assert validar_pedido(json.dumps(v)) == v
    assert validar_pedido(_linha(pedido="voz_testar", id=2, motor="sapi", voz="x", velocidade=1.0)) is None


def test_config_mudar_aceita_os_tipos_simples():
    for valor in ("Toledo", 2, 0.8, True):
        assert validar_pedido(_linha(pedido="config_mudar", id=1, chave="clima.cidade", valor=valor))
    assert validar_pedido(_linha(pedido="config_mudar", id=1, chave="clima.cidade", valor=[1])) is None


def test_leituras_existem():
    for nome in ("resumo", "memorias", "conversas", "lembretes", "rotinas", "config",
                 "dispositivos", "vozes", "diagnostico", "habilidades"):
        assert nome in PEDIDOS
        assert validar_pedido(_linha(pedido=nome, id=1)) == {"pedido": nome, "id": 1}


def test_do_nucleo_so_eventos_conhecidos():
    assert validar_do_nucleo(_linha(evento="x.y")) is None
    assert validar_do_nucleo(_linha(evento="painel.frente", secao="config")) == {"evento": "painel.frente",
                                                                                  "secao": "config"}
    assert validar_do_nucleo(_linha(evento="painel.frente", secao="../x")) is None
    assert validar_do_nucleo(_linha(evento="assistant.state_changed", estado="ouvindo"))
    assert validar_do_nucleo(_linha(evento="assistant.state_changed", estado="dançando")) is None


def test_do_nucleo_resposta():
    d = {"resposta": 3, "dados": {"ok": True, "dados": [1, 2]}}
    assert validar_do_nucleo(json.dumps(d)) == d
    assert validar_do_nucleo(_linha(resposta="3", dados={})) is None
    assert validar_do_nucleo(_linha(resposta=3)) is None


def test_texto_seguro_recusa_aspas_e_quebras():
    assert not texto_seguro('Tole"do', 60)
    assert not texto_seguro("a\\b", 60)
    assert not texto_seguro("a\nb", 60)
    assert not texto_seguro("a\x07b", 60)
    assert not texto_seguro("x" * 61, 60)
    assert texto_seguro("São Paulo", 60)


def test_opcoes_cobrem_a_maquete():
    assert set(OPCOES) == {
        "escuta.modo", "escuta.atalho", "escuta.silencio_fim", "escuta.limiar_fala", "escuta.abaixar_ao_ouvir",
        "ouvido.microfone", "ouvido.interromper_com_voz",
        "voz.motor", "voz.piper_modelo", "voz.kokoro_voz", "voz.piper_lentidao", "voz.kokoro_velocidade",
        "cerebro.modelo", "clima.cidade", "jogo.automatico", "personalidade.intensidade",
        "corvo.mostrar", "corvo.tamanho", "corvo.velocidade", "corvo.frequencia", "corvo.no_jogo", "corvo.tela",
        # E5c
        "jogo.modelo_leve", "jogo.processos", "personalidade.sarcasmo", "personalidade.formalidade",
        "personalidade.humor", "personalidade.objetividade", "personalidade.instrucoes",
        "habilidades.desligadas", "historico.gravar", "voz.volume",
        # aviso de versão nova
        "atualizacao.procurar",
        # voz do dono
        "voz_dono.ligado", "voz_dono.limite",
        # E7
        "corvo.olhar_cursor",
    }


def test_opcoes_conferem_os_valores():
    o = OPCOES
    assert o["corvo.tamanho"].valida(2) and not o["corvo.tamanho"].valida(7) and not o["corvo.tamanho"].valida(True)
    assert o["escuta.modo"].valida("palavra") and not o["escuta.modo"].valida("tudo")
    assert o["voz.piper_lentidao"].valida(0.8) and not o["voz.piper_lentidao"].valida(5.0)
    assert o["clima.cidade"].valida("São Paulo") and not o["clima.cidade"].valida('a"b')
    assert o["escuta.atalho"].valida("ctrl+alt+m") and not o["escuta.atalho"].valida("ctrl+alt+m\n")
    assert o["cerebro.modelo"].valida("qwen3:8b") and not o["cerebro.modelo"].valida("qwen 3; rm")
    assert o["voz.piper_modelo"].valida("vozes/pt_BR-faber-medium.onnx")
    assert not o["voz.piper_modelo"].valida("../segredo.onnx")
    assert o["personalidade.intensidade"].na_hora and not o["voz.motor"].na_hora
