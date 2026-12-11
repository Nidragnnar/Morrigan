"""Conversa e interpretação de frases livres pelo modelo local (Ollama)."""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from pathlib import Path
from typing import Callable

import httpx

from . import habilidades
from .comandos import Comando
from .config import Config
from .memoria import ASSUNTOS
from . import estado
from .texto import normalizar

ACOES = habilidades.acoes()  # montada pelo registro das habilidades

log = logging.getLogger(__name__)

EXPIRA_CONVERSA = 30 * 60  # s sem falar: a conversa recente recomeça

# Curto de propósito: modelos como a Qwen 3.5 relêem todo o texto a cada pergunta.
SISTEMA = """Você é Morrigan, assistente de voz do PC, em português do Brasil. Responda em JSON.
Só quando o usuário pedir para fazer algo no PC: "acao" em [{acoes}], "alvo" = programa, pasta ou busca ("" se não houver).
Ex.: "abre o de mensagem, o discord" -> abrir, "discord".
Pergunta, conversa, opinião ou pedido de conselho: "acao" "conversa" e "resposta" falada curta (1-2 frases, sem listas); responda você mesma, sem pesquisar.
Em "conversa" nunca diga que vai fazer algo no PC. Frase sem sentido: "conversa" pedindo para repetir.
Clima, cotações e notícias: use as ações "clima", "cotacao" (alvo USD, EUR ou BTC) e "noticias". Não invente; se não souber, diga.
Pergunta sobre este computador (lento, memória, processador, disco, se dá para jogar): ação "computador", alvo lento, memoria, processador, disco, jogar ou resumo; nunca invente números. Como computadores funcionam em geral: "conversa"."""

# Jeito dela na conversa (E2). Curto de propósito: o modelo relê tudo a cada pergunta.
PERSONALIDADE = {
    "sobria": "",
    "discreta": ('Seu jeito: inteligente, elegante e leal; ironia leve e rara, nunca grosseira. '
                 'Frases curtas e precisas, sem bordões nem exclamações. Fala de si no feminino e não '
                 'finge ser humana. Ex.: "Essa me escapou. Repete?" / "Paris. Fácil demais para você, '
                 'imagino." / "Descanse um pouco; o resto pode esperar."'),
    "afiada": ('Seu jeito: inteligente, elegante e leal; ironia frequente e afiada, mas nunca ofensiva. '
               'Frases curtas, sem bordões. Fala de si no feminino e não finge ser humana. Ex.: '
               '"Essa me escapou. Repete?" / "Paris. Achei que você soubesse." / "Vá dormir. O mundo espera até amanhã."'),
}
# Modelo leve (modo jogo): só o essencial, para não confundir o modelo pequeno.
PERSONALIDADE_LEVE = {
    "sobria": "",
    "discreta": ('Seu jeito: elegante e direta, ironia leve, nunca grosseira; fala de si no feminino; não chame de "meu amigo". '
                 'Ex.: "Canberra. Essa foi fácil." / "Descanse. O resto pode esperar."'),
    "afiada": ('Seu jeito: elegante e direta, irônica mas nunca ofensiva; fala de si no feminino; não chame de "meu amigo". '
               'Ex.: "Canberra. Achei que você soubesse." / "Vá dormir. O mundo espera."'),
}


# Personalizada (E5c): uma frase por eixo e nível; o nível 2 é o neutro (não acrescenta nada).
JEITO_BASE = ("Seu jeito: inteligente, elegante e leal; nunca grosseira nem ofensiva. Fala de si no feminino "
              "e não finge ser humana.")
JEITO_BASE_LEVE = 'Seu jeito: elegante e leal, nunca grosseira; fala de si no feminino; não chame de "meu amigo".'
JEITO_EIXOS: dict[str, dict[int, str]] = {
    "sarcasmo": {0: "Sem ironia nem sarcasmo.", 1: "Ironia leve e rara.", 2: "",
                 3: "Ironia frequente e afiada.", 4: "Sarcasmo afiado quase sempre, sem ofender."},
    "formalidade": {0: "Fale de forma bem descontraída, como amiga próxima.", 1: "Tom informal e leve.", 2: "",
                    3: "Tom educado e formal.", 4: "Trate o usuário por 'senhor' e evite gírias."},
    "humor": {0: "Séria, sem piadas.", 1: "Humor raro.", 2: "",
              3: "Bem-humorada, com tiradas ocasionais.", 4: "Muito bem-humorada; faça graça sempre que couber."},
    "objetividade": {0: "Pode se alongar um pouco e comentar.", 1: "Respostas com algum comentário.", 2: "",
                     3: "Seja direta, sem rodeios.", 4: "Responda em uma frase, só o essencial."},
}


def _jeito_eixos(cfg, leve: bool) -> str:
    frases = [JEITO_EIXOS[nome][getattr(cfg, nome)] for nome in JEITO_EIXOS]
    return " ".join([JEITO_BASE_LEVE if leve else JEITO_BASE, *(f for f in frases if f)])


def linha_instrucoes(cfg) -> str:
    """Pedidos seus sobre o jeito dela; entram depois do .format (chaves no texto não quebram nada)."""
    texto = getattr(cfg, "instrucoes", "")
    return f"\nPedidos do usuário sobre o seu jeito: {texto}" if texto else ""


# Pergunta de conhecimento geral sobre computadores (não sobre este PC agora).
_GERAL = re.compile(r"\b(?:como funciona|o que e|o que sao|por que (?:o|os) (?:computador|pc)\w*|para que serve)\b")
_ESTE_PC = re.compile(r"\b(?:meu|minha|meus|minhas|esse|este|essa|esta|nesse|neste|nessa|nesta|aqui|daqui|agora"
                      r"|hoje|estou|to|ta|eu|tenho|ficou)\b")


def _linha_rotinas(rotinas: dict) -> str:
    """E4: o cérebro só escolhe o nome de uma rotina que existe (o executor confere de novo)."""
    nomes = ", ".join(f'"{n}"' for n in rotinas).replace("{", "{{").replace("}", "}}")
    return ("\n" + f'Pedido para rodar uma rotina do usuário: ação "rotina", alvo = o nome exato, um destes: {nomes}. '
            'Se nenhuma combinar, ou se pedir para criar ou mudar rotina, "conversa" (rotina nova é pelo arquivo '
            'de configuração). Nunca invente rotina nem passo.')


def montar_sistema(cfg_ou_intensidade: Config | str, so_conversa: bool, sem_exemplos: bool = False) -> str:
    """Prompt do cérebro com o jeito (sóbria = o de sempre; personalizada = pelos eixos). Grande ainda tem {acoes}."""
    base = SISTEMA_SO_CONVERSA if so_conversa else SISTEMA
    if isinstance(cfg_ou_intensidade, str):
        intensidade, cfg = cfg_ou_intensidade, None
    else:
        cfg = cfg_ou_intensidade
        intensidade = getattr(cfg, "personalidade", "sobria")
    if not so_conversa and getattr(cfg, "rotinas", None):
        base += _linha_rotinas(cfg.rotinas)
    if sem_exemplos and intensidade != "sobria":  # assunto sério (E3): os modelos copiavam "O mundo espera."
        jeito = JEITO_BASE_LEVE if so_conversa else JEITO_BASE
    elif intensidade == "personalizada" and cfg is not None:
        jeito = _jeito_eixos(cfg, so_conversa)
    else:
        jeito = (PERSONALIDADE_LEVE if so_conversa else PERSONALIDADE).get(intensidade, "")
    if not jeito:
        return base
    primeira, _, resto = base.partition("\n")
    return f"{primeira}\n{jeito}\n{resto}"


# A ordem importa: o cérebro escreve nesta ordem, e a resposta vem logo depois da ação
# para a Morrigan começar a falar uma conversa o quanto antes.
ESQUEMA = {
    "type": "object",
    "properties": {
        "acao": {"type": "string", "enum": [*ACOES, "conversa"]},
        "resposta": {"type": "string"},
        "alvo": {"type": "string"},
        "valor": {"type": "integer"},
        # Sugestão de lembrança (E3): o app pergunta antes de guardar.
        "lembrar": {"type": "object", "properties": {"texto": {"type": "string"},
                                                     "assunto": {"type": "string", "enum": list(ASSUNTOS)}}},
    },
    "required": ["acao", "resposta", "alvo"],
}
# Medido no 8B: a versão curta ("preencha lembrar") nunca era usada e fatos pessoais viravam ações
# (mãe -> lembretes_listar); esta sugeriu em 5 de 6 fatos, sem ações.
LEMBRAR = ('\nSe o usuário contar um fato pessoal e duradouro sobre si (gosto, projeto, pessoa, rotina), isso é '
           '"conversa": responda e preencha "lembrar" com {"texto": frase dele em 1ª pessoa, "assunto": ...}. '
           'Se ele mudou algo que já te contou ("me mudei", "não gosto mais"), preencha "lembrar" com o fato novo. '
           'Nunca use ação para isso. Senha, documento, dinheiro ou saúde: não preencha.')

# Modo jogo: o cérebro leve (1,7B) erra a escolha de ação (chamou curiosidade de "clima"),
# então ele só conversa. Os comandos continuam pelas regras fixas, que não usam o cérebro.
SISTEMA_SO_CONVERSA = """Você é Morrigan, assistente de voz do PC, em português do Brasil. Responda em JSON
com "acao": "conversa" e "resposta" falada curta (1-2 frases, sem listas, sem emojis).
Não invente; se não souber, diga."""
ESQUEMA_SO_CONVERSA = {
    "type": "object",
    "properties": {"acao": {"type": "string", "enum": ["conversa"]}, "resposta": {"type": "string"}},
    "required": ["acao", "resposta"],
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
    def __init__(self, cfg: Config, arquivo_conversa: Path | None = None,
                 relogio: Callable[[], float] = time.time) -> None:
        self.cfg = cfg
        self.historico: list[dict] = []
        # Conversa recente (E3): sobrevive a um reinício; 30 min sem falar = começa do zero.
        self.arquivo_conversa, self.relogio = arquivo_conversa, relogio
        self._ultima_troca = 0.0
        self.nova_sessao = True
        self._ler_conversa()
        self.sugestao: dict | None = None  # lembrança que o cérebro sugeriu na última resposta
        self.http = httpx.Client(base_url=cfg.ollama_url, timeout=90)
        # Modo jogo: troca para um modelo leve (ou só processador) para não disputar a placa.
        self.modelo = cfg.ollama_modelo
        self.so_processador = False
        self.so_conversa = False  # cérebro leve: não escolhe ações, só conversa
        self.contexto = ""  # uma linha com as últimas ações (E1), posta pelo app antes de cada pergunta
        self.tom = ""  # uma linha com o estado do turno (E3: assunto sério, falha, jogo...), posta pelo app
        self.manter = "30m"  # quanto tempo o modelo fica carregado depois de usado

    # ----- conversa recente -----

    def _ler_conversa(self) -> None:
        if not self.arquivo_conversa or not self.arquivo_conversa.exists():
            return
        try:
            d = json.loads(self.arquivo_conversa.read_text(encoding="utf-8"))
            ate, msgs = float(d["ate"]), list(d["mensagens"])
        except Exception as e:  # corrompido: começa do zero
            log.warning("conversa.json ilegível (%s)", e)
            return
        if self.relogio() - ate >= EXPIRA_CONVERSA:
            self.arquivo_conversa.unlink(missing_ok=True)  # vencida: não fica no disco
            return
        validas = [m for m in msgs if isinstance(m, dict) and m.get("role") in ("user", "assistant")
                   and isinstance(m.get("content"), str)]
        self.historico, self._ultima_troca, self.nova_sessao = validas[-6:], ate, not validas

    def _gravar_conversa(self) -> None:
        if not self.arquivo_conversa:
            return
        try:
            tmp = self.arquivo_conversa.with_suffix(".tmp")
            tmp.write_text(json.dumps({"ate": self._ultima_troca, "mensagens": self.historico[-6:]},
                                      ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.arquivo_conversa)
        except OSError as e:
            log.warning("gravar conversa: %s", e)

    def _comecar(self) -> None:
        """Antes de cada pergunta: 30 min sem falar zera a conversa (nova sessão)."""
        self.sugestao = None
        if self.historico and self.relogio() - self._ultima_troca >= EXPIRA_CONVERSA:
            self.historico = []
            if self.arquivo_conversa:
                self.arquivo_conversa.unlink(missing_ok=True)
        self.nova_sessao = not self.historico

    def limpar_conversa(self) -> None:
        """"Esquece o que eu acabei de falar": apaga a conversa recente (também do disco)."""
        self.historico = []
        self.nova_sessao = True
        if self.arquivo_conversa:
            self.arquivo_conversa.unlink(missing_ok=True)

    def disponivel(self) -> bool:
        try:
            return self.http.get("/api/tags").status_code == 200
        except httpx.HTTPError:
            return False

    def instalados(self) -> list[str]:
        try:
            return [m["name"] for m in self.http.get("/api/tags").json().get("models", [])]
        except (httpx.HTTPError, ValueError):
            return []

    def modo_jogo(self, ligar: bool, modelo_leve: str = "", modelo_medio: str = "", jogo: bool = True) -> str:
        """Liga: tira o grande da placa. Placa cheia sem jogo (jogo=False): usa o médio, com ações.
        Jogo: usa o leve (só conversa); sem o leve, o médio ou o grande só no processador.
        Desliga: volta ao grande. Devolve o modelo em uso."""
        grande = self.cfg.ollama_modelo
        if ligar:
            instalados = self.instalados()
            tem_medio = bool(modelo_medio) and modelo_medio != grande and modelo_medio in instalados
            if not jogo and tem_medio:
                novo = (modelo_medio, False, False, "30m")
            elif modelo_leve and modelo_leve in instalados:
                novo = (modelo_leve, False, True, "5m")
            else:
                novo = (modelo_medio if tem_medio else grande, True, False, "5m")
        else:
            novo = (grande, False, False, "30m")
        # Troca de modelo ou de lugar (placa/processador): tira o atual da memória.
        if (novo[0], novo[1]) != (self.modelo, self.so_processador):
            self.descarregar(self.modelo)
        self.modelo, self.so_processador, self.so_conversa, self.manter = novo
        return self.modelo + (" (só processador)" if self.so_processador else "")

    def descarregar(self, modelo: str) -> None:
        """Tira o modelo da memória da placa agora (keep_alive 0)."""
        try:
            self.http.post("/api/generate", json={"model": modelo, "keep_alive": 0})
        except httpx.HTTPError as e:
            log.warning("descarregar %s: %s", modelo, e)

    def _opcoes(self, temperatura: float) -> dict:
        op = {"temperature": temperatura}
        if self.so_processador:
            op["num_gpu"] = 0  # nenhuma camada na placa de vídeo
        return op

    def _pedido(self, frase: str, fatos: list[str] | None, fluxo: bool) -> dict:
        sistema = montar_sistema(self.cfg, self.so_conversa,
                                 sem_exemplos=self.tom.startswith(estado.LINHA[estado.RESERVADA]))
        if not self.so_conversa:
            sistema = sistema.format(acoes=",".join(ACOES)) + LEMBRAR
        sistema += linha_instrucoes(self.cfg)
        if fatos:
            sistema += "\nO que o usuário te contou (fala dele, em 1ª pessoa): " + " | ".join(fatos)
        # A linha das últimas ações (E1) vai no fim, junto da frase: o começo do texto fica igual entre
        # uma pergunta e outra e o Ollama reaproveita o que já leu. O histórico guarda só a frase.
        pedido = frase + (f"\n\n({self.contexto} Use só se o pedido se referir a isso.)" if self.contexto else "")
        if self.tom:
            pedido += f"\n\n({self.tom})"
        msgs = [{"role": "system", "content": sistema}, *self.historico[-6:], {"role": "user", "content": pedido}]
        return {"model": self.modelo, "messages": msgs, "stream": fluxo, "think": False,
                "format": ESQUEMA_SO_CONVERSA if self.so_conversa else ESQUEMA,
                "options": self._opcoes(0.3), "keep_alive": self.manter}

    def pensar(self, frase: str, fatos: list[str] | None = None) -> tuple[Comando | None, str]:
        """Devolve (comando, resposta falada). Comando None = só conversa.

        fatos: o que o usuário pediu para guardar ("Meu nome é ...", "Eu gosto de ...")."""
        self._comecar()
        r = self.http.post("/api/chat", json=self._pedido(frase, fatos, fluxo=False))
        r.raise_for_status()
        return self._resultado(frase, r.json()["message"]["content"])

    def pensar_em_fluxo(self, frase: str, fatos: list[str] | None = None,
                        ao_falar: Callable[[str], None] = lambda f: None,
                        cancelar: threading.Event | None = None) -> tuple[Comando | None, str]:
        """Como pensar(), mas chama ao_falar(frase) para cada frase da conversa assim que ela
        fica pronta, enquanto o cérebro ainda escreve o resto. Comandos não são falados aqui.

        cancelar ligado (você interrompeu): para de ler e guarda só o que já foi falado."""
        self._comecar()
        leitor = LeitorResposta()
        faladas: list[str] = []
        with self.http.stream("POST", "/api/chat", json=self._pedido(frase, fatos, fluxo=True)) as r:
            r.raise_for_status()
            for linha in r.iter_lines():
                if not linha:
                    continue
                d = json.loads(linha)
                for f in leitor.alimentar(d.get("message", {}).get("content", "")):
                    if not (cancelar is not None and cancelar.is_set()):
                        faladas.append(f)
                        ao_falar(f)
                if cancelar is not None and cancelar.is_set():
                    falado = " ".join(faladas)
                    log.info("cérebro interrompido depois de: %r", falado)
                    return self._resultado(frase, json.dumps({"acao": "conversa", "resposta": falado, "alvo": ""},
                                                             ensure_ascii=False))
                if d.get("done"):
                    break
        for f in leitor.terminar():
            ao_falar(f)
        return self._resultado(frase, leitor.bruto)

    def _resultado(self, frase: str, bruto: str) -> tuple[Comando | None, str]:
        self.sugestao = None
        try:
            d = json.loads(bruto)
        except json.JSONDecodeError:
            log.warning("Resposta fora do formato: %r", bruto)
            return None, "Desculpe, me confundi. Pode repetir?"
        resposta = str(d.get("resposta", "")).strip()
        self.sugestao = self._sugestao(d)
        self.historico = (self.historico + [{"role": "user", "content": frase},
                                            {"role": "assistant", "content": bruto}])[-6:]
        self._ultima_troca = self.relogio()
        self._gravar_conversa()
        acao = d.get("acao", "conversa")
        if acao == "rotina" and not str(d.get("alvo") or "").strip():
            acao = "conversa"  # "o que é uma rotina?": sem nome é conversa
        if acao == "computador" and resposta and _GERAL.search(normalizar(frase)) and not _ESTE_PC.search(normalizar(frase)):
            acao = "conversa"  # "como funciona a RAM?": explicação, não o retrato deste PC (bateria do E3)
        if acao in ACOES:
            return Comando(acao, str(d.get("alvo") or ""), d.get("valor")), resposta
        return None, resposta or "Não entendi. Pode repetir?"

    @staticmethod
    def _sugestao(d: dict) -> dict | None:
        """Sugestão de lembrança válida (só em conversa), ou None."""
        s = d.get("lembrar")
        if d.get("acao", "conversa") != "conversa" or not isinstance(s, dict):
            return None
        texto, assunto = str(s.get("texto", "")).strip(), s.get("assunto")
        return {"texto": texto, "assunto": assunto} if texto and assunto in ASSUNTOS else None

    def tarefa(self, instrucao: str, texto: str) -> str:
        """Texto livre (sem JSON): traduzir, resumir... sobre um texto dado."""
        r = self.http.post("/api/chat", json={
            "model": self.modelo, "stream": False, "think": False,
            "options": self._opcoes(0.2), "keep_alive": self.manter,
            "messages": [
                {"role": "system", "content": instrucao + " Responda só com o resultado, sem comentários, sem markdown."},
                {"role": "user", "content": texto[:6000]},
            ],
        })
        r.raise_for_status()
        return r.json()["message"]["content"].strip()

    def aquecer(self) -> None:
        """Carrega o modelo na placa antes da primeira pergunta."""
        modelo, lugar = self.modelo, self.so_processador
        try:
            self.http.post("/api/generate", json={"model": modelo, "keep_alive": self.manter,
                                                  "options": self._opcoes(0.3)})
        except httpx.HTTPError:
            pass  # demorou demais: o Ollama pode ter carregado mesmo assim
        # Trocou de cérebro (ou de lugar) durante a carga: não deixa este ocupando a placa.
        if (self.modelo, self.so_processador) != (modelo, lugar):
            self.descarregar(modelo)
