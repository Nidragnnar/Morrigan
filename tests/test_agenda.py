from datetime import datetime

import pytest

from morrigan import app as app_mod
from morrigan.comandos import Comando
from morrigan.roteador import interpretar
from morrigan.config import Config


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
