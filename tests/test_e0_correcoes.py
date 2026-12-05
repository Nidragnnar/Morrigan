"""E0 da 0.4.8: erros conhecidos, cada um reproduzido antes de corrigir."""

from datetime import datetime

import pytest

from morrigan.agenda import calcular_quando
from morrigan.roteador import interpretar


# 1. "daqui a 2 dias às 9" agendava para hoje, com "daqui a 2 dias" no texto.
@pytest.mark.parametrize("frase, texto, hora, dia", [
    ("me lembra daqui a 2 dias às 9 de pagar a conta", "pagar a conta", "9:00", "+2"),
    ("me lembra daqui a dois dias às 9", "", "9:00", "+2"),
    ("me lembra em 3 dias às 10 de ligar pro banco", "ligar pro banco", "10:00", "+3"),
    ("daqui a uma semana às 8 me lembra da consulta", "consulta", "8:00", "+7"),
    ("me lembra dentro de duas semanas às 9 de renovar o seguro", "renovar o seguro", "9:00", "+14"),
    ("me lembra de pagar a conta daqui a 2 dias às 9", "pagar a conta", "9:00", "+2"),
])
def test_lembrete_daqui_a_n_dias(frase, texto, hora, dia):
    c = interpretar(frase)
    assert (c.acao, c.alvo, c.hora, c.dia) == ("agendar", texto, hora, dia)


# Revisão: um prazo dentro do texto do lembrete não é a data dele, e o dia dito vale mais.
@pytest.mark.parametrize("frase, texto, dia", [
    ("me lembra amanhã às 9 de ver a promoção que acaba em 2 dias", "ver a promoção que acaba em 2 dias", "amanha"),
    ("me lembra segunda às 9 de ver o prazo que vence em 5 dias", "ver o prazo que vence em 5 dias", "segunda"),
    ("me lembra amanhã às 9 que o boleto vence daqui a 3 dias", "boleto vence daqui a 3 dias", "amanha"),
    ("me lembra às 9 de pensar em 2 dias de folga", "pensar em 2 dias de folga", ""),
    ("me lembra às 9 de tomar o remédio em 3 dias seguidos", "tomar o remédio em 3 dias seguidos", ""),
])
def test_prazo_no_texto_nao_vira_data(frase, texto, dia):
    c = interpretar(frase)
    assert (c.acao, c.alvo, c.dia) == ("agendar", texto, dia)


def test_daqui_a_n_dias_vira_data():
    agora = datetime(2026, 11, 29, 14, 0)
    assert calcular_quando("9:00", "+2", agora) == datetime(2026, 12, 1, 9, 0)
    assert calcular_quando("9:00", "+7", agora) == datetime(2026, 12, 6, 9, 0)


# 2. "põe o despertador pra 7" gravava o texto "põe o".
@pytest.mark.parametrize("frase", [
    "põe o despertador pra 7", "coloca o despertador para as 7", "bota o alarme pras 7",
    "põe meu despertador pras 7", "coloca o meu alarme para as 7",
])
def test_despertador_com_artigo_sem_texto(frase):
    c = interpretar(frase)
    assert (c.acao, c.alvo, c.hora) == ("agendar", "", "7:00")


# 3. "vai fazer calor no sábado" respondia o clima de hoje.
@pytest.mark.parametrize("frase, dia", [
    ("vai fazer calor no sábado", "sabado"),
    ("vai chover no sábado", "sabado"),
    ("previsão do tempo para sexta-feira", "sexta"),
    ("vai chover depois de amanhã", "depois"),
    ("vai chover amanhã", "amanha"),
    ("como está o tempo", "hoje"),
])
def test_clima_de_outro_dia(frase, dia):
    c = interpretar(frase)
    assert (c.acao, c.alvo) == ("clima", dia)


def _previsao_falsa():
    # 05/12/2026 é sábado; 7 dias a partir de hoje.
    return {"current": {"temperature_2m": 20.4, "weather_code": 0},
            "daily": {"time": [f"2026-12-{d:02d}" for d in range(5, 12)],
                      "temperature_2m_max": [30, 31, 32, 33, 34, 35, 36],
                      "temperature_2m_min": [10, 11, 12, 13, 14, 15, 16],
                      "precipitation_probability_max": [0, 10, 20, 30, 40, 50, 60],
                      "weather_code": [0, 0, 0, 0, 0, 0, 0]}}


@pytest.mark.parametrize("dia, comeco, maxima", [
    ("hoje", "Agora em Toledo", 30),
    ("sabado", "Agora em Toledo", 30),     # hoje é sábado
    ("amanha", "Amanhã em Toledo", 31),
    ("domingo", "Amanhã em Toledo", 31),
    ("depois", "Depois de amanhã em Toledo", 32),
    ("quarta", "Na quarta-feira em Toledo", 34),
    ("sexta", "Na sexta-feira em Toledo", 36),
])
def test_frase_do_clima_pelo_dia(dia, comeco, maxima):
    from morrigan.clima import montar_frase
    frase = montar_frase(_previsao_falsa(), "Toledo", dia)
    assert frase.startswith(comeco) and f"máxima de {maxima}" in frase


def test_clima_pede_a_semana(monkeypatch):
    import morrigan.clima as clima
    pedidos = []

    class Resp:
        def __init__(self, dados):
            self.dados = dados

        def raise_for_status(self):
            pass

        def json(self):
            return self.dados

    class Cliente:
        def __init__(self, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def get(self, url, params=None):
            pedidos.append(params)
            return Resp(_previsao_falsa())
    monkeypatch.setattr(clima.httpx, "Client", Cliente)
    monkeypatch.setattr(clima, "_local", lambda cidade, http: (0.0, 0.0, "Toledo"))
    assert clima.previsao("Toledo", "sexta").startswith("Na sexta-feira")
    assert pedidos[-1]["forecast_days"] == 7


# 4. "o que está acontecendo hoje com meu PC?" virava notícias.
@pytest.mark.parametrize("frase", [
    "o que está acontecendo hoje com meu PC?", "o que tá acontecendo hoje com o computador",
    "o que está acontecendo no meu notebook hoje",
])
def test_acontecendo_com_o_pc_nao_e_noticia(frase):
    c = interpretar(frase)
    assert c is None or c.acao != "noticias"


@pytest.mark.parametrize("frase", ["o que está acontecendo no mundo hoje", "me dá as notícias", "o que tá acontecendo hoje"])
def test_noticias_continuam(frase):
    assert interpretar(frase).acao == "noticias"


# 7. "Modo jogo" pedido por voz com o Ollama fora do ar ficava no processador para sempre.
def test_modo_jogo_manual_sai_do_processador_quando_o_ollama_volta():
    from morrigan.config import Config
    from tests.test_jogo import GB, _controlador
    ctrl, cerebro, _ = _controlador([""], outros=4 * GB)
    ctrl.ligar_manual()
    cerebro.modelo, cerebro.so_processador = Config().ollama_modelo, True  # o que o modo_jogo fez sem Ollama
    cerebro.instalados = lambda: [Config().ollama_modelo, Config().jogo_modelo_leve]
    ctrl.passo()
    assert cerebro.trocas[-1] == (True, True) and len(cerebro.trocas) == 2
    assert ctrl.forcado  # continua no modo jogo pedido


# 5 e 6. Frase inventada pelo Whisper: decidida também pelo áudio (no_speech_prob), e repetida também conta.
# Medido (ferramentas sintéticas, modelo small): silêncio/ruído inventando texto deu 0,72 a 0,89;
# "obrigado"/"tchau" falados deram 0,003 a 0,07.
@pytest.mark.parametrize("texto", ["Obrigado. Obrigado.", "Obrigada! Obrigada!", "Tchau. Tchau. Tchau.",
                                   "Obrigado por assistir. Obrigado.", "Morrigan.com.br"])
def test_alucinacao_repetida_ou_de_site(texto):
    from morrigan.ouvido import alucinacao
    assert alucinacao(texto)


def test_alucinacao_decide_pelo_audio():
    from morrigan.ouvido import alucinacao
    assert not alucinacao("Obrigado.", sem_fala=0.01)   # você falou de verdade
    assert not alucinacao("Tchau, tchau.", sem_fala=0.07)
    assert alucinacao("Obrigado.", sem_fala=0.85)       # silêncio que virou texto
    assert alucinacao("Morrigan.", sem_fala=0.8)        # a dica de vocabulário inventada no ruído
    assert not alucinacao("Morrigan.", sem_fala=0.02)
    assert not alucinacao("Morrigan.")                  # sem o áudio, chamar o nome é chamar
    assert not alucinacao("que horas são", sem_fala=0.9)  # só as frases conhecidas


class _SegNS:
    def __init__(self, texto, ns):
        self.text, self.no_speech_prob = texto, ns


def _transcritor(monkeypatch, segs):
    import sys
    import types

    from morrigan import ouvido
    from morrigan.config import Config

    class Modelo:
        def __init__(self, nome, **k):
            pass

        def transcribe(self, audio, **k):
            return iter(segs), None
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=Modelo))
    return ouvido.Transcritor(Config())


def test_transcritor_guarda_a_chance_de_nao_haver_fala(monkeypatch):
    import numpy as np
    t = _transcritor(monkeypatch, [_SegNS("Obrigado.", 0.8), _SegNS("Obrigado.", 0.6)])
    assert t.transcrever(np.zeros(16000, np.float32)) == "Obrigado. Obrigado."
    assert t.sem_fala == pytest.approx(0.6)  # o trecho mais parecido com fala decide


def test_transcritor_guarda_a_chance_tambem_no_antecipado(monkeypatch):
    import sys
    import types

    import numpy as np

    from morrigan import ouvido
    from morrigan.config import Config
    vistos = []

    class Modelo:
        def __init__(self, nome, **k):
            pass

        def transcribe(self, audio, **k):
            vistos.append(len(audio))
            return iter([_SegNS("Tchau.", len(audio) / 1e6)]), None  # chance diferente para cada áudio
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=Modelo))
    t = ouvido.Transcritor(Config())
    a = np.linspace(-0.5, 0.5, 8000).astype(np.float32)
    t.antecipar(a)
    t.transcrever(np.concatenate([a, np.zeros(4800, np.float32)]))
    assert vistos == [8000] and t.sem_fala == pytest.approx(0.008)  # a do antecipado, sem reconhecer de novo


def test_transcritor_sem_texto_nao_tem_chance(monkeypatch):
    import numpy as np
    t = _transcritor(monkeypatch, [])
    assert t.transcrever(np.zeros(16000, np.float32)) == ""
    assert t.sem_fala is None


def _guia(tmp_path, respostas, sem_fala):
    from morrigan.config import Config
    from morrigan.primeiros_passos import PrimeirosPassos
    from falsos import montar_morrigan
    from test_primeiros_passos import BandejaFalsa
    m = montar_morrigan(Config(), tmp_path, respostas_usuario=respostas)
    m.bandeja = BandejaFalsa()
    m.ouvido.sem_fala = sem_fala
    return m, PrimeirosPassos(m, tmp_path)


@pytest.mark.parametrize("dito", ["Obrigado.", "Obrigado. Obrigado."])
def test_guia_aceita_obrigado_falado_de_verdade(tmp_path, dito):
    m, pp = _guia(tmp_path, [dito], 0.02)
    pp.rodar()
    assert "Te ouvi direitinho" in " | ".join(m.voz.falas)


def test_guia_conta_tchau_como_ouvido_sem_fechar(tmp_path):
    # Revisão: "Tchau." conta como ouvido, mas não é executado no guia. Um "Tchau." inventado num ruído
    # que o áudio não pegou fecharia a Morrigan na primeira vez que ela abre.
    m, pp = _guia(tmp_path, ["Tchau."], 0.02)
    pp.rodar()
    assert "Te ouvi direitinho" in " | ".join(m.voz.falas) and not m.sair


def test_guia_ignora_obrigado_repetido_inventado_no_silencio(tmp_path):
    m, pp = _guia(tmp_path, ["Obrigado. Obrigado.", "Obrigado. Obrigado."], 0.85)
    pp.rodar()
    falas = " | ".join(m.voz.falas)
    assert "Te ouvi direitinho" not in falas and "Não estou te ouvindo" in falas


# Achado ao conferir o README: "som no máximo" só funcionava com a palavra "volume".
@pytest.mark.parametrize("frase", ["põe o som no máximo", "aumenta o som no máximo", "bota o som no máximo",
                                   "deixa o som no máximo", "sobe o som ao máximo"])
def test_som_no_maximo(frase):
    from morrigan.comandos import Comando
    assert interpretar(frase) == Comando("volume_definir", valor=100)


@pytest.mark.parametrize("frase", ["põe o som", "baixa o som da anitta no máximo", "abaixa o som que tá no máximo"])
def test_som_no_maximo_sem_falso_positivo(frase):
    c = interpretar(frase)
    assert c is None or c.acao != "volume_definir"
