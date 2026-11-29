"""Programa principal: ouve, entende, age e responde."""

from __future__ import annotations

import logging
import re
import sys
import threading
import time
from datetime import datetime
from typing import Callable

from . import pc
from .comandos import Comando, interpretar, normalizar, remover_ativacao
from .config import RAIZ, Config, carregar

log = logging.getLogger("morrigan")

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]
SIM = {"sim", "pode", "confirmo", "confirma", "isso", "claro", "manda", "pode sim", "sim pode", "com certeza"}


class Encerrar(Exception):
    pass


def hora_falada(agora: datetime) -> str:
    h, m = agora.hour, agora.minute
    if h == 0:
        inicio = "É meia-noite"
    elif h == 12:
        inicio = "É meio-dia"
    elif h == 1:
        inicio = "É uma hora"
    else:
        inicio = f"São {h} horas"
    if m == 0:
        return inicio + " em ponto."
    return f"{inicio} e {m} minuto{'s' if m > 1 else ''}."


def termo_da_frase(frase: str) -> str:
    """'bota uma música animada no youtube' -> 'musica animada'."""
    t = normalizar(frase)
    t = re.sub(r"\s+(?:no|na) (?:youtube|google|internet)$", "", t)
    t = re.sub(r"^(?:\w+)\s+(?:(?:um|uma|o|a|uns|umas|algum|alguma)\s+)?", "", t)
    return t or normalizar(frase)


def data_falada(agora: datetime) -> str:
    return f"Hoje é {DIAS[agora.weekday()]}, {agora.day} de {MESES[agora.month - 1]}."


SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "whatsapp": "https://web.whatsapp.com",
    "twitch": "https://www.twitch.tv", "netflix": "https://www.netflix.com",
}


class Executor:
    """Executa um Comando e devolve a frase que a Morrigan fala.

    perguntar(frase) fala a frase e devolve o que o usuário respondeu ("" se nada)."""

    def __init__(self, cfg: Config, apps: list[pc.App], perguntar: Callable[[str], str]) -> None:
        self.cfg, self.apps, self.perguntar = cfg, apps, perguntar

    def confirmar(self, pergunta: str) -> bool:
        r = normalizar(self.perguntar(pergunta))
        return r in SIM or r.startswith("sim")

    def executar(self, c: Comando) -> str:
        a = c.acao
        if a == "encerrar":
            raise Encerrar
        if a in ("pesquisar", "youtube") and normalizar(c.alvo) in ("", "youtube", "google", "internet"):
            onde = "no YouTube" if a == "youtube" else ""
            termo = self.perguntar(f"O que você quer procurar {onde}?".replace("  ", " ").replace(" ?", "?"))
            if not termo:
                return ""
            c = Comando(a, termo)
        if a == "abrir":
            app = pc.achar_app(c.alvo, self.apps, self.cfg.apelidos)
            site = SITES.get(normalizar(c.alvo))
            if not app and site:
                pc.abrir_site(site)
                return f"Abrindo {c.alvo}."
            if not app:
                return f"Não achei nenhum programa chamado {c.alvo}."
            pc.abrir_app(app)
            return f"Abrindo {app.nome}."
        if a == "fechar":
            n = pc.fechar(c.alvo, self.apps, self.cfg.apelidos)
            return f"Fechando {c.alvo}." if n else f"Não encontrei {c.alvo} aberto."
        if a == "pasta":
            pc.abrir_pasta(c.alvo)
            return "Abrindo a pasta."
        if a == "volume_subir":
            return f"Volume em {pc.volume_definir(pc.volume_atual() + (c.valor or 10))} por cento."
        if a == "volume_descer":
            return f"Volume em {pc.volume_definir(pc.volume_atual() - (c.valor or 10))} por cento."
        if a == "volume_definir":
            return f"Volume em {pc.volume_definir(c.valor if c.valor is not None else 50)} por cento."
        if a == "mudo":
            pc.volume_mudo(True)
            return ""  # sem som, não adianta falar
        if a == "som":
            pc.volume_mudo(False)
            return "Som de volta."
        if a == "midia_pausar":
            pc.midia_pausar()
            return ""
        if a == "midia_proxima":
            pc.midia_proxima()
            return ""
        if a == "midia_anterior":
            pc.midia_anterior()
            return ""
        if a == "hora":
            return hora_falada(datetime.now())
        if a == "data":
            return data_falada(datetime.now())
        if a == "pesquisar":
            pc.pesquisar(c.alvo)
            return f"Pesquisando {c.alvo}."
        if a == "youtube":
            pc.youtube(c.alvo)
            return f"Procurando {c.alvo} no YouTube."
        if a == "area_de_trabalho":
            pc.area_de_trabalho()
            return ""
        if a == "bloquear":
            pc.bloquear()
            return ""
        if a in ("desligar", "reiniciar"):
            verbo = "reiniciar" if a == "reiniciar" else "desligar"
            if not self.confirmar(f"Quer mesmo {verbo} o computador?"):
                return "Tudo bem, cancelei."
            pc.desligar(reiniciar=a == "reiniciar", segundos=60)
            return f"Vou {verbo} em um minuto. Se mudar de ideia, diga: cancelar desligamento."
        if a == "cancelar_desligar":
            return "Cancelado." if pc.cancelar_desligar() else "Não havia nada agendado."
        return "Ainda não sei fazer isso."


class Morrigan:
    def __init__(self, cfg: Config) -> None:
        from .cerebro import Cerebro
        from .ouvido import Cortador, Microfone, Transcritor
        from .voz import Voz, bipe

        self.cfg = cfg
        self.bipe = bipe
        print("Carregando voz...")
        self.voz = Voz(cfg)
        print("Carregando reconhecimento de fala...")
        self.ouvido = Transcritor(cfg)
        self.cortador = Cortador(cfg)
        print("Lendo programas do Menu Iniciar...")
        self.apps = pc.listar_apps()
        self.cerebro = Cerebro(cfg)
        self.tem_cerebro = self.cerebro.disponivel()
        if self.tem_cerebro:
            threading.Thread(target=self.cerebro.aquecer, daemon=True).start()
        self.executor = Executor(cfg, self.apps, self._perguntar)
        self.mic = Microfone()
        self.ativado = threading.Event()

    # ----- escuta -----

    def _ouvir(self, espera: float) -> str:
        audio = self.cortador.proxima_fala(self.mic, espera_max=espera, pausar=self.voz.falando)
        if audio is None:
            return ""
        t0 = time.monotonic()
        texto = self.ouvido.transcrever(audio)
        log.info("ouvi (%.1fs): %s", time.monotonic() - t0, texto)
        return texto

    def _perguntar(self, pergunta: str) -> str:
        self.voz.falar(pergunta)
        self.mic.limpar()
        self.bipe()
        _, resposta = remover_ativacao(self._ouvir(6), self.cfg.palavras_ativacao)
        print(f"Você: {resposta}")
        return resposta

    def _ouvir_pedido(self) -> str:
        """Depois de chamar só o nome: bipe e escuta. Se repetir o nome, escuta de novo."""
        for _ in range(2):
            self.mic.limpar()
            self.bipe()
            chamou, resto = remover_ativacao(self._ouvir(6), self.cfg.palavras_ativacao)
            if resto or not chamou:
                return resto
        return ""

    # ----- ação -----

    def processar(self, frase: str) -> bool:
        """Trata um pedido. Devolve True se foi conversa (abre janela de continuação)."""
        print(f"Você: {frase}")
        cmd = interpretar(frase)
        resposta = ""
        conversa = False
        if cmd is None:
            if not self.tem_cerebro:
                self.tem_cerebro = self.cerebro.disponivel()
            if not self.tem_cerebro:
                self.voz.falar("Não entendi, e o Ollama não está rodando para eu pensar.")
                return False
            t0 = time.monotonic()
            cmd, resposta = self.cerebro.pensar(frase)
            log.info("cérebro (%.1fs): %s | %s", time.monotonic() - t0, cmd, resposta)
            conversa = cmd is None
            # Modelo pequeno às vezes esquece o termo da busca: usa a própria frase.
            if cmd and cmd.acao in ("pesquisar", "youtube") and not cmd.alvo:
                cmd = Comando(cmd.acao, termo_da_frase(frase))
        if cmd is not None:
            log.info("comando: %s", cmd)
            resposta = self.executor.executar(cmd)
        if resposta:
            self.voz.falar(resposta)
        return conversa

    def _atender(self, frase: str) -> None:
        conversa = self.processar(frase) if frase else False
        # Depois de uma conversa, escuta a continuação sem precisar chamar de novo.
        while conversa:
            self.mic.limpar()
            seguinte = self._ouvir(5)
            if not seguinte:
                break
            _, seguinte = remover_ativacao(seguinte, self.cfg.palavras_ativacao)
            conversa = self.processar(seguinte) if seguinte else False

    def rodar(self) -> None:
        modo = self.cfg.modo
        if modo in ("atalho", "ambos"):
            import keyboard
            keyboard.add_hotkey(self.cfg.atalho, self.ativado.set)
        dica = []
        if modo in ("palavra", "ambos"):
            dica.append('diga "Morrigan"')
        if modo in ("atalho", "ambos"):
            dica.append(f"aperte {self.cfg.atalho.upper()}")
        print(f"\nMorrigan pronta: {' ou '.join(dica)}. Feche esta janela para sair.\n")
        self.voz.falar("Morrigan pronta.")
        while True:
            if self.ativado.is_set():
                self.ativado.clear()
                self._atender(self._ouvir_pedido())
                continue
            audio = self.cortador.proxima_fala(self.mic, pausar=self.voz.falando, interromper=self.ativado)
            if audio is None or modo == "atalho":
                continue
            texto = self.ouvido.transcrever(audio)
            chamou, resto = remover_ativacao(texto, self.cfg.palavras_ativacao)
            log.info("fundo: %r (chamou=%s)", texto, chamou)
            if not chamou:
                continue
            if not resto:  # só chamou o nome: espera o pedido
                resto = self._ouvir_pedido()
            if len(resto) < 3:  # sobra sem sentido ("com br")
                continue
            self._atender(resto)


def configurar_log() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(RAIZ / "morrigan.log", encoding="utf-8")],
    )


def main() -> None:
    configurar_log()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    m = Morrigan(carregar())
    try:
        m.rodar()
    except (Encerrar, KeyboardInterrupt):
        m.voz.falar("Até mais.")


if __name__ == "__main__":
    main()
