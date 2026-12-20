"""Voz do dono ligada à Morrigan: comandos, onde a fala é julgada, aprender pela voz e o painel."""

from concurrent.futures import Future

import pytest

from morrigan.app import Morrigan
from morrigan.config import Config
from morrigan.roteador import interpretar
from morrigan.seguranca import Risco, avaliar
from morrigan.voz_dono import Julgamento
from tests.falsos import VigiaFalsa, VozFalsa, montar_morrigan


# ---------------------------------------------------------------- frases

@pytest.mark.parametrize("frase,acao,alvo", [
    ("aprende a minha voz", "voz_aprender", ""),
    ("Morrigan aprende minha voz", "voz_aprender", ""),
    ("grava a minha voz", "voz_aprender", ""),
    ("aprenda a minha voz de novo", "voz_aprender", ""),
    ("aprende mais uma voz", "voz_aprender", "outra"),
    ("aprende outra voz", "voz_aprender", "outra"),
    ("aprende a voz da Ana", "voz_aprender", "Ana"),
    ("esquece a minha voz", "voz_esquecer", ""),
    ("esquece as vozes", "voz_esquecer", ""),
    ("apaga todas as vozes", "voz_esquecer", ""),
    ("para de reconhecer a minha voz", "voz_esquecer", ""),
    ("esquece a voz da Ana", "voz_esquecer", "Ana"),
    ("você reconhece a minha voz?", "voz_quem", ""),
    ("de quem é essa voz?", "voz_quem", ""),
])
def test_frases_da_voz_do_dono(frase, acao, alvo):
    from morrigan.comandos import remover_ativacao
    _, resto = remover_ativacao(frase, ["morrigan"])
    c = interpretar(resto)
    assert c is not None and (c.acao, c.alvo) == (acao, alvo), (frase, c)


@pytest.mark.parametrize("frase,acao", [
    ("esquece que eu moro em Toledo", "memoria_esquecer"),
    ("fala mais baixo", "voz_ajuste"),
    ("fala mais devagar", "voz_ajuste"),
])
def test_frases_parecidas_continuam_como_antes(frase, acao):
    c = interpretar(frase)
    assert c is not None and c.acao == acao


def test_aprende_a_tocar_violao_nao_e_voz():
    c = interpretar("aprende a tocar violão")
    assert c is None or not c.acao.startswith("voz_")


@pytest.mark.parametrize("acao", ["voz_aprender", "voz_esquecer", "voz_quem"])
def test_cerebro_e_rotina_nao_mexem_nas_vozes(acao):
    from morrigan.comandos import Comando
    from morrigan.habilidades import acoes
    conhecidas = set(acoes())
    assert avaliar(Comando(acao, origem="regra"), conhecidas) is Risco.LIVRE
    assert avaliar(Comando(acao, origem="cerebro"), conhecidas) is Risco.BLOQUEADO
    assert avaliar(Comando(acao, origem="rotina"), conhecidas) is Risco.BLOQUEADO


# ---------------------------------------------------------------- onde julga

class DonoFalso:
    """A "fala" é o próprio texto (OuvidoFalso): o que começa com "tv" é voz de fora."""

    def __init__(self, ativo=True) -> None:
        self.ativo = ativo
        self.julgadas: list[tuple[str, str]] = []
        self.esquecidas: list = []
        self._vozes = [{"nome": "Ana", "criada": "2026-12-20 10:00", "coerencia": 0.8}]

    def julgar_em_fundo(self, audio, onde=""):
        self.julgadas.append((audio, onde))
        f = Future()
        fora = str(audio).lower().startswith("tv")
        f.set_result(Julgamento(not fora, 0.1 if fora else 0.6, "Ana"))
        return f

    def esquecer(self, nome=None):
        self.esquecidas.append(nome)
        n = len(self._vozes) if nome is None else 1
        self._vozes = [] if nome is None else self._vozes
        return n

    def vozes(self):
        return list(self._vozes)

    def ultimas(self):
        return [{"hora": "10:00:00", "nota": 0.6, "aceita": True, "onde": "nome", "nome": "Ana"}]


class OuvidoSemMarca:
    """O reconhecimento não ouve a marca "tv " (ela só diz ao DonoFalso de quem é a voz)."""

    sem_fala = 0.0

    def transcrever(self, audio) -> str:
        return str(audio).removeprefix("tv ")


class CortadorFalso:
    def __init__(self, falas) -> None:
        self.falas = list(falas)

    def proxima_fala(self, fonte, espera_max=None, pausar=None, interromper=None):
        return self.falas.pop(0) if self.falas else None


def _morrigan(tmp_path, falas=(), dono=None, voz=None, vigia=None):
    cfg = Config()
    cfg.abaixar_ao_ouvir = False
    voz = voz or VozFalsa()
    m = montar_morrigan(cfg, tmp_path, voz=voz, vigia=vigia)
    m._ouvir = Morrigan._ouvir.__get__(m)  # o de verdade: pega a fala no cortador
    m.cortador = CortadorFalso(falas)
    m.ouvido = OuvidoSemMarca()
    m.dono = dono if dono is not None else DonoFalso()
    return m


def test_pedido_de_voz_de_fora_vira_silencio(tmp_path):
    m = _morrigan(tmp_path, ["tv abre o chrome"])
    assert m._ouvir(6) == ""
    assert m.dono.julgadas == [("tv abre o chrome", "pedido")]


def test_pedido_da_voz_conhecida_passa(tmp_path):
    m = _morrigan(tmp_path, ["abre o chrome"])
    assert m._ouvir(6) == "abre o chrome"
    assert m._ultimo_julgamento.aceita


def test_comandos_da_voz_do_dono_valem_para_qualquer_voz(tmp_path):
    # Quem foi recusado por engano (microfone novo, gripe) consegue aprender de novo ou desligar.
    m = _morrigan(tmp_path, ["tv Morrigan, aprende a minha voz", "tv esquece as vozes"])
    assert m._ouvir(6) == "Morrigan, aprende a minha voz"
    assert m._ouvir(6) == "esquece as vozes"


def test_desligada_nem_julga(tmp_path):
    m = _morrigan(tmp_path, ["tv abre o chrome"], dono=DonoFalso(ativo=False))
    assert m._ouvir(6) == "abre o chrome" and m.dono.julgadas == []


def test_sem_dono_como_antes(tmp_path):
    m = _morrigan(tmp_path, ["tv abre o chrome"])
    del m.dono
    assert m._ouvir(6) == "abre o chrome"


def test_interrupcao_de_voz_de_fora_so_cala(tmp_path):
    voz = VozFalsa(interromper_apos=0, dito="tv abre o chrome")
    m = _morrigan(tmp_path, voz=voz)
    m.vigia = VigiaFalsa(voz)
    assert m._pegar_interrupcao() == ""
    assert m.dono.julgadas == [("tv abre o chrome", "interrupcao")]


def test_interrupcao_da_voz_conhecida_vale(tmp_path):
    voz = VozFalsa(interromper_apos=0, dito="abre o chrome")
    m = _morrigan(tmp_path, voz=voz)
    m.vigia = VigiaFalsa(voz)
    assert m._pegar_interrupcao() == "abre o chrome"


def test_nome_de_voz_de_fora_e_ignorado(tmp_path):
    m = _morrigan(tmp_path)
    assert m._chamado_de_fora("tv Morrigan abre o chrome", "abre o chrome")
    assert not m._chamado_de_fora("Morrigan abre o chrome", "abre o chrome")
    assert not m._chamado_de_fora("tv Morrigan esquece as vozes", "esquece as vozes")


def test_avisa_uma_vez_quando_recusa_o_nome_seguido(tmp_path, monkeypatch):
    m = _morrigan(tmp_path)
    agora = [1000.0]
    monkeypatch.setattr("morrigan.app.time.monotonic", lambda: agora[0])
    m._chamado_de_fora("tv Morrigan", "")
    assert m.voz.falas == []
    agora[0] += 20
    m._chamado_de_fora("tv Morrigan", "")
    assert len(m.voz.falas) == 1 and "aprende a minha voz" in m.voz.falas[0]
    agora[0] += 30
    m._chamado_de_fora("tv Morrigan", "")
    m._chamado_de_fora("tv Morrigan", "")
    assert len(m.voz.falas) == 1  # no máximo um aviso a cada 10 minutos
    agora[0] += 700
    m._chamado_de_fora("tv Morrigan", "")
    m._chamado_de_fora("tv Morrigan", "")
    assert len(m.voz.falas) == 2


def test_recusas_espacadas_nao_avisam(tmp_path, monkeypatch):
    m = _morrigan(tmp_path)
    agora = [1000.0]
    monkeypatch.setattr("morrigan.app.time.monotonic", lambda: agora[0])
    for _ in range(3):
        m._chamado_de_fora("tv Morrigan", "")
        agora[0] += 90
    assert m.voz.falas == []


# ---------------------------------------------------------------- comandos executados

def _executar(m, frase):
    m.processar(frase)
    return m.voz.falas[-1] if m.voz.falas else ""


def test_esquecer_as_vozes(tmp_path):
    m = _morrigan(tmp_path)
    fala = _executar(m, "esquece as vozes")
    assert m.dono.esquecidas == [None] and "todo mundo" in fala


def test_esquecer_sem_voz_aprendida(tmp_path):
    m = _morrigan(tmp_path)
    m.dono._vozes = []
    assert "nenhuma voz" in _executar(m, "esquece a minha voz")


def test_quem_esta_falando(tmp_path):
    m = _morrigan(tmp_path)
    m._ultimo_julgamento = Julgamento(True, 0.62, "Ana")
    fala = _executar(m, "você reconhece a minha voz?")
    assert "Ana" in fala and "0,62" in fala


def test_quem_esta_falando_fala_curta(tmp_path):
    m = _morrigan(tmp_path)
    m._ultimo_julgamento = Julgamento(True, None, "")
    assert "curta" in _executar(m, "você reconhece a minha voz?")


def test_quem_esta_falando_sem_vozes(tmp_path):
    m = _morrigan(tmp_path, dono=DonoFalso(ativo=False))
    m.dono._vozes = []
    assert "aprende a minha voz" in _executar(m, "você reconhece a minha voz?")


def test_aprender_pela_voz_chama_o_fluxo(tmp_path):
    m = _morrigan(tmp_path)
    chamadas = []
    m.aprender_voz = type("A", (), {"rodar": lambda self, alvo="": chamadas.append(alvo)})()
    m.processar("aprende a voz da Ana")
    assert chamadas == ["Ana"]


# ---------------------------------------------------------------- aprender (o fluxo)

class DonoAprendiz(DonoFalso):
    def __init__(self, resultado=(True, 0.8, "")) -> None:
        super().__init__()
        self.aprendidas = []
        self.resultado = resultado
        self._vozes = []

    def aprender(self, nome, audios):
        self.aprendidas.append((nome, list(audios)))
        if self.resultado[0]:
            self._vozes.append({"nome": nome, "criada": "", "coerencia": self.resultado[1]})
        return self.resultado


def _aprendiz(tmp_path, falas, resultado=(True, 0.8, ""), modelo=True, baixar=lambda: True, respostas=()):
    from morrigan.aprender_voz import AprenderVoz
    m = _morrigan(tmp_path, falas, dono=DonoAprendiz(resultado))
    m.respostas_usuario.extend(respostas)
    m.ouvido.sem_fala = 0.0
    m.dono.impressor = type("I", (), {"disponivel": modelo})()
    a = AprenderVoz(m, medir=lambda audio: 0.5 if "curta" in audio else 2.0, baixar=baixar)
    return m, a


def test_aprende_tres_frases(tmp_path):
    m, a = _aprendiz(tmp_path, ["frase um", "frase dois", "frase três"])
    a.rodar("")
    (nome, audios), = m.dono.aprendidas
    assert nome == "Você" and audios == ["frase um", "frase dois", "frase três"]
    assert "aprendi a sua voz" in m.voz.falas[-1] and "esquece as vozes" in m.voz.falas[-1]
    from morrigan.voz_dono import FRASES
    for f in FRASES:
        assert any(f in fala for fala in m.voz.falas)


def test_aprende_com_o_nome_que_ela_sabe(tmp_path):
    m, a = _aprendiz(tmp_path, ["um", "dois", "três"])
    m.executor.memoria.adicionar("Meu nome é Nidra")
    a.rodar("")
    assert m.dono.aprendidas[0][0] == "Nidra"


def test_repete_a_frase_curta(tmp_path):
    m, a = _aprendiz(tmp_path, ["curta", "um", "dois", "três"])
    a.rodar("")
    assert m.dono.aprendidas[0][1] == ["um", "dois", "três"]
    assert any("De novo" in f for f in m.voz.falas)


def test_desiste_sem_ouvir(tmp_path):
    m, a = _aprendiz(tmp_path, ["um"])
    a.rodar("")
    assert m.dono.aprendidas == [] and "Não consegui gravar" in m.voz.falas[-1]


def test_gravacoes_diferentes_explica(tmp_path):
    m, a = _aprendiz(tmp_path, ["um", "dois", "três"], resultado=(False, 0.2, "As gravações ficaram diferentes entre si."))
    a.rodar("")
    assert "diferentes" in m.voz.falas[-1] and "quieto" in m.voz.falas[-1]


def test_outra_pessoa_pergunta_o_nome(tmp_path):
    m, a = _aprendiz(tmp_path, ["o nome dela é Bia", "um", "dois", "três"])
    a.rodar("outra")
    assert m.dono.aprendidas[0][0] == "Bia"
    assert "voz de Bia" in m.voz.falas[-1]


def test_sem_modelo_baixa_antes(tmp_path):
    baixou = []
    m, a = _aprendiz(tmp_path, ["um", "dois", "três"], modelo=False, baixar=lambda: baixou.append(1) or True)
    a.rodar("")
    assert baixou == [1] and m.dono.aprendidas


def test_sem_modelo_e_sem_internet(tmp_path):
    m, a = _aprendiz(tmp_path, ["um", "dois", "três"], modelo=False, baixar=lambda: False)
    a.rodar("")
    assert m.dono.aprendidas == [] and "internet" in m.voz.falas[-1]


def test_painel_pede_e_o_laco_conduz(tmp_path):
    m = _morrigan(tmp_path)
    m.pedir_aprender_voz("outra")
    assert m.voz_pendente == "outra" and m.acordar.is_set()


# ---------------------------------------------------------------- painel

def test_painel_le_as_vozes(tmp_path):
    from morrigan.painel_atendente import Atendente
    m = _morrigan(tmp_path)
    r = Atendente(m).atender({"pedido": "voz_dono"})
    d = r["dados"]
    assert r["ok"] and d["ativo"] and d["limite"] == 0.30 and d["vozes"][0]["nome"] == "Ana"
    assert d["ultimas"][0]["nota"] == 0.6 and "modelo" in d


def test_painel_esquece_e_pede_para_aprender(tmp_path):
    from morrigan.painel_atendente import Atendente
    m = _morrigan(tmp_path)
    at = Atendente(m)
    assert at.atender({"pedido": "voz_dono_esquecer", "nome": "Ana"})["ok"]
    assert m.dono.esquecidas == ["Ana"]
    assert at.atender({"pedido": "voz_dono_aprender"})["ok"]
    assert m.voz_pendente == "outra"  # o botão é para outra pessoa: pergunta o nome (não troca a sua)


def test_pedidos_do_painel_validados():
    import json
    from morrigan.painel.mensagens import validar_pedido
    def ok(d):
        return validar_pedido(json.dumps({**d, "id": 1})) is not None
    assert ok({"pedido": "voz_dono"})
    assert ok({"pedido": "voz_dono_esquecer", "nome": "Ana"})
    assert ok({"pedido": "voz_dono_aprender"})
    assert not ok({"pedido": "voz_dono_esquecer", "nome": 5})


# ---------------------------------------------------------------- revisão independente

# I1: outra pessoa dizendo "aprende a minha voz" não pode trocar a voz do dono
def _com_dono_nidra(tmp_path, falas, julgamento):
    m, a = _aprendiz(tmp_path, falas)
    m.dono._vozes = [{"nome": "Nidra", "criada": "", "coerencia": 0.8}]
    m._ultimo_julgamento = julgamento
    return m, a


def test_minha_voz_de_quem_ela_nao_conhece_pergunta_o_nome(tmp_path):
    m, a = _com_dono_nidra(tmp_path, ["Bia", "um", "dois", "três"], Julgamento(False, 0.1, "Nidra"))
    a.rodar("")
    assert m.dono.aprendidas[0][0] == "Bia"
    assert any("Como se chama" in f for f in m.voz.falas)


def test_minha_voz_de_quem_ela_conhece_reaprende_a_mesma(tmp_path):
    m, a = _com_dono_nidra(tmp_path, ["um", "dois", "três"], Julgamento(True, 0.7, "Nidra"))
    a.rodar("")
    assert m.dono.aprendidas[0][0] == "Nidra"


def test_o_nome_dito_pela_voz_nova_vale(tmp_path):
    # quem responde "Como se chama a pessoa?" costuma ser a própria pessoa nova (voz que ela ainda não conhece)
    m, a = _aprendiz(tmp_path, ["tv Bia", "um", "dois", "três"])
    a.rodar("outra")
    assert m.dono.aprendidas[0][0] == "Bia"


@pytest.mark.parametrize("resposta, nome", [("meu nome é Bia", "Bia"), ("o nome dela é Bia.", "Bia"), ("Bia", "Bia")])
def test_nome_da_resposta(resposta, nome):
    from morrigan.aprender_voz import nome_da_resposta
    assert nome_da_resposta(resposta) == nome


@pytest.mark.parametrize("resposta", ["deixa pra lá", "não", "cancela", "para"])
def test_desistir_na_pergunta_do_nome(tmp_path, resposta):
    m, a = _aprendiz(tmp_path, [resposta, "um", "dois", "três"])
    a.rodar("outra")
    assert m.dono.aprendidas == [] and "Tudo bem" in m.voz.falas[-1]


# I2: erro ao aprender (modelo estragado, disco) não pode fechar a Morrigan
def test_erro_ao_aprender_nao_derruba(tmp_path):
    m, a = _aprendiz(tmp_path, ["um", "dois", "três"])
    def quebra(nome, audios):
        raise OSError("disco travado")
    m.dono.aprender = quebra
    a.rodar("")
    assert "Não consegui aprender" in m.voz.falas[-1] and not a.rodando


# I3: falar por cima da frase não vira pedido depois (nem cria o lembrete de verdade)
def test_falar_por_cima_da_frase_nao_sobra_para_o_laco(tmp_path):
    from morrigan.aprender_voz import AprenderVoz
    voz = VozFalsa(interromper_apos=0, dito="Morrigan, me lembra daqui a dez minutos de beber água")
    m = _morrigan(tmp_path, ["um", "dois", "três"], dono=DonoAprendiz(), voz=voz)
    m.vigia = VigiaFalsa(voz)
    m.dono.impressor = type("I", (), {"disponivel": True})()
    AprenderVoz(m, medir=lambda audio: 2.0, baixar=lambda: True).rodar("")
    assert m.dono.aprendidas
    assert m._pegar_interrupcao() is None  # nada sobrou para o laço principal atender


def test_para_no_meio_cancela(tmp_path):
    m, a = _aprendiz(tmp_path, ["um", "para", "três"])
    a.rodar("")
    assert m.dono.aprendidas == [] and "Tudo bem" in m.voz.falas[-1]


# I4: "você reconhece a minha voz?" vale para qualquer voz (para dizer "não reconheço" e a nota)
def test_quem_esta_falando_com_voz_de_fora(tmp_path):
    m = _morrigan(tmp_path, ["tv você reconhece a minha voz?"])
    assert m._ouvir(6) == "você reconhece a minha voz?"
    assert m._ultimo_julgamento.aceita is False
    assert "Não reconheço" in _executar(m, "você reconhece a minha voz?")


# menor: julgamento travado não deixa todo pedido 5 s mais lento
class DonoTravado(DonoFalso):
    def julgar_em_fundo(self, audio, onde=""):
        self.julgadas.append((audio, onde))
        f = Future()
        f.set_running_or_notify_cancel()  # rodando e nunca termina
        return f


def test_julgamento_travado_nao_empilha(tmp_path, monkeypatch):
    monkeypatch.setattr("morrigan.app.ESPERA_VOZ", 0.05)
    m = _morrigan(tmp_path, ["abre o chrome", "abre o spotify"], dono=DonoTravado())
    assert m._ouvir(6) == "abre o chrome"  # não deu tempo de julgar: atende
    assert m._ouvir(6) == "abre o spotify"
    assert len(m.dono.julgadas) == 1  # o anterior ainda roda: não põe outro na fila


# menor: o aviso de voz recusada não fala no "não me perturbe"
def test_aviso_de_voz_fica_quieto_no_silencio(tmp_path, monkeypatch):
    m = _morrigan(tmp_path)
    agora = [1000.0]
    monkeypatch.setattr("morrigan.app.time.monotonic", lambda: agora[0])
    m.em_silencio = lambda: True
    m._chamado_de_fora("tv Morrigan", "")
    agora[0] += 20
    m._chamado_de_fora("tv Morrigan", "")
    assert m.voz.falas == []
