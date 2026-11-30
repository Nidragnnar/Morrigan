"""Conversa e interpretação de frases livres pelo modelo local (Ollama)."""

from __future__ import annotations

import json
import logging

import httpx

from .comandos import ACOES, Comando
from .config import Config

log = logging.getLogger(__name__)

# Curto de propósito: modelos como a Qwen 3.5 relêem todo o texto a cada pergunta.
SISTEMA = """Você é Morrigan, assistente de voz do PC, em português do Brasil. Responda em JSON.
Pedido de ação: "acao" em [{acoes}], "alvo" = programa, pasta ou busca ("" se não houver).
Ex.: "abre o de mensagem, o discord" -> abrir, "discord".
Senão: "acao" "conversa" e "resposta" falada curta (1-2 frases, sem listas).
Em "conversa" nunca diga que vai fazer algo no PC. Frase sem sentido: peça para repetir.
Clima, cotações e notícias: use as ações "clima", "cotacao" (alvo USD, EUR ou BTC) e "noticias". Não invente; se não souber, diga."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "acao": {"type": "string", "enum": [*ACOES, "conversa"]},
        "alvo": {"type": "string"},
        "valor": {"type": "integer"},
        "resposta": {"type": "string"},
    },
    "required": ["acao", "alvo", "resposta"],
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

    def pensar(self, frase: str, fatos: list[str] | None = None) -> tuple[Comando | None, str]:
        """Devolve (comando, resposta falada). Comando None = só conversa.

        fatos: o que o usuário pediu para guardar ("Meu nome é ...", "Eu gosto de ...")."""
        sistema = SISTEMA.format(acoes=",".join(ACOES))
        if fatos:
            sistema += "\nO que o usuário te contou (fala dele, em 1ª pessoa): " + " | ".join(fatos)
        msgs = [{"role": "system", "content": sistema}]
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

    def tarefa(self, instrucao: str, texto: str) -> str:
        """Texto livre (sem JSON): traduzir, resumir... sobre um texto dado."""
        r = self.http.post("/api/chat", json={
            "model": self.cfg.ollama_modelo, "stream": False, "think": False,
            "options": {"temperature": 0.2}, "keep_alive": "30m",
            "messages": [
                {"role": "system", "content": instrucao + " Responda só com o resultado, sem comentários, sem markdown."},
                {"role": "user", "content": texto[:6000]},
            ],
        })
        r.raise_for_status()
        return r.json()["message"]["content"].strip()

    def aquecer(self) -> None:
        """Carrega o modelo na placa antes da primeira pergunta."""
        try:
            self.http.post("/api/generate", json={"model": self.cfg.ollama_modelo, "keep_alive": "30m"})
        except httpx.HTTPError:
            pass
