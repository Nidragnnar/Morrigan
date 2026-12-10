"""Persona: escolhe como a Morrigan fala cada evento (falas em falas.toml).

Sóbria = sempre a frase de sempre (Evento.padrao). Discreta/afiada: varia entre as bases e às
vezes troca por um comentário, conforme a dose da fala, a hora e a repetição."""

from __future__ import annotations

import logging
import random
import string
import time
import tomllib
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import estado as estados
from .habilidades.base import Evento

log = logging.getLogger("morrigan.persona")

ARQUIVO = Path(__file__).with_name("falas.toml")
CHANCE = {"nunca": 0.0, "rara": 0.1, "normal": 0.25}
JANELA_REPETICAO = 600  # s: mesma fala 3 vezes nesse tempo = repetição
NOME_A_CADA = 5         # o nome do usuário no máximo 1 vez a cada 5 falas


def carregar_falas(arquivo: Path) -> dict[str, dict]:
    """Lê o arquivo de falas. Com erro, devolve {} (ela fala as frases de sempre)."""
    try:
        # utf-8-sig: aceita o arquivo salvo "com BOM" pelo Bloco de Notas.
        dados = tomllib.loads(Path(arquivo).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (ValueError, OSError) as e:  # TOML inválido ou salvo em ANSI
        log.warning("falas.toml com erro, usando as frases de sempre: %s", e)
        return {}
    # Seções com ponto ("abrir.app") viram tabelas aninhadas: achata de volta.
    planas: dict[str, dict] = {}

    def achatar(prefixo: str, tabela: dict) -> None:
        if any(not isinstance(v, dict) for v in tabela.values()) or not tabela:
            planas[prefixo] = tabela
        for k, v in tabela.items():
            if isinstance(v, dict):
                achatar(f"{prefixo}.{k}" if prefixo else k, v)

    achatar("", dados)
    planas.pop("", None)
    return planas


def multiplicador(cfg) -> float | None:
    """Quanto a personalizada comenta: (sarcasmo + humor) / 3; objetividade 3 corta pela metade,
    4 zera. None = um atalho (sóbria, discreta, afiada), que segue as regras de sempre."""
    if getattr(cfg, "personalidade", "discreta") != "personalizada":
        return None
    if cfg.objetividade >= 4:
        return 0
    m = (cfg.sarcasmo + cfg.humor) / 3
    return m / 2 if cfg.objetividade == 3 else m


def _campos(molde: str) -> set[str]:
    try:
        return {c for _, c, _, _ in string.Formatter().parse(molde) if c}
    except ValueError:
        return {"?"}  # molde malformado: nunca é usado


class Persona:
    def __init__(self, cfg, relogio: Callable[[], datetime] = datetime.now,
                 aleatorio: random.Random | None = None, arquivo: Path = ARQUIVO) -> None:
        t0 = time.perf_counter()
        self.cfg, self.relogio = cfg, relogio
        self.aleatorio = aleatorio or random.Random()
        self.falas = carregar_falas(arquivo)
        self.nome_usuario: Callable[[], str] = lambda: ""
        self._ultima = ""
        self._vezes: dict[str, deque] = {}        # chave -> horários recentes
        self._repetida_feita: set[str] = set()     # já comentou a repetição desta sequência
        self._comentarios_hoje: set[str] = set()
        self._dia = None
        self._madrugada_em = None                  # data da última "Ainda acordado?"
        self._desde_nome = NOME_A_CADA
        self.estado = estados.DESCONTRAIDA  # estado do turno (E3), posto pelo app a cada pedido
        log.debug("falas carregadas em %.1f ms", (time.perf_counter() - t0) * 1000)

    # ----- escolha -----

    def _opcoes(self, moldes, dados: dict) -> list[str]:
        """Moldes que dá para preencher (dado faltando descarta), já preenchidos."""
        if not isinstance(moldes, list):
            return []
        saida = []
        for m in moldes:
            if not isinstance(m, str):
                continue
            campos = _campos(m)
            if not campos <= dados.keys():
                continue
            if "nome_usuario" in campos and self._desde_nome < NOME_A_CADA - 1:
                continue
            try:
                fala = m.format(**dados)
                saida.append(fala[:1].upper() + fala[1:])  # "lofi no YouTube" -> "Lofi..."
            except (KeyError, IndexError, ValueError):
                continue
        return saida

    def _sortear(self, opcoes: list[str]) -> str:
        sem_repetir = [o for o in opcoes if o != self._ultima]
        return self.aleatorio.choice(sem_repetir or opcoes)

    def _repeticao(self, chave: str, agora: float, registrar: bool) -> bool:
        """True quando esta fala é a 3ª da mesma chave em 10 min (e ainda não foi comentada)."""
        vezes = self._vezes.setdefault(chave, deque())
        while vezes and agora - vezes[0] > JANELA_REPETICAO:
            vezes.popleft()
        if not vezes:
            self._repetida_feita.discard(chave)  # sequência acabou
        repetiu = len(vezes) >= 2 and chave not in self._repetida_feita
        if registrar:
            vezes.append(agora)
        return repetiu

    def falar(self, evento: Evento | str, registrar: bool = True) -> str:
        if isinstance(evento, str):
            return evento
        try:
            fala = self._escolher(evento, registrar)
        except Exception:  # fala malformada no arquivo nunca pode calar nem derrubar a Morrigan
            log.exception("persona: %s", evento.chave)
            fala = evento.padrao
        if registrar:
            self._ultima = fala
            self._desde_nome = 0 if (n := self.nome_usuario()) and n in fala else self._desde_nome + 1
        return fala

    def _escolher(self, ev: Evento, registrar: bool) -> str:
        intensidade = getattr(self.cfg, "personalidade", "discreta")
        regras = self.falas.get(ev.chave)
        mult = multiplicador(self.cfg)
        if intensidade == "sobria" or mult == 0 and self.cfg.objetividade >= 4 or not regras:
            return ev.padrao
        agora_dt = self.relogio()
        if self._dia != agora_dt.date():
            self._dia = agora_dt.date()
            self._comentarios_hoje.clear()
        dados = dict(ev.dados)
        if nome := self.nome_usuario():
            dados["nome_usuario"] = nome
        base = [] if ev.conteudo else self._opcoes(regras.get("base"), dados)

        def com_base(frase: str = "") -> str:
            if ev.conteudo:
                return f"{frase} {ev.padrao}".strip() if frase else ev.padrao
            return frase or (self._sortear(base) if base else ev.padrao)

        # Repetição é do mesmo pedido (mesmo alvo), não da mesma chave: Chrome e Discord não repetem.
        pedido = f"{ev.chave}|{sorted(ev.dados.items())}"
        repetiu = self._repeticao(pedido, agora_dt.timestamp(), registrar)
        if ev.direto:
            return com_base()
        fator = estados.FATOR.get(self.estado, 1.0)
        if self.estado == estados.OBJETIVA and mult is not None and self.cfg.objetividade >= 3:
            fator = 1.0  # a barra de objetividade já cortou: não corta de novo
        if not fator:  # Reservada ou Atenta: nada de comentário, nem o da madrugada nem o da repetição
            return com_base()
        madrugada = agora_dt.hour < 5
        if madrugada:
            variantes = self._opcoes(regras.get("madrugada"), dados)
            if variantes and self._madrugada_em != agora_dt.date():
                if registrar:
                    self._madrugada_em = agora_dt.date()
                return com_base(self._sortear(variantes))
            return com_base()
        if repetiu:
            variantes = self._opcoes(regras.get("repetida"), dados)
            if variantes:
                if registrar:
                    self._repetida_feita.add(pedido)
                return com_base(self._sortear(variantes))
        chance = CHANCE.get(regras.get("dose", "normal"), CHANCE["normal"]) * fator
        comentarios = self._opcoes(regras.get("comentario"), dados)
        if mult is not None:  # personalizada: pelos eixos
            chance = min(0.5, chance * mult)
            if self.cfg.sarcasmo >= 3:
                comentarios += self._opcoes(regras.get("afiada"), dados)
        elif intensidade == "afiada":
            chance = min(0.5, chance * 2)
            comentarios += self._opcoes(regras.get("afiada"), dados)
        comentarios = [c for c in comentarios if c not in self._comentarios_hoje]
        if comentarios and chance and self.aleatorio.random() < chance:
            frase = self._sortear(comentarios)
            if registrar:
                self._comentarios_hoje.add(frase)
            return com_base(frase)
        return com_base()
