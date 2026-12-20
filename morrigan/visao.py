"""Olhar a tela: um modelo de visão no Ollama do próprio PC explica o print (a imagem nunca sai do PC).

Medido no PC de desenvolvimento (RX 7600, 8 GB) com o qwen3-vl:4b e telas falsas: ~5 s por pergunta com
a placa livre, mais ~10 s para carregar; com o cliente do League aberto (3 GB da placa) levou 100 a 150 s.
Por isso ela só olha quando sobra placa, tira o cérebro antes e devolve o cérebro depois."""

from __future__ import annotations

import base64
import json
import logging
import re
import threading

import httpx

log = logging.getLogger(__name__)

MODELO = "qwen3-vl:4b"
TAMANHO = int(3.6 * 2**30)   # o qwen3-vl:4b na placa (medido 3,57 GB)
FOLGA = int(1.5 * 2**30)     # contas da imagem e o resto do Windows (estimativa)
LARGURA = 1280               # ~1180 pedaços de imagem: lê texto de 24 px numa tela 1920
SAIDA = 250                  # no máximo isso de resposta: o modelo às vezes desanda a "pensar"
TEMPO = 90                   # s: passou disso, desiste (placa ocupada)
SISTEMA = ("Você é a Morrigan, assistente de voz. Vai receber um print da tela do usuário e a pergunta dele. "
           "Responda em português do Brasil, em no máximo 3 frases curtas para ler em voz alta, sem markdown, "
           "sem listas. Descreva só o que está visível; se não der para ler algo, diga que não deu. Não invente.")


def cabe_na_placa(outros: int, total: int) -> bool:
    """O modelo de visão cabe com o que os outros programas já usam? (total 0 = não sei: tenta)."""
    return total <= 0 or outros + TAMANHO + FOLGA <= total


def placa_livre() -> bool:
    """Lê a placa agora (os mesmos contadores do modo jogo). Sem contador: tenta."""
    from .jogo import memoria_placa, memoria_total_placa
    try:
        return cabe_na_placa(memoria_placa().outros_na_placa, memoria_total_placa())
    except Exception as e:
        log.warning("visão: memória da placa: %s", e)
        return True


def reduzir(img, largura: int = LARGURA):
    if img.width <= largura:
        return img
    return img.resize((largura, round(img.height * largura / img.width)))


def limpar(texto: str) -> str:
    """Tira o "pensamento" e o markdown (a resposta vai para a voz)."""
    texto = re.sub(r"(?s)^.*?</think>", "", texto or "")  # "pensamento" sem a abertura
    texto = re.sub(r"(?s)<think>.*?(?:</think>|$)", "", texto)
    texto = re.sub(r"[*#`]+", "", texto)  # "_" fica: nomes de arquivo como meu_arquivo.xlsx
    texto = re.sub(r"(?m)^\s*[-•]\s*", "", texto)
    return " ".join(texto.split())


class Olhos:
    def __init__(self, url: str, modelo: str = MODELO, http: httpx.Client | None = None) -> None:
        self.modelo = modelo
        self.http = http or httpx.Client(base_url=url, timeout=TEMPO)
        self.baixando = False

    def instalado(self) -> bool:
        r = self.http.get("/api/tags", timeout=10)
        r.raise_for_status()
        nomes = {m.get("name", "") for m in r.json().get("models", [])}
        return self.modelo in nomes or f"{self.modelo}:latest" in nomes

    def olhar(self, pergunta: str, png: bytes) -> str:
        r = self.http.post("/api/chat", json={
            "model": self.modelo, "stream": False, "think": False,
            "keep_alive": 0,  # sai da placa logo depois: o cérebro volta para o lugar dele
            "options": {"temperature": 0.2, "num_predict": SAIDA},
            "messages": [{"role": "system", "content": SISTEMA},
                         {"role": "user", "content": pergunta, "images": [base64.b64encode(png).decode()]}],
        })
        r.raise_for_status()
        return limpar(r.json().get("message", {}).get("content", ""))

    def baixar(self) -> bool:
        """Lê o progresso do Ollama: rede parada por 2 min desiste (o "baixando" nunca fica preso)."""
        ultimo = ""
        try:
            with self.http.stream("POST", "/api/pull", json={"model": self.modelo, "stream": True},
                                  timeout=httpx.Timeout(15, read=120)) as r:
                if r.status_code != 200:
                    return False
                for linha in r.iter_lines():
                    if not linha.strip():
                        continue
                    d = json.loads(linha)
                    if d.get("error"):
                        log.warning("visão: o Ollama não baixou %s: %s", self.modelo, d["error"])
                        return False
                    ultimo = d.get("status", ultimo)
        except (httpx.HTTPError, ValueError) as e:
            log.warning("visão: não consegui baixar %s: %s", self.modelo, e)
            return False
        return ultimo == "success"

    def baixar_em_fundo(self, avisar) -> None:
        """Baixa sem segurar a escuta; avisa quando terminar."""
        if self.baixando:
            return
        self.baixando = True

        def rodar():
            try:
                ok = self.baixar()
            finally:
                self.baixando = False
            avisar("Pronto, já posso olhar a tela. É só pedir de novo." if ok
                   else "Não consegui baixar o modelo para olhar a tela. Confira a internet e tente de novo.")
        threading.Thread(target=rodar, name="baixar-visao", daemon=True).start()
