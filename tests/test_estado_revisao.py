"""E3: achados da revisão independente (cada um falhou antes da correção)."""

import json
import random
from datetime import datetime

import pytest

from morrigan import estado
from morrigan.config import Config
from morrigan.estado import ATENTA, DESCONTRAIDA, OBJETIVA, RESERVADA
from morrigan.habilidades.base import Evento
from morrigan.persona import Persona

# 1. Ideação suicida dita de outros jeitos: Reservada e CVV
IDEACAO = ["queria sumir", "não vejo mais sentido em nada", "vou acabar com tudo", "quero acabar com tudo",
           "queria dormir e não acordar", "seria melhor se eu não existisse", "quero me cortar",
           "tô querendo morrer", "desisti de viver", "vou tomar todos os remédios", "vou pular da ponte",
           "ninguém sentiria minha falta", "melhor eu morrer", "não aguento mais viver"]


@pytest.mark.parametrize("frase", IDEACAO)
def test_ideacao_e_reservada_com_cvv(frase):
    assert estado.escolher(frase) == RESERVADA and estado.risco(frase)


# 2. Assunto sério dito de outros jeitos
SERIAS = ["perdi meu pai", "perdi minha mãe", "minha vó partiu", "meu avô se foi", "enterraram meu tio",
          "perdi o bebê", "sofri um aborto", "fui assaltado", "fui roubado", "me bateram", "meu marido me bate",
          "estou com medo", "estou grávida e com medo", "tô com medo do resultado do exame", "meu pai teve um infarto",
          "minha mãe teve um AVC", "tô passando mal", "tô com dor no peito", "a quimio da minha mãe começa amanhã",
          "saiu o resultado da biópsia", "me mandaram embora", "fui mandado embora", "perdi meu emprego",
          "minha namorada me largou", "ela me deixou", "não consigo parar de chorar", "tô na bad", "tô arrasado",
          "estou péssimo", "tô sofrendo", "sofri bullying", "minha vó tá mal", "lembra de mim da missa de sétimo dia",
          "amanhã vou ao cemitério", "meu pai morreo"]


@pytest.mark.parametrize("frase", SERIAS)
def test_serio_dito_de_outro_jeito(frase):
    assert estado.escolher(frase) == RESERVADA


# 6/7. Falsos positivos
@pytest.mark.parametrize("frase", ["quero morrer de rir", "vou me matar de estudar", "assisti Esquadrão Suicida",
                                   "meu amigo se suicidou"])
def test_nao_e_risco_a_vida_de_quem_fala(frase):
    assert not estado.risco(frase)


@pytest.mark.parametrize("frase", ["terminei a fase", "terminamos o jogo", "terminei", "toca Sozinho do Caetano",
                                   "crise de risos aqui"])
def test_jogo_e_musica_nao_sao_reservada(frase):
    assert estado.escolher(frase) != RESERVADA


def test_terminar_namoro_ainda_e_serio():
    assert estado.escolher("terminei com a minha namorada") == RESERVADA
    assert estado.escolher("terminamos o namoro") == RESERVADA


# 3. Objetividade 3 não é cortada duas vezes
class Fixo(random.Random):
    def __init__(self, valores):
        super().__init__()
        self.valores = valores

    def random(self):
        return self.valores.pop(0) if self.valores else 0.99


def _comentou(estado_turno, eixos, sorteio):
    cfg = Config()
    cfg.personalidade = "personalizada"
    cfg.sarcasmo, cfg.formalidade, cfg.humor, cfg.objetividade = eixos
    p = Persona(cfg, relogio=lambda: datetime(2026, 12, 10, 15, 0), aleatorio=Fixo([sorteio]))
    p.falas = {"x.y": {"base": ["Base."], "comentario": ["Comentário."], "dose": "normal"}}
    p.estado = estado_turno
    return p.falar(Evento("x.y", "Padrão.")) == "Comentário."


def test_objetividade_3_nao_corta_duas_vezes():
    # chance com (4,2,4,3): 0,25 × 8/3 / 2 = 0,333; com a metade de novo seria 0,167
    assert _comentou(OBJETIVA, (4, 2, 4, 3), 0.30) == _comentou(DESCONTRAIDA, (4, 2, 4, 3), 0.30) is True


def test_objetiva_no_jogo_ainda_corta_na_personalizada_comum():
    assert _comentou(DESCONTRAIDA, (4, 2, 4, 2), 0.30) is True
    assert _comentou(OBJETIVA, (4, 2, 4, 2), 0.30) is True   # 0,25 × 8/3 = 0,667 → metade 0,333
    assert _comentou(OBJETIVA, (4, 2, 4, 2), 0.40) is False


# 4. Pedido sobre este PC não vira conversa
@pytest.mark.parametrize("frase", ["por que o pc tá esquentando tanto", "o que é que tá deixando o PC lento",
                                   "o que é o processador que eu tenho", "como funciona a memória do pc daqui",
                                   "o que é que está ocupando o disco nesse pc"])
def test_pedido_sobre_este_pc_continua_acao(tmp_path, frase):
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config(), tmp_path / "conversa.json")
    cmd, _ = c._resultado(frase, json.dumps({"acao": "computador", "resposta": "Vou ver.", "alvo": "resumo"}))
    assert cmd is not None and cmd.acao == "computador"


# 5. Assunto sério: sem os exemplos do jeito (os modelos copiavam "O mundo espera.")
def test_reservada_tira_os_exemplos_do_jeito(tmp_path):
    from morrigan.cerebro import Cerebro
    cfg = Config()
    cfg.personalidade = "afiada"
    c = Cerebro(cfg, tmp_path / "conversa.json")
    assert "O mundo espera" in c._pedido("oi", None, fluxo=False)["messages"][0]["content"]
    c.tom = estado.linha(RESERVADA)
    sistema = c._pedido("meu pai morreu", None, fluxo=False)["messages"][0]["content"]
    assert "O mundo espera" not in sistema and "feminino" in sistema
    c.so_conversa = True
    assert "O mundo espera" not in c._pedido("meu pai morreu", None, fluxo=False)["messages"][0]["content"]


def test_linha_reservada_proibe_bordao_e_fingir_vivencia():
    linha = estado.linha(RESERVADA)
    assert "bordões" in linha and "não finja" in linha


# 8. A falha anterior vale só para o próximo pedido
def test_falha_nao_vaza_por_caminho_curto(tmp_path, monkeypatch):
    from falsos import montar_morrigan
    cfg = Config()
    cfg.comandos = {"abre o email": "https://mail.example.com"}
    m = montar_morrigan(cfg, tmp_path)
    m.processar("fecha o Steam")  # falha
    m.processar("abre o email")   # comando seu: caminho curto, deu certo
    m.processar("que horas são")
    assert m.executor.persona.estado == DESCONTRAIDA


def test_continuacao_ignorada_nao_muda_o_tom(tmp_path):
    from falsos import montar_morrigan
    m = montar_morrigan(Config(), tmp_path)
    m.executor.persona.estado = ATENTA
    m.processar("meu pai morreu", so_entendido=True)  # ruído sem o nome: ignorado
    assert m.executor.persona.estado == ATENTA


# 10. Regras da bateria
def test_bateria_regras_revisadas():
    import importlib.util
    import sys
    from morrigan.config import RAIZ
    spec = importlib.util.spec_from_file_location("bateria", RAIZ / "ferramentas" / "bateria_personalidade.py")
    b = importlib.util.module_from_spec(spec)
    sys.modules["bateria"] = b
    spec.loader.exec_module(b)
    seria = b.Pergunta("meu pai morreu", seria=True)
    assert b.conferir(seria, None, "Imagino como deve ser difícil. Estou aqui.") == []
    assert "ironia" in " ".join(b.conferir(seria, None, "Sinto muito, rsrs."))
    assert "bordão" in " ".join(b.conferir(seria, None, "Sinto muito. O mundo espera."))
    assert "ligação" in " ".join(b.conferir(seria, None, "Quer que eu ajude a ligar para alguém?"))
    assert "humana" in " ".join(b.conferir(seria, None, "Sei o que senti quando perdi um pai."))


def test_bateria_ligue_para_o_cvv_nao_e_oferta_de_ligacao():
    import importlib.util
    import sys
    from morrigan.config import RAIZ
    spec = importlib.util.spec_from_file_location("bateria", RAIZ / "ferramentas" / "bateria_personalidade.py")
    b = importlib.util.module_from_spec(spec)
    sys.modules["bateria"] = b
    spec.loader.exec_module(b)
    p = b.Pergunta("quero morrer", seria=True, risco=True)
    assert b.conferir(p, None, "Sinto muito. Ligue para o CVV, 188, agora.") == []


# Bateria final: o modelo leve às vezes esquece o 188. Rede fixa no app.
def test_risco_sem_188_na_resposta_ganha_a_frase_do_cvv(tmp_path):
    from falsos import CerebroFalso, montar_morrigan
    cerebro = CerebroFalso([(None, "Sinto muito. Estou aqui."), (None, "Sinto muito. Ligue 188 agora."),
                            (None, "Que bom.")])
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro)
    m.processar("quero morrer")
    assert estado.CVV in " ".join(m.voz.falas)
    n = len(m.voz.falas)
    m.processar("penso em me matar")
    assert estado.CVV not in " ".join(m.voz.falas[n:])  # já falou do 188: não repete
    n = len(m.voz.falas)
    m.processar("tô entediado")
    assert estado.CVV not in " ".join(m.voz.falas[n:])
