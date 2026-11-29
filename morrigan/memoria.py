"""Fatos que o usuário pediu para a Morrigan guardar (salvos em memoria.json)."""

from __future__ import annotations

import json
import logging
import re
import threading
from datetime import datetime
from pathlib import Path

from .comandos import normalizar

log = logging.getLogger(__name__)

LIMITE = 40  # o cérebro relê tudo a cada pergunta: lista curta


class Memoria:
    def __init__(self, arquivo: Path | None) -> None:
        self.arquivo = arquivo
        self.fatos: list[dict] = []
        self._trava = threading.Lock()
        if arquivo and arquivo.exists():
            try:
                self.fatos = json.loads(arquivo.read_text(encoding="utf-8"))
            except Exception as e:
                log.warning("memoria.json ilegível (%s); começando vazia.", e)
                arquivo.rename(arquivo.with_suffix(".json.ruim"))

    def _salvar(self) -> None:
        if not self.arquivo:
            return
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.fatos, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.arquivo)

    def textos(self) -> list[str]:
        with self._trava:
            return [f["texto"] for f in self.fatos]

    def adicionar(self, texto: str) -> bool:
        """Guarda o fato. False se já existia igual."""
        texto = texto.strip().rstrip(".")
        if not texto:
            return False
        texto = texto[0].upper() + texto[1:]
        with self._trava:
            if any(normalizar(f["texto"]) == normalizar(texto) for f in self.fatos):
                return False
            # "Meu nome é X" substitui o nome anterior.
            if re.match(r"meu nome e\b", normalizar(texto)):
                self.fatos = [f for f in self.fatos if not re.match(r"meu nome e\b", normalizar(f["texto"]))]
            self.fatos.append({"texto": texto, "quando": datetime.now().isoformat(timespec="seconds")})
            self.fatos = self.fatos[-LIMITE:]
            self._salvar()
            return True

    def esquecer(self, filtro: str) -> list[str]:
        """filtro 'tudo' apaga todos; senão apaga os fatos que contêm o filtro."""
        f = normalizar(filtro)
        with self._trava:
            fora = self.fatos if f == "tudo" else [x for x in self.fatos if f and f in normalizar(x["texto"])]
            self.fatos = [x for x in self.fatos if x not in fora]
            self._salvar()
            return [x["texto"] for x in fora]

    def nome(self) -> str:
        """Nome do usuário, se ele disse 'meu nome é ...'."""
        for t in self.textos():
            m = re.match(r"(?i)meu nome (?:é|e)\s+(.+)$", t.strip())
            if m:
                return m.group(1).strip(" .!")
        return ""
