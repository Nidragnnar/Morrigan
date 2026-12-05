"""Timers e lembretes que sobrevivem ao fechar a Morrigan (salvos em JSON)."""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

DIAS_SEMANA = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]
DIAS_FALADOS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
# Atraso máximo para ainda avisar um lembrete perdido (PC desligado etc.).
ATRASO_MAXIMO = timedelta(days=7)


@dataclass
class Item:
    id: int
    quando: str           # ISO, hora local
    texto: str = ""       # "" = timer/alarme
    repetir: str = ""     # "", "diario" ou "semanal"
    segundos: int = 0     # duração original do timer (para a frase)
    tipo: str = ""        # "timer" (texto = nome: "do arroz"); vazio = lembrete/alarme

    @property
    def dt(self) -> datetime:
        return datetime.fromisoformat(self.quando)


def hora_curta(dt: datetime) -> str:
    """'9 horas', '15 horas e 30', 'meio-dia'."""
    if dt.hour == 12 and dt.minute == 0:
        return "meio-dia"
    if dt.hour == 0 and dt.minute == 0:
        return "meia-noite"
    h = "1 hora" if dt.hour == 1 else f"{dt.hour} horas"
    return h + (f" e {dt.minute}" if dt.minute else "")


def quando_falado(dt: datetime, agora: datetime) -> str:
    """'hoje às 9 horas', 'amanhã às 15 horas e 30', 'na sexta-feira às 8 horas'."""
    dias = (dt.date() - agora.date()).days
    if dias == -1:
        dia = "ontem"
    elif dias == 0:
        dia = "hoje"
    elif dias == 1:
        dia = "amanhã"
    elif 1 < dias < 7:
        dia = ("no " if dt.weekday() >= 5 else "na ") + DIAS_FALADOS[dt.weekday()]
    else:
        dia = f"dia {dt.day}/{dt.month}"
    return f"{dia} às {hora_curta(dt)}"


def quando_repetido(dt: datetime, repetir: str) -> str:
    """'todo dia às 22 horas', 'toda segunda-feira às 8 horas', 'todo sábado às 9 horas'."""
    if repetir == "diario":
        return f"todo dia às {hora_curta(dt)}"
    dia = DIAS_FALADOS[dt.weekday()]
    return f"{'todo' if dt.weekday() >= 5 else 'toda'} {dia} às {hora_curta(dt)}"


def calcular_quando(hora: str, dia: str, agora: datetime, periodo: str = "") -> datetime:
    """Converte '9:00' (já em 24 h) + 'amanha'/'sexta'/'' em data e hora.

    Sem dia e já passou: vai para a próxima vez ("às 5" às 14h = 17h; senão amanhã).
    periodo preenchido ("manha", "tarde", "fixo"...) desliga a suposição das 12 h."""
    h, m = (int(x) for x in hora.split(":"))
    base = agora.replace(hour=h % 24, minute=m, second=0, microsecond=0)
    if dia == "amanha":
        return base + timedelta(days=1)
    if dia == "depois":
        return base + timedelta(days=2)
    if dia.startswith("+") and dia[1:].isdigit():  # "daqui a 2 dias"
        return base + timedelta(days=int(dia[1:]))
    if dia in DIAS_SEMANA:
        alvo = DIAS_SEMANA.index(dia)
        dias = (alvo - agora.weekday()) % 7
        dt = base + timedelta(days=dias)
        return dt if dt > agora else dt + timedelta(days=7)
    if base > agora:
        return base
    if not periodo and h < 12 and base + timedelta(hours=12) > agora:
        return base + timedelta(hours=12)  # "às 5" depois do meio-dia = 17h
    return base + timedelta(days=1)


class Agenda:
    """Guarda os itens, confere a cada segundo e chama avisar() no vencimento."""

    def __init__(self, arquivo: Path | None, avisar: Callable[[str], None],
                 relogio: Callable[[], datetime] = datetime.now) -> None:
        self.arquivo, self.avisar, self.relogio = arquivo, avisar, relogio
        self.itens: list[Item] = []
        self.ultimo_vencido: tuple[Item, datetime] | None = None
        self._trava = threading.Lock()
        self._parar = threading.Event()
        self._carregar()
        self._thread = threading.Thread(target=self._laco, daemon=True)
        self._thread.start()

    # ----- arquivo -----

    def _carregar(self) -> None:
        if not self.arquivo or not self.arquivo.exists():
            return
        try:
            dados = json.loads(self.arquivo.read_text(encoding="utf-8"))
            self.itens = [Item(**d) for d in dados]
        except Exception as e:
            log.warning("lembretes.json ilegível (%s); começando vazio.", e)
            self.arquivo.rename(self.arquivo.with_suffix(".json.ruim"))

    def _salvar(self) -> None:
        if not self.arquivo:
            return
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps([asdict(i) for i in self.itens], ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.arquivo)  # troca atômica: não corrompe se o PC desligar no meio

    # ----- operações -----

    def adicionar(self, quando: datetime, texto: str = "", repetir: str = "", segundos: int = 0,
                  tipo: str = "") -> Item:
        with self._trava:
            novo = Item(max((i.id for i in self.itens), default=0) + 1,
                        quando.isoformat(timespec="seconds"), texto, repetir, segundos, tipo)
            self.itens.append(novo)
            self._salvar()
            return novo

    def listar(self) -> list[Item]:
        with self._trava:
            return sorted(self.itens, key=lambda i: i.dt)

    def cancelar(self, filtro: str) -> list[Item]:
        """filtro: 'timers' (só timers/alarmes), 'todos', ou parte do texto."""
        from .texto import normalizar
        f = normalizar(filtro)
        with self._trava:
            if f == "todos":
                fora = list(self.itens)
            elif f in ("", "timers"):
                fora = [i for i in self.itens if not i.texto]
            else:
                fora = [i for i in self.itens if f in normalizar(i.texto)]
            self.itens = [i for i in self.itens if i not in fora]
            self._salvar()
            return fora

    def cancelar_id(self, id_: int) -> Item | None:
        """Cancela um item pelo número (painel)."""
        with self._trava:
            item = next((i for i in self.itens if i.id == id_), None)
            if item is not None:
                self.itens = [i for i in self.itens if i is not item]
                self._salvar()
            return item

    def parar(self) -> None:
        self._parar.set()

    # ----- vencimento -----

    def _frase(self, item: Item, atraso: timedelta) -> str:
        from .falas import duracao_falada
        if item.tipo == "aviso":  # frase pronta (pomodoro)
            return item.texto
        if item.tipo == "timer" and item.texto:
            frase = f"O timer {item.texto} terminou."
        elif item.texto:
            frase = f"Lembrete: {item.texto}."
        elif item.segundos:
            frase = f"O timer de {duracao_falada(item.segundos)} terminou."
        else:
            frase = "Alarme!"
        if atraso > timedelta(minutes=2):
            frase += f" Era para {quando_falado(item.dt, self.relogio())}, mas eu estava fechada."
        return frase

    def verificar(self) -> None:
        """Avisa o que venceu e remarca os repetidos. Chamado a cada segundo."""
        agora = self.relogio()
        avisos = []
        with self._trava:
            mudou = False
            for item in list(self.itens):
                if item.dt > agora:
                    continue
                atraso = agora - item.dt
                mudou = True
                if item.repetir:
                    passo = timedelta(days=7 if item.repetir == "semanal" else 1)
                    if atraso <= timedelta(minutes=10):
                        avisos.append(self._frase(item, atraso))
                    proximo = item.dt
                    while proximo <= agora:  # PC ficou desligado: pula para a próxima vez
                        proximo += passo
                    item.quando = proximo.isoformat(timespec="seconds")
                else:
                    self.itens.remove(item)
                    if atraso <= ATRASO_MAXIMO:
                        avisos.append(self._frase(item, atraso))
                self.ultimo_vencido = (item, agora)  # para a soneca
            if mudou:
                self._salvar()
        for frase in avisos:
            self.avisar(frase)

    def _laco(self) -> None:
        while not self._parar.wait(1.0):
            try:
                self.verificar()
            except Exception:
                log.exception("erro na agenda")
