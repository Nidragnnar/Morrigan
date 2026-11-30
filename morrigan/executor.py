"""Executor: transforma um Comando em ação no PC e na frase que a Morrigan fala."""

from __future__ import annotations

import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import pc
from .comandos import Comando, interpretar, normalizar
from .config import Config

log = logging.getLogger("morrigan.executor")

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
        # Tarefas de texto livre no cérebro (traduzir, resumir): llm(instrução, texto) -> texto.
        self.llm: Callable[[str, str], str] | None = None

    def _pomodoro(self, foco: int, rodadas: int = 4, pausa: int = 300, pausa_longa: int = 900) -> str:
        """Agenda o ciclo inteiro: foco, pausa curta... e pausa longa no fim."""
        from datetime import timedelta
        self.agenda.cancelar("pomodoro")  # um ciclo por vez
        t = self.relogio()
        for r in range(1, rodadas + 1):
            t += timedelta(seconds=foco)
            if r < rodadas:
                self.agenda.adicionar(t, f"Pomodoro: fim do foco {r} de {rodadas}. Pausa de "
                                         f"{duracao_falada(pausa)}.", tipo="aviso")
                t += timedelta(seconds=pausa)
                self.agenda.adicionar(t, f"Pomodoro: fim da pausa. Foco {r + 1} de {rodadas}.", tipo="aviso")
            else:
                self.agenda.adicionar(t, f"Pomodoro: ciclo completo! Pausa longa de {duracao_falada(pausa_longa)}.",
                                      tipo="aviso")
        return (f"Pomodoro começando: {rodadas} rodadas de {duracao_falada(foco)} de foco, com pausas de "
                f"{duracao_falada(pausa)}. Para parar, diga: cancela o pomodoro.")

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
        if a in ("ler_selecao", "traduzir", "resumir"):
            return self._selecao(c)
        if a == "converter":
            from . import info
            from .conversao import converter
            valor, de, para = c.alvo.split("|")
            try:
                return converter(float(valor), de, para, cotacao=info.preco_em_reais)
            except Exception as e:
                log.warning("conversão: %s", e)
                return "Não consegui buscar a cotação agora. Verifique a internet."
        if a == "pomodoro":
            return self._pomodoro(int(c.valor or 1500))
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
