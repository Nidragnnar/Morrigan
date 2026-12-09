"""E4: achados da revisão independente (cada um falhou antes da correção)."""

import threading

import pytest

from morrigan import pc, rotinas
from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.seguranca import Risco, avaliar
from morrigan import habilidades

from falsos import montar_morrigan
from test_rotinas_ligacoes import _esperar, _executor

CONHECIDAS = set(habilidades.acoes())


@pytest.fixture
def feitos(monkeypatch):
    lista = []
    monkeypatch.setattr(pc, "abrir_app", lambda app: lista.append(("abrir", app.nome)))
    monkeypatch.setattr(pc, "volume_definir", lambda v: lista.append(("volume", v)) or v)
    monkeypatch.setattr(pc, "volume_atual", lambda: 0)
    monkeypatch.setattr(pc, "janelas_do", lambda *a: [])
    monkeypatch.setattr(pc, "desligar", lambda **k: lista.append(("desligar", k)))
    monkeypatch.setattr(rotinas, "PAUSA", 0.0)
    return lista


# 1. Habilidade que dá certo e não fala nada ("") não é falha
def test_passo_que_da_certo_em_silencio_nao_e_falha(feitos, monkeypatch):
    monkeypatch.setattr(pc, "midia_pausar", lambda: feitos.append(("pausar",)))
    cfg = Config()
    cfg.rotinas = {"silêncio": ["pausa a música", "volume em 30"]}
    ex, _ = _executor(cfg)
    assert ex.personalizado("silêncio") == "Rotina silêncio pronta."


def test_pesquisa_sem_termo_numa_rotina_e_falha(feitos):
    ex, _ = _executor(Config())
    assert ex.executar_passo(Comando("pesquisar", "", origem="rotina"))[0] is False


# 2. Passo que é um comando seu ([comandos]) continua funcionando
def test_passo_de_comandos_do_config(feitos, monkeypatch):
    sites = []
    monkeypatch.setattr(pc, "abrir_site", sites.append)
    cfg = Config()
    cfg.comandos = {"abre o email": "https://mail.example.com"}
    cfg.rotinas = {"manhã": ["abre o email", "volume em 30"]}
    ex, _ = _executor(cfg)
    assert ex.personalizado("manhã") == "Rotina manhã pronta."
    assert sites == ["https://mail.example.com"] and feitos == [("volume", 30)]


# 3. Memória não muda dentro de rotina
@pytest.mark.parametrize("cmd", [Comando("memoria_esquecer", "café"), Comando("memoria_pausar", valor=1)])
def test_memoria_bloqueada_em_rotina(cmd):
    from dataclasses import replace
    assert avaliar(replace(cmd, origem="rotina"), CONHECIDAS) is Risco.BLOQUEADO
    assert avaliar(replace(cmd, origem="regra"), CONHECIDAS) is Risco.LIVRE


# 4. "Roda a rotina de trabalho" não vira "abrir programa"
def test_roda_a_rotina_com_nome_aproximado_pergunta(feitos):
    cfg = Config()
    cfg.rotinas = {"prepara meu ambiente de trabalho": ["volume em 30"]}
    ex, perguntas = _executor(cfg, ["sim"])
    assert ex.personalizado("roda a rotina de trabalho") == "Rotina prepara meu ambiente de trabalho pronta."
    assert perguntas == ["Quer que eu rode a rotina prepara meu ambiente de trabalho?"]
    ex, perguntas = _executor(cfg)
    assert ex.personalizado("executa a rotina de limpar o disco") == "Não conheço essa rotina."
    assert perguntas == [] and ex.personalizado("o que é uma rotina") is None


# 5. "Para" dito por cima da fala dela cancela a rotina
def test_para_por_cima_da_fala_cancela_a_rotina(tmp_path, feitos):
    class Vigia:
        disparou = True

        def pegar(self):
            return b"audio"
    m = montar_morrigan(Config(), tmp_path, vigia=Vigia())
    m.ouvido.transcrever = lambda audio: "para"
    cancelada = []
    m.rotina = type("R", (), {"cancelar": lambda self: cancelada.append(1), "plano": rotinas.Plano("x", [])})()
    assert m._pegar_interrupcao() == ""
    assert cancelada == [1]


# 6. "Ok"/"beleza" e "pausa a música" não cancelam a rotina; "para" e "chega" cancelam
def _rotina_lenta(tmp_path, feitos, monkeypatch):
    liberar = threading.Event()
    monkeypatch.setattr(pc, "volume_definir", lambda v: feitos.append(("volume", v)) or liberar.wait(3) or v)
    cfg = Config()
    cfg.rotinas = {"modo foco": ["volume em 10", "volume em 20"]}
    m = montar_morrigan(cfg, tmp_path)
    m.processar("modo foco")
    assert _esperar(lambda: feitos == [("volume", 10)])
    return m, liberar


@pytest.mark.parametrize("frase", ["ok", "beleza", "obrigada", "pausa a música"])
def test_ok_nao_cancela_a_rotina(tmp_path, feitos, monkeypatch, frase):
    m, liberar = _rotina_lenta(tmp_path, feitos, monkeypatch)
    m.processar(frase)
    assert not m.rotina.cancelada
    liberar.set()
    assert m.avisos.get(timeout=3) == "Rotina modo foco pronta."


@pytest.mark.parametrize("frase", ["para", "Pare.", "chega", "pode parar", "cancela a rotina", "para a rotina"])
def test_para_cancela_a_rotina(tmp_path, feitos, monkeypatch, frase):
    m, liberar = _rotina_lenta(tmp_path, feitos, monkeypatch)
    m.processar(frase)
    liberar.set()
    assert m.avisos.get(timeout=3) == "Parei a rotina modo foco: fiz 1 de 2."


# 7. No meio da rotina dá para cancelar o desligamento; desligar aparece no resumo
def test_cancelar_desligamento_no_meio_da_rotina(tmp_path, feitos, monkeypatch):
    canceladas = []
    monkeypatch.setattr(pc, "cancelar_desligar", lambda: canceladas.append(1) or True)
    m, liberar = _rotina_lenta(tmp_path, feitos, monkeypatch)
    m.processar("cancela o desligamento")
    assert canceladas == [1] and not m.rotina.cancelada
    liberar.set()


def test_desligar_aparece_no_resumo():
    assert {"desligar", "reiniciar", "calcular", "converter", "traduzir", "resumir", "ler_selecao"} <= rotinas.INFORMA


# 9. "Para a rotina" quando cancela não diz "nenhuma rotina"
def test_parar_rotina_diz_que_parou(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    m.rotina = type("R", (), {"cancelar": lambda self: None, "plano": rotinas.Plano("x", [])})()
    assert m.parar_rotina() == "Vou parar a rotina x."


# 10. Duas rotinas ao mesmo tempo (painel e voz): só uma roda; o painel avisa
def test_iniciar_rotina_tem_trava(tmp_path, feitos, monkeypatch):
    liberar = threading.Event()
    monkeypatch.setattr(pc, "volume_definir", lambda v: liberar.wait(3) or v)
    cfg = Config()
    cfg.rotinas = {"manhã": ["volume em 10"], "noite": ["volume em 20"]}
    m = montar_morrigan(cfg, tmp_path)
    planos = [rotinas.planejar(n, cfg.rotinas) for n in ("manhã", "noite")]
    saidas = []
    fios = [threading.Thread(target=lambda p=p: saidas.append(m.iniciar_rotina(m.executor.nova_execucao(p))))
            for p in planos for _ in range(5)]
    for f in fios:
        f.start()
    for f in fios:
        f.join()
    assert saidas.count("") == 1
    from morrigan.painel_atendente import Atendente
    r = Atendente(m).atender({"pedido": "rotina_rodar", "id": 1, "nome": "noite"})
    assert not r["ok"] and r["erro"].startswith("Já estou rodando a rotina")
    liberar.set()


# 11. Volume no valor mas mudo: não pula (o volume_definir tira o mudo)
def test_volume_mudo_nao_e_feito(monkeypatch):
    monkeypatch.setattr(pc, "volume_atual", lambda: 30)
    monkeypatch.setattr(pc, "esta_mudo", lambda: True)
    assert rotinas.ja_feito(Comando("volume_definir", valor=30), [], {}) is False
    monkeypatch.setattr(pc, "esta_mudo", lambda: False)
    assert rotinas.ja_feito(Comando("volume_definir", valor=30), [], {}) is True


# 14. Falha sem nome diz qual passo
def test_falha_sem_nome_diz_o_passo(feitos):
    cfg = Config()
    cfg.habilidades_desligadas = ["midia"]
    cfg.rotinas = {"festa": ["volume em 30"]}
    ex, _ = _executor(cfg)
    assert ex.personalizado("festa") == "Fiz 0 de 1. \"volume em 30\": essa habilidade está desligada no painel."
