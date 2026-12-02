"""O laço principal de ponta a ponta (frase -> regra ou cérebro -> executor -> fala), com peças falsas."""

from morrigan import pc
from morrigan.comandos import Comando
from morrigan.config import Config

from falsos import CerebroFalso, VozFalsa, montar_morrigan


def test_comando_por_regra_fala_resultado(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    assert m.processar("que horas são") is False
    assert m.voz.falas[-1].startswith(("São", "É"))


def test_conversa_pelo_cerebro_em_fluxo(tmp_path):
    cerebro = CerebroFalso([(None, "Buracos negros são densos. Nem a luz escapa.")])
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro)
    assert m.processar("o que é um buraco negro?") is True
    assert cerebro.frases == ["o que é um buraco negro?"]
    assert m.voz.falas == ["Buracos negros são densos.", "Nem a luz escapa."]
    assert m.ultima_fala == "Buracos negros são densos. Nem a luz escapa."


def test_desligar_pede_confirmacao_no_laco(tmp_path, monkeypatch):
    chamadas = []
    monkeypatch.setattr(pc, "desligar", lambda **k: chamadas.append(k))
    m = montar_morrigan(Config(), tmp_path, respostas_usuario=["não"])
    m.processar("desliga o computador")
    assert m.voz.falas == ["Quer mesmo desligar o computador?", "Tudo bem, cancelei."]
    assert chamadas == []


def test_excecao_na_acao_nao_derruba(tmp_path):
    m = montar_morrigan(Config(), tmp_path)

    def quebra(cmd):
        raise RuntimeError("falhou")
    m.executor.executar = quebra
    m.processar("que horas são")
    assert m.voz.falas[-1] == "Não consegui fazer isso."


def test_atalho_corta_resposta(tmp_path):
    cerebro = CerebroFalso([(None, "Primeira frase longa. Segunda frase. Terceira frase.")])
    m = montar_morrigan(Config(), tmp_path, voz=VozFalsa(interromper_apos=1), cerebro=cerebro)
    m.processar("me conta uma história")
    assert m.voz.falas == ["Primeira frase longa."]


def test_cerebro_escolhe_comando(tmp_path):
    cerebro = CerebroFalso([(Comando("data"), "")])
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro)
    assert m.processar("consulta o calendário pra mim") is False
    assert cerebro.frases == ["consulta o calendário pra mim"]
    assert m.voz.falas[-1].startswith("Hoje é")


def test_modo_jogo_pelo_laco(tmp_path):
    m = montar_morrigan(Config(), tmp_path)
    m.processar("modo jogo")
    assert m.jogo.ativo and m.cerebro.modelo == Config().jogo_modelo_leve
    assert m.voz.falas[-1].startswith("Modo jogo ligado")
    m.processar("sai do modo jogo")
    assert not m.jogo.ativo and m.voz.falas[-1].startswith("Modo jogo desligado")


def test_cerebro_fecha_programa_so_com_confirmacao(tmp_path, monkeypatch):
    fechados = []
    monkeypatch.setattr(pc, "fechar", lambda alvo, apps, apelidos: fechados.append(alvo) or 1)
    cerebro = CerebroFalso([(Comando("fechar", "Chrome"), "")])
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro, respostas_usuario=["não"])
    m.processar("acho que já deu de navegador por hoje")
    assert m.voz.falas == ["Quer mesmo que eu feche Chrome?", "Tudo bem, cancelei."]
    assert fechados == []


def test_cerebro_com_acao_inventada_e_bloqueado(tmp_path):
    cerebro = CerebroFalso([(Comando("formatar_disco", "C:"), "")])
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro)
    m.processar("limpa tudo do meu computador")
    assert m.voz.falas == ["Isso eu não faço por aqui."]


def test_habilidade_que_quebra_nao_derruba(tmp_path, monkeypatch):
    def quebra():
        raise OSError("sem permissão")
    monkeypatch.setattr(pc, "print_tela", quebra)
    m = montar_morrigan(Config(), tmp_path)
    m.processar("tira um print")
    assert m.voz.falas[-1] == "Não consegui fazer isso."


def test_rotina_nao_conta_como_repeticao(tmp_path, monkeypatch):
    monkeypatch.setattr(pc, "volume_definir", lambda v: v)
    monkeypatch.setattr("morrigan.executor.time.sleep", lambda s: None)
    cfg = Config()
    cfg.rotinas = {"modo foco": ["volume em 30", "volume em 30", "volume em 30"]}
    m = montar_morrigan(cfg, tmp_path)
    chamadas = []
    original = m.executor.persona.falar
    monkeypatch.setattr(m.executor.persona, "falar",
                        lambda ev, registrar=True: chamadas.append(registrar) or original(ev, registrar))
    m.processar("modo foco")
    assert chamadas == [False, False, False]
    m.processar("volume em 30")
    assert chamadas[-1] is True


def test_aviso_fica_igual_em_discreta(tmp_path):
    cfg = Config()
    cfg.personalidade = "discreta"
    m = montar_morrigan(cfg, tmp_path)
    m.avisos.put("Lembrete: pagar a conta.")
    m._dar_avisos()
    assert m.voz.falas == ["Lembrete: pagar a conta."]


def test_app_manda_so_lembrancas_relevantes(tmp_path):
    cerebro = CerebroFalso([(None, "Pixel é um ótimo nome.")])
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro)
    for f in ["Meu nome é Nidra", "Eu tenho um gato chamado Pixel"] + [f"Fato qualquer {i}" for i in range(30)]:
        m.executor.memoria.adicionar(f)
    m.processar("você lembra do meu gato?")
    assert "Eu tenho um gato chamado Pixel" in cerebro.fatos[-1] and len(cerebro.fatos[-1]) <= 11
