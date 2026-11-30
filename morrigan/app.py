"""Programa principal: ouve, entende, age e responde."""

from __future__ import annotations

import logging
import os
import queue
import re
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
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


def duracao_falada(seg: int) -> str:
    """5400 -> '1 hora e 30 minutos'."""
    h, resto = divmod(int(seg), 3600)
    m, s = divmod(resto, 60)
    partes = []
    if h:
        partes.append(f"{h} hora{'s' if h > 1 else ''}")
    if m:
        partes.append(f"{m} minuto{'s' if m > 1 else ''}")
    if s or not partes:
        partes.append(f"{s} segundo{'s' if s != 1 else ''}")
    return " e ".join(partes)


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
        self._apps_relidos = -1e9  # última releitura do Menu Iniciar

    def achar_app_relendo(self, falado: str):
        """Não achou o programa: relê o Menu Iniciar (algo pode ter sido instalado) e tenta de novo.

        Relê no máximo uma vez por minuto (a leitura leva ~2 s)."""
        agora = time.monotonic()
        if agora - self._apps_relidos < 60:
            return None
        self._apps_relidos = agora
        try:
            novos = pc.listar_apps()
        except Exception as e:
            log.warning("reler programas: %s", e)
            return None
        if novos:
            log.info("programas relidos: %d -> %d", len(self.apps), len(novos))
            self.apps[:] = novos  # mesma lista: quem guardou a referência vê os novos
        return pc.achar_app(falado, self.apps, self.cfg.apelidos)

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

    def datas(self, tipo: str, mes_dia: str) -> str:
        """'dias' até a data (próxima ocorrência) ou 'semana' em que ela cai. mes_dia = 'MM-DD'."""
        hoje = self.relogio().date()
        mes, dia = (int(x) for x in mes_dia.split("-"))
        try:
            alvo = hoje.replace(month=mes, day=dia)
            if alvo < hoje:
                alvo = alvo.replace(year=hoje.year + 1)
        except ValueError:
            return "Essa data não existe."
        quando = f"{alvo.day} de {MESES[alvo.month - 1]}" + (f" de {alvo.year}" if alvo.year != hoje.year else "")
        if tipo == "semana":
            return f"{quando[0].upper() + quando[1:]} cai {'num' if alvo.weekday() >= 5 else 'numa'} {DIAS[alvo.weekday()]}."
        faltam = (alvo - hoje).days
        if faltam == 0:
            return f"É hoje! {quando[0].upper() + quando[1:]}."
        return f"Falta{'m' if faltam > 1 else ''} {faltam} dia{'s' if faltam > 1 else ''} para {quando}, {DIAS[alvo.weekday()]}."

    def resumo(self) -> str:
        """Saudação + hora + data + clima + lembretes de hoje."""
        from .agenda import hora_curta
        agora = self.relogio()
        saudacao = "Bom dia" if 5 <= agora.hour < 12 else ("Boa tarde" if 12 <= agora.hour < 18 else "Boa noite")
        nome = self.memoria.nome()
        partes = [f"{saudacao}{', ' + nome if nome else ''}.", hora_falada(agora), data_falada(agora)]
        if self.cfg.cidade:
            try:
                from .clima import previsao
                partes.append(previsao(self.cfg.cidade, "hoje"))
            except Exception as e:
                log.warning("clima no resumo: %s", e)
        hoje = [i for i in self.agenda.listar() if i.dt.date() == agora.date() and i.dt > agora]
        if hoje:
            itens = [f"{i.texto or 'alarme'} às {hora_curta(i.dt)}" for i in hoje[:4]]
            plural = "lembretes" if len(hoje) > 1 else "lembrete"
            partes.append(f"Hoje ainda tem {len(hoje)} {plural}: " + "; ".join(itens) + ".")
        else:
            partes.append("Nenhum lembrete para o resto de hoje.")
        return " ".join(partes)

    def _memoria(self, c: Comando) -> str:
        if c.acao == "memorizar":
            if not self.memoria.adicionar(c.alvo):
                return "Isso eu já sabia."
            nome = self.memoria.nome()
            if normalizar(c.alvo).startswith("meu nome e") and nome:
                return f"Prazer, {nome}. Vou lembrar."
            return "Pode deixar, vou lembrar."
        if c.acao == "memoria_listar":
            fatos = self.memoria.textos()
            if not fatos:
                return "Ainda não sei nada sobre você. Diga, por exemplo: lembra que eu gosto de café."
            return "Eu sei que: " + "; ".join(fatos[:8]) + "." + (f" E mais {len(fatos) - 8}." if len(fatos) > 8 else "")
        # memoria_esquecer
        if c.alvo == "tudo":
            if not self.confirmar("Quer que eu esqueça tudo o que sei sobre você?"):
                return "Tudo bem, não apaguei nada."
        fora = self.memoria.esquecer(c.alvo)
        if not fora:
            return "Não achei isso na minha memória."
        return "Esqueci." if len(fora) == 1 else f"Esqueci {len(fora)} coisas."

    def confirmar(self, pergunta: str) -> bool:
        r = normalizar(self.perguntar(pergunta))
        return r in SIM or r.startswith("sim")

    def _descrever(self, item) -> str:
        from .agenda import quando_falado, quando_repetido
        if item.tipo == "timer" and item.texto:
            o_que = f"timer {item.texto}"
        else:
            o_que = item.texto or (f"timer de {duracao_falada(item.segundos)}" if item.segundos else "alarme")
        if item.repetir:
            return f"{o_que}, {quando_repetido(item.dt, item.repetir)}"
        return f"{o_que}, {quando_falado(item.dt, self.relogio())}"

    def _lembretes(self, c: Comando) -> str:
        from datetime import timedelta

        from .agenda import calcular_quando, quando_falado, quando_repetido
        agora = self.relogio()
        if c.acao == "lembrete":  # relativo: "daqui a 10 minutos"
            seg = int(c.valor or 0)
            item = self.agenda.adicionar(agora + timedelta(seconds=seg), c.alvo.rstrip("."), segundos=seg)
            if item.texto:
                return f"Certo, te lembro em {duracao_falada(seg)}."
            return f"Timer de {duracao_falada(seg)} começando agora."
        if c.acao == "timer":  # "timer de 5 minutos", "timer do arroz de 10 minutos"
            seg = int(c.valor or 0)
            nome = c.alvo.rstrip(".")
            self.agenda.adicionar(agora + timedelta(seconds=seg), nome, segundos=seg, tipo="timer")
            return f"Timer {nome + ' ' if nome else ''}de {duracao_falada(seg)} começando agora."
        if c.acao == "soneca":
            ultimo = self.agenda.ultimo_vencido
            if not ultimo or agora - ultimo[1] > timedelta(minutes=30):
                return "Não teve nenhum aviso agora há pouco para adiar."
            item, seg = ultimo[0], int(c.valor or 300)
            self.agenda.adicionar(agora + timedelta(seconds=seg), item.texto, segundos=item.segundos, tipo=item.tipo)
            self.agenda.ultimo_vencido = None
            return f"Certo, te aviso de novo em {duracao_falada(seg)}."
        if c.acao == "agendar":  # hora marcada
            quando = calcular_quando(c.hora, c.dia, agora, c.periodo)
            item = self.agenda.adicionar(quando, c.alvo.rstrip("."), c.repetir)
            quando_txt = quando_repetido(quando, c.repetir) if c.repetir else quando_falado(quando, agora)
            return f"Certo, {'te lembro' if item.texto else 'alarme para'} {quando_txt}."
        if c.acao == "lembretes_listar":
            itens = self.agenda.listar()
            if not itens:
                return "Você não tem nenhum lembrete."
            frases = [self._descrever(i) for i in itens[:5]]
            extra = f" E mais {len(itens) - 5}." if len(itens) > 5 else ""
            return f"Você tem {len(itens)}: " + "; ".join(frases) + "." + extra
        if c.acao == "timer_cancelar":
            filtro = c.alvo or "timers"
            if filtro == "proximo":
                com_texto = [i for i in self.agenda.listar() if i.texto]
                filtro = normalizar(com_texto[0].texto) if com_texto else "nada-para-cancelar"
            fora = self.agenda.cancelar(filtro)
            if not fora:
                return "Não achei nada para cancelar."
            if len(fora) == 1:
                return f"Cancelei: {self._descrever(fora[0])}."
            return f"Cancelei {len(fora)}."
        # timer_restante
        itens = self.agenda.listar()
        if not itens:
            return "Não há nenhum timer ativo."
        falta = duracao_falada(max(1, round((itens[0].dt - agora).total_seconds())))
        return f"Faltam {falta}." + (f" Há mais {len(itens) - 1} na fila." if len(itens) > 1 else "")

    def executar(self, c: Comando) -> str:
        a = c.acao
        if a == "encerrar":
            raise Encerrar
        if a in ("lembrete", "timer", "soneca", "agendar", "lembretes_listar", "timer_cancelar", "timer_restante"):
            return self._lembretes(c)
        if a == "datas":
            return self.datas(c.alvo, c.hora)
        if a == "versao":
            from . import DATA_VERSAO, __version__
            ano, mes, dia = (int(x) for x in DATA_VERSAO.split("-"))
            return f"Sou a Morrigan versão {__version__}, de {dia} de {MESES[mes - 1]} de {ano}."
        if a in ("memorizar", "memoria_listar", "memoria_esquecer"):
            return self._memoria(c)
        if a == "resumo":
            return self.resumo()
        if a in ("cotacao", "noticias"):
            from . import info
            try:
                return info.cotacao(c.alvo) if a == "cotacao" else info.noticias()
            except Exception as e:
                log.warning("%s: %s", a, e)
                return "Não consegui buscar isso agora. Verifique a internet."
        if a == "calcular":
            from .calc import extrair, responder
            # Vindo do cérebro, o alvo pode ser a conta em palavras.
            return responder(c.alvo if not re.search(r"[a-z]", c.alvo) else (extrair("quanto é " + c.alvo) or c.alvo))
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


class Morrigan:
    def __init__(self, cfg: Config) -> None:
        from .cerebro import Cerebro
        from .ouvido import Cortador, Microfone, Transcritor
        from .voz import Voz, alarme, bipe

        self.cfg = cfg
        self.bipe, self.alarme = bipe, alarme
        self.acordar = threading.Event()  # tira o loop da escuta de fundo
        self.pedido_atalho = False
        self.sair = False
        self.ultima_fala = ""
        self.silencio_ate: datetime | None = None  # "não me perturbe"
        self.avisos: queue.Queue[str] = queue.Queue()
        self.bandeja = None
        try:
            from .bandeja import Bandeja
            self.bandeja = Bandeja(self._sair, self.reiniciar, self._proximos_lembretes)
        except Exception as e:
            log.warning("bandeja indisponível: %s", e)
        # Carrega em paralelo: reconhecimento e lista de programas enquanto a voz carrega.
        from concurrent.futures import ThreadPoolExecutor
        t0 = time.monotonic()
        print("Carregando voz, reconhecimento de fala e programas...")
        with ThreadPoolExecutor(max_workers=2) as fila:
            f_ouvido = fila.submit(Transcritor, cfg)
            f_apps = fila.submit(pc.listar_apps)
            self.voz = Voz(cfg)
            self.ouvido = f_ouvido.result()
            self.apps = f_apps.result()
        self.cortador = Cortador(cfg)
        log.info("carregada em %.1fs (%d programas)", time.monotonic() - t0, len(self.apps))
        self.cerebro = Cerebro(cfg)
        self.tem_cerebro = self.cerebro.disponivel()
        if self.tem_cerebro:
            threading.Thread(target=self.cerebro.aquecer, daemon=True).start()
        self.executor = Executor(cfg, self.apps, self._perguntar, self._avisar,
                                 arquivo_agenda=RAIZ / "lembretes.json",
                                 arquivo_memoria=RAIZ / "memoria.json")
        self.mic = Microfone(cfg.microfone)

    # ----- estado e eventos -----

    def _estado(self, nome: str) -> None:
        if self.bandeja:
            self.bandeja.estado(nome)

    def _falar(self, texto: str, guardar: bool = True) -> None:
        if texto:
            if guardar:
                self.ultima_fala = texto  # para o "repete"
            self._estado("falando")
            self.voz.falar(texto)
            self._estado("esperando")

    def _proximos_lembretes(self) -> list[str]:
        """Textos para o menu do ícone ('pagar a conta — amanhã às 9 horas')."""
        if not hasattr(self, "executor"):
            return []  # o ícone aparece antes de o resto carregar
        return [self.executor._descrever(i).replace(", ", " — ", 1) for i in self.executor.agenda.listar()]

    def _sobre_mim(self, cmd: Comando) -> str | None:
        """Comandos sobre a própria Morrigan. None = não é um deles."""
        if cmd.acao == "repetir":
            if not self.ultima_fala:
                return "Ainda não falei nada."
            self._falar(self.ultima_fala, guardar=False)
            return ""
        if cmd.acao == "voz_ajuste":
            self.voz.ajustar(cmd.alvo)
            return {"devagar": "Assim, mais devagar, está melhor?", "rapido": "Assim, mais rápido, está melhor?",
                    "baixo": "Assim está melhor?", "alto": "Assim está melhor?"}[cmd.alvo]
        if cmd.acao == "diagnostico":
            return self.diagnostico()
        if cmd.acao == "nao_perturbe":
            from datetime import timedelta
            if not cmd.valor:
                self.silencio_ate = None
                self._estado("esperando")
                return "Voltei. Pode me chamar."
            self.silencio_ate = datetime.now() + timedelta(seconds=int(cmd.valor))
            from .agenda import hora_curta
            return (f"Certo, não vou atender pelo nome até as {hora_curta(self.silencio_ate)}. "
                    f"Lembretes só na tela. Para me chamar, use o atalho.")
        if cmd.acao == "reiniciar_morrigan":
            self._falar("Reiniciando.")
            self.reiniciar()
            return ""
        return None

    def diagnostico(self) -> str:
        """Confere microfone, cérebro e internet e diz o que achou."""
        import httpx
        partes = []
        if self.mic.funcionando:
            partes.append(f"Microfone: {self.mic.dispositivo}, funcionando.")
        else:
            partes.append("Microfone: não estou recebendo áudio. Confira se o fone está conectado.")
        try:
            modelos = [m["name"] for m in self.cerebro.http.get("/api/tags").json().get("models", [])]
            if self.cfg.ollama_modelo in modelos:
                partes.append(f"Cérebro: {self.cfg.ollama_modelo}, pronto.")
            else:
                partes.append(f"Cérebro: o Ollama está aberto, mas falta o modelo {self.cfg.ollama_modelo}. "
                              "Rode o instalador de novo.")
        except Exception:
            partes.append("Cérebro: o Ollama não está respondendo. Abra o Ollama pelo Menu Iniciar.")
        try:
            httpx.get("https://www.google.com/generate_204", timeout=5).raise_for_status()
            partes.append("Internet: ok.")
        except Exception:
            partes.append("Internet: sem conexão. Pesquisa, clima, cotações e notícias não vão funcionar.")
        partes.append(f"Lembretes ativos: {len(self.executor.agenda.listar())}.")
        return " ".join(partes)

    def reiniciar(self) -> None:
        """Abre uma Morrigan nova (relê o config.toml) e encerra esta."""
        import subprocess
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pythonw if pythonw.exists() else sys.executable)
        subprocess.Popen([exe, "-m", "morrigan", "--reiniciado"], cwd=str(RAIZ),
                         creationflags=0x00000008 | 0x00000200)  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        self._sair()

    def _sair(self) -> None:
        self.sair = True
        self.voz.parar()
        self.acordar.set()

    def _avisar(self, frase: str) -> None:
        """Chamado pelos timers (outra thread): o loop principal fala o aviso."""
        if self.bandeja:
            self.bandeja.notificar(frase)  # aparece na tela mesmo sem som
        self.avisos.put(frase)
        self.acordar.set()

    def _atalho(self) -> None:
        if self.voz.falando.is_set():
            self.voz.parar()  # atalho durante a fala = cala
        else:
            self.pedido_atalho = True
            self.acordar.set()

    def _bipe_entendi(self) -> None:
        """Bipe descendente em paralelo: 'ouvi, estou pensando' sem atrasar nada."""
        threading.Thread(target=self.bipe, args=(False,), daemon=True).start()

    def em_silencio(self) -> bool:
        if self.silencio_ate and datetime.now() >= self.silencio_ate:
            self.silencio_ate = None  # acabou o tempo
        return self.silencio_ate is not None

    def _dar_avisos(self) -> None:
        while not self.avisos.empty():
            frase = self.avisos.get_nowait()
            if self.em_silencio():
                log.info("aviso só na tela (não perturbe): %s", frase)
                continue  # a notificação na tela já saiu em _avisar
            self.alarme()
            self._falar(frase)

    # ----- escuta -----

    def _abaixar_som(self) -> int | None:
        """Se o PC estiver alto, baixa para ela te ouvir. Devolve o volume para restaurar."""
        if not self.cfg.abaixar_ao_ouvir:
            return None
        try:
            v = pc.volume_atual()
            if v > 25 and not pc.esta_mudo():
                pc.volume_definir(max(10, v // 3))
                return v
        except Exception as e:
            log.warning("abaixar som: %s", e)
        return None

    def _ouvir(self, espera: float) -> str:
        self._estado("ouvindo")
        volume_antes = self._abaixar_som()
        try:
            audio = self.cortador.proxima_fala(self.mic, espera_max=espera, pausar=self.voz.falando)
        finally:
            if volume_antes is not None:
                pc.volume_definir(volume_antes)  # devolve antes de executar o pedido
        if audio is None:
            self._estado("esperando")
            return ""
        self._estado("pensando")
        self._bipe_entendi()
        t0 = time.monotonic()
        texto = self.ouvido.transcrever(audio)
        log.info("ouvi (%.1fs): %s", time.monotonic() - t0, texto)
        self._estado("esperando")
        return texto

    def _perguntar(self, pergunta: str) -> str:
        self._falar(pergunta)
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
        try:
            proprio = self.executor.personalizado(frase)
        except Exception as e:
            log.exception("comando personalizado")
            proprio = f"Erro no comando personalizado: {e}"
        if proprio is not None:
            log.info("personalizado: %r -> %s", frase, proprio)
            self._falar(proprio)
            return False
        cmd = interpretar(frase)
        resposta = ""
        conversa = False
        if cmd is not None:
            sobre = self._sobre_mim(cmd)
            if sobre is not None:
                self._falar(sobre)
                return False
        if cmd is None:
            if not self.tem_cerebro:
                self.tem_cerebro = self.cerebro.disponivel()
            if not self.tem_cerebro:
                self._falar("Não entendi, e o Ollama não está rodando para eu pensar.")
                return False
            self._estado("pensando")
            t0 = time.monotonic()
            try:
                cmd, resposta = self.cerebro.pensar(frase, self.executor.memoria.textos())
            except Exception as e:
                log.warning("cérebro falhou: %s", e)
                cmd, resposta = None, "Tive um problema para pensar nisso. Tente de novo."
            log.info("cérebro (%.1fs): %s | %s", time.monotonic() - t0, cmd, resposta)
            conversa = cmd is None
            # Modelo pequeno às vezes esquece o termo da busca: usa a própria frase.
            if cmd and cmd.acao in ("pesquisar", "youtube") and not cmd.alvo:
                cmd = Comando(cmd.acao, termo_da_frase(frase))
        if cmd is not None:
            log.info("comando: %s", cmd)
            try:
                resposta = self.executor.executar(cmd)
            except Encerrar:
                raise
            except Exception as e:
                log.exception("comando falhou: %s", cmd)
                resposta = "Não consegui fazer isso."
        self._falar(resposta)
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
            keyboard.add_hotkey(self.cfg.atalho, self._atalho)
        dica = []
        if modo in ("palavra", "ambos"):
            dica.append('diga "Morrigan"')
        if modo in ("atalho", "ambos"):
            dica.append(f"aperte {self.cfg.atalho.upper()}")
        print(f"\nMorrigan pronta: {' ou '.join(dica)}. Para sair: \"tchau Morrigan\" ou o ícone perto do relógio.\n")
        from . import __version__
        log.info("pronta (versão %s, modo=%s, modelo=%s, voz=%s)", __version__, modo,
                 self.cfg.ollama_modelo, self.cfg.motor_voz)
        nome = self.executor.memoria.nome()
        self._falar(f"Oi, {nome}. Morrigan pronta." if nome else "Morrigan pronta.")
        while True:
            self.acordar.clear()
            if self.sair:
                return
            self._dar_avisos()
            if self.pedido_atalho:
                self.pedido_atalho = False
                self._atender(self._ouvir_pedido())
                continue
            audio = self.cortador.proxima_fala(self.mic, pausar=self.voz.falando, interromper=self.acordar)
            if audio is None or modo == "atalho":
                continue
            texto = self.ouvido.transcrever(audio)
            chamou, resto = remover_ativacao(texto, self.cfg.palavras_ativacao)
            log.info("fundo: %r (chamou=%s)", texto, chamou)
            if not chamou:
                continue
            if self.em_silencio():
                cmd = interpretar(resto) if resto else None
                if not (cmd and cmd.acao == "nao_perturbe" and not cmd.valor):
                    continue  # em silêncio só atende "Morrigan, pode voltar"
            if not resto:  # só chamou o nome: espera o pedido
                resto = self._ouvir_pedido()
            elif len(resto) >= 3:
                self._bipe_entendi()  # "Morrigan, abre o Chrome" de uma vez
            if len(resto) < 3:  # sobra sem sentido ("com br")
                continue
            self._atender(resto)


def configurar_log() -> None:
    from logging.handlers import RotatingFileHandler
    # Até 1 MB por arquivo, guardando os 3 anteriores (morrigan.log.1, .2, .3).
    arquivo = RotatingFileHandler(RAIZ / "morrigan.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        handlers=[arquivo])
    for barulhento in ("httpx", "httpcore", "faster_whisper"):
        logging.getLogger(barulhento).setLevel(logging.WARNING)  # uma linha por pedido enche o registro


def pegar_trava(espera: float = 0.0) -> bool:
    """Impede duas Morrigans ao mesmo tempo (ex.: início com o Windows + clique).

    espera > 0: aguarda a anterior fechar (usado ao reiniciar)."""
    import ctypes
    k = ctypes.windll.kernel32
    fim = time.monotonic() + espera
    while True:
        h = k.CreateMutexW(None, False, "Local\\MorriganAssistente")
        if k.GetLastError() != 183:  # ERROR_ALREADY_EXISTS
            return True  # a trava fica aberta enquanto esta Morrigan viver
        k.CloseHandle(h)
        if time.monotonic() >= fim:
            return False
        time.sleep(0.5)


def main() -> None:
    # Sem janela (pythonw): não há console para os print().
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    configurar_log()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if not pegar_trava(espera=15 if "--reiniciado" in sys.argv else 0):
        print("A Morrigan já está aberta (veja o ícone perto do relógio).")
        log.info("segunda instância recusada")
        return
    m = Morrigan(carregar())
    try:
        m.rodar()
    except (Encerrar, KeyboardInterrupt):
        m.voz.falar("Até mais.")
    finally:
        if m.bandeja:
            m.bandeja.parar()
        log.info("encerrada")
        logging.shutdown()
        # Garante que o processo termina (e solta a trava) mesmo se alguma thread de
        # biblioteca ficar presa. Lembretes e memória já são salvos a cada mudança.
        os._exit(0)


if __name__ == "__main__":
    main()
