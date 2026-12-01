"""Executor: transforma um Comando em ação no PC e na frase que a Morrigan fala."""

from __future__ import annotations

import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import habilidades, pc
from .comandos import Comando
from .roteador import interpretar
from .texto import normalizar, termo_da_frase  # noqa: F401
from .config import Config
from .habilidades.base import Contexto, Encerrar, achar_app_relendo  # noqa: F401 (Encerrar reexportado)
from .falas import DIAS, MESES, data_falada, duracao_falada, hora_falada  # noqa: F401

log = logging.getLogger("morrigan.executor")

SIM = {"sim", "pode", "confirmo", "confirma", "isso", "claro", "manda", "pode sim", "sim pode", "com certeza"}


SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "whatsapp": "https://web.whatsapp.com",
    "twitch": "https://www.twitch.tv", "netflix": "https://www.netflix.com",
}


class Executor:
    """Executa um Comando e devolve a frase que a Morrigan fala.

    perguntar(frase) fala a frase e devolve o que o usuário respondeu ("" se nada).
    avisar(frase) é chamado (de outra thread) quando um timer ou lembrete vence.
    arquivo_agenda: onde guardar timers/lembretes (None = só na memória, para testes)."""

    def __init__(self, cfg: Config, apps: list[pc.App], perguntar: Callable[[str], str],
                 avisar: Callable[[str], None] = lambda frase: None,
                 arquivo_agenda=None, relogio: Callable[[], datetime] = datetime.now,
                 arquivo_memoria=None) -> None:
        from .agenda import Agenda
        from .memoria import Memoria
        self.cfg, self.apps, self.perguntar, self.avisar = cfg, apps, perguntar, avisar
        self.relogio = relogio
        self.agenda = Agenda(arquivo_agenda, avisar, relogio)
        self.memoria = Memoria(arquivo_memoria)
        self._estado: dict = {}  # estado das habilidades (ex.: última releitura do Menu Iniciar)
        self.nucleo = None  # a Morrigan (voz, modo jogo...), quando roda de verdade
        # Tarefas de texto livre no cérebro (traduzir, resumir): llm(instrução, texto) -> texto.
        self.llm: Callable[[str, str], str] | None = None

    def _selecao(self, c: Comando) -> str:
        """Lê, traduz ou resume o texto selecionado na janela em foco."""
        texto = pc.texto_selecionado()
        if not texto:
            return "Não tem nenhum texto selecionado. Selecione com o mouse e peça de novo."
        if c.acao == "ler_selecao":
            return texto[:3000]  # textos enormes: Ctrl+Alt+M faz ela calar
        if self.llm is None:
            return "Preciso do Ollama aberto para isso."
        if c.acao == "traduzir":
            idioma = c.alvo or "português"
            instrucao = f"Traduza o texto para {idioma}. Se ele já estiver em {idioma}, traduza para inglês."
            resultado = self.llm(instrucao, texto)
            pc.escrever_area(resultado)
            return f"{resultado} . A tradução ficou na área de transferência."
        return self.llm("Resuma o texto em português, em 2 ou 3 frases curtas para ler em voz alta.", texto)

    def achar_app_relendo(self, falado: str):
        return achar_app_relendo(self.contexto(), falado)

    def contexto(self) -> Contexto:
        return Contexto(self.cfg, self.apps, self.agenda, self.memoria, self.perguntar, self.confirmar,
                        self.avisar, self.relogio, self.llm, self.nucleo, self._estado)

    def personalizado(self, frase: str, profundidade: int = 0) -> str | None:
        """Rotinas e comandos do config ([rotinas] e [comandos]). None = não é personalizado."""
        t = normalizar(frase)
        t = re.sub(r"^(?:ativ\w*|liga\w*|inici\w*|faz\w*|execut\w*|rod\w*)\s+(?:o |a )?", "", t)
        for nome, passos in self.cfg.rotinas.items():
            if t == normalizar(nome) and profundidade < 2:
                falhas = []
                for passo in passos:
                    sub = self.personalizado(passo, profundidade + 1)
                    if sub is None:
                        cmd = interpretar(passo)
                        if cmd is None or cmd.acao in ("encerrar", "desligar", "reiniciar"):
                            falhas.append(passo)
                            continue
                        try:
                            self.executar(cmd)
                        except Exception as e:
                            log.warning("rotina %s, passo %r: %s", nome, passo, e)
                            falhas.append(passo)
                    time.sleep(0.3)  # dá tempo de cada programa abrir
                if falhas:
                    return f"Rotina {nome} feita, mas não entendi: {'; '.join(falhas)}."
                return f"Rotina {nome} pronta."
        for frase_cfg, alvo in self.cfg.comandos.items():
            if normalizar(frase) == normalizar(frase_cfg):
                return self._abrir_alvo(alvo)
        return None

    def _abrir_alvo(self, alvo: str) -> str:
        """Abre site, pasta, arquivo ou programa (comandos personalizados)."""
        if re.match(r"^https?://", alvo):
            pc.abrir_site(alvo)
            return "Abrindo."
        caminho = Path(os.path.expandvars(os.path.expanduser(alvo)))
        if caminho.exists():
            os.startfile(caminho)
            return "Abrindo."
        app = pc.achar_app(alvo, self.apps, self.cfg.apelidos)
        if app:
            pc.abrir_app(app)
            return f"Abrindo {app.nome}."
        return f"Não achei {alvo}. Confira o caminho no config."

    def confirmar(self, pergunta: str) -> bool:
        r = normalizar(self.perguntar(pergunta))
        return r in SIM or r.startswith("sim")

    def _descrever(self, item) -> str:
        from .habilidades.tempo import descrever
        return descrever(item, self.relogio())

    def executar(self, c: Comando) -> str:
        dono = habilidades.por_acao().get(c.acao)
        if dono is not None and dono.nome != "legado":
            return dono.executar(c, self.contexto())
        return self._executar_legado(c)

    def _executar_legado(self, c: Comando) -> str:
        a = c.acao
        if a in ("ler_selecao", "traduzir", "resumir"):
            return self._selecao(c)
        if a == "versao":
            from . import DATA_VERSAO, __version__
            ano, mes, dia = (int(x) for x in DATA_VERSAO.split("-"))
            return f"Sou a Morrigan versão {__version__}, de {dia} de {MESES[mes - 1]} de {ano}."
        if a == "focar":
            achadas = pc.janelas_do(c.alvo, self.apps, self.cfg.apelidos)
            if achadas:
                pc.focar(achadas[0])
                return ""
            app = pc.achar_app(c.alvo, self.apps, self.cfg.apelidos) or self.achar_app_relendo(c.alvo)
            if app:  # não estava aberto: abre
                pc.abrir_app(app)
                return f"{app.nome} não estava aberto. Abrindo."
            return f"Não achei {c.alvo} aberto."
        if a == "janela":
            hwnd = pc.janela_atual()
            if hwnd:
                pc.janela_mostrar(hwnd, c.alvo)
            return ""
        if a == "alternar_janela":
            pc.alternar_janela()
            return ""
        if a == "tecla":
            pc.tecla(c.alvo)
            return ""
        if a == "tocando":
            from .musica import frase_tocando, tocando_agora
            return frase_tocando(tocando_agora())
        if a == "spotify":
            from .musica import spotify_buscar
            if not c.alvo:
                c = Comando(a, self.perguntar("O que você quer ouvir no Spotify?"))
                if not c.alvo:
                    return ""
            spotify_buscar(c.alvo, tem_app=pc.achar_app("spotify", self.apps, {}) is not None)
            return f"Abri a busca de {c.alvo} no Spotify."
        if a == "digitar":
            pc.digitar(c.alvo)
            return ""
        if a == "print":
            pc.print_tela()
            return "Print salvo na pasta Imagens, Screenshots."
        if a == "clima":
            from .clima import previsao
            try:
                return previsao(self.cfg.cidade, c.alvo or "hoje")
            except Exception as e:  # sem internet etc.
                log.warning("clima: %s", e)
                return "Não consegui ver o clima agora. Verifique a internet."
        if a == "pesquisar" and normalizar(c.alvo) == "youtube":
            a = "youtube"  # "pesquisa no YouTube" que veio como pesquisa comum
        if a in ("pesquisar", "youtube") and normalizar(c.alvo) in ("", "youtube", "google", "internet"):
            onde = "no YouTube" if a == "youtube" else ""
            termo = self.perguntar(f"O que você quer procurar {onde}?".replace("  ", " ").replace(" ?", "?"))
            if not termo:
                return ""
            c = Comando(a, termo)
        if a == "abrir":
            site = SITES.get(normalizar(c.alvo))
            app = pc.achar_app(c.alvo, self.apps, self.cfg.apelidos)
            if not app and site:
                pc.abrir_site(site)
                return f"Abrindo {c.alvo}."
            app = app or self.achar_app_relendo(c.alvo)
            if not app:
                if self.confirmar(f"Não achei o programa {c.alvo}. Quer que eu pesquise na internet?"):
                    pc.pesquisar(c.alvo)
                    return f"Pesquisando {c.alvo}."
                return "Tudo bem."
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
