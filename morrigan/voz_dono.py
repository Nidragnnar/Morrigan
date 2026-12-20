"""Voz do dono: a Morrigan aprende a voz de quem usa e ignora as outras (TV, vídeo, visita, o próprio eco).

Cada fala vira uma "impressão" de 256 números (modelo WeSpeaker ResNet34, VoxCeleb, CC BY 4.0, no
processador). A impressão de quem ela conhece é a média de 3 gravações, guardada em voz_dono.json.
Não é senha: sem modelo, sem voz aprendida ou com qualquer erro, ela ouve todo mundo.

O cálculo das características (fbank) segue o voice_id.py do OpenUltron (Apache 2.0)."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import urllib.request
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

import numpy as np

log = logging.getLogger(__name__)

SR = 16000
QUADRO = 480            # 30 ms, o mesmo quadro do microfone
DIMENSAO = 256          # números de uma impressão (o que o modelo devolve)
VOZ_MINIMA = 1.0        # s de voz para julgar; menos ("sim", "para", "Morrigan") passa sem julgar
VOZ_APRENDER = 1.5      # s de voz em cada gravação para aprender
MAXIMO = 4.0            # s de voz usados (mais não melhora e custa mais)
COERENCIA_MINIMA = 0.40  # gravações muito diferentes entre si (barulho, outra pessoa): não grava
ARQUIVO = "voz_dono.json"
MODELO = Path(__file__).resolve().parent.parent / "vozes" / "voxceleb_resnet34_LM.onnx"
URL = ("https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM"
       "/resolve/main/voxceleb_resnet34_LM.onnx")
SHA256 = "7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068"
TAMANHO_MAXIMO = 64 * 2**20  # o modelo tem 26,5 MB: mais que isso não é ele
# Frases para aprender (ela fala, você repete): têm o nome e sons variados.
FRASES = ("Morrigan, como vai estar o tempo amanhã de manhã?",
          "Morrigan, abre o navegador e procura uma receita de bolo de cenoura.",
          "Morrigan, me lembra daqui a dez minutos de beber água.")


# ---------------------------------------------------------------- características

@lru_cache(maxsize=1)
def _banco_mel() -> np.ndarray:
    """80 filtros triangulares na escala mel sobre 256 faixas da FFT (20 Hz a 8 kHz), como o Kaldi."""
    def mel(f):
        return 1127.0 * np.log(1.0 + np.asarray(f) / 700.0)
    bordas = np.linspace(mel(20.0), mel(SR / 2), 82)
    faixas = mel(np.arange(256) * SR / 512)
    baixo, meio, alto = bordas[:-2, None], bordas[1:-1, None], bordas[2:, None]
    return np.maximum(0.0, np.minimum((faixas - baixo) / (meio - baixo), (alto - faixas) / (alto - meio)))


def caracteristicas(audio: np.ndarray) -> np.ndarray:
    """(quadros, 80): log-mel de 25 ms a cada 10 ms, centrado na média (o que o modelo espera)."""
    x = audio.astype(np.float64) * 32768.0
    n = 1 + (len(x) - 400) // 160
    q = x[np.arange(400)[None, :] + 160 * np.arange(n)[:, None]]
    q -= q.mean(axis=1, keepdims=True)
    q[:, 1:] -= 0.97 * q[:, :-1].copy()
    q[:, 0] *= 0.03
    janela = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(400) / 399)) ** 0.85
    potencia = np.abs(np.fft.rfft(q * janela, 512)) ** 2
    f = np.log(np.maximum(potencia[:, :256] @ _banco_mel().T, 1.19e-7))
    return (f - f.mean(axis=0)).astype(np.float32)


def _detector_padrao() -> Callable[[np.ndarray], float] | None:
    from .ouvido import _novo_continuo
    return _novo_continuo()


def so_voz(audio: np.ndarray, fabrica: Callable[[], Callable[[np.ndarray], float] | None] | None
           = _detector_padrao) -> np.ndarray:
    """Só os quadros com voz (Silero; sem ele, os mais altos), até MAXIMO segundos."""
    n = len(audio) // QUADRO
    if n == 0:
        return np.zeros(0, np.float32)
    quadros = audio[:n * QUADRO].reshape(n, QUADRO).astype(np.float32)
    prob = None
    if fabrica is not None:
        try:
            prob = fabrica()
        except Exception as e:
            log.warning("voz do dono: detector de voz indisponível (%s)", e)
    if prob is not None:
        try:
            voz = np.array([prob(q * 32768.0) > 0.5 for q in quadros])
        except Exception as e:
            log.warning("voz do dono: detector de voz falhou (%s): pelo volume", e)
            prob = None
    if prob is None:  # pelo volume: quadros acima de 15% do mais alto
        rms = np.sqrt((quadros.astype(np.float64) ** 2).mean(axis=1))
        voz = rms > max(0.15 * float(rms.max()), 1e-4)
    escolhidos = quadros[voz][:int(MAXIMO * SR) // QUADRO]
    return escolhidos.reshape(-1) if len(escolhidos) else np.zeros(0, np.float32)


class Impressor:
    """Impressão da voz de uma fala (vetor de tamanho 1), pelo modelo no processador."""

    def __init__(self, modelo: Path = MODELO) -> None:
        self.modelo = Path(modelo)
        self._sessao = None
        self._trava = threading.Lock()

    @property
    def disponivel(self) -> bool:
        return self.modelo.exists()

    def _carregar(self):
        with self._trava:
            if self._sessao is None:
                import onnxruntime as ort
                op = ort.SessionOptions()
                op.intra_op_num_threads = 2  # o Whisper usa o resto do processador
                self._sessao = ort.InferenceSession(str(self.modelo), op, providers=["CPUExecutionProvider"])
            return self._sessao

    def impressao(self, audio: np.ndarray, minimo: float = VOZ_MINIMA) -> np.ndarray | None:
        """None: menos de `minimo` segundos de voz (não dá para julgar)."""
        voz = so_voz(audio)
        if len(voz) < minimo * SR:
            return None
        saida = self._carregar().run(None, {"feats": caracteristicas(voz)[None]})[0][0]
        return saida / np.linalg.norm(saida)


# ---------------------------------------------------------------- quem ela atende

@dataclass(frozen=True)
class Julgamento:
    aceita: bool
    nota: float | None = None  # None: não julgou (desligada ou fala curta)
    nome: str = ""             # a voz conhecida mais parecida


def _normal(nome: str) -> str:
    from .texto import normalizar
    return normalizar(nome)


class VozDono:
    def __init__(self, cfg, pasta: Path, impressor: Impressor | None = None) -> None:
        self.cfg = cfg
        self.arquivo = Path(pasta) / ARQUIVO
        self.impressor = impressor or Impressor()
        self._trava = threading.Lock()
        self._ultimas: deque[dict] = deque(maxlen=10)
        self._fundo: ThreadPoolExecutor | None = None

    # ----- arquivo -----

    def _ler(self) -> list[dict]:
        try:
            dados = json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        lista = dados.get("vozes") if isinstance(dados, dict) else None
        if not isinstance(lista, list):
            return []
        boas = []
        for v in lista:
            if not isinstance(v, dict) or not isinstance(v.get("nome"), str) or not v["nome"].strip():
                continue
            vetor = v.get("vetor")
            if (not isinstance(vetor, list) or len(vetor) != DIMENSAO
                    or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in vetor)):
                continue
            a = np.asarray(vetor, np.float64)
            norma = float(np.linalg.norm(a))
            if not np.isfinite(norma) or norma == 0:
                continue
            boas.append({"nome": v["nome"].strip()[:40], "vetor": a / norma,
                         "criada": str(v.get("criada", "")), "coerencia": v.get("coerencia")})
        return boas

    def _gravar(self, vozes: list[dict]) -> None:
        if not vozes:
            self.arquivo.unlink(missing_ok=True)
            return
        dados = {"vozes": [{"nome": v["nome"], "criada": v["criada"], "coerencia": v["coerencia"],
                            "vetor": [round(float(x), 6) for x in v["vetor"]]} for v in vozes]}
        tmp = self.arquivo.with_name(ARQUIVO + ".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.arquivo)

    def vozes(self) -> list[dict]:
        with self._trava:
            return [{"nome": v["nome"], "criada": v["criada"], "coerencia": v["coerencia"]} for v in self._ler()]

    @property
    def ativo(self) -> bool:
        if not self.cfg.voz_dono_ligado or not self.impressor.disponivel:
            return False
        with self._trava:
            return bool(self._ler())

    # ----- julgar -----

    def julgar(self, audio: np.ndarray, onde: str = "") -> Julgamento:
        """Aceita, a não ser que esteja ligada e a fala seja claramente de outra voz."""
        j = Julgamento(True)
        try:
            if self.ativo:
                imp = self.impressor.impressao(audio)
                if imp is not None:
                    with self._trava:
                        vozes = self._ler()
                    notas = [(float(imp @ v["vetor"]), v["nome"]) for v in vozes]
                    if notas:
                        nota, nome = max(notas)
                        j = Julgamento(nota >= self.cfg.voz_dono_limite, round(nota, 3), nome)
                        log.info("voz do dono (%s): %.2f %s (limite %.2f)", onde or "?", nota,
                                 nome if j.aceita else "voz de fora", self.cfg.voz_dono_limite)
        except Exception as e:  # um modelo quebrado nunca deixa a Morrigan surda
            log.warning("voz do dono falhou (%s): ouvindo todo mundo", e)
            j = Julgamento(True)
        if j.nota is not None:
            with self._trava:
                self._ultimas.append({"hora": time.strftime("%H:%M:%S"), "nota": j.nota, "aceita": j.aceita,
                                      "onde": onde, "nome": j.nome})
        return j

    def julgar_em_fundo(self, audio: np.ndarray, onde: str = "") -> Future:
        """Começa a julgar enquanto o Whisper reconhece (os dois juntos, não um depois do outro)."""
        with self._trava:
            if self._fundo is None:
                self._fundo = ThreadPoolExecutor(max_workers=1, thread_name_prefix="voz-dono")
        return self._fundo.submit(self.julgar, audio, onde)

    def aquecer(self) -> None:
        """Carrega o modelo na abertura (~0,3 s), para não atrasar a primeira fala julgada."""
        try:
            carregar = getattr(self.impressor, "_carregar", None)
            if self.ativo and carregar is not None:
                carregar()
        except Exception as e:
            log.warning("voz do dono: o modelo não carregou (%s)", e)

    def ultimas(self) -> list[dict]:
        with self._trava:
            return list(self._ultimas)

    # ----- aprender e esquecer -----

    def aprender(self, nome: str, audios: list[np.ndarray]) -> tuple[bool, float | None, str]:
        """(gravou, coerência, motivo de não ter gravado)."""
        imps = [self.impressor.impressao(a, minimo=VOZ_APRENDER) for a in audios]
        if len(imps) < 2 or any(i is None for i in imps):
            return False, None, "Uma das gravações ficou curta demais."
        coerencia = 1.0
        for i, imp in enumerate(imps):
            resto = np.mean([x for k, x in enumerate(imps) if k != i], axis=0)
            coerencia = min(coerencia, float(imp @ (resto / np.linalg.norm(resto))))
        if coerencia < COERENCIA_MINIMA:
            return False, round(coerencia, 3), "As gravações ficaram diferentes entre si."
        media = np.mean(imps, axis=0)
        nome = " ".join(nome.split())[:40] or "Você"
        with self._trava:
            vozes = [v for v in self._ler() if _normal(v["nome"]) != _normal(nome)]
            vozes.append({"nome": nome, "vetor": media / np.linalg.norm(media),
                          "criada": time.strftime("%Y-%m-%d %H:%M"), "coerencia": round(coerencia, 3)})
            self._gravar(vozes)
        log.info("voz do dono: aprendi a voz de %s (coerência %.2f)", nome, coerencia)
        return True, round(coerencia, 3), ""

    def esquecer(self, nome: str | None = None) -> int:
        """Esquece uma voz pelo nome, ou todas (None). Devolve quantas."""
        with self._trava:
            vozes = self._ler()
            ficam = [] if nome is None else [v for v in vozes if _normal(v["nome"]) != _normal(nome)]
            if len(ficam) != len(vozes):
                self._gravar(ficam)
            return len(vozes) - len(ficam)


# ---------------------------------------------------------------- baixar o modelo

def _sha(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def baixar_modelo(destino: Path = MODELO, url: str = URL, sha: str = SHA256,
                  abrir=urllib.request.urlopen) -> bool:
    """Baixa o modelo (26,5 MB) e confere a assinatura. True: está lá e é o certo."""
    destino = Path(destino)
    parte = destino.with_name(destino.name + ".part")
    try:
        if destino.exists() and _sha(destino) == sha:
            return True
        destino.parent.mkdir(parents=True, exist_ok=True)
        with abrir(url, timeout=60) as r, open(parte, "wb") as f:
            total = 0
            for bloco in iter(lambda: r.read(1 << 20), b""):
                total += len(bloco)
                if total > TAMANHO_MAXIMO:
                    raise ValueError("arquivo grande demais")
                f.write(bloco)
        if _sha(parte) != sha:
            log.warning("voz do dono: o modelo baixado não bate com a assinatura")
            parte.unlink(missing_ok=True)
            return False
        parte.replace(destino)
        return True
    except Exception as e:
        log.warning("voz do dono: não consegui baixar o modelo (%s)", e)
        parte.unlink(missing_ok=True)
        return False
