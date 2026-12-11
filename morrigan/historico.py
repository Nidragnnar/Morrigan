"""Histórico de conversas (E5c): 30 dias em historico.jsonl, uma linha JSON por troca.

Fica só no seu PC (fora do git e do pacote). Não alimenta o cérebro: é só para você consultar no
painel. Linha quebrada (queda no meio, edição à mão) é pulada; erro de disco vai para o log.
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from .registro import Troca
from .texto import normalizar

log = logging.getLogger("morrigan.historico")

DIAS = 30
TIPOS = ("todos", "comandos", "conversas")


def _troca(linha: str) -> Troca | None:
    try:
        d = json.loads(linha)
        return Troca(datetime.fromisoformat(d["hora"]).replace(tzinfo=None), str(d["voce"]), str(d["ela"]), str(d.get("acao", "")))
    except (ValueError, KeyError, TypeError):
        return None


def _linha(t: Troca) -> str:
    return json.dumps({"hora": t.hora.isoformat(timespec="seconds"), "voce": t.voce, "ela": t.ela,
                       "acao": t.acao}, ensure_ascii=False)


def _tamanho(t: Troca) -> int:
    return len(_linha(t).encode("utf-8"))


class Historico:
    def __init__(self, arquivo: Path, relogio: Callable[[], datetime] = datetime.now) -> None:
        self.arquivo, self.relogio = Path(arquivo), relogio
        self._trava = threading.Lock()

    # ----- gravar -----

    def anotar(self, voce: str, ela: str, acao: str = "") -> None:
        linha = _linha(Troca(self.relogio().replace(microsecond=0), voce, ela, acao))
        with self._trava:
            try:
                with open(self.arquivo, "a", encoding="utf-8") as f:
                    f.write(linha + "\n")
                    f.flush()
            except OSError as e:
                log.warning("histórico não gravou: %s", e)

    def _ler(self) -> list[Troca]:
        try:
            texto = self.arquivo.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            return []
        except OSError as e:
            log.warning("histórico não abriu: %s", e)
            return []
        return [t for t in map(_troca, texto.splitlines()) if t is not None]

    def _regravar(self, trocas: list[Troca]) -> None:
        tmp = self.arquivo.with_suffix(".tmp")
        try:
            tmp.write_text("".join(_linha(t) + "\n" for t in trocas), encoding="utf-8")
            tmp.replace(self.arquivo)
        except OSError as e:
            log.warning("histórico não regravou: %s", e)

    def limpar_velhos(self) -> int:
        """Tira o que tem mais de 30 dias. Devolve quantas saíram."""
        limite = self.relogio() - timedelta(days=DIAS)
        with self._trava:
            todas = self._ler()
            ficam = [t for t in todas if t.hora >= limite]
            if len(ficam) < len(todas):
                self._regravar(ficam)
            return len(todas) - len(ficam)

    def esquecer_ultima(self, minutos: int = 30) -> bool:
        """"Esquece o que eu acabei de falar": tira a última troca, se tiver menos de 30 min."""
        with self._trava:
            todas = self._ler()
            if not todas or todas[-1].hora < self.relogio() - timedelta(minutes=minutos):
                return False
            self._regravar(todas[:-1])
            return True

    def apagar(self) -> None:
        with self._trava:
            try:
                self.arquivo.unlink(missing_ok=True)
            except OSError as e:
                log.warning("histórico não foi apagado: %s", e)

    # ----- consultar -----

    def acoes(self) -> list[tuple[str, int]]:
        """As ações que aparecem no histórico, da mais comum para a menos (para o filtro do painel)."""
        with self._trava:
            todas = self._ler()
        contagem: dict[str, int] = {}
        for t in todas:
            if t.acao:
                contagem[t.acao] = contagem.get(t.acao, 0) + 1
        return sorted(contagem.items(), key=lambda x: (-x[1], x[0]))

    def buscar(self, busca: str = "", tipo: str = "todos", antes: date | None = None,
               dias: int = 7, maximo_bytes: int = 900_000, acao: str = "") -> dict:
        """Até 7 dias com trocas (do mais novo ao mais velho), antes de 'antes'. Dia grande demais
        fica só com as trocas mais novas que cabem (cortado)."""
        termo = normalizar(busca)
        with self._trava:
            todas = self._ler()
        por_dia: dict[date, list[Troca]] = {}
        for t in reversed(todas):  # mais novas primeiro
            if antes is not None and t.hora.date() >= antes:
                continue
            if tipo == "comandos" and not t.acao or tipo == "conversas" and t.acao:
                continue
            if acao and t.acao != acao:
                continue
            if termo and termo not in normalizar(t.voce) and termo not in normalizar(t.ela):
                continue
            por_dia.setdefault(t.hora.date(), []).append(t)
        ordem = sorted(por_dia, reverse=True)
        saida, usado = [], 0
        for d in ordem[:dias]:
            trocas, cortado = [], False
            for t in por_dia[d]:
                n = _tamanho(t) + 20  # chaves e vírgulas da resposta
                if usado + n > maximo_bytes:
                    cortado = True
                    break
                trocas.append(t)
                usado += n
            if cortado and saida:
                break  # não coube inteiro: a próxima página começa nele
            saida.append({"dia": d.isoformat(), "trocas": trocas, "cortado": cortado})
            if cortado:
                break  # só o primeiro dia da página pode vir cortado
        return {"dias": saida, "mais": len(ordem) > len(saida)}
