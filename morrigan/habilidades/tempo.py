"""Tempo: pomodoro, timers, lembretes, alarmes, soneca, datas, hora e data."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from ..comandos import _NUM, Comando, _agendar, _data_falada, _resto_original, _trecho_original, duracao
from ..falas import DIAS, MESES, data_falada, duracao_falada, hora_falada
from ..texto import normalizar
from .base import Contexto, Evento, Habilidade, Regra


def _pomodoro(t: str, original: str) -> Comando | None:
    m = re.search(r"\b(?:comec\w*|inici\w*|lig\w*|faz\w*|bot\w*|poe|coloc\w*)?\s*(?:um |o )?pomodoro\b(?:\s+de\s+(.+))?", t)
    if m and not re.search(r"\b(?:cancel\w*|para|parar|desliga\w*)\b", t):
        return Comando("pomodoro", valor=(duracao(m.group(1)) if m.group(1) else None) or 1500)
    return None


def _timers(t: str, original: str) -> Comando | None:
    # Timers e lembretes.
    if re.search(r"\b(?:cancel\w*|para|parar|desliga\w*|encerr\w*) (?:o )?pomodoro\b", t):
        return Comando("timer_cancelar", "pomodoro")
    m = re.search(r"\bcancel\w* (?:o |os |a |as |todos os |todas as )?(timers?|lembretes?|alarmes?|cronometros?|tudo)\b"
                  r"(?:\s+(?:de|da|do|para|pra|pro|que)\s+(.+))?", t)
    if m:
        tipo, texto = m.group(1), (m.group(2) or "").strip()
        if texto:
            return Comando("timer_cancelar", _trecho_original(original, texto))
        if tipo in ("lembretes", "tudo") or "todos" in t or "todas" in t:
            return Comando("timer_cancelar", "todos")
        return Comando("timer_cancelar", "proximo" if tipo == "lembrete" else "timers")
    if re.search(r"\bquanto (?:tempo )?falta\b", t):
        return Comando("timer_restante")
    if re.search(r"\b(?:quais|que) (?:sao )?(?:os |meus )?lembretes\b|\blist\w* (?:os |meus )?lembretes\b"
                 r"|\bo que (?:eu )?tenho (?:agendado|marcado)\b|^(?:meus )?lembretes$", t):
        return Comando("lembretes_listar")
    m = re.match(r"^(?:me )?(?:lembr\w*|avis\w*)(?: me)?\s+(?:daqui a|daqui|em|dentro de)\s+(.+)$", t)
    if m:
        seg = duracao(m.group(1))
        if seg:
            texto = re.split(r"\b(?:segundos?|minutos?|horas?|meia)\b", m.group(1))[-1]
            texto = re.sub(r"^\s*(?:e meia\s*)?(?:de|da|do|para|pra|que|pro)?\s*", "", texto).strip()
            return Comando("lembrete", _resto_original(original, texto) if texto else "", seg)
    # Soneca logo depois de um aviso.
    m = re.fullmatch(r"(?:soneca|mais (.+)|adi\w*(?: (?:o|a|esse|essa|isso))?(?: (?:lembrete|alarme|aviso))?(?: (?:por|em|para daqui a|pra daqui a))?(?: (.+))?"
                     r"|(?:me )?(?:lembr\w*|avis\w*)(?: me)? de novo(?: (?:em|daqui a|daqui))?(?: (.+))?)", t)
    if m:
        resto = next((g for g in m.groups() if g), "")
        seg = duracao(resto) if resto else 300
        if seg or not resto:
            return Comando("soneca", valor=seg or 300)

    agendado = _agendar(t, original)
    if agendado:
        return agendado
    # "time de 5 minutos": o reconhecimento costuma cortar o "r" de "timer".
    if re.search(r"\b(?:timer|time|temporizador|cronometro|alarme|despertador)\b", t) or re.match(r"^(?:marc\w*|cont\w*)\s", t):
        seg = duracao(t)
        if seg:
            # Nome opcional: "timer do arroz de 10 minutos" / "timer de 10 minutos pro bolo".
            prep = r"(?:d[oa]s?|pr[oa]s?|para (?:o|a)|pra (?:o|a))"
            m = re.search(rf"\b(?:timer|time|temporizador|cronometro|alarme)\s+({prep}\s+(?!\d)[a-z ]+?)\s+de\s+(?:\d|{_NUM})", t) \
                or re.search(rf"\b(?:segundos?|minutos?|horas?|meia)\s+({prep}\s+[a-z ]+)$", t)
            nome = _trecho_original(original, m.group(1).strip()) if m else ""
            return Comando("timer", nome, seg)

    # Datas: "quantos dias faltam para o Natal", "que dia da semana cai 15 de dezembro".
    data = _data_falada(t)
    if data and re.search(r"\bquantos dias\b|\bfalta\w*\b", t):
        return Comando("datas", "dias", hora=data)
    if data and re.search(r"\bdia da semana\b|\bque dia cai\b|\bcai (?:numa|em que|que dia)\b", t):
        return Comando("datas", "semana", hora=data)
    return None


def _hora_data(t: str, original: str) -> Comando | None:
    if re.search(r"\bque horas\b|\bhoras sao\b|\bhora agora\b|\bque hora e agora\b"
                 r"|\bme (?:diz|diga|fala|fale) (?:a|as) horas?(?: (?:certa|agora|pra mim|por favor))?$", t) \
            or re.fullmatch(r"(?:voce )?(?:tem|sabe) (?:as )?horas?", t):
        return Comando("hora")
    # "que dia lindo" é conversa (a escuta sem o nome depois de um comando atende o que as regras entendem).
    if re.search(r"\bque dia\b(?! (?:mais|tao|lind|bonit|fei|horrivel|maravilh|chat|long|cansativ|quent|fri|agradav"
                 r"|incrive|otim|pessim|trist|cheio|corrid|bom|ruim|daqueles|perfeit|abafad|nublad|chuvos)\w*)"
                 r"|\bdata de hoje\b|\bqual a data\b|\bdia e hoje\b", t) \
            or (re.search(r"\bque (?:mes|ano) (?:estamos|e hoje)$", t) and not re.match(r"^(?:pesquis|procur|busc)", t)):
        return Comando("data")
    return None


def pomodoro(ctx: Contexto, foco: int, rodadas: int = 4, pausa: int = 300, pausa_longa: int = 900) -> Evento:
    """Agenda o ciclo inteiro: foco, pausa curta... e pausa longa no fim."""
    ctx.agenda.cancelar("pomodoro")  # um ciclo por vez
    t = ctx.relogio()
    for r in range(1, rodadas + 1):
        t += timedelta(seconds=foco)
        if r < rodadas:
            ctx.agenda.adicionar(t, f"Pomodoro: fim do foco {r} de {rodadas}. Pausa de "
                                    f"{duracao_falada(pausa)}.", tipo="aviso")
            t += timedelta(seconds=pausa)
            ctx.agenda.adicionar(t, f"Pomodoro: fim da pausa. Foco {r + 1} de {rodadas}.", tipo="aviso")
        else:
            ctx.agenda.adicionar(t, f"Pomodoro: ciclo completo! Pausa longa de {duracao_falada(pausa_longa)}.",
                                 tipo="aviso")
    return Evento("pomodoro.inicio", f"Pomodoro começando: {rodadas} rodadas de {duracao_falada(foco)} de foco, "
                  f"com pausas de {duracao_falada(pausa)}. Para parar, diga: cancela o pomodoro.", conteudo=True)


def datas(ctx: Contexto, tipo: str, mes_dia: str) -> Evento:
    """'dias' até a data (próxima ocorrência) ou 'semana' em que ela cai. mes_dia = 'MM-DD'."""
    hoje = ctx.relogio().date()
    mes, dia = (int(x) for x in mes_dia.split("-"))
    try:
        alvo = hoje.replace(month=mes, day=dia)
        if alvo < hoje:
            alvo = alvo.replace(year=hoje.year + 1)
    except ValueError:
        return Evento("datas.invalida", "Essa data não existe.", direto=True)
    quando = f"{alvo.day} de {MESES[alvo.month - 1]}" + (f" de {alvo.year}" if alvo.year != hoje.year else "")
    if tipo == "semana":
        return _data(f"{quando[0].upper() + quando[1:]} cai {'num' if alvo.weekday() >= 5 else 'numa'} {DIAS[alvo.weekday()]}.")
    faltam = (alvo - hoje).days
    if faltam == 0:
        return _data(f"É hoje! {quando[0].upper() + quando[1:]}.")
    return _data(f"Falta{'m' if faltam > 1 else ''} {faltam} dia{'s' if faltam > 1 else ''} para {quando}, {DIAS[alvo.weekday()]}.")


def _data(frase: str) -> Evento:
    return Evento("datas.resposta", frase, conteudo=True)


def descrever(item, agora) -> str:
    """'pagar a conta, amanhã às 9 horas' (também usado no menu do ícone)."""
    from ..agenda import quando_falado, quando_repetido
    if item.tipo == "timer" and item.texto:
        o_que = f"timer {item.texto}"
    else:
        o_que = item.texto or (f"timer de {duracao_falada(item.segundos)}" if item.segundos else "alarme")
    if item.repetir:
        return f"{o_que}, {quando_repetido(item.dt, item.repetir)}"
    return f"{o_que}, {quando_falado(item.dt, agora)}"


def _lembretes(c: Comando, ctx: Contexto) -> Evento:
    from ..agenda import calcular_quando, quando_falado, quando_repetido
    agora = ctx.relogio()
    if c.acao == "lembrete":  # relativo: "daqui a 10 minutos"
        seg = int(c.valor or 0)
        item = ctx.agenda.adicionar(agora + timedelta(seconds=seg), c.alvo.rstrip("."), segundos=seg)
        if item.texto:
            return Evento("lembrete.relativo", f"Certo, te lembro em {duracao_falada(seg)}.",
                          {"duracao": duracao_falada(seg)})
        return Evento("timer.iniciado", f"Timer de {duracao_falada(seg)} começando agora.",
                      {"duracao": duracao_falada(seg)})
    if c.acao == "timer":  # "timer de 5 minutos", "timer do arroz de 10 minutos"
        seg = int(c.valor or 0)
        nome = c.alvo.rstrip(".")
        ctx.agenda.adicionar(agora + timedelta(seconds=seg), nome, segundos=seg, tipo="timer")
        dados = {"duracao": duracao_falada(seg), **({"nome": nome} if nome else {})}
        return Evento("timer.nomeado" if nome else "timer.iniciado",
                      f"Timer {nome + ' ' if nome else ''}de {duracao_falada(seg)} começando agora.", dados)
    if c.acao == "soneca":
        ultimo = ctx.agenda.ultimo_vencido
        if not ultimo or agora - ultimo[1] > timedelta(minutes=30):
            return Evento("soneca.sem_aviso", "Não teve nenhum aviso agora há pouco para adiar.", direto=True)
        item, seg = ultimo[0], int(c.valor or 300)
        ctx.agenda.adicionar(agora + timedelta(seconds=seg), item.texto, segundos=item.segundos, tipo=item.tipo)
        ctx.agenda.ultimo_vencido = None
        return Evento("soneca.ok", f"Certo, te aviso de novo em {duracao_falada(seg)}.", {"duracao": duracao_falada(seg)})
    if c.acao == "agendar":  # hora marcada
        quando = calcular_quando(c.hora, c.dia, agora, c.periodo)
        item = ctx.agenda.adicionar(quando, c.alvo.rstrip("."), c.repetir)
        quando_txt = quando_repetido(quando, c.repetir) if c.repetir else quando_falado(quando, agora)
        chave = "lembrete.agendado" if item.texto else "alarme.agendado"
        return Evento(chave, f"Certo, {'te lembro' if item.texto else 'alarme para'} {quando_txt}.", {"quando": quando_txt})
    if c.acao == "lembretes_listar":
        itens = ctx.agenda.listar()
        if not itens:
            return Evento("lembretes.vazio", "Você não tem nenhum lembrete.")
        frases = [descrever(i, agora) for i in itens[:5]]
        extra = f" E mais {len(itens) - 5}." if len(itens) > 5 else ""
        return Evento("lembretes.lista", f"Você tem {len(itens)}: " + "; ".join(frases) + "." + extra, conteudo=True)
    if c.acao == "timer_cancelar":
        filtro = c.alvo or "timers"
        if filtro == "proximo":
            com_texto = [i for i in ctx.agenda.listar() if i.texto]
            filtro = normalizar(com_texto[0].texto) if com_texto else "nada-para-cancelar"
        fora = ctx.agenda.cancelar(filtro)
        if not fora:
            return Evento("cancelar.nada", "Não achei nada para cancelar.", direto=True)
        if len(fora) == 1:
            return Evento("cancelar.ok", f"Cancelei: {descrever(fora[0], agora)}.", conteudo=True)
        return Evento("cancelar.ok", f"Cancelei {len(fora)}.", conteudo=True)
    # timer_restante
    itens = ctx.agenda.listar()
    if not itens:
        return Evento("timer.nenhum", "Não há nenhum timer ativo.")
    falta = duracao_falada(max(1, round((itens[0].dt - agora).total_seconds())))
    return Evento("timer.restante", f"Faltam {falta}." + (f" Há mais {len(itens) - 1} na fila." if len(itens) > 1 else ""),
                  conteudo=True)


def executar(c: Comando, ctx: Contexto) -> Evento:
    if c.acao == "hora":
        return Evento("tempo.hora", hora_falada(datetime.now()), conteudo=True)
    if c.acao == "data":
        return Evento("tempo.data", data_falada(datetime.now()), conteudo=True)
    if c.acao == "pomodoro":
        return pomodoro(ctx, int(c.valor or 1500))
    if c.acao == "datas":
        return datas(ctx, c.alvo, c.hora)
    return _lembretes(c, ctx)


ACOES = ("hora", "data", "pomodoro", "lembrete", "timer", "soneca", "agendar", "lembretes_listar",
         "timer_cancelar", "timer_restante", "datas")
REGRAS = (Regra(40, _pomodoro), Regra(80, _timers), Regra(220, _hora_data))
HABILIDADE = Habilidade("tempo", ACOES, REGRAS, executar)
