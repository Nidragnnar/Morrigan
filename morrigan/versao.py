"""Aviso de versão nova: pergunta ao GitHub, no máximo uma vez por dia, qual é a última Release publicada.

Só aparece na tela (notificação, menu do ícone, painel); nunca baixa nem instala nada. Desligado nas
Configurações ([atualizacao] procurar = false), não pergunta nada ao GitHub.
"""

from __future__ import annotations

import json
import logging
import math
import re
import threading
import time
from pathlib import Path
from typing import Callable

import httpx

from . import __version__
from .config import Config

log = logging.getLogger(__name__)

URL = "https://api.github.com/repos/Nidragnnar/Morrigan/releases/latest"
RELEASES = "https://github.com/Nidragnnar/Morrigan/releases"
DIA = 24 * 3600
NOVA_TENTATIVA = 3600  # sem internet (ou GitHub fora do ar): tenta de novo em 1 hora
ESPERA_INICIAL = 120  # não disputa com o carregamento
INTERVALO = 60  # o laço confere a cada minuto (a pergunta ao GitHub, no máximo uma vez por dia)


def numeros(tag) -> tuple[int, int, int] | None:
    """'v0.4.4' -> (0, 4, 4); qualquer outro formato (beta, 'latest') -> None."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", tag) if isinstance(tag, str) else None
    return tuple(int(n) for n in m.groups()) if m else None


def consultar(get=httpx.get) -> tuple[str, str] | None:
    """(versão, página da Release) da última Release publicada; None se algo falhar."""
    try:
        r = get(URL, headers={"User-Agent": "Morrigan", "Accept": "application/vnd.github+json"}, timeout=10)
        r.raise_for_status()
        dados = r.json()
        tag = dados.get("tag_name") if isinstance(dados, dict) else None
        if not numeros(tag):
            log.info("versão nova: resposta sem versão reconhecível (%r)", tag)
            return None
        pagina = dados.get("html_url")
        if not (isinstance(pagina, str) and pagina.startswith(RELEASES + "/")):
            pagina = RELEASES  # link estranho: vai o fixo
        return tag.lstrip("v"), pagina
    except Exception as e:  # sem internet, limite do GitHub, resposta estranha: só no registro
        log.info("versão nova: não consegui conferir (%s)", e)
        return None


class AvisoVersao:
    def __init__(self, cfg: Config, arquivo: Path, avisar: Callable[[str], None], em_jogo: Callable[[], bool],
                 get=httpx.get, agora: Callable[[], float] = time.time,
                 ao_mudar: Callable[[], None] = lambda: None) -> None:
        self.cfg, self.arquivo, self.avisar, self.em_jogo = cfg, arquivo, avisar, em_jogo
        self.ao_mudar = ao_mudar  # o menu do ícone no Windows só muda se for remontado
        self.get, self.agora = get, agora
        self.estado = self._ler()
        self._parar = threading.Event()
        self._thread: threading.Thread | None = None

    def _ler(self) -> dict:
        try:
            d = json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(d, dict):
            return {}
        limpo = {}
        c = d.get("conferido_em")
        if isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c):  # NaN travaria a conta
            limpo["conferido_em"] = float(d["conferido_em"])
        for k in ("ultima", "pagina", "avisada"):
            if isinstance(d.get(k), str):
                limpo[k] = d[k]
        return limpo

    def _gravar(self) -> None:
        try:
            tmp = self.arquivo.with_name(self.arquivo.name + ".tmp")
            tmp.write_text(json.dumps(self.estado, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.arquivo)
        except OSError as e:
            log.warning("versão nova: não consegui gravar %s (%s)", self.arquivo.name, e)

    @property
    def nova(self) -> tuple[str, str] | None:
        """(versão, página) se saiu uma versão maior que esta e a opção está ligada."""
        e = self.estado  # uma leitura só: a outra thread troca o dicionário inteiro
        ultima = e.get("ultima")
        if not self.cfg.procurar_versao or not numeros(ultima) or numeros(ultima) <= numeros(__version__):
            return None
        pagina = e.get("pagina", "")
        return ultima, pagina if pagina == RELEASES or pagina.startswith(RELEASES + "/") else RELEASES

    def passo(self) -> None:
        if not self.cfg.procurar_versao:
            return
        antes = self.nova
        agora = self.agora()
        conferido = self.estado.get("conferido_em")
        # Uma pergunta por dia; relógio que voltou (conferido no futuro) também confere de novo
        if conferido is None or agora - conferido >= DIA or conferido > agora:
            achou = consultar(self.get)
            novo = dict(self.estado)  # troca tudo de uma vez: o menu (outra thread) nunca lê pela metade
            # Falhou: finge que conferiu há 23 h, para tentar de novo em 1 hora (e não só amanhã).
            novo["conferido_em"] = agora if achou else agora - DIA + NOVA_TENTATIVA
            if achou:
                novo["ultima"], novo["pagina"] = achou
            self.estado = novo
            self._gravar()
        nova = self.nova
        if nova != antes:
            self.ao_mudar()
        if nova and self.estado.get("avisada") != nova[0] and not self.em_jogo():
            self.estado["avisada"] = nova[0]
            self._gravar()
            self.avisar(f"Saiu a Morrigan {nova[0]}. Para baixar, clique no ícone da Morrigan perto do relógio.")

    def _laco(self) -> None:
        if self._parar.wait(ESPERA_INICIAL):
            return
        while True:
            try:
                self.passo()
            except Exception:
                log.exception("versão nova")
            if self._parar.wait(INTERVALO):
                return

    def iniciar(self) -> None:
        self._thread = threading.Thread(target=self._laco, name="versao-nova", daemon=True)
        self._thread.start()

    def parar(self) -> None:
        self._parar.set()
