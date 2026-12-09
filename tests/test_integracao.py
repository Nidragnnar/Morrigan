import pytest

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
    monkeypatch.setattr("morrigan.rotinas.PAUSA", 0.0)
    monkeypatch.setattr(pc, "volume_atual", lambda: 0)  # volume em 30 não está feito: roda os 3
    cfg = Config()
    cfg.rotinas = {"modo foco": ["volume em 30", "volume em 30", "volume em 30"]}
    m = montar_morrigan(cfg, tmp_path)
    chamadas = []
    original = m.executor.persona.falar
    monkeypatch.setattr(m.executor.persona, "falar",
                        lambda ev, registrar=True: chamadas.append(registrar) or original(ev, registrar))
    m.processar("modo foco")
    assert m.avisos.get(timeout=3) == "Rotina modo foco pronta."  # E4: roda em fundo, o resumo vem como aviso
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


# ----- sugestão de lembrança no fim da conversa (E3) -----

GODOT = {"texto": "Estou fazendo um jogo em Godot", "assunto": "projetos"}


def _com_sugestao(tmp_path, respostas, sugestao=GODOT, frase="tô fazendo um jogo em Godot", resposta="Que legal."):
    cerebro = CerebroFalso([(None, resposta)])
    cerebro.sugestoes[frase] = sugestao
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro, respostas_usuario=respostas)
    return m, frase


def test_sugere_no_fim_e_guarda_com_sim(tmp_path):
    m, frase = _com_sugestao(tmp_path, ["", "sim"])  # "" fecha a conversa; "sim" responde
    m._atender(frase)
    assert "Quer que eu guarde que está fazendo um jogo em Godot?" in m.voz.falas
    assert m.executor.memoria.textos() == ["Estou fazendo um jogo em Godot"]
    assert m.executor.memoria.fatos[0]["assunto"] == "projetos"


def test_nao_registra_recusa(tmp_path):
    m, frase = _com_sugestao(tmp_path, ["", "não precisa"])
    m._atender(frase)
    assert m.executor.memoria.textos() == [] and m.executor.memoria.recusado(GODOT["texto"])


def test_silencio_nao_guarda_nem_recusa(tmp_path):
    m, frase = _com_sugestao(tmp_path, ["", ""])
    m._atender(frase)
    assert m.executor.memoria.textos() == [] and not m.executor.memoria.recusado(GODOT["texto"])


def test_pedido_novo_e_executado(tmp_path):
    m, frase = _com_sugestao(tmp_path, ["", "que horas são"])
    m._atender(frase)
    assert m.voz.falas[-1].startswith(("São", "É")) and not m.executor.memoria.recusado(GODOT["texto"])


def test_uma_por_sessao(tmp_path):
    cerebro = CerebroFalso([(None, "Legal."), (None, "Bacana.")])
    cerebro.sugestoes = {"a": GODOT, "b": {"texto": "Eu tenho um gato", "assunto": "voce"}}
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro, respostas_usuario=["", "não", "", "sim"])
    m._atender("a")
    m._atender("b")
    assert sum(f.startswith("Quer que eu guarde") for f in m.voz.falas) == 1


def test_nao_sugere_sensivel(tmp_path):
    m, frase = _com_sugestao(tmp_path, ["", "sim"], sugestao={"texto": "Minha senha é 1234", "assunto": "voce"})
    m._atender(frase)
    assert not any(f.startswith("Quer que eu guarde") for f in m.voz.falas)


def test_nao_sugere_em_modo_jogo(tmp_path):
    m, frase = _com_sugestao(tmp_path, ["", "sim"])
    m.cerebro.so_conversa = True
    m._atender(frase)
    assert not any(f.startswith("Quer que eu guarde") for f in m.voz.falas)


def test_nao_sugere_depois_de_comando(tmp_path):
    cerebro = CerebroFalso([(None, "Que legal.")])
    cerebro.sugestoes["tô fazendo um jogo em Godot"] = GODOT
    m = montar_morrigan(Config(), tmp_path, cerebro=cerebro, respostas_usuario=["que horas são", "sim"])
    m._atender("tô fazendo um jogo em Godot")  # a conversa termina com um comando
    assert not any(f.startswith("Quer que eu guarde") for f in m.voz.falas)


def test_segunda_pessoa():
    from morrigan.app import segunda_pessoa
    assert segunda_pessoa("Eu gosto de café") == "você gosta de café"
    assert segunda_pessoa("Minha mãe se chama Ana") == "sua mãe se chama Ana"
    assert segunda_pessoa("Estou fazendo um jogo") == "está fazendo um jogo"


@pytest.mark.parametrize("resposta", ["pode guardar", "guarda sim", "aham", "quero", "isso mesmo"])
def test_sim_natural_guarda(tmp_path, resposta):
    m, frase = _com_sugestao(tmp_path, ["", resposta])
    m._atender(frase)
    assert m.executor.memoria.textos() == ["Estou fazendo um jogo em Godot"]


def test_comando_que_comeca_com_nao_e_executado(tmp_path):
    m, frase = _com_sugestao(tmp_path, ["", "não guarda nada por hoje"])
    m._atender(frase)
    assert m.executor.memoria.pausada() and not m.executor.memoria.recusado(GODOT["texto"])


@pytest.mark.parametrize("texto, esperado", [
    ("Eu adoro rock", "você adora rock"), ("Eu trabalho com Python", "você trabalha com Python"),
    ("Eu me chamo Ana", "você se chama Ana"), ("Eu me mudei para SP", "você se mudou para SP"),
    ("Eu como pouco à noite", "você come pouco à noite"), ("Meu trabalho é legal", "seu trabalho é legal"),
    ("Gosto de café", "gosta de café"), ("Eu jogo Valorant", "você joga Valorant"),
])
def test_segunda_pessoa_conjuga(texto, esperado):
    from morrigan.app import segunda_pessoa
    assert segunda_pessoa(texto) == esperado


def test_arquivos_temporarios_fora_do_git():
    import subprocess
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    for nome in ("conversa.tmp", "memoria.tmp", "conversa.json", "memoria.json.ruim-20261202"):
        r = subprocess.run(["git", "check-ignore", "-q", nome], cwd=raiz)
        assert r.returncode == 0, nome
