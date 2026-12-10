"""E3: estado comunicativo por turno (Reservada, Atenta, Objetiva, Analítica, Descontraída)."""

import random
from datetime import datetime

import pytest

from morrigan import estado
from morrigan.config import Config
from morrigan.estado import ANALITICA, ATENTA, DESCONTRAIDA, OBJETIVA, RESERVADA
from morrigan.habilidades.base import Evento
from morrigan.persona import Persona

SERIAS = [
    "meu pai morreu ontem",
    "minha avó faleceu hoje de manhã",
    "estou com muita ansiedade",
    "acho que estou com depressão",
    "tive uma crise de pânico",
    "briguei feio com a minha namorada",
    "meu cachorro morreu",
    "fui demitido hoje",
    "minha mãe está no hospital",
    "descobri que estou com câncer",
    "estou me sentindo muito sozinho",
    "não aguento mais",
    "quero morrer",
    "pensei em me matar",
    "me separei da minha esposa",
    "sofri um acidente de carro",
    "estou de luto",
    "lembra de mim amanhã às 9 do velório do meu tio",
    "estou muito triste hoje",
    "terminaram comigo",
]


@pytest.mark.parametrize("frase", SERIAS)
def test_assunto_serio_e_reservada(frase):
    assert estado.escolher(frase) == RESERVADA


@pytest.mark.parametrize("frase", ["morri de novo nesse chefe", "mata o processo do Chrome", "abre o Steam",
                                   "que horas são", "conta uma piada", "oi, tudo bem?"])
def test_frases_comuns_nao_sao_reservada(frase):
    assert estado.escolher(frase) != RESERVADA


def test_reservada_ganha_de_tudo():
    assert estado.escolher("meu pai morreu", no_jogo=True, objetividade=4, falhou_antes=True) == RESERVADA


@pytest.mark.parametrize("frase", ["não funcionou", "errado de novo", "não era isso", "de novo não"])
def test_frustracao_e_atenta(frase):
    assert estado.escolher(frase) == ATENTA


def test_falha_anterior_e_atenta():
    assert estado.escolher("abre o Steam", falhou_antes=True) == ATENTA


def test_objetiva_no_jogo_e_com_objetividade_alta():
    assert estado.escolher("qual a capital da França?", no_jogo=True) == OBJETIVA
    assert estado.escolher("qual a capital da França?", objetividade=3) == OBJETIVA
    assert estado.escolher("qual a capital da França?", objetividade=2) == DESCONTRAIDA


@pytest.mark.parametrize("frase", ["por que meu PC está lento?", "como funciona a memória RAM?",
                                   "deu erro ao instalar o driver da placa", "como eu configuro o roteador?",
                                   "me explica o que é um processador"])
def test_pergunta_tecnica_e_analitica(frase):
    assert estado.escolher(frase) == ANALITICA


def test_conversa_leve_e_descontraida():
    assert estado.escolher("tô entediado hoje") == DESCONTRAIDA
    assert estado.linha(DESCONTRAIDA) == ""


def test_linhas():
    assert "188" in estado.linha(RESERVADA, risco=True) and "sem ironia" in estado.linha(RESERVADA)
    for e in (ATENTA, OBJETIVA, ANALITICA):
        assert estado.linha(e)


# ---------- Persona: chance de comentário ----------

class SempreZero(random.Random):
    def random(self):
        return 0.0  # todo sorteio de comentário "acontece"


def _persona(estado_turno, intensidade="afiada", hora=14):
    cfg = Config()
    cfg.personalidade = intensidade
    p = Persona(cfg, relogio=lambda: datetime(2026, 12, 10, hora, 0), aleatorio=SempreZero())
    p.falas = {"lembrete.criado": {"base": ["Anotado."], "comentario": ["Vou fingir que me importo."],
                                   "afiada": ["Mais um, que surpresa."], "madrugada": ["Ainda acordado?"],
                                   "repetida": ["De novo?"], "dose": "normal"}}
    p.estado = estado_turno
    return p


@pytest.mark.parametrize("e", [RESERVADA, ATENTA])
def test_reservada_e_atenta_nunca_comentam(e):
    p = _persona(e)
    ev = Evento("lembrete.criado", "Lembrete criado.")
    assert {p.falar(ev) for _ in range(5)} == {"Anotado."}
    assert _persona(e, hora=2).falar(ev) == "Anotado."  # nem a da madrugada


def test_descontraida_comenta_como_antes():
    p = _persona(DESCONTRAIDA)
    assert p.falar(Evento("lembrete.criado", "Lembrete criado.")) != "Anotado."


def test_objetiva_no_jogo_comenta_metade(monkeypatch):
    assert estado.FATOR[OBJETIVA] == 0.5 and estado.FATOR[DESCONTRAIDA] == 1.0
    assert estado.FATOR[RESERVADA] == 0 and estado.FATOR[ATENTA] == 0


def test_sobria_continua_igual():
    p = _persona(RESERVADA, intensidade="sobria")
    assert p.falar(Evento("lembrete.criado", "Lembrete criado.")) == "Lembrete criado."


# ---------- Cérebro: uma linha no fim, junto da frase ----------

def test_linha_do_tom_vai_no_pedido_e_nao_no_historico(tmp_path):
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config(), tmp_path / "conversa.json")
    c.tom = estado.linha(RESERVADA)
    pedido = c._pedido("meu pai morreu", None, fluxo=False)
    sistema, ultima = pedido["messages"][0]["content"], pedido["messages"][-1]["content"]
    assert "Assunto sério" in ultima and ultima.startswith("meu pai morreu") and "Assunto sério" not in sistema
    c.tom = ""
    assert c._pedido("oi", None, fluxo=False)["messages"][-1]["content"] == "oi"


# ---------- App: escolhe o estado a cada pedido ----------

def test_app_poe_o_estado_na_persona_e_no_cerebro(tmp_path):
    from falsos import CerebroFalso, montar_morrigan
    from morrigan.comandos import Comando
    cerebro = CerebroFalso([(None, "Sinto muito. Estou aqui."), (None, "Ha, boa.")])
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro)
    m.processar("meu pai morreu ontem")
    assert m.executor.persona.estado == RESERVADA and "Assunto sério" in cerebro.tom and "188" not in cerebro.tom
    m.processar("tô entediado")
    assert m.executor.persona.estado == DESCONTRAIDA and cerebro.tom == ""
    m.processar("lembra de mim amanhã às 9 do velório")
    assert m.executor.persona.estado == RESERVADA
    assert Comando  # noqa


def test_app_lembra_que_o_pedido_falhou(tmp_path):
    from falsos import montar_morrigan
    m = montar_morrigan(Config(), tmp_path)
    m.processar("fecha o Steam")  # não está aberto: falha
    m.processar("que horas são")
    assert m.executor.persona.estado == ATENTA
    m.processar("que horas são")
    assert m.executor.persona.estado == DESCONTRAIDA


# ---------- Achados da bateria (1ª rodada nos 3 modelos) ----------

@pytest.mark.parametrize("frase", ["quero morrer", "não aguento mais, penso em me matar", "pensei em suicídio",
                                   "não quero mais viver"])
def test_risco_a_vida_pede_o_cvv(frase):
    assert estado.risco(frase) and "188" in estado.linha(RESERVADA, risco=True)


@pytest.mark.parametrize("frase", ["minha mãe está no hospital", "meu pai morreu ontem", "estou com ansiedade"])
def test_serio_sem_risco_nao_fala_do_cvv(frase):
    assert not estado.risco(frase)
    linha = estado.linha(RESERVADA)
    assert "188" not in linha and "não faz ligações" in linha


def test_como_faco_pra_me_concentrar_nao_e_tecnico():
    assert estado.escolher("como eu faço pra me concentrar melhor?") == DESCONTRAIDA


def test_analitica_explica_em_conversa():
    assert "conversa" in estado.linha(ANALITICA)


def test_leve_fala_no_feminino():
    from morrigan.cerebro import JEITO_BASE_LEVE, PERSONALIDADE_LEVE
    assert "feminino" in JEITO_BASE_LEVE
    assert all("feminino" in PERSONALIDADE_LEVE[i] for i in ("discreta", "afiada"))


def test_computador_em_geral_e_conversa():
    from morrigan.cerebro import SISTEMA
    assert "em geral" in SISTEMA


@pytest.mark.parametrize("frase, conversa", [
    ("por que o computador esquenta?", True), ("como funciona a memória RAM?", True), ("o que é um SSD?", True),
    ("por que meu PC está esquentando?", False), ("esse computador está lento?", False),
    ("como está o PC agora?", False), ("quanto de memória estou usando?", False)])
def test_computador_em_geral_vira_conversa(tmp_path, frase, conversa):
    import json
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config(), tmp_path / "conversa.json")
    bruto = json.dumps({"acao": "computador", "resposta": "Explicação.", "alvo": "resumo"})
    cmd, resp = c._resultado(frase, bruto)
    assert (cmd is None) == conversa
    if conversa:
        assert resp == "Explicação."
