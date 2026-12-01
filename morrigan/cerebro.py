"""Conversa e interpretação de frases livres pelo modelo local (Ollama)."""

from __future__ import annotations

import json
import logging
import re
from typing import Callable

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

# A ordem importa: o cérebro escreve nesta ordem, e a resposta vem logo depois da ação
# para a Morrigan começar a falar uma conversa o quanto antes.
ESQUEMA = {
    "type": "object",
    "properties": {
        "acao": {"type": "string", "enum": [*ACOES, "conversa"]},
        "resposta": {"type": "string"},
        "alvo": {"type": "string"},
        "valor": {"type": "integer"},
    },
    "required": ["acao", "resposta", "alvo"],
}


class LeitorResposta:
    """Lê o JSON do cérebro em pedaços, enquanto ele é escrito, e solta as frases de "resposta"
    assim que ficam completas — só quando "acao" é "conversa" (comandos não são falados aqui).

    Uso: leitor.alimentar(pedaco) devolve frases prontas; leitor.terminar() devolve o resto."""

    _FIM_FRASE = re.compile(r"(?<=[.!?…])\s+")
    MIN_PRIMEIRO_TRECHO = 30  # caracteres antes da vírgula para valer a pena começar a falar

    def __init__(self) -> None:
        self.bruto = ""
        self.acao: str | None = None
        self._inicio_resposta: int | None = None  # posição logo depois de "resposta": "
        self._lido = 0          # quanto do texto da resposta já foi decodificado
        self._texto = ""        # resposta decodificada até agora
        self._entregue = 0      # quanto de _texto já virou frase
        self._fechou = False

    def _decodificar(self) -> None:
        """Avança no texto da resposta, tratando escapes do JSON (\\" \\n \\uXXXX)."""
        s, i = self.bruto, self._inicio_resposta + self._lido
        while i < len(s):
            c = s[i]
            if c == "\\":
                if i + 1 >= len(s):
                    break  # escape cortado no meio: espera o próximo pedaço
                n = s[i + 1]
                if n == "u":
                    if i + 6 > len(s):
                        break
                    try:
                        self._texto += chr(int(s[i + 2:i + 6], 16))
                    except ValueError:
                        pass
                    i += 6
                else:
                    self._texto += {"n": " ", "t": " ", "r": " "}.get(n, n)
                    i += 2
            elif c == '"':
                self._fechou = True
                i += 1
                break
            else:
                self._texto += c
                i += 1
        self._lido = i - self._inicio_resposta

    def alimentar(self, pedaco: str) -> list[str]:
        self.bruto += pedaco
        if self.acao is None:
            m = re.search(r'"acao"\s*:\s*"([^"]*)"', self.bruto)
            if m:
                self.acao = m.group(1)
        if self.acao != "conversa":
            return []
        if self._inicio_resposta is None:
            m = re.search(r'"resposta"\s*:\s*"', self.bruto)
            if not m:
                return []
            self._inicio_resposta = m.end()
        if not self._fechou:
            self._decodificar()
        pendente = self._texto[self._entregue:]
        partes = self._FIM_FRASE.split(pendente)
        if len(partes) <= 1:
            # Primeira fala: não espera a frase inteira se já houver um trecho bom até uma vírgula.
            if self._entregue == 0 and not self._fechou:
                virgula = pendente.find(", ", self.MIN_PRIMEIRO_TRECHO)
                if virgula > 0:
                    self._entregue = virgula + 2
                    return [pendente[:virgula + 1].strip()]
            return []
        prontas = [p.strip() for p in partes[:-1] if p.strip()]
        self._entregue += len(pendente) - len(partes[-1])
        return prontas

    def terminar(self) -> list[str]:
        """O que sobrou da resposta (a última frase, sem pontuação depois)."""
        if self.acao != "conversa":
            return []
        resto = self._texto[self._entregue:].strip()
        self._entregue = len(self._texto)
        return [resto] if resto else []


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

    def _pedido(self, frase: str, fatos: list[str] | None, fluxo: bool) -> dict:
        sistema = SISTEMA.format(acoes=",".join(ACOES))
        if fatos:
            sistema += "\nO que o usuário te contou (fala dele, em 1ª pessoa): " + " | ".join(fatos)
        msgs = [{"role": "system", "content": sistema}, *self.historico[-6:], {"role": "user", "content": frase}]
        return {"model": self.cfg.ollama_modelo, "messages": msgs, "stream": fluxo, "think": False,
                "format": ESQUEMA, "options": {"temperature": 0.3}, "keep_alive": "30m"}

    def pensar(self, frase: str, fatos: list[str] | None = None) -> tuple[Comando | None, str]:
        """Devolve (comando, resposta falada). Comando None = só conversa.

        fatos: o que o usuário pediu para guardar ("Meu nome é ...", "Eu gosto de ...")."""
        r = self.http.post("/api/chat", json=self._pedido(frase, fatos, fluxo=False))
        r.raise_for_status()
        return self._resultado(frase, r.json()["message"]["content"])

    def pensar_em_fluxo(self, frase: str, fatos: list[str] | None = None,
                        ao_falar: Callable[[str], None] = lambda f: None) -> tuple[Comando | None, str]:
        """Como pensar(), mas chama ao_falar(frase) para cada frase da conversa assim que ela
        fica pronta, enquanto o cérebro ainda escreve o resto. Comandos não são falados aqui."""
        leitor = LeitorResposta()
        with self.http.stream("POST", "/api/chat", json=self._pedido(frase, fatos, fluxo=True)) as r:
            r.raise_for_status()
            for linha in r.iter_lines():
                if not linha:
                    continue
                d = json.loads(linha)
                for f in leitor.alimentar(d.get("message", {}).get("content", "")):
                    ao_falar(f)
                if d.get("done"):
                    break
        for f in leitor.terminar():
            ao_falar(f)
        return self._resultado(frase, leitor.bruto)

    def _resultado(self, frase: str, bruto: str) -> tuple[Comando | None, str]:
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
