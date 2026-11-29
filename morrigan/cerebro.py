"""Conversa e interpretação de frases livres pelo modelo local (Ollama)."""

from __future__ import annotations

import json
import logging
from datetime import datetime

import httpx

from .comandos import ACOES, Comando
from .config import Config

log = logging.getLogger(__name__)

SISTEMA = """Você é Morrigan, assistente de voz no PC do usuário (Windows), em português do Brasil.
Responda SEMPRE em JSON. Se a frase pedir uma ação no PC, escolha "acao" entre:
{acoes}
e preencha "alvo" (nome do programa, pasta ou termo de busca) e "valor" (número de 0 a 100, se houver).
Se for conversa ou pergunta, use "acao": "conversa" e escreva em "resposta" uma resposta falada,
curta (1 a 2 frases), natural, sem listas, sem emojis e sem markdown.
Se não souber algo atual (notícias, clima), diga que ainda não tem acesso a isso.
Não invente fatos: se não tiver certeza, diga que não sabe.
Agora são {agora}."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "acao": {"type": "string", "enum": [*ACOES, "conversa"]},
        "alvo": {"type": "string"},
        "valor": {"type": "integer"},
        "resposta": {"type": "string"},
    },
    "required": ["acao", "resposta"],
}


class Cerebro:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.historico: list[dict] = []
        self.http = httpx.Client(base_url=cfg.ollama_url, timeout=90)

    def disponivel(self) -> bool:
        try:
            return self.http.get("/api/tags").status_code == 200
        except httpx.HTTPError:
            return False

    def pensar(self, frase: str) -> tuple[Comando | None, str]:
        """Devolve (comando, resposta falada). Comando None = só conversa."""
        agora = datetime.now().strftime("%A, %d/%m/%Y, %H:%M")
        msgs = [{"role": "system", "content": SISTEMA.format(acoes=", ".join(ACOES), agora=agora)}]
        msgs += self.historico[-6:]
        msgs.append({"role": "user", "content": frase})
        r = self.http.post("/api/chat", json={
            "model": self.cfg.ollama_modelo, "messages": msgs, "stream": False,
            "think": False, "format": ESQUEMA, "options": {"temperature": 0.3},
            "keep_alive": "30m",
        })
        r.raise_for_status()
        bruto = r.json()["message"]["content"]
        try:
            d = json.loads(bruto)
        except json.JSONDecodeError:
            log.warning("Resposta fora do formato: %r", bruto)
            return None, "Desculpe, me confundi. Pode repetir?"
        resposta = str(d.get("resposta", "")).strip()
        self.historico += [{"role": "user", "content": frase},
                           {"role": "assistant", "content": bruto}]
        acao = d.get("acao", "conversa")
        if acao in ACOES:
            return Comando(acao, str(d.get("alvo") or ""), d.get("valor")), resposta
        return None, resposta or "Não entendi. Pode repetir?"

    def aquecer(self) -> None:
        """Carrega o modelo na placa antes da primeira pergunta."""
        try:
            self.http.post("/api/generate", json={"model": self.cfg.ollama_modelo, "keep_alive": "30m"})
        except httpx.HTTPError:
            pass
