"""Como a Morrigan fala horas, datas e durações. Sem dependências da Morrigan."""

from __future__ import annotations

from datetime import datetime

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]


def hora_falada(agora: datetime) -> str:
    h, m = agora.hour, agora.minute
    if h == 0:
        inicio = "É meia-noite"
    elif h == 12:
        inicio = "É meio-dia"
    elif h == 1:
        inicio = "É uma hora"
    else:
        inicio = f"São {h} horas"
    if m == 0:
        return inicio + " em ponto."
    return f"{inicio} e {m} minuto{'s' if m > 1 else ''}."


def data_falada(agora: datetime) -> str:
    return f"Hoje é {DIAS[agora.weekday()]}, {agora.day} de {MESES[agora.month - 1]}."


def duracao_falada(seg: int) -> str:
    """5400 -> '1 hora e 30 minutos'."""
    h, resto = divmod(int(seg), 3600)
    m, s = divmod(resto, 60)
    partes = []
    if h:
        partes.append(f"{h} hora{'s' if h > 1 else ''}")
    if m:
        partes.append(f"{m} minuto{'s' if m > 1 else ''}")
    if s or not partes:
        partes.append(f"{s} segundo{'s' if s != 1 else ''}")
    return " e ".join(partes)
