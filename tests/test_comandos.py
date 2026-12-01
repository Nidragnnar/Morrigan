from datetime import datetime

import pytest

from morrigan import app as app_mod
from morrigan.comandos import Comando, interpretar, remover_ativacao
from morrigan.config import Config
from morrigan.pc import App, achar_app

PALAVRAS = Config().palavras_ativacao + ["morrigã", "morigan"]


@pytest.mark.parametrize("frase, esperado", [
    ("Abre o Chrome", Comando("abrir", "Chrome")),
    ("abrir o bloco de notas", Comando("abrir", "bloco de notas")),
    ("inicia o Steam pra mim", Comando("abrir", "Steam")),
    ("Pode abrir o Discord, por favor?", Comando("abrir", "Discord")),
    ("abre a pasta de downloads", Comando("pasta", "Downloads")),
    ("abre documentos", Comando("pasta", "Documents")),
    ("fecha o Chrome", Comando("fechar", "Chrome")),
    ("fechar a calculadora", Comando("fechar", "calculadora")),
    ("aumenta o volume", Comando("volume_subir", valor=10)),
    ("aumenta o volume em 20", Comando("volume_subir", valor=20)),
    ("abaixa o volume", Comando("volume_descer", valor=10)),
    ("diminui o volume em cinco", Comando("volume_descer", valor=5)),
    ("volume em 30%", Comando("volume_definir", valor=30)),
    ("coloca o volume em cinquenta", Comando("volume_definir", valor=50)),
    ("tira o som", Comando("mudo")),
    ("mutar", Comando("mudo")),
    ("volta o som", Comando("som")),
    ("pausa a música", Comando("midia_pausar")),
    ("continua", Comando("midia_pausar")),
    ("próxima música", Comando("midia_proxima")),
    ("pula essa", Comando("midia_proxima")),
    ("música anterior", Comando("midia_anterior")),
    ("Que horas são?", Comando("hora")),
    ("que dia é hoje", Comando("data")),
    ("pesquisa receita de bolo de cenoura", Comando("pesquisar", "receita de bolo de cenoura")),
    ("procura no google preço da RX 7600", Comando("pesquisar", "preço da RX 7600")),
    ("toca lofi no YouTube", Comando("youtube", "lofi")),
    ("pesquisa trailer do Hollow Knight no youtube", Comando("youtube", "trailer do Hollow Knight")),
    ("Presquisa no YouTube.", Comando("youtube", "")),
    ("pesquisa no youtube por receita de pão", Comando("youtube", "receita de pão")),
    ("pesquisar", Comando("pesquisar")),
    ("abre o YouTube", Comando("abrir", "YouTube")),
    ("timer de 5 minutos", Comando("timer", "", 300)),
    ("time de 5 minutos.", Comando("timer", "", 300)),
    ("põe um cronômetro de 30 segundos", Comando("timer", "", 30)),
    ("marca uma hora e meia", Comando("timer", "", 5400)),
    ("me lembra daqui a 10 minutos de tirar o bolo do forno", Comando("lembrete", "tirar o bolo do forno", 600)),
    ("Me avisa em meia hora pra ligar pro João.", Comando("lembrete", "ligar pro João.", 1800)),
    ("me lembra em 2 horas que a reunião começa", Comando("lembrete", "a reunião começa", 7200)),
    ("quanto falta?", Comando("timer_restante")),
    ("cancela o timer", Comando("timer_cancelar", "timers")),
    ("cancela todos os lembretes", Comando("timer_cancelar", "todos")),
    ("cancela o lembrete de pagar a conta", Comando("timer_cancelar", "pagar a conta")),
    ("cancela o lembrete", Comando("timer_cancelar", "proximo")),
    ("quais são meus lembretes?", Comando("lembretes_listar")),
    ("o que eu tenho agendado", Comando("lembretes_listar")),
    ("digita: Olá, tudo bem? Já chego aí.", Comando("digitar", "Olá, tudo bem? Já chego aí.")),
    ("escreve Bom dia, pessoal!", Comando("digitar", "Bom dia, pessoal!")),
    ("tira um print", Comando("print")),
    ("bate uma foto da tela", Comando("print")),
    ("como está o tempo?", Comando("clima", "hoje")),
    ("vai chover amanhã?", Comando("clima", "amanha")),
    ("qual a previsão do tempo", Comando("clima", "hoje")),
    ("bloqueia o computador", Comando("bloquear")),
    ("desliga o PC", Comando("desligar")),
    ("reinicia o computador", Comando("reiniciar")),
    ("cancelar desligamento", Comando("cancelar_desligar")),
    ("minimiza tudo", Comando("area_de_trabalho")),
    ("tchau Morrigan", Comando("encerrar")),
])
def test_interpretar(frase, esperado):
    assert interpretar(frase) == esperado


A = "agendar"


@pytest.mark.parametrize("frase, esperado", [
    ("me lembra amanhã às 9 de pagar a conta", Comando(A, "pagar a conta", hora="9:00", dia="amanha")),
    ("Me lembra às 15h30 de ligar pro João", Comando(A, "ligar pro João", hora="15:30")),
    ("me lembra hoje às 10 da noite de tirar o lixo", Comando(A, "tirar o lixo", hora="22:00", dia="hoje", periodo="noite")),
    ("me lembra de comprar pão na sexta às 18 horas", Comando(A, "comprar pão", hora="18:00", dia="sexta")),
    ("todo dia às 22h me lembra de tomar o remédio", Comando(A, "tomar o remédio", hora="22:00", repetir="diario")),
    ("me lembra todo dia às 8 e meia de alongar", Comando(A, "alongar", hora="8:30", repetir="diario")),
    ("toda segunda às 8 me lembra da reunião", Comando(A, "reunião", hora="8:00", dia="segunda", repetir="semanal")),
    ("me acorda amanhã às 7", Comando(A, "", hora="7:00", dia="amanha")),
    ("coloca um alarme para as 6 e 15 da manhã", Comando(A, "", hora="6:15", periodo="manha")),
    ("me lembra ao meio-dia de almoçar", Comando(A, "almoçar", hora="12:00", periodo="fixo")),
    ("me lembra às 3 da tarde de buscar o carro", Comando(A, "buscar o carro", hora="15:00", periodo="tarde")),
    ("me lembra às 15 30 de ligar", Comando(A, "ligar", hora="15:30")),
])
def test_agendar(frase, esperado):
    assert interpretar(frase) == esperado


def _relogio(ano=2026, mes=11, dia=29, h=14, m=0):  # 29/11/2026 é domingo
    return lambda: datetime(ano, mes, dia, h, m)


@pytest.mark.parametrize("hora, dia, periodo, agora_h, esperado", [
    ("9:00", "amanha", "", 14, datetime(2026, 11, 30, 9, 0)),
    ("15:30", "", "", 14, datetime(2026, 11, 29, 15, 30)),
    ("5:00", "", "", 14, datetime(2026, 11, 29, 17, 0)),      # "às 5" depois do meio-dia = 17h
    ("5:00", "", "manha", 14, datetime(2026, 11, 30, 5, 0)),   # "5 da manhã" = amanhã
    ("9:00", "", "", 22, datetime(2026, 11, 30, 9, 0)),        # já passou das 21h: amanhã
    ("18:00", "sexta", "", 14, datetime(2026, 12, 4, 18, 0)),
    ("8:00", "domingo", "", 14, datetime(2026, 12, 6, 8, 0)),  # domingo já passou hoje: próximo
    ("8:00", "depois", "", 14, datetime(2026, 12, 1, 8, 0)),
])
def test_calcular_quando(hora, dia, periodo, agora_h, esperado):
    from morrigan.agenda import calcular_quando
    assert calcular_quando(hora, dia, datetime(2026, 11, 29, agora_h, 0), periodo) == esperado


def test_agenda_sobrevive_e_avisa_atrasado(tmp_path):
    from morrigan.agenda import Agenda
    arq = tmp_path / "lembretes.json"
    agora = [datetime(2026, 11, 29, 14, 0)]
    avisos = []
    a = Agenda(arq, avisos.append, lambda: agora[0])
    a.adicionar(datetime(2026, 11, 29, 15, 0), "pagar a conta")
    a.adicionar(datetime(2026, 11, 29, 22, 0), "tomar o remédio", repetir="diario")
    a.parar()
    # "Reabre" no dia seguinte às 9h: o de 15h venceu com o PC desligado.
    agora[0] = datetime(2026, 11, 30, 9, 0)
    b = Agenda(arq, avisos.append, lambda: agora[0])
    b.verificar()
    b.parar()
    assert avisos == ["Lembrete: pagar a conta. Era para ontem às 15 horas, mas eu estava fechada."]
    # O diário não avisa atrasado e foi remarcado para hoje às 22h.
    itens = b.listar()
    assert [(i.texto, i.dt) for i in itens] == [("tomar o remédio", datetime(2026, 11, 30, 22, 0))]


def test_lembrete_diario_repete(tmp_path):
    from morrigan.agenda import Agenda
    agora = [datetime(2026, 11, 29, 21, 59)]
    avisos = []
    a = Agenda(None, avisos.append, lambda: agora[0])
    a.parar()
    a.adicionar(datetime(2026, 11, 29, 22, 0), "tomar o remédio", repetir="diario")
    agora[0] = datetime(2026, 11, 29, 22, 0, 1)
    a.verificar()
    assert avisos == ["Lembrete: tomar o remédio."]
    assert a.listar()[0].dt == datetime(2026, 11, 30, 22, 0)


def test_executor_agendar_e_listar(tmp_path):
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "", arquivo_agenda=tmp_path / "l.json",
                          relogio=_relogio())
    ex.agenda.parar()
    assert ex.executar(interpretar("me lembra amanhã às 9 de pagar a conta")) == "Certo, te lembro amanhã às 9 horas."
    assert ex.executar(interpretar("todo dia às 22h me lembra de tomar o remédio")) == \
        "Certo, te lembro todo dia às 22 horas."
    assert ex.executar(interpretar("toda segunda às 8 me lembra da reunião")) == \
        "Certo, te lembro toda segunda-feira às 8 horas."
    assert ex.executar(interpretar("me acorda amanhã às 7")) == "Certo, alarme para amanhã às 7 horas."
    lista = ex.executar(Comando("lembretes_listar"))
    assert lista.startswith("Você tem 4: tomar o remédio, todo dia às 22 horas; alarme, amanhã às 7 horas;")
    assert ex.executar(interpretar("cancela o lembrete de pagar a conta")) == \
        "Cancelei: pagar a conta, amanhã às 9 horas."
    # Persistiu no arquivo: uma "nova Morrigan" enxerga os 3 que sobraram.
    ex2 = app_mod.Executor(Config(), [], perguntar=lambda p: "", arquivo_agenda=tmp_path / "l.json",
                           relogio=_relogio())
    ex2.agenda.parar()
    assert len(ex2.agenda.listar()) == 3


@pytest.mark.parametrize("frase, esperado", [
    ("que música é essa?", Comando("tocando")),
    ("o que está tocando?", Comando("tocando")),
    ("qual o nome dessa música", Comando("tocando")),
    ("quem canta essa?", Comando("tocando")),
    ("toca Linkin Park no Spotify", Comando("spotify", "Linkin Park")),
    ("coloca música para estudar no Spotify", Comando("spotify", "música para estudar")),
    ("pausa a música", Comando("midia_pausar")),
    ("toca lofi no YouTube", Comando("youtube", "lofi")),
])
def test_musica_frases(frase, esperado):
    assert interpretar(frase) == esperado


def test_frase_tocando():
    from morrigan.musica import Tocando, frase_tocando
    assert frase_tocando(None) == "Não tem nada tocando agora."
    assert frase_tocando(Tocando("Numb", "Linkin Park", "Spotify", True)) == \
        "Está tocando Numb, de Linkin Park no Spotify."
    assert frase_tocando(Tocando("Numb", "", "", False)) == "Está pausado: Numb."


@pytest.mark.parametrize("frase, esperado", [
    ("Bom dia, Morrigan!", Comando("resumo")),
    ("boa noite", Comando("resumo")),
    ("o que eu tenho pra hoje?", Comando("resumo")),
    ("resumo do dia", Comando("resumo")),
    ("como vai ser meu dia", Comando("resumo")),
    ("bom dia, abre o Chrome", Comando("abrir", "Chrome")),  # saudação + pedido: cumpre o pedido
])
def test_resumo_frases(frase, esperado):
    assert interpretar(frase) == esperado


def test_resumo_do_dia(tmp_path):
    from datetime import datetime as dt
    relogio = lambda: dt(2026, 11, 30, 8, 5)  # noqa: E731  segunda-feira
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "", arquivo_agenda=tmp_path / "l.json",
                          arquivo_memoria=tmp_path / "m.json", relogio=relogio)
    ex.agenda.parar()
    ex.memoria.adicionar("Meu nome é Nidra")
    ex.agenda.adicionar(dt(2026, 11, 30, 22, 0), "tomar o remédio", "diario")
    ex.agenda.adicionar(dt(2026, 11, 30, 9, 30), "reunião")
    ex.agenda.adicionar(dt(2026, 12, 1, 9, 0), "amanhã não entra")
    assert ex.executar(Comando("resumo")) == (
        "Bom dia, Nidra. São 8 horas e 5 minutos. Hoje é segunda-feira, 30 de novembro. "
        "Hoje ainda tem 2 lembretes: reunião às 9 horas e 30; tomar o remédio às 22 horas.")


@pytest.mark.parametrize("frase, esperado", [
    ("muda para o Chrome", Comando("focar", "Chrome")),
    ("vai pro Discord", Comando("focar", "Discord")),
    ("volta para o VS Code", Comando("focar", "VS Code")),
    ("maximiza", Comando("janela", "maximizar")),
    ("maximiza essa janela", Comando("janela", "maximizar")),
    ("minimiza essa janela", Comando("janela", "minimizar")),
    ("fecha essa janela", Comando("janela", "fechar")),
    ("fecha isso", Comando("janela", "fechar")),
    ("troca de janela", Comando("alternar_janela")),
    ("minimiza tudo", Comando("area_de_trabalho")),
    ("fecha o Chrome", Comando("fechar", "Chrome")),
    ("volta o som", Comando("som")),
])
def test_janelas_frases(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, resposta", [
    ("quanto é 17 vezes 23?", "Dá 391."),
    ("Quanto é 17 x 23?", "Dá 391."),
    ("quanto é 15% de 230", "Dá 34,5."),
    ("quanto é quinze por cento de duzentos e trinta", None),  # números grandes por extenso: cérebro
    ("calcula 1.250,50 mais 349,50", "Dá 1600."),
    ("quanto dá 100 dividido por 3", "Dá 33,333."),
    ("quanto é raiz de 144", "Dá 12."),
    ("quanto é 2 elevado a 10", "Dá 1024."),
    ("quanto é 7 ao quadrado", "Dá 49."),
    ("quanto é 10 menos 25", "Dá -15."),
    ("quanto é 5 dividido por 0", "Não dá para dividir por zero."),
    ("quanto é dois mais dois", "Dá 4."),
])
def test_calculadora(frase, resposta):
    c = interpretar(frase)
    if resposta is None:
        assert c is None or c.acao != "calcular"
        return
    assert c.acao == "calcular", c
    assert app_mod.Executor(Config(), [], perguntar=lambda p: "").executar(c) == resposta


@pytest.mark.parametrize("frase, resposta", [
    ("conta 17 vezes 20 e 3", "Dá 391."),          # "quanto é ... vinte e três" mal ouvido
    ("quanto é 100 e 5 mais 20 e 1", "Dá 126."),
    ("quanto é 2 e 3", None),                       # "2 e 3" não é número composto
])
def test_calculadora_mal_ouvida(frase, resposta):
    c = interpretar(frase)
    if resposta is None:
        assert c is None or c.acao != "calcular" or "2" in c.alvo
        return
    assert c and c.acao == "calcular", c
    assert app_mod.Executor(Config(), [], perguntar=lambda p: "").executar(c) == resposta


def test_reconhecimento_tortinho():
    from morrigan.config import Config as Cfg
    assert remover_ativacao("E Morrigan, bom dia!", Cfg().palavras_ativacao) == (True, "bom dia!")
    assert remover_ativacao("Em Morrigan, bom dia.", Cfg().palavras_ativacao) == (True, "bom dia.")
    assert interpretar("lembrei que eu prefiro café") == Comando("memorizar", "eu prefiro café")
    assert interpretar("toca lofi YouTube") == Comando("youtube", "lofi")


@pytest.mark.parametrize("frase", ["quanto é 9 elevado a 999999", "quanto é __import__"])
def test_calculadora_segura(frase):
    c = interpretar(frase)
    if c and c.acao == "calcular":
        assert app_mod.Executor(Config(), [], perguntar=lambda p: "").executar(c) == "Não consegui fazer essa conta."


@pytest.mark.parametrize("frase", ["quanto custa um PS5", "quanto tempo falta", "quanto é o dólar hoje"])
def test_nao_e_conta(frase):
    c = interpretar(frase)
    assert c is None or c.acao != "calcular"


@pytest.mark.parametrize("frase, esperado", [
    ("quanto está o dólar?", Comando("cotacao", "USD")),
    ("qual a cotação do euro", Comando("cotacao", "EUR")),
    ("preço do bitcoin", Comando("cotacao", "BTC")),
    ("cotação", Comando("cotacao")),
    ("quais as notícias de hoje?", Comando("noticias")),
    ("me fala as manchetes", Comando("noticias")),
    ("pesquisa notícias do Corinthians", Comando("pesquisar", "notícias do Corinthians")),
])
def test_info_frases(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("valor, texto", [
    (5.5582, "5 reais e 56 centavos"), (1.0, "1 real"), (6.999, "7 reais"),
    (331696, "331 mil e 696 reais"), (2000, "2 mil reais"),
])
def test_reais_falado(valor, texto):
    from morrigan.info import reais_falado
    assert reais_falado(valor) == texto


@pytest.mark.parametrize("frase, esperado", [
    ("repete", Comando("repetir")),
    ("pode repetir?", Comando("repetir")),
    ("o que você disse?", Comando("repetir")),
    ("fala mais devagar", Comando("voz_ajuste", "devagar")),
    ("fale mais rápido", Comando("voz_ajuste", "rapido")),
    ("fala mais baixo", Comando("voz_ajuste", "baixo")),
    ("fala mais alto, por favor", Comando("voz_ajuste", "alto")),
    ("deixa sua voz mais baixinho", Comando("voz_ajuste", "baixo")),
    ("aumenta o volume", Comando("volume_subir", valor=10)),  # volume do PC continua igual
    ("mais alto", Comando("volume_subir", valor=10)),
    ("faz um diagnóstico", Comando("diagnostico")),
    ("reinicia", Comando("reiniciar_morrigan")),
    ("reinicia a Morrigan", Comando("reiniciar_morrigan")),
    ("reinicia o computador", Comando("reiniciar")),
])
def test_sobre_a_morrigan(frase, esperado):
    assert interpretar(frase) == esperado


def test_salvar_valor_preserva_comentarios(tmp_path):
    from morrigan.config import carregar, salvar_valor
    arq = tmp_path / "config.toml"
    arq.write_text('[voz]\n# comentário importante\nmotor = "piper"\n\n[cerebro]\nmodelo = "qwen3:8b"\n',
                   encoding="utf-8")
    salvar_valor("voz", "velocidade", 1.15, arq)   # cria
    salvar_valor("voz", "velocidade", 0.85, arq)   # troca
    salvar_valor("voz", "volume", 1.25, arq)
    texto = arq.read_text(encoding="utf-8")
    assert "# comentário importante" in texto and texto.count("velocidade =") == 1
    c = carregar(arq)
    assert (c.voz_velocidade, c.voz_volume, c.motor_voz, c.ollama_modelo) == (0.85, 1.25, "piper", "qwen3:8b")


def test_ajustar_voz_tem_limites(tmp_path, monkeypatch):
    from morrigan import config as config_mod
    from morrigan.voz import Voz
    arq = tmp_path / "config.toml"
    arq.write_text("[voz]\n", encoding="utf-8")
    monkeypatch.setattr(config_mod, "RAIZ", tmp_path)
    v = Voz.__new__(Voz)  # sem carregar modelo de voz
    v.cfg, v._sapi = Config(), None
    for _ in range(10):
        v.ajustar("rapido")
        v.ajustar("baixo")
    assert (v.cfg.voz_velocidade, v.cfg.voz_volume) == (1.6, 0.25)
    assert config_mod.carregar(arq).voz_velocidade == 1.6


@pytest.mark.parametrize("frase, esperado", [
    ("aperta enter", Comando("tecla", "enter")),
    ("Aperte a tecla Esc.", Comando("tecla", "esc")),
    ("copia", Comando("tecla", "ctrl+c")),
    ("cola", Comando("tecla", "ctrl+v")),
    ("desfaz", Comando("tecla", "ctrl+z")),
    ("salva", Comando("tecla", "ctrl+s")),
    ("seleciona tudo", Comando("tecla", "ctrl+a")),
    ("nova aba", Comando("tecla", "ctrl+t")),
    ("fecha essa aba", Comando("tecla", "ctrl+w")),
    ("atualiza a página", Comando("tecla", "f5")),
    # Não confundir com outros comandos:
    ("fecha essa janela", Comando("janela", "fechar")),
    ("volta o som", Comando("som")),
    ("guarda que eu gosto de pizza", Comando("memorizar", "eu gosto de pizza")),
])
def test_teclas_faladas(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("timer do arroz de 10 minutos", Comando("timer", "do arroz", 600)),
    ("timer de 15 minutos pro bolo", Comando("timer", "pro bolo", 900)),
    ("põe um timer da lasanha de 40 minutos", Comando("timer", "da lasanha", 2400)),
    ("soneca", Comando("soneca", valor=300)),
    ("mais 10 minutos", Comando("soneca", valor=600)),
    ("adia o alarme por 5 minutos", Comando("soneca", valor=300)),
    ("me lembra de novo em 15 minutos", Comando("soneca", valor=900)),
    ("mais alto", Comando("volume_subir", valor=10)),
    ("quantos dias faltam para o Natal?", Comando("datas", "dias", hora="12-25")),
    ("quantos dias faltam pro dia 15 de março", Comando("datas", "dias", hora="03-15")),
    ("que dia da semana cai 25 de dezembro", Comando("datas", "semana", hora="12-25")),
    ("não me perturbe", Comando("nao_perturbe", valor=3600)),
    ("não me perturbe por 2 horas", Comando("nao_perturbe", valor=7200)),
    ("fica quieta por 30 minutos", Comando("nao_perturbe", valor=1800)),
    ("pode voltar", Comando("nao_perturbe", valor=0)),
])
def test_rodada_soneca_datas(frase, esperado):
    assert interpretar(frase) == esperado


def test_timer_com_nome_e_soneca(tmp_path):
    from datetime import datetime as dt, timedelta as td
    agora = [dt(2026, 11, 30, 12, 0)]
    avisos = []
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "", avisar=avisos.append,
                          arquivo_agenda=tmp_path / "l.json", relogio=lambda: agora[0])
    ex.agenda.parar()
    assert ex.executar(interpretar("timer do arroz de 10 minutos")) == "Timer do arroz de 10 minutos começando agora."
    assert ex.executar(Comando("lembretes_listar")) == "Você tem 1: timer do arroz, hoje às 12 horas e 10."
    assert ex.executar(Comando("soneca", valor=300)) == "Não teve nenhum aviso agora há pouco para adiar."
    agora[0] += td(minutes=10, seconds=1)
    ex.agenda.verificar()
    assert avisos == ["O timer do arroz terminou."]
    assert ex.executar(Comando("soneca", valor=300)) == "Certo, te aviso de novo em 5 minutos."
    agora[0] += td(minutes=5, seconds=1)
    ex.agenda.verificar()
    assert avisos[-1] == "O timer do arroz terminou."


@pytest.mark.parametrize("hoje, frase, resposta", [
    ((2026, 11, 29), "quantos dias faltam para o Natal?", "Faltam 26 dias para 25 de dezembro, sexta-feira."),
    ((2026, 12, 24), "quantos dias faltam para o Natal", "Falta 1 dia para 25 de dezembro, sexta-feira."),
    ((2026, 12, 25), "quantos dias faltam pro natal", "É hoje! 25 de dezembro."),
    ((2026, 12, 26), "quantos dias faltam para o Natal", "Faltam 364 dias para 25 de dezembro de 2027, sábado."),
    ((2026, 11, 29), "que dia da semana cai 25 de dezembro", "25 de dezembro cai numa sexta-feira."),
    ((2026, 11, 29), "que dia da semana cai 5 de dezembro", "5 de dezembro cai num sábado."),
    ((2026, 11, 29), "quantos dias faltam pro dia 31 de fevereiro", "Essa data não existe."),
])
def test_datas(hoje, frase, resposta):
    from datetime import datetime as dt
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "", relogio=lambda: dt(*hoje, 10, 0))
    ex.agenda.parar()
    assert ex.executar(interpretar(frase)) == resposta


def test_config_local_por_cima(tmp_path):
    from morrigan.config import carregar
    (tmp_path / "config.toml").write_text(
        '[clima]\ncidade = ""\n[voz]\nmotor = "piper"\n[apelidos]\n"chrome" = "Google Chrome"\n', encoding="utf-8")
    (tmp_path / "config.local.toml").write_text(
        '[clima]\ncidade = "Rondon"\n[apelidos]\n"jogo" = "Steam"\n'
        '[rotinas]\n"modo trabalho" = ["abre o Chrome", "volume em 30"]\n', encoding="utf-8")
    c = carregar(tmp_path / "config.toml")
    assert c.cidade == "Rondon" and c.motor_voz == "piper"
    assert c.apelidos == {"chrome": "Google Chrome", "jogo": "Steam"}  # apelidos somam
    assert c.rotinas == {"modo trabalho": ["abre o Chrome", "volume em 30"]}


def test_rotina_e_comando_personalizado(tmp_path, monkeypatch):
    feitos = []
    monkeypatch.setattr(app_mod.pc, "abrir_app", lambda app: feitos.append(("abrir", app.nome)))
    monkeypatch.setattr(app_mod.pc, "volume_definir", lambda v: feitos.append(("volume", v)) or v)
    monkeypatch.setattr(app_mod.pc, "abrir_site", lambda u: feitos.append(("site", u)))
    monkeypatch.setattr(app_mod.time, "sleep", lambda s: None)
    cfg = Config()
    cfg.rotinas = {"modo trabalho": ["abre o Chrome", "volume em 30", "faz um bolo", "desliga o PC"]}
    cfg.comandos = {"abre o email": "https://mail.google.com", "abre minha pasta": str(tmp_path / "nao-existe")}
    ex = app_mod.Executor(cfg, APPS, perguntar=lambda p: "sim")
    ex.agenda.parar()
    assert ex.personalizado("Ativa o modo trabalho.") == \
        "Rotina modo trabalho feita, mas não entendi: faz um bolo; desliga o PC."
    assert feitos == [("abrir", "Google Chrome"), ("volume", 30)]  # desligar nunca roda em rotina
    assert ex.personalizado("abre o email") == "Abrindo." and feitos[-1] == ("site", "https://mail.google.com")
    assert ex.personalizado("abre minha pasta").startswith("Não achei")
    assert ex.personalizado("abre o Chrome") is None  # não é personalizado: segue o fluxo normal


@pytest.mark.parametrize("frase, esperado", [
    ("lê isso", Comando("ler_selecao")),
    ("leia pra mim", Comando("ler_selecao")),
    ("lê o texto selecionado", Comando("ler_selecao")),
    ("traduz isso", Comando("traduzir", "")),
    ("traduz isso para o inglês", Comando("traduzir", "inglês")),
    ("traduza pro espanhol", Comando("traduzir", "espanhol")),
    ("resume isso", Comando("resumir")),
    ("faz um resumo disso", Comando("resumir")),
    ("converte 10 milhas em quilômetros", Comando("converter", "10.0|milhas|quilometros")),
    ("quantos centímetros tem 5 polegadas", Comando("converter", "5.0|polegadas|centimetros")),
    ("quanto é 100 dólares em reais", Comando("converter", "100.0|dolares|reais")),
    ("30 graus celsius em fahrenheit", Comando("converter", "30.0|graus celsius|fahrenheit")),
    ("converte 2,5 quilos em libras", Comando("converter", "2.5|quilos|libras")),
    ("converte 1.500 metros em quilômetros", Comando("converter", "1500.0|metros|quilometros")),
    ("quanto está o dólar?", Comando("cotacao", "USD")),  # cotação continua igual
    ("começa um pomodoro", Comando("pomodoro", valor=1500)),
    ("pomodoro de 50 minutos", Comando("pomodoro", valor=3000)),
    ("cancela o pomodoro", Comando("timer_cancelar", "pomodoro")),
])
def test_rodada_selecao_conversao_pomodoro(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("valor, de, para, frase", [
    (10, "milhas", "quilometros", "10 milhas dão 16,09 quilômetros."),
    (1, "milha", "metros", "1 milha dá 1609 metros."),
    (5, "polegadas", "centimetros", "5 polegadas dão 12,7 centímetros."),
    (30, "graus celsius", "fahrenheit", "30 graus Celsius dão 86 graus Fahrenheit."),
    (100, "fahrenheit", "celsius", "100 graus Fahrenheit dão 37,78 graus Celsius."),
    (2.5, "quilos", "libras", "2,5 quilos dão 5,51 libras."),
    (3, "metros", "quilos", "Essas unidades não combinam."),
])
def test_converter_unidades(valor, de, para, frase):
    from morrigan.conversao import converter
    assert converter(valor, de, para) == frase


def test_converter_moedas():
    from morrigan.conversao import converter
    precos = {"USD": 5.0, "EUR": 6.0}
    assert converter(100, "dolares", "reais", precos.__getitem__) == "100 dólares dão 500 reais, pela cotação de agora."
    assert converter(60, "reais", "euros", precos.__getitem__) == "60 reais dão 10 euros, pela cotação de agora."
    assert converter(12, "euros", "dolares", precos.__getitem__) == "12 euros dão 14,4 dólares, pela cotação de agora."


def test_selecao_ler_traduzir_resumir(monkeypatch):
    area = []
    monkeypatch.setattr(app_mod.pc, "texto_selecionado", lambda: "Hello world.")
    monkeypatch.setattr(app_mod.pc, "escrever_area", area.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    ex.agenda.parar()
    assert ex.executar(Comando("ler_selecao")) == "Hello world."
    assert ex.executar(Comando("traduzir", "")) == "Preciso do Ollama aberto para isso."
    ex.llm = lambda instrucao, texto: "Olá, mundo." if "Traduza" in instrucao else "Um resumo."
    assert ex.executar(Comando("traduzir", "")).startswith("Olá, mundo. . A tradução ficou")
    assert area == ["Olá, mundo."]
    assert ex.executar(Comando("resumir")) == "Um resumo."
    monkeypatch.setattr(app_mod.pc, "texto_selecionado", lambda: "")
    assert ex.executar(Comando("ler_selecao")).startswith("Não tem nenhum texto selecionado")


def test_pomodoro(tmp_path):
    from datetime import datetime as dt, timedelta as td
    agora = [dt(2026, 11, 30, 9, 0)]
    avisos = []
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "", avisar=avisos.append,
                          arquivo_agenda=tmp_path / "l.json", relogio=lambda: agora[0])
    ex.agenda.parar()
    assert ex.executar(Comando("pomodoro", valor=1500)).startswith("Pomodoro começando: 4 rodadas de 25 minutos")
    assert len(ex.agenda.listar()) == 7  # 3 x (fim do foco + fim da pausa) + fim do ciclo
    agora[0] += td(minutes=25, seconds=1)
    ex.agenda.verificar()
    assert avisos == ["Pomodoro: fim do foco 1 de 4. Pausa de 5 minutos."]
    agora[0] += td(minutes=5)
    ex.agenda.verificar()
    assert avisos[-1] == "Pomodoro: fim da pausa. Foco 2 de 4."
    assert ex.executar(interpretar("cancela o pomodoro")) == "Cancelei 5."
    assert ex.agenda.listar() == []


def _alimentar_aos_pedacos(texto: str, tamanho: int):
    from morrigan.cerebro import LeitorResposta
    leitor, frases = LeitorResposta(), []
    for i in range(0, len(texto), tamanho):
        frases += leitor.alimentar(texto[i:i + tamanho])
    return leitor, frases + leitor.terminar()


@pytest.mark.parametrize("tamanho", [1, 2, 3, 7, 1000])
def test_leitor_resposta_em_pedacos(tamanho):
    import json as js
    resposta = 'Sabia que a Lua se afasta 3,8 cm por ano? Isso é "lento". E o Sol é enorme!\nFim'
    bruto = js.dumps({"acao": "conversa", "alvo": "", "resposta": resposta}, ensure_ascii=False)
    leitor, frases = _alimentar_aos_pedacos(bruto, tamanho)
    assert frases == ["Sabia que a Lua se afasta 3,8 cm por ano?", 'Isso é "lento".', "E o Sol é enorme!", "Fim"]
    assert leitor.acao == "conversa" and leitor.bruto == bruto


@pytest.mark.parametrize("tamanho", [1, 4, 1000])
def test_leitor_primeiro_trecho_na_virgula(tamanho):
    import json as js
    resposta = "Tente manter uma rotina de sono regular, evite telas antes de dormir, e relaxe."
    bruto = js.dumps({"acao": "conversa", "resposta": resposta}, ensure_ascii=False)
    _, frases = _alimentar_aos_pedacos(bruto, tamanho)
    if tamanho == 1000:  # chegou tudo de uma vez: a frase já está completa, sem cortar
        assert frases == [resposta]
    else:
        assert frases == ["Tente manter uma rotina de sono regular,", "evite telas antes de dormir, e relaxe."]
    # Frase curta: não corta (vírgula antes de 30 caracteres).
    _, frases = _alimentar_aos_pedacos(js.dumps({"acao": "conversa", "resposta": "Oi, tudo bem? Sim."}), 1)
    assert frases == ["Oi, tudo bem?", "Sim."]


GB = 2**30


def test_modo_jogo_decidir_e_caber():
    from morrigan.jogo import cabe_o_cerebro, decidir
    assert decidir(False, 0, []) == ""
    assert decidir(True, 0, []) == "app em tela cheia"
    assert decidir(False, int(1.26 * GB), []).startswith("placa cheia (1.3 GB")  # o caso do Minecraft
    assert decidir(False, 50 * 2**20, []) == ""                                 # um pouco na RAM é normal
    assert decidir(False, 0, ["javaw"]) == "jogo aberto: javaw"
    total = int(7.98 * GB)
    assert not cabe_o_cerebro(int(3.96 * GB), int(5.72 * GB), total)  # com o Minecraft: não cabe
    assert cabe_o_cerebro(int(1.6 * GB), int(5.72 * GB), total)       # sem jogo: cabe
    assert cabe_o_cerebro(int(9 * GB), int(5.72 * GB), 0)             # não sei o total: deixa


def test_modo_jogo_histerese():
    from morrigan.jogo import ModoJogo
    m = ModoJogo(confirmar=2)
    t = 1000.0
    assert m.atualizar("placa cheia", False, int(4.0 * GB), t) == "entrar"
    # Depois de descarregar, o sinal some, mas nem cabe nem liberou memória (jogo aberto): fica.
    assert [m.atualizar("", False, int(4.0 * GB), t + 15 * i) for i in range(1, 6)] == [""] * 5
    # O jogo fechou: os outros programas soltaram 1,4 GB. Duas checagens seguidas: sai.
    assert m.atualizar("", False, int(2.6 * GB), t + 100) == ""
    assert m.atualizar("", False, int(2.6 * GB), t + 115) == "sair"
    # Placa encheu de novo 1 min depois de sair: volta e não tenta sair por 10 min.
    assert m.atualizar("placa cheia", False, int(2.6 * GB), t + 175) == "entrar"
    assert m.atualizar("", True, int(1.0 * GB), t + 190) == ""
    assert m.atualizar("", True, int(1.0 * GB), t + 205) == ""
    assert m.atualizar("", True, int(1.0 * GB), t + 175 + 600) == ""
    assert m.atualizar("", True, int(1.0 * GB), t + 175 + 615) == "sair"
    # Voltou rápido de novo: agora espera 20 min.
    assert m.atualizar("jogo aberto: javaw", False, int(4 * GB), t + 175 + 700) == "entrar"
    assert m.atualizar("", True, int(1 * GB), t + 175 + 700 + 1100) == ""
    assert m.atualizar("", True, int(1 * GB), t + 175 + 700 + 1210) == ""
    assert m.atualizar("", True, int(1 * GB), t + 175 + 700 + 1225) == "sair"


@pytest.mark.parametrize("frase, valor", [
    ("modo jogo", 1), ("ativa o modo de jogo", 1), ("vou jogar", 1),
    ("sai do modo jogo", 0), ("desativa o modo jogo", 0), ("acabei de jogar", 0),
])
def test_modo_jogo_frases(frase, valor):
    assert interpretar(frase) == Comando("modo_jogo", valor=valor)


def test_cerebro_modo_jogo_troca_modelo(monkeypatch):
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config())
    tirados = []
    monkeypatch.setattr(c, "descarregar", tirados.append)
    monkeypatch.setattr(c, "instalados", lambda: ["qwen3:8b", "qwen3:1.7b"])
    assert c.modo_jogo(True, "qwen3:1.7b") == "qwen3:1.7b"
    assert tirados == ["qwen3:8b"] and c._pedido("oi", None, False)["model"] == "qwen3:1.7b"
    # O leve só conversa (escolhia ações erradas): o esquema só permite "conversa".
    assert c._pedido("oi", None, False)["format"]["properties"]["acao"]["enum"] == ["conversa"]
    assert c.modo_jogo(False) == "qwen3:8b" and tirados[-1] == "qwen3:1.7b"
    # Leve não instalado: usa o grande só no processador (não ocupa a placa).
    monkeypatch.setattr(c, "instalados", lambda: ["qwen3:8b"])
    assert c.modo_jogo(True, "qwen3:1.7b") == "qwen3:8b (só processador)"
    assert c._pedido("oi", None, False)["options"]["num_gpu"] == 0
    c.modo_jogo(False)
    assert "num_gpu" not in c._pedido("oi", None, False)["options"]


def test_limpar_para_fala():
    from morrigan.voz import limpar_para_fala
    assert limpar_para_fala("O oceano é enorme! 🌊🐳") == "O oceano é enorme!"
    assert limpar_para_fala("🌊") == ""
    assert limpar_para_fala("São 20 horas, 25°C e 50% de chance — ok?") == "São 20 horas, 25°C e 50% de chance — ok?"


def test_corrigir_comando_do_cerebro():
    from morrigan.app import corrigir_comando_do_cerebro as corrigir
    assert corrigir(Comando("pesquisar", "música animada youtube"), "x", "bota música no youtube") == \
        (Comando("youtube", "música animada"), "x")
    assert corrigir(Comando("youtube", ""), "x", "bota uma música animada no youtube") == \
        (Comando("youtube", "musica animada"), "x")
    assert corrigir(Comando("calcular", ""), "17 vezes 23 é 391.", "quanto é 17 vezes 23") == \
        (None, "17 vezes 23 é 391.")
    assert corrigir(Comando("calcular", "17*23"), "", "") == (Comando("calcular", "17*23"), "")
    assert corrigir(Comando("abrir", "discord"), "", "") == (Comando("abrir", "discord"), "")
    assert corrigir(None, "oi", "oi") == (None, "oi")


def test_leitor_resposta_escapes_unicode_e_comando():
    import json as js
    bruto = js.dumps({"acao": "conversa", "resposta": "Ação concluída. Até já!"})  # ç etc.
    _, frases = _alimentar_aos_pedacos(bruto, 1)
    assert frases == ["Ação concluída.", "Até já!"]
    # Comando: nada é falado pelo leitor (o executor fala o resultado).
    bruto = js.dumps({"acao": "abrir", "alvo": "discord", "resposta": "Abrindo o Discord. Pronto."})
    leitor, frases = _alimentar_aos_pedacos(bruto, 2)
    assert frases == [] and leitor.acao == "abrir"


def test_versao():
    from morrigan import __version__
    assert interpretar("qual é a sua versão?") == Comando("versao")
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    ex.agenda.parar()
    assert ex.executar(Comando("versao")).startswith(f"Sou a Morrigan versão {__version__}, de ")


def test_vocabulario_personalizado():
    from morrigan.ouvido import VOCABULARIO, vocabulario
    cfg = Config()
    assert vocabulario(cfg) == VOCABULARIO
    cfg.apelidos = {"chrome": "Google Chrome", "nidra": "NidraRealm"}
    cfg.rotinas = {"modo trabalho": ["abre o VS Code"]}
    cfg.cidade = "Rondon"
    v = vocabulario(cfg)
    assert v.startswith("Morrigan.") and "nidra" in v and "modo trabalho" in v and "Rondon" in v
    assert v.lower().count("chrome") == 1  # não repete o que já está na dica fixa
    cfg.apelidos = {f"programa numero {i}": "x" for i in range(100)}
    assert len(vocabulario(cfg)) <= 240


def test_escolher_microfone():
    from morrigan.ouvido import escolher_microfone
    devs = [{"name": "Alto-falantes (fifine)", "max_input_channels": 0},
            {"name": "Microfone (fifine Headset)", "max_input_channels": 1},
            {"name": "Microfone (Webcam)", "max_input_channels": 2}]
    assert escolher_microfone(devs, "fifine") == 1  # pula a saída de som com o mesmo nome
    assert escolher_microfone(devs, "WEBCAM") == 2
    assert escolher_microfone(devs, "") is None
    assert escolher_microfone(devs, "inexistente") is None


M = "memorizar"


@pytest.mark.parametrize("frase, esperado", [
    ("lembra que eu prefiro café sem açúcar", Comando(M, "eu prefiro café sem açúcar")),
    ("Guarda que minha irmã se chama Ana.", Comando(M, "minha irmã se chama Ana")),
    ("anota isso: o Wi-Fi da casa é Morrigan123", Comando(M, "o Wi-Fi da casa é Morrigan123")),
    ("Meu nome é Nidragnnar.", Comando(M, "Meu nome é Nidragnnar")),
    ("o que você sabe sobre mim?", Comando("memoria_listar")),
    ("esquece que eu prefiro café", Comando("memoria_esquecer", "eu prefiro café")),
    ("esquece tudo sobre mim", Comando("memoria_esquecer", "tudo")),
    # "me lembra" continua sendo lembrete, não memória.
    ("me lembra amanhã às 9 de pagar a conta", Comando("agendar", "pagar a conta", hora="9:00", dia="amanha")),
])
def test_memoria_frases(frase, esperado):
    assert interpretar(frase) == esperado


def test_memoria_executor(tmp_path):
    arq = tmp_path / "memoria.json"
    respostas = iter(["não", "sim"])
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: next(respostas), arquivo_memoria=arq)
    ex.agenda.parar()
    assert ex.executar(Comando(M, "Meu nome é Nidragnnar.")) == "Prazer, Nidragnnar. Vou lembrar."
    assert ex.executar(Comando(M, "eu prefiro café sem açúcar")) == "Pode deixar, vou lembrar."
    assert ex.executar(Comando(M, "Eu prefiro café sem açúcar.")) == "Isso eu já sabia."
    assert ex.executar(Comando(M, "Meu nome é Nidra")) == "Prazer, Nidra. Vou lembrar."  # troca o nome
    assert ex.executar(Comando("memoria_listar")) == "Eu sei que: Eu prefiro café sem açúcar; Meu nome é Nidra."
    # Persistiu: outra "Morrigan" lê o mesmo arquivo.
    ex2 = app_mod.Executor(Config(), [], perguntar=lambda p: "", arquivo_memoria=arq)
    ex2.agenda.parar()
    assert ex2.memoria.nome() == "Nidra"
    assert ex.executar(Comando("memoria_esquecer", "tudo")) == "Tudo bem, não apaguei nada."
    assert ex.executar(Comando("memoria_esquecer", "café")) == "Esqueci."
    assert ex.executar(Comando("memoria_esquecer", "tudo")) == "Esqueci."
    assert ex.executar(Comando("memoria_listar")).startswith("Ainda não sei nada")


@pytest.mark.parametrize("frase", [
    "o time de futebol ganhou ontem",
    "qual a capital da França",
    "me conta uma piada",
    "como você está",
    "",
])
def test_vai_para_o_cerebro(frase):
    assert interpretar(frase) is None


@pytest.mark.parametrize("frase, chamou, resto", [
    ("Morrigan, abre o Chrome.", True, "abre o Chrome."),
    ("Oi Morrigan", True, ""),
    ("Ei, Morigan, que horas são?", True, "que horas são?"),
    ("Morrigã aumenta o volume", True, "aumenta o volume"),
    ("Morridão. Toca lofi no YouTube.", True, "Toca lofi no YouTube."),
    ("Morrigan, digita: Olá, tudo bem?", True, "digita: Olá, tudo bem?"),
    ("Mortadela é bom", False, "Mortadela é bom"),
    ("Morango com chocolate", False, "Morango com chocolate"),
    ("Moedas de ouro", False, "Moedas de ouro"),
    ("eu estava falando com o Morgan ontem", False, "eu estava falando com o Morgan ontem"),
    ("abre o chrome", False, "abre o chrome"),
])
def test_ativacao(frase, chamou, resto):
    assert remover_ativacao(frase, PALAVRAS) == (chamou, resto)


APPS = [App("Google Chrome", "Chrome"), App("Visual Studio Code", "Microsoft.VisualStudioCode"),
        App("Bloco de Notas", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"),
        App("Steam", "C:\\Program Files (x86)\\Steam\\steam.exe"), App("Steam VR", "x"),
        App("Discord", "com.squirrel.Discord.Discord"), App("Calculadora", "calc")]


@pytest.mark.parametrize("falado, nome", [
    ("chrome", "Google Chrome"),
    ("google chrome", "Google Chrome"),
    ("vs code", "Visual Studio Code"),
    ("visual studio", "Visual Studio Code"),
    ("bloco de notas", "Bloco de Notas"),
    ("steam", "Steam"),
    ("discorde", "Discord"),
    ("calculadora", "Calculadora"),
])
def test_achar_app(falado, nome):
    apelidos = {"chrome": "Google Chrome", "vs code": "Visual Studio Code"}
    assert achar_app(falado, APPS, apelidos).nome == nome


def test_achar_app_inexistente():
    assert achar_app("photoshop", APPS, {}) is None


@pytest.mark.parametrize("h, m, texto", [
    (0, 0, "É meia-noite em ponto."),
    (1, 1, "É uma hora e 1 minuto."),
    (12, 30, "É meio-dia e 30 minutos."),
    (13, 5, "São 13 horas e 5 minutos."),
    (21, 0, "São 21 horas em ponto."),
])
def test_hora_falada(h, m, texto):
    assert app_mod.hora_falada(datetime(2026, 11, 29, h, m)) == texto


@pytest.mark.parametrize("frase, termo", [
    ("bota uma música animada no youtube", "musica animada"),
    ("coloca o trailer novo no YouTube", "trailer novo"),
    ("acha receitas fáceis", "receitas faceis"),
])
def test_termo_da_frase(frase, termo):
    assert app_mod.termo_da_frase(frase) == termo


def test_data_falada():
    assert app_mod.data_falada(datetime(2026, 11, 29)) == "Hoje é domingo, 29 de novembro."


def test_pesquisa_sem_termo_pergunta(monkeypatch):
    buscas, perguntas = [], []
    monkeypatch.setattr(app_mod.pc, "youtube", buscas.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: perguntas.append(p) or "lofi")
    assert ex.executar(Comando("youtube", "")) == "Procurando lofi no YouTube."
    assert perguntas == ["O que você quer procurar no YouTube?"] and buscas == ["lofi"]
    calado = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    assert calado.executar(Comando("youtube", "youtube")) == ""


def test_pesquisa_youtube_vai_para_o_youtube(monkeypatch):
    buscas = []
    monkeypatch.setattr(app_mod.pc, "youtube", buscas.append)
    monkeypatch.setattr(app_mod.pc, "pesquisar", lambda t: buscas.append("GOOGLE:" + t))
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "vídeo sobre Dragon Age")
    ex.executar(Comando("pesquisar", "YouTube"))
    assert buscas == ["vídeo sobre Dragon Age"]


def test_abrir_programa_novo_e_oferecer_pesquisa(monkeypatch):
    abertos, buscas, leituras = [], [], []
    novos = APPS + [App("Blender", "blender.exe")]
    monkeypatch.setattr(app_mod.pc, "abrir_app", lambda a: abertos.append(a.nome))
    monkeypatch.setattr(app_mod.pc, "pesquisar", buscas.append)
    monkeypatch.setattr(app_mod.pc, "listar_apps", lambda: leituras.append(1) or list(novos))
    respostas = iter(["sim", "não"])
    ex = app_mod.Executor(Config(), list(APPS), perguntar=lambda p: next(respostas))
    ex.agenda.parar()
    # Instalado depois de a Morrigan abrir: relê o Menu Iniciar e acha.
    assert ex.executar(Comando("abrir", "blender")) == "Abrindo Blender."
    # Não existe: relê só uma vez por minuto e oferece pesquisar.
    assert ex.executar(Comando("abrir", "photoshop")) == "Pesquisando photoshop."
    assert ex.executar(Comando("abrir", "gimp")) == "Tudo bem."
    assert abertos == ["Blender"] and buscas == ["photoshop"] and len(leituras) == 1


def test_abrir_site_quando_nao_e_programa(monkeypatch):
    abertos = []
    monkeypatch.setattr(app_mod.pc, "abrir_site", abertos.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    assert ex.executar(Comando("abrir", "youtube")) == "Abrindo youtube."
    assert abertos == ["https://www.youtube.com"]


@pytest.mark.parametrize("seg, texto", [
    (30, "30 segundos"), (60, "1 minuto"), (300, "5 minutos"),
    (5400, "1 hora e 30 minutos"), (7261, "2 horas e 1 minuto e 1 segundo"),
])
def test_duracao_falada(seg, texto):
    assert app_mod.duracao_falada(seg) == texto


def test_dividir_frases():
    from morrigan.voz import dividir_frases
    assert dividir_frases("Ok. A capital é Paris. Quer mais alguma coisa?") == [
        "Ok. A capital é Paris.", "Quer mais alguma coisa?"]


def test_timer_avisa_e_cancela(tmp_path):
    import time as t
    avisos = []
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "", avisar=avisos.append,
                          arquivo_agenda=tmp_path / "l.json")
    assert ex.executar(Comando("lembrete", "tirar o bolo.", 1)) == "Certo, te lembro em 1 segundo."
    assert ex.executar(Comando("lembrete", "", 60)) == "Timer de 1 minuto começando agora."
    assert ex.executar(Comando("timer_restante")).startswith("Faltam 1 segundo.")
    t.sleep(2.2)
    assert avisos == ["Lembrete: tirar o bolo."]
    assert ex.executar(Comando("timer_cancelar", "timers")).startswith("Cancelei: timer de 1 minuto")
    assert ex.executar(Comando("timer_restante")) == "Não há nenhum timer ativo."


def test_digitar_usa_texto_original(monkeypatch):
    digitado = []
    monkeypatch.setattr(app_mod.pc, "digitar", digitado.append)
    ex = app_mod.Executor(Config(), [], perguntar=lambda p: "")
    ex.executar(interpretar("Digita: Olá, João! Já estou indo."))
    assert digitado == ["Olá, João! Já estou indo."]


def test_escolher_cidade():
    from morrigan.clima import escolher_local
    res = [
        {"name": "Rondonópolis", "admin1": "Mato Grosso", "country_code": "BR"},
        {"name": "Rondón", "admin1": "Boyacá", "country_code": "CO"},
        {"name": "Rondon", "admin1": "Paraná", "country_code": "BR"},
        {"name": "Rondon", "admin1": "Friul", "country_code": "IT"},
    ]
    assert escolher_local("Rondon", res)["admin1"] == "Paraná"
    assert escolher_local("Rondon, Friul", res)["country_code"] == "IT"
    assert escolher_local("Rondonópolis", res)["admin1"] == "Mato Grosso"
    assert escolher_local("Rondon", []) is None


def test_clima_sem_cidade():
    from morrigan.clima import previsao
    assert "config" in previsao("")


def test_desligar_pede_confirmacao(monkeypatch):
    chamadas = []
    monkeypatch.setattr(app_mod.pc, "desligar", lambda **kw: chamadas.append(kw))
    nao = app_mod.Executor(Config(), [], perguntar=lambda p: "não")
    assert nao.executar(Comando("desligar")) == "Tudo bem, cancelei."
    assert chamadas == []
    sim = app_mod.Executor(Config(), [], perguntar=lambda p: "Sim, pode.")
    assert "um minuto" in sim.executar(Comando("desligar"))
    assert chamadas == [{"reiniciar": False, "segundos": 60}]
