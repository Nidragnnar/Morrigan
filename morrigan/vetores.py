"""Busca por significado na memória (embeddings pelo Ollama, só no seu PC).

Cada lembrança vira um vetor de sentido; a pergunta também; as mais parecidas (cosseno) vão ao cérebro junto
com as achadas por palavras. Roda no processador (num_gpu 0) para não disputar a placa com o cérebro.
Vetores guardados em memoria.json.vetores (texto -> float32 em base64), refeitos se o modelo mudar.
Sem o modelo, com o Ollama parado ou lento: devolve nada e a memória segue só com palavras."""

from __future__ import annotations

import base64
import json
import logging
import math
import threading
import time
from array import array
from pathlib import Path
from typing import Callable

import httpx

log = logging.getLogger(__name__)

MANTER = "30m"           # o modelo fica carregado (~1,2 GB de RAM) enquanto você conversa
TEMPO_LIMITE = 1.5       # s por pergunta (carregar frio levou 0,9 s; quente, 70 ms)
MINIMO = 0.35            # nota mínima (medido: certas a partir de 0,38; sem relação até 0,58: filtra pouco, e tudo bem)
LOTE = 32
ESPERA_SEM_MODELO = 600  # s sem tentar de novo quando o modelo não foi baixado
ESPERA_FALHA = 30        # s sem tentar depois de o Ollama não responder


def _normalizado(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _codificar(v: list[float]) -> str:
    return base64.b64encode(array("f", v).tobytes()).decode("ascii")


def _decodificar(s: str) -> list[float]:
    a = array("f")
    a.frombytes(base64.b64decode(s))
    return list(a)


class Vetores:
    def __init__(self, modelo: str, arquivo: Path | None, base_url: str = "http://127.0.0.1:11434",
                 http: httpx.Client | None = None, pausado: Callable[[], bool] = lambda: False,
                 em_fundo: Callable[[Callable[[], None]], None] | None = None,
                 relogio: Callable[[], float] = time.monotonic) -> None:
        self.modelo = modelo
        self.arquivo = arquivo
        self.http = http or httpx.Client(base_url=base_url, timeout=60)
        self.pausado = pausado  # no modo jogo: só palavras (não gasta processador nem RAM)
        self.em_fundo = em_fundo or (lambda f: threading.Thread(target=f, daemon=True, name="vetores").start())
        self.relogio = relogio
        self._vetores: dict[str, list[float]] = {}
        self._trava = threading.Lock()
        self._calculando = False
        self._parado_ate = 0.0
        self._ler()

    # ----- arquivo -----

    def _ler(self) -> None:
        if not self.arquivo or not self.arquivo.exists():
            return
        try:
            d = json.loads(self.arquivo.read_text(encoding="utf-8"))
            if d.get("modelo") == self.modelo:
                self._vetores = {str(t): _decodificar(v) for t, v in d.get("vetores", {}).items()}
        except Exception as e:
            log.warning("vetores da memória ilegíveis (%s); recalculo.", e)
            self._vetores = {}

    def _salvar(self) -> None:
        if not self.arquivo:
            return
        try:
            tmp = self.arquivo.with_name(self.arquivo.name + ".tmp")
            tmp.write_text(json.dumps({"modelo": self.modelo, "vetores": {t: _codificar(v) for t, v in
                                                                           self._vetores.items()}}), encoding="utf-8")
            tmp.replace(self.arquivo)
        except OSError as e:
            log.warning("não consegui gravar os vetores da memória (%s).", e)

    # ----- Ollama -----

    def _disponivel(self) -> bool:
        return bool(self.modelo) and self.relogio() >= self._parado_ate and not self.pausado()

    def _pedir(self, textos: list[str], tempo_limite: float | None = None) -> list[list[float]] | None:
        try:
            r = self.http.post("/api/embed", json={"model": self.modelo, "input": textos, "keep_alive": MANTER,
                                                   "options": {"num_gpu": 0}},
                               timeout=tempo_limite or 60)
            if r.status_code == 404:
                log.info("modelo de embeddings %s não está no Ollama; memória só por palavras.", self.modelo)
                self._parado_ate = self.relogio() + ESPERA_SEM_MODELO
                return None
            r.raise_for_status()
            return [_normalizado(v) for v in r.json()["embeddings"]]
        except httpx.TimeoutException:
            log.info("embeddings demoraram mais de %.1fs; desta vez só palavras.", tempo_limite or 60)
            return None
        except Exception as e:
            log.info("embeddings indisponíveis (%s); só palavras por %ds.", e, ESPERA_FALHA)
            self._parado_ate = self.relogio() + ESPERA_FALHA
            return None

    # ----- uso -----

    def preparar(self, textos: list[str]) -> None:
        """Calcula (em segundo plano) os vetores que faltam e esquece os de lembranças apagadas."""
        if not self.modelo:
            return
        textos = list(dict.fromkeys(textos))
        with self._trava:
            if self._calculando:
                return
            self._calculando = True
        self.em_fundo(lambda: self._calcular(textos))

    def _calcular(self, textos: list[str]) -> None:
        try:
            with self._trava:
                mudou = set(self._vetores) - set(textos)
                for t in mudou:
                    del self._vetores[t]
                faltam = [t for t in textos if t not in self._vetores]
            for i in range(0, len(faltam), LOTE):
                if not self._disponivel():
                    break
                lote = faltam[i:i + LOTE]
                vetores = self._pedir(lote)
                if vetores is None:
                    break
                with self._trava:
                    self._vetores.update(zip(lote, vetores))
                mudou = True
            if mudou:
                with self._trava:
                    self._salvar()
        finally:
            with self._trava:
                self._calculando = False

    def parecidas(self, pergunta: str, textos: list[str], n: int = 3, minimo: float = MINIMO) -> list[str]:
        """As lembranças (dentre textos) mais parecidas com a pergunta no sentido, da mais para a menos."""
        if not self._disponivel() or not textos:
            return []
        with self._trava:
            conhecidos = {t: self._vetores[t] for t in textos if t in self._vetores}
        faltam = len(conhecidos) < len(set(textos))
        notas = []
        if conhecidos:
            vp = self._pedir([pergunta], TEMPO_LIMITE)
            if vp is not None:
                notas = sorted(((sum(a * b for a, b in zip(vp[0], v)), t) for t, v in conhecidos.items()),
                               reverse=True)
        if faltam:
            self.preparar(textos)  # a lembrança nova entra na próxima pergunta
        return [t for nota, t in notas[:n] if nota >= minimo]
