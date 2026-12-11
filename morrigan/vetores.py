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
import statistics
import threading
import time
from array import array
from pathlib import Path
from typing import Callable

import httpx

from .memoria import _palavras

log = logging.getLogger(__name__)

MANTER = "30m"           # o modelo fica carregado (~1,2 GB de RAM) enquanto você conversa
TEMPO_LIMITE = 1.5       # s por pergunta (carregar frio levou 0,9 s; quente, 70 ms)
MINIMO = 0.40            # nota mínima, e também acima da média + DESVIOS (medido: notas sem relação chegam a 0,6)
DESVIOS = 1.5            # corte relativo: 15 de 20 certas e 0,4 lembrança a mais por frase de conversa sem relação
POUCAS = 8               # abaixo disso, sem corte relativo
LOTE = 8                 # pequeno: uma pergunta não espera muito atrás do cálculo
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
        self._alvo: list[str] = []   # as lembranças de agora (o cálculo em andamento segue esta lista)
        self._pendente = False
        self._carregado = False      # o modelo está na RAM do Ollama (para descarregar no modo jogo)
        self._parado_ate = 0.0
        self._ler()

    # ----- arquivo -----

    def _ler(self) -> None:
        if not self.arquivo or not self.arquivo.exists():
            return
        try:
            d = json.loads(self.arquivo.read_text(encoding="utf-8"))
            if d.get("modelo") == self.modelo:
                vetores = {str(t): _decodificar(v) for t, v in d.get("vetores", {}).items()}
                if len({len(v) for v in vetores.values()}) <= 1:  # tamanhos diferentes: veio de outro modelo
                    self._vetores = vetores
        except Exception as e:
            log.warning("vetores da memória ilegíveis (%s); recalculo.", e)
            self._vetores = {}

    def _salvar(self) -> None:
        if not self.arquivo:
            return
        try:
            if not self._vetores:  # sem lembranças: nenhum texto fica no disco
                self.arquivo.unlink(missing_ok=True)
                return
            tmp = self.arquivo.with_name(self.arquivo.name + ".tmp")
            tmp.write_text(json.dumps({"modelo": self.modelo, "vetores": {t: _codificar(v) for t, v in
                                                                           self._vetores.items()}}), encoding="utf-8")
            tmp.replace(self.arquivo)
        except OSError as e:
            log.warning("não consegui gravar os vetores da memória (%s).", e)

    # ----- Ollama -----

    def _disponivel(self) -> bool:
        if not self.modelo:
            return False
        if self.pausado():
            if self._carregado:  # modo jogo: devolve a RAM agora (não espera os 30 min)
                self._carregado = False
                self._chamar_fundo(self._descarregar)
            return False
        return self.relogio() >= self._parado_ate

    def _descarregar(self) -> None:
        try:
            self.http.post("/api/embed", json={"model": self.modelo, "input": [], "keep_alive": 0}, timeout=5)
        except Exception as e:
            log.info("não consegui descarregar o modelo de embeddings (%s).", e)

    def _pedir(self, textos: list[str], tempo_limite: float | None = None) -> list[list[float]] | None:
        try:
            r = self.http.post("/api/embed", json={"model": self.modelo, "input": textos, "keep_alive": MANTER,
                                                   "options": {"num_gpu": 0}},
                               timeout=httpx.Timeout(tempo_limite or 60, connect=0.5))
            if r.status_code == 404:
                log.info("modelo de embeddings %s não está no Ollama; memória só por palavras.", self.modelo)
                self._parado_ate = self.relogio() + ESPERA_SEM_MODELO
                return None
            r.raise_for_status()
            vetores = [_normalizado([float(x) for x in v]) for v in r.json()["embeddings"]]
            if len(vetores) != len(textos) or len({len(v) for v in vetores}) > 1:
                raise ValueError(f"{len(vetores)} vetores para {len(textos)} textos")
            self._carregado = True
            return vetores
        except httpx.TimeoutException:
            log.info("embeddings demoraram mais de %.1fs; só palavras por %ds.", tempo_limite or 60, ESPERA_FALHA)
            self._parado_ate = self.relogio() + ESPERA_FALHA  # Ollama parado ou travado: não paga a espera toda vez
            return None
        except Exception as e:
            log.info("embeddings indisponíveis (%s); só palavras por %ds.", e, ESPERA_FALHA)
            self._parado_ate = self.relogio() + ESPERA_FALHA
            return None

    # ----- uso -----

    def _chamar_fundo(self, f: Callable[[], None]) -> bool:
        try:
            self.em_fundo(f)
            return True
        except Exception as e:
            log.warning("vetores: não consegui rodar em segundo plano (%s).", e)
            return False

    def preparar(self, textos: list[str]) -> None:
        """Esquece na hora (e no disco) os vetores de lembranças apagadas; calcula em segundo plano os que faltam."""
        if not self.modelo:
            return
        textos = list(dict.fromkeys(textos))
        with self._trava:
            self._alvo = textos
            fora = set(self._vetores) - set(textos)
            for t in fora:
                del self._vetores[t]
            if fora:
                self._salvar()  # "esquece tudo": nenhum texto apagado fica em memoria.json.vetores
            if self._calculando:
                self._pendente = True  # o cálculo em andamento repete com a lista nova
                return
            if all(t in self._vetores for t in textos):
                return
            self._calculando = True
        if not self._chamar_fundo(self._calcular):
            with self._trava:
                self._calculando = False

    def _calcular(self) -> None:
        try:
            while True:
                with self._trava:
                    self._pendente = False
                    faltam = [t for t in self._alvo if t not in self._vetores]
                mudou = False
                for i in range(0, len(faltam), LOTE):
                    if not self._disponivel():
                        break
                    lote = faltam[i:i + LOTE]
                    vetores = self._pedir(lote)
                    if vetores is None:
                        break
                    with self._trava:
                        vale = set(self._alvo)  # apagada enquanto calculava: não volta
                        self._vetores.update((t, v) for t, v in zip(lote, vetores) if t in vale)
                    mudou = True
                with self._trava:
                    if mudou:
                        self._salvar()
                    if not self._pendente:
                        return
        finally:
            with self._trava:
                self._calculando = False

    def parecidas(self, pergunta: str, textos: list[str], n: int = 3, minimo: float = MINIMO) -> list[str]:
        """As lembranças (dentre textos) mais parecidas com a pergunta no sentido, da mais para a menos."""
        if not textos or len(pergunta.split()) < 2 or not _palavras(pergunta) or not self._disponivel():
            return []  # "oi", "obrigado": nada a buscar
        with self._trava:
            calculando = self._calculando
            conhecidos = {t: self._vetores[t] for t in textos if t in self._vetores}
        if len(conhecidos) < len(set(textos)):
            self.preparar(textos)  # a lembrança nova entra numa próxima pergunta
        if calculando or not conhecidos:
            return []  # o Ollama atende um pedido por vez: não espera atrás do cálculo
        vp = self._pedir([pergunta], TEMPO_LIMITE)
        if vp is None:
            return []
        notas = [(sum(a * b for a, b in zip(vp[0], v)), t) for t, v in conhecidos.items() if len(v) == len(vp[0])]
        if not notas:
            return []
        valores = [x for x, _ in notas]
        corte = minimo
        if len(valores) >= POUCAS:  # com poucas lembranças a média não diz nada: só a nota mínima
            corte = max(minimo, statistics.fmean(valores) + DESVIOS * statistics.pstdev(valores))
        return [t for nota, t in sorted(notas, reverse=True)[:n] if nota >= corte - 1e-9]
