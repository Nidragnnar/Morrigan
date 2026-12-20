"""Programa principal: ouve, entende, age e responde."""

from __future__ import annotations

import logging
import os
import queue
import re
import sys
import threading
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from . import estado, eventos, pc
from .comandos import Comando, remover_ativacao
from .roteador import acordou, corrigir_comando_do_cerebro, interpretar  # noqa: F401
from .config import RAIZ, Config, carregar
from .contexto import resolver
from .ouvido import alucinacao
# Reexporta o que antes morava aqui (testes e outros módulos usam app.X).
from .habilidades.base import Evento
from .memoria import assunto_de, resposta_troca, sensivel
from .texto import normalizar, ordem_de_parar, parece_eco, segunda_pessoa  # noqa: F401 (reexportado)
from .executor import (  # noqa: F401
    DIAS, MESES, SIM, SITES, Encerrar, Executor, data_falada, duracao_falada, hora_falada,
    termo_da_frase,
)

log = logging.getLogger("morrigan")

_TRAVA_ROTINA = threading.Lock()
# No meio da rotina, só isto interrompe ("ok", "beleza" e "pausa a música" não).
_PARAR_ROTINA = re.compile(r"(?:para|pare|parar|pode parar|chega|ja chega|cancela|cancelar|para tudo|interrompe)")

# Depois destes comandos ela escuta 5 s sem o nome ("fecha ele", "mais um pouco", "e amanhã?").
CONTINUA_APOS = frozenset({"abrir", "focar", "spotify", "clima", "cotacao", "volume_subir", "volume_descer",
                           "volume_definir", "pesquisar", "youtube", "midia_proxima", "midia_anterior", "mudo", "som"})
# Nessa escuta sem o nome, só isto (e as continuações, que passam pela segurança). "Para" e "tchau" da TV,
# desligar, fechar ou digitar exigem o nome.
ACEITA_SEM_NOME = frozenset({"abrir", "focar", "spotify", "clima", "cotacao", "volume_subir", "volume_descer",
                             "volume_definir", "pesquisar", "youtube", "midia_proxima", "midia_anterior", "hora", "data"})
SEGUIDAS_SEM_NOME = 3
# Voz do dono: estes comandos valem para qualquer voz; o aviso sai no máximo a cada 10 minutos.
_COMANDOS_DA_VOZ = ("voz_aprender", "voz_esquecer", "voz_quem")
ESPERA_VOZ = 5  # s: julgamento que passa disso não segura o pedido (a fala vale)
AVISO_VOZ = "Ouvi meu nome, mas não reconheci a voz. Se for você, diga: Morrigan, aprende a minha voz."
AVISO_VOZ_INTERVALO = 600

# Respostas naturais de "sim" para "Quer que eu guarde...?".
_ACEITE = r"(?:pode )?guard\w*(?: sim| sim por favor| por favor)?|quero|aham|uhum|isso mesmo|por favor|pode sim|claro que sim"



# Frase sua que pode virar lembrança: curta, sem vírgula, sem "ou" e sem palavra de pergunta (E2).
_DECLARACAO = re.compile(r"(?!.*\b(?:qual|quais|como|onde|quando|quanto|quanta|por que|porque|sera|normal|ou|se)\b)"
                         r"[^,]{3,90}")

class Morrigan:
    def __init__(self, cfg: Config) -> None:
        from .cerebro import Cerebro
        from .ouvido import Cortador, Microfone, Transcritor, aquecer_detector, detector_da_config
        from .voz import Voz, alarme, bipe

        self.cfg = cfg
        self.bipe, self.alarme = bipe, alarme
        self.acordar = threading.Event()  # tira o loop da escuta de fundo
        self.pedido_atalho = False
        self.sair = False
        self.ultima_fala = ""
        self.silencio_ate: datetime | None = None  # "não me perturbe"
        self.avisos: queue.Queue[str] = queue.Queue()
        self.rotina = None  # rotina rodando em fundo (E4): "para" interrompe
        self.para_falar: queue.Queue[str] = queue.Queue()  # amostras do painel, faladas pelo laço
        self.bandeja = None
        try:
            from .bandeja import Bandeja
            self.bandeja = Bandeja(self._sair, self.reiniciar, self._proximos_lembretes,
                                   corvo=(lambda: self.cfg.corvo_mostrar, self._mostrar_corvo),
                                   painel=self.abrir_painel,
                                   versao=lambda: self.versao.nova if getattr(self, "versao", None) else None)
            self._ligar_bandeja()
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
        # Numa pausa curta ela já começa a reconhecer; se a fala continuar, descarta.
        if cfg.antecipar_fala:
            self.cortador = Cortador(cfg, ao_pausar=self._antecipar, ao_retomar=self.ouvido.descartar,
                                     detector=detector_da_config(cfg))
        else:
            self.cortador = Cortador(cfg, detector=detector_da_config(cfg))
        if cfg.fim_pela_voz:  # o Silero carrega agora, não na primeira fala
            threading.Thread(target=aquecer_detector, daemon=True, name="silero").start()
        log.info("carregada em %.1fs (%d programas)", time.monotonic() - t0, len(self.apps))
        self.cerebro = Cerebro(cfg, RAIZ / "conversa.json")
        from .visao import Olhos
        self.olhos = Olhos(cfg.ollama_url, cfg.visao_modelo)  # "o que tem na minha tela?"
        self.tem_cerebro = self.cerebro.disponivel()
        # O cérebro grande só é carregado depois da 1ª checagem do modo jogo (ControladorJogo):
        # se você já estiver jogando, ele nem ocupa a placa.
        self.executor = Executor(cfg, self.apps, self._perguntar, self._avisar,
                                 arquivo_agenda=RAIZ / "lembretes.json",
                                 arquivo_memoria=RAIZ / "memoria.json")
        self.executor.llm = self.cerebro.tarefa
        self.executor.nucleo = self  # para a habilidade "morrigan" (voz, modo jogo, reiniciar...)
        from .contexto import Recente
        self.recente = Recente()  # o que ela fez nos últimos 2 min ("fecha ele", "de novo")
        self.mic = Microfone(cfg.microfone)
        # Modo jogo: libera a placa de vídeo quando você joga.
        from .jogo import ControladorJogo
        self._trava_cerebro = threading.Lock()  # não troca de modelo no meio de uma resposta
        self.jogo = ControladorJogo(cfg, self.cerebro, self._trava_cerebro,
                                    ao_mudar=lambda ligado, modelo: self._estado("esperando"),
                                    pode_aquecer=lambda: self.tem_cerebro)
        self.jogo.iniciar()
        self._ligar_vetores(RAIZ / "memoria.json.vetores")  # busca por significado na memória (se configurada)
        # Computador: amostra processador e placa a cada 2 s ("por que o PC está lento?").
        from .maquina import Vigia as VigiaMaquina
        self.maquina = VigiaMaquina()
        self.maquina.iniciar()
        # Versão nova: uma pergunta por dia ao GitHub; o aviso é só na tela (bandeja e painel).
        from .versao import AvisoVersao
        self.versao = AvisoVersao(cfg, RAIZ / "versao.json",
                                  lambda texto: self.bandeja.notificar(texto) if self.bandeja else log.info(texto),
                                  lambda: bool(self.jogo.jogando),
                                  ao_mudar=lambda: self.bandeja and self.bandeja.atualizar_menu())
        if self.bandeja:
            self.bandeja.atualizar_menu()  # versão nova já guardada de outro dia
        self.versao.iniciar()
        # Vigia: falar por cima dela faz ela parar e ouvir (E4).
        from .ouvido import Vigia
        self.vigia = Vigia(self.mic, self.cortador, self.voz.falando, self._vigia_ligada, self.voz.parar,
                           trava=self.voz.trava)
        self.vigia.iniciar()
        # Corvo no desktop (E5a): outro processo, alimentado pelo canal de eventos.
        from .corvo_ponte import PonteCorvo
        self.corvo = PonteCorvo(cfg, self._pedido_corvo)
        eventos.canal.assinar(self.corvo.receber)
        # Registro em memória para o painel (E5b): nunca vai para o disco.
        from .registro import Registro
        self.registro = Registro()
        from .historico import Historico
        self.historico = Historico(RAIZ / "historico.jsonl")  # 30 dias, só no seu PC
        eventos.canal.assinar(self.registro.evento)
        # Painel (E5b): outro processo; lê e muda os dados só pelo Atendente.
        from .painel_atendente import Atendente
        from .painel_ponte import PontePainel
        self.painel = PontePainel(cfg, Atendente(self), avisar=self._avisar)
        eventos.canal.assinar(self.painel.receber)
        self.painel_ao_iniciar = False  # --abrir-painel: reiniciada pelo painel
        # Primeiros passos: na primeira abertura ela testa o microfone e ensina 4 pedidos.
        from .primeiros_passos import PrimeirosPassos
        self.primeiros = PrimeirosPassos(self, RAIZ)
        self.reiniciado = False      # --reiniciado: não é a primeira abertura de verdade
        self.guia_pendente = False   # o painel pediu o guia: o laço principal conduz
        # Voz do dono: só atende as vozes que aprendeu (sem nenhuma, todo mundo).
        from .aprender_voz import AprenderVoz
        from .voz_dono import VozDono
        self.dono = VozDono(cfg, RAIZ)
        self.aprender_voz = AprenderVoz(self)
        self.voz_pendente: str | None = None  # o painel pediu para aprender: o laço principal conduz
        self.aprendendo_voz = False  # durante o "aprende a minha voz" toda voz vale
        threading.Thread(target=self.dono.aquecer, daemon=True).start()  # o modelo leva ~0,3 s para carregar

    # ----- estado e eventos -----

    _ESPECIFICO = {"ouvindo": "assistant.listening", "pensando": "assistant.thinking",
                   "falando": "assistant.speaking"}

    def _antecipar(self, audio) -> None:
        # No jogo a escuta de fundo ouve a conversa com os amigos: não gasta processador antecipando.
        jogo = getattr(self, "jogo", None)
        if not (jogo and jogo.jogando):
            self.ouvido.antecipar(audio)

    def _estado(self, nome: str) -> None:
        if nome == "esperando" and getattr(self, "jogo", None) and self.jogo.ativo:
            nome = "jogo"
        if nome == getattr(self, "_estado_atual", None):
            return
        self._estado_atual = nome
        eventos.canal.publicar("assistant.state_changed", estado=nome)
        if nome in self._ESPECIFICO:
            eventos.canal.publicar(self._ESPECIFICO[nome])

    def _ligar_bandeja(self) -> None:
        eventos.canal.assinar(self._evento_bandeja)

    def _evento_bandeja(self, e: dict) -> None:
        if e["evento"] == "assistant.state_changed" and self.bandeja:
            self.bandeja.estado(e["estado"])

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

    def _pensar_falando(self, frase: str) -> tuple[Comando | None, str, bool]:
        """Pergunta ao cérebro e já vai falando cada frase da conversa assim que fica pronta.

        Devolve (comando, resposta completa, se algo já foi falado)."""
        fatos = self._fatos_turno = self.executor.memoria.relevantes(frase)  # só o que tem a ver com a pergunta
        if not self.voz.pode_falar_de_outra_thread:  # voz do Windows: jeito antigo
            with self._trava_cerebro:
                cmd, resposta = self.cerebro.pensar(frase, fatos)
            return cmd, resposta, False
        fila: queue.Queue[str | None] = queue.Queue()
        estado = {"falou": False, "cortada": False, "primeira": None}
        cancelar = threading.Event()
        t0 = time.monotonic()

        def falador() -> None:
            while (f := fila.get()) is not None:
                if estado["cortada"]:
                    continue  # atalho apertado: descarta o resto da resposta
                if estado["primeira"] is None:
                    estado["primeira"] = time.monotonic() - t0
                self._estado("falando")
                self.voz.falar(f)
                estado["falou"] = True
                estado["cortada"] = self.voz.foi_interrompida()
                if estado["cortada"]:
                    cancelar.set()  # o cérebro para de escrever o resto

        t = threading.Thread(target=falador, daemon=True)
        t.start()
        try:
            with self._trava_cerebro:
                cmd, resposta = self.cerebro.pensar_em_fluxo(frase, fatos, ao_falar=fila.put, cancelar=cancelar)
        finally:
            fila.put(None)
            t.join()
            self._estado("esperando")
        if estado["primeira"] is not None:
            log.info("primeira frase falada em %.2fs", estado["primeira"])
        return cmd, resposta, estado["falou"]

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
        if getattr(self, "jogo", None):
            partes.append(f"Cérebro em uso: {self.jogo.explicar()}.")
        from . import maquina
        from .habilidades.computador import resumo
        partes.append(resumo(maquina.retratar(getattr(self, "maquina", None)), "Computador"))  # só dados locais
        return " ".join(partes)

    def reiniciar(self, abrir_painel: bool = False) -> None:
        """Abre uma Morrigan nova (relê o config.toml) e encerra esta.

        abrir_painel: reiniciada pelo painel; a nova abre o painel de volta (em Configurações)."""
        import subprocess
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pythonw if pythonw.exists() else sys.executable)
        args = [exe, "-m", "morrigan", "--reiniciado"] + (["--abrir-painel"] if abrir_painel else [])
        subprocess.Popen(args, cwd=str(RAIZ),
                         creationflags=0x00000008 | 0x00000200)  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        self._sair()

    def _sair(self) -> None:
        self.sair = True
        if getattr(self, "jogo", None):
            self.jogo.parar()
        if getattr(self, "maquina", None):
            self.maquina.parar()
        if getattr(self, "versao", None):
            self.versao.parar()
        self.voz.parar()
        self.acordar.set()

    # ----- rotinas em fundo (E4) -----

    def iniciar_rotina(self, execucao) -> str:
        """Roda a rotina numa linha de fundo; a escuta continua e "para" interrompe. O resumo vem como aviso."""
        with _TRAVA_ROTINA:  # voz e painel ao mesmo tempo: só uma
            if getattr(self, "rotina", None) is not None:
                return f"Já estou rodando a rotina {self.rotina.plano.nome}."
            self.rotina = execucao
        threading.Thread(target=self._rodar_rotina, args=(execucao,), daemon=True, name="rotina").start()
        return ""

    def _rodar_rotina(self, execucao) -> None:
        from . import rotinas
        com = False
        try:
            import comtypes
            comtypes.CoInitialize()  # volume (COM) nesta linha
            com = True
        except Exception:
            log.debug("COM indisponível na rotina", exc_info=True)
        try:
            frase = rotinas.resumo(execucao.plano, execucao.rodar())
        except Exception:
            log.exception("rotina %s", execucao.plano.nome)
            frase = f"Tive um problema na rotina {execucao.plano.nome}."
        finally:
            self.rotina = None
            if com:
                import comtypes
                comtypes.CoUninitialize()
        log.info("rotina %s: %s", execucao.plano.nome, frase)
        self._avisar(frase)

    def parar_rotina(self) -> str:
        """"Para" durante a rotina: interrompe entre um passo e outro. "" se nenhuma roda."""
        rotina = getattr(self, "rotina", None)
        if rotina is None:
            return ""
        rotina.cancelar()
        return f"Vou parar a rotina {rotina.plano.nome}."

    def _avisar(self, frase: str) -> None:
        """Chamado pelos timers (outra thread): o loop principal fala o aviso."""
        if self.bandeja:
            self.bandeja.notificar(frase)  # aparece na tela mesmo sem som
        self.avisos.put(frase)
        self.acordar.set()

    def _pedido_corvo(self, pedido: str) -> None:
        """Pedidos do corvo: clique = painel; menu = ouvir (como o atalho) ou esconder."""
        if pedido == "painel":
            self.abrir_painel()
        elif pedido == "ouvir":
            self._atalho()
        elif pedido == "esconder":
            self._mostrar_corvo(False)

    def abrir_painel(self, secao: str | None = None) -> None:
        if getattr(self, "painel", None):
            self.painel.abrir(secao)

    def _mostrar_corvo(self, ligar: bool) -> None:
        if getattr(self, "corvo", None):
            self.corvo.mostrar(ligar)
        else:
            self.cfg.corvo_mostrar = ligar

    def _atalho(self) -> None:
        if self.voz.falando.is_set():
            self.voz.parar()  # atalho durante a fala = cala
            guia = getattr(self, "primeiros", None)
            if guia is not None and guia.esperando_atalho:  # no guia, enquanto ela explica: já vale
                self.pedido_atalho = True
                self.acordar.set()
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

    def falar_depois(self, frase: str) -> None:
        """Outra thread (painel) quer que ela fale: o laço principal fala, na thread da voz."""
        self.para_falar.put(frase)
        self.acordar.set()

    def _dar_avisos(self) -> None:
        while not self.para_falar.empty():
            self._falar(self.para_falar.get_nowait(), guardar=False)
        while not self.avisos.empty():
            frase = self.avisos.get_nowait()
            if self.em_silencio():
                log.info("aviso só na tela (não perturbe): %s", frase)
                continue  # a notificação na tela já saiu em _avisar
            self.alarme()
            self._falar(self.executor.persona.falar(Evento("aviso", frase, direto=True, conteudo=True)))
            dito = self._pegar_interrupcao()  # aviso cortado conta como dado
            if dito:
                self._atender(dito)

    # ----- escuta -----

    def _abaixar_som(self) -> int | None:
        """Se o PC estiver alto, baixa para ela te ouvir. Devolve o volume para restaurar."""
        if not self.cfg.abaixar_ao_ouvir or getattr(self, "_nao_abaixar", False):
            return None  # escuta sem o nome depois de um comando: a música não afunda a cada pedido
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
        futuro = self._julgar_voz(audio, "pedido")  # junto com o reconhecimento
        texto = self.ouvido.transcrever(audio)
        log.info("ouvi (%.1fs): %s", time.monotonic() - t0, texto)
        self._estado("esperando")
        if self._de_fora(futuro, texto, "pedido"):
            return ""  # voz de fora: como se fosse silêncio (numa pergunta, é um não)
        return texto

    # ----- voz do dono -----

    def _julgar_voz(self, audio, onde: str):
        dono = getattr(self, "dono", None)
        if dono is None or audio is None or getattr(self, "aprendendo_voz", False) or not dono.ativo:
            return None
        anterior = getattr(self, "_futuro_voz", None)
        if anterior is not None and not anterior.done():
            log.warning("voz do dono: o julgamento anterior ainda não acabou; esta fala vale")
            return None  # nunca empilha: um julgamento travado não atrasa todo pedido
        self._futuro_voz = dono.julgar_em_fundo(audio, onde)
        return self._futuro_voz

    def _de_fora(self, futuro, texto: str, onde: str) -> bool:
        """A fala é de uma voz que ela não conhece? Os comandos da voz do dono valem para qualquer voz
        (quem foi recusado por engano consegue aprender de novo ou desligar)."""
        if futuro is None:
            return False
        try:
            j = futuro.result(timeout=ESPERA_VOZ)
        except Exception as e:
            futuro.cancel()
            log.warning("voz do dono: %r", e)
            return False
        self._ultimo_julgamento = j
        if j.aceita:
            return False
        _, resto = remover_ativacao(texto, self.cfg.palavras_ativacao)
        cmd = interpretar(resto) if resto.strip() else None
        if cmd is not None and cmd.acao in _COMANDOS_DA_VOZ:
            log.info("voz de fora (%.2f), mas é comando da voz do dono: vale", j.nota)
            return False
        log.info("ignorei uma voz de fora (%s, nota %.2f): %r", onde, j.nota, texto)
        return True

    def _chamado_de_fora(self, audio, resto: str) -> bool:
        """Chamou o nome, mas com uma voz que ela não conhece? Recusas seguidas ganham um aviso."""
        if not self._de_fora(self._julgar_voz(audio, "nome"), resto, "nome"):
            return False
        agora = time.monotonic()
        self._recusas = [t for t in getattr(self, "_recusas", []) if agora - t < 60] + [agora]
        if (len(self._recusas) >= 2 and not self.em_silencio()
                and agora - getattr(self, "_avisou_voz", -1e9) >= AVISO_VOZ_INTERVALO):
            self._avisou_voz, self._recusas = agora, []
            self._falar(AVISO_VOZ)
        return True

    def pedir_aprender_voz(self, alvo: str = "") -> None:
        """Do painel (outra thread): o laço principal conduz a conversa."""
        aprender = getattr(self, "aprender_voz", None)
        if aprender is not None and aprender.rodando:
            return
        self.voz_pendente = alvo
        self.acordar.set()

    def _vigia_ligada(self) -> bool:
        """Só com a opção ligada, escutando pela palavra e fora do modo jogo (papo com amigos)."""
        jogo = getattr(self, "jogo", None)
        return (self.cfg.interromper_com_voz and self.cfg.modo in ("palavra", "ambos")
                and not (jogo is not None and jogo.ativo))

    def _pegar_interrupcao(self) -> str | None:
        """O que você falou por cima dela. None: ninguém interrompeu; "": só calar (parar, eco, ruído)."""
        vigia = getattr(self, "vigia", None)
        if vigia is None or not vigia.disparou:
            return None
        audio = vigia.pegar()
        futuro = self._julgar_voz(audio, "interrupcao")
        texto = self.ouvido.transcrever(audio) if audio is not None else ""
        if self._de_fora(futuro, texto, "interrupcao"):
            return ""  # a TV (ou ela mesma) falando por cima: só cala
        chamou, resto = remover_ativacao(texto, self.cfg.palavras_ativacao)
        log.info("interrompida por voz: %r", texto)
        if chamou and not resto:
            return self._ouvir_pedido()  # só disse "Morrigan": escuta o pedido
        if not resto.strip() or ordem_de_parar(resto):
            rotina = getattr(self, "rotina", None)
            if rotina is not None and resto.strip() and _PARAR_ROTINA.fullmatch(normalizar(resto)):
                rotina.cancelar()  # "para" por cima do "Estou no meio da rotina..."
            return ""
        if parece_eco(resto, f"{self.voz.ultimo_texto} {self.ultima_fala}"):
            log.info("ouvi a mim mesma: %r", resto)
            return ""
        return resto

    def _perguntar(self, pergunta: str) -> str:
        self._falar(pergunta)
        dito = self._pegar_interrupcao()
        if dito is not None:  # respondeu por cima da pergunta ("para" = silêncio = não)
            print(f"Você: {dito}")
            return dito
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

    def processar(self, frase: str, so_entendido: bool = False) -> bool:
        """Trata um pedido. Devolve True se foi conversa (abre janela de continuação).

        so_entendido: veio da escuta sem o nome depois de um comando; o que as regras e o contexto
        não entendem é ignorado (não vai para o cérebro)."""
        print(f"Você: {frase}")
        self._depois_de_comando = False
        falhou_antes, self._falhou = getattr(self, "_falhou", False), False  # vale só para o próximo pedido
        self.frase_atual = frase  # origem de uma lembrança guardada por voz (E2)
        rotina = getattr(self, "rotina", None)
        if rotina is not None:  # no meio da rotina só o "para" vale (a rotina não para para conversar)
            cmd = interpretar(frase)
            if _PARAR_ROTINA.fullmatch(normalizar(frase)) or (cmd is not None and cmd.acao == "rotina_parar"):
                log.info("rotina %s: parar (%r)", rotina.plano.nome, frase)
                rotina.cancelar()
                self.voz.parar()
                return False
            if so_entendido:
                return False
            if cmd is None or cmd.acao not in ("cancelar_desligar", "encerrar"):  # esses valem no meio da rotina
                self._falar(f"Estou no meio da rotina {rotina.plano.nome}. Diga \"para\" se quiser interromper.")
                return False
        if so_entendido and alucinacao(frase, getattr(getattr(self, "ouvido", None), "sem_fala", None)):
            log.info("continuação sem o nome inventada no ruído (ignorada): %r", frase)
            return False  # "Tchau." ou "Obrigado." que o reconhecimento inventa na música/TV
        try:
            proprio = self.executor.personalizado(frase)
        except Exception as e:
            log.exception("comando personalizado")
            proprio = f"Erro no comando personalizado: {e}"
        if proprio is not None:
            log.info("personalizado: %r -> %s", frase, proprio)
            self._falar(proprio)
            if proprio:  # "": a rotina começou em fundo; o resumo chega como aviso
                self._anotar(frase, proprio, "personalizado")
            return False
        recente = getattr(self, "recente", None)
        ref = resolver(frase, recente, self._perguntar) if recente is not None else None
        if isinstance(ref, str):  # nada para repetir/desfazer, ou você não escolheu o programa
            self._falar(ref)
            if ref:
                self._anotar(frase, ref)
            return False
        cmd = ref if ref is not None else interpretar(frase)
        if so_entendido and (cmd is None or (cmd.origem != "contexto" and cmd.acao not in ACEITA_SEM_NOME)):
            log.info("continuação sem o nome não atendida (ignorada): %r -> %s", frase, cmd)
            return False
        self._escolher_tom(frase, falhou_antes)
        if cmd is not None and cmd.acao != "memoria_origem":
            self.executor.memoria.anotar_uso([], "")  # "de onde você tirou isso?" fala da última conversa
        resposta = ""
        conversa = False
        falhou = False
        if cmd is None:
            if recente is not None:
                self.cerebro.contexto = recente.linha()  # uma linha, não a conversa toda
            if not self.tem_cerebro:
                self.tem_cerebro = self.cerebro.disponivel()
            if not self.tem_cerebro:
                aviso = self.executor.persona.falar(Evento(
                    "cerebro.ausente", "Não entendi, e o Ollama não está rodando para eu pensar.", direto=True))
                self._falar(aviso)
                self._anotar(frase, aviso)
                return False
            self._estado("pensando")
            t0 = time.monotonic()
            ja_falou = False
            try:
                cmd, resposta, ja_falou = self._pensar_falando(frase)
            except Exception as e:
                log.warning("cérebro falhou: %s", e)
                eventos.canal.publicar("assistant.error", tipo=type(e).__name__)
                cmd, resposta = None, "Tive um problema para pensar nisso. Tente de novo."
                falhou = True
            log.info("cérebro (%.1fs): %s | %s", time.monotonic() - t0, cmd, resposta)
            conversa = cmd is None
            if getattr(self.cerebro, "nova_sessao", False):
                self._sugeriu_nesta_sessao = False  # 30 min sem falar: sessão nova
            if conversa:  # sugestão perguntada no fim da conversa
                sugestao = self._sugestao_da_conversa(frase, getattr(self.cerebro, "sugestao", None))
                if sugestao:
                    self._sugestao_pendente = {**sugestao, "frase": frase}
            self.executor.memoria.anotar_uso(getattr(self, "_fatos_turno", []), resposta, frase)
            if ja_falou:  # a conversa já foi falada enquanto o cérebro escrevia
                self.ultima_fala = resposta
                resposta = ""
            cmd, resposta = corrigir_comando_do_cerebro(cmd, resposta, frase)
            if cmd is None and self._sem_cvv(frase, resposta if not ja_falou else self.ultima_fala):
                resposta = f"{resposta} {estado.CVV}".strip()  # o modelo leve às vezes esquece o 188
            if cmd is not None:
                cmd = replace(cmd, origem="cerebro")  # a segurança confere o que o cérebro pede
        if cmd is not None:
            log.info("comando: %s", cmd)
            try:
                resposta = self.executor.executar(cmd)
                falhou = getattr(self.executor, "ultima_falha", False)
                if recente is not None and getattr(self.executor, "ultimo_ok", True):  # recusado não conta
                    recente.anotar(cmd)
                    self._depois_de_comando = self._abre_continuacao(cmd)
            except Encerrar:
                raise
            except Exception as e:
                log.exception("comando falhou: %s", cmd)
                eventos.canal.publicar("assistant.error", tipo=type(e).__name__)
                resposta = "Não consegui fazer isso."
                falhou = True
        self._falhou = falhou  # o próximo turno fica "atento"
        self._falar(resposta)
        if not (cmd is not None and cmd.acao == "memoria_esquecer" and cmd.alvo == "ultima"):
            self._anotar(frase, resposta or self.ultima_fala, cmd.acao if cmd is not None else "")
        return conversa

    @staticmethod
    def _sem_cvv(frase: str, dito: str) -> bool:
        """Frase de risco à vida e a resposta não falou do 188?"""
        return estado.risco(frase) and "188" not in (dito or "")

    def _escolher_tom(self, frase: str, falhou_antes: bool = False) -> None:
        """Estado do turno (E3): sério, depois de falha, no jogo, técnico ou o de sempre."""
        jogo = getattr(self, "jogo", None)
        no_jogo = jogo is not None and bool(getattr(jogo, "jogando", False) or getattr(jogo, "ativo", False))
        cfg = self.cfg
        objetividade = cfg.objetividade if getattr(cfg, "personalidade", "") == "personalizada" else 2
        e = estado.escolher(frase, no_jogo, objetividade, falhou_antes)
        self.executor.persona.estado = e
        self.cerebro.tom = estado.linha(e, estado.risco(frase))
        if e != estado.DESCONTRAIDA:
            log.info("tom: %s", e)

    def _abre_continuacao(self, cmd: Comando) -> bool:
        """Depois deste comando ela escuta 5 s sem o nome? (não no modo jogo: papo com amigos)"""
        jogo = getattr(self, "jogo", None)
        no_jogo = jogo is not None and (getattr(jogo, "jogando", False) or getattr(jogo, "ativo", False))
        return cmd.acao in CONTINUA_APOS and getattr(self.cfg, "continuar_comando", True) and not no_jogo

    def _anotar(self, voce: str, ela: str, acao: str = "") -> None:
        """Conversas recentes do painel (memória) e o histórico de 30 dias (o "esquece..." não entra)."""
        registro = getattr(self, "registro", None)
        if registro is not None:
            registro.anotar_troca(voce, ela, acao)
        historico = getattr(self, "historico", None)
        if historico is not None and self.cfg.historico_gravar:
            historico.anotar(voce, ela, acao)

    def _limpar_historico(self, repetir: bool = True) -> None:
        """Tira o que passou de 30 dias; de novo a cada 24 h (em fundo, nunca atrasa a fala)."""
        try:
            n = self.historico.limpar_velhos()
            if n:
                log.info("histórico: %d trocas com mais de 30 dias apagadas", n)
        except Exception:
            log.exception("limpeza do histórico")
        if repetir:
            t = threading.Timer(24 * 3600, self._limpar_historico)
            t.daemon = True
            t.start()

    def _atender(self, frase: str) -> None:
        t0 = time.monotonic()
        self._depois_de_comando = False  # nada de escuta sem o nome sobrando de um pedido antigo
        conversa = self.processar(frase) if frase else False
        if frase and getattr(self, "registro", None) is not None:
            self.registro.ultima_resposta = time.monotonic() - t0
        seguidas = 0  # continuações sem o nome em sequência (a TV repetindo "mais uma vez" não vai longe)
        while True:
            so_entendido = False
            dito = self._pegar_interrupcao()  # falou por cima dela: é o próximo pedido
            if dito == "":
                conversa = False  # mandou parar (ou era ruído): fica quieta
                break
            if dito is None:
                # Depois de uma conversa (ou de alguns comandos), escuta a continuação sem chamar de novo.
                depois_de_comando = getattr(self, "_depois_de_comando", False) and seguidas < SEGUIDAS_SEM_NOME
                if not (conversa or depois_de_comando):
                    break
                self.mic.limpar()
                self._nao_abaixar = not conversa  # depois de comando: a música não afunda a cada pedido
                try:
                    seguinte = self._ouvir(5)
                finally:
                    self._nao_abaixar = False
                if not seguinte:
                    break
                chamou, dito = remover_ativacao(seguinte, self.cfg.palavras_ativacao)
                if not dito:
                    conversa = False
                    break
                so_entendido = not conversa and not chamou  # sem o nome, depois de comando: só o que entende
                seguidas = seguidas + 1 if so_entendido else 0
            conversa = self.processar(dito, so_entendido=so_entendido)
        if conversa:  # terminou em conversa (não em comando): hora de oferecer a lembrança
            self._oferecer_lembranca()
        self._sugestao_pendente = None

    def _ligar_vetores(self, arquivo, em_fundo=None) -> None:
        """Busca por significado: só com [memoria] embeddings; no modo jogo, pausa (só palavras)."""
        if not self.cfg.memoria_embeddings:
            return
        from .vetores import Vetores
        v = Vetores(self.cfg.memoria_embeddings, arquivo, base_url=self.cfg.ollama_url, em_fundo=em_fundo,
                    pausado=lambda: bool(getattr(getattr(self, "jogo", None), "jogando", False)))
        self.executor.memoria.semantica = v
        v.preparar(self.executor.memoria.textos())

    def _sugestao_da_conversa(self, frase: str, sugestao: dict | None) -> dict | None:
        """A do cérebro; mas se a sua frase contradiz uma lembrança e o modelo não sugeriu nada novo, a sua frase
        (o 8B às vezes sugere a lembrança antiga de volta)."""
        mem = self.executor.memoria
        if sugestao and not mem.ja_sabe(sugestao["texto"]):
            return sugestao
        if not _DECLARACAO.fullmatch(normalizar(frase)) or frase.strip().endswith("?") or mem.conflito(frase) is None:
            return sugestao  # pergunta sem "?" ("moro longe, qual o melhor ônibus") não vira lembrança
        texto = frase.strip().rstrip(".!")
        return {"texto": texto[:1].upper() + texto[1:], "assunto": assunto_de(texto)}

    def _oferecer_lembranca(self) -> None:
        """'Quer que eu guarde que ...?' — só com o seu "sim" ela guarda (E3)."""
        s = getattr(self, "_sugestao_pendente", None)
        self._sugestao_pendente = None
        mem = self.executor.memoria
        if (not s or getattr(self.cerebro, "so_conversa", False) or getattr(self, "_sugeriu_nesta_sessao", False)
                or sensivel(s["texto"]) or mem.recusado(s["texto"]) or mem.pausada() or not mem.pode_sugerir_hoje()):
            return
        s = {**s, "texto": mem.sem_validade(s["texto"])}
        antigo = mem.conflito(s["texto"])  # contradiz uma antiga: pergunta se troca (E2), nunca guarda as duas
        if antigo is None and mem.ja_sabe(s["texto"]):
            return
        self._sugeriu_nesta_sessao = True
        mem.contar_sugestao()
        if antigo is not None:
            pergunta = (f"Antes você disse que {segunda_pessoa(antigo)}. Troco por: {segunda_pessoa(s['texto'])}, "
                        "ou guardo as duas?")
        else:
            pergunta = f"Quer que eu guarde que {segunda_pessoa(s['texto'])}?"
        resposta = self._perguntar(pergunta)
        r = normalizar(resposta)
        if not r:
            return  # silêncio: nem guarda nem conta como recusa
        escolha = resposta_troca(resposta) if antigo is not None else ""
        if escolha == "duas":
            mem.adicionar(s["texto"], s["assunto"], origem={"via": "sugestao", "frase": s.get("frase", "")})
            self._falar(self.executor.persona.falar(Evento("memoria.guardou", "Pode deixar, vou lembrar.")))
            return
        if escolha == "nao":
            mem.recusar(s["texto"])
            return
        if interpretar(resposta) is not None:
            self._atender(resposta)  # um comando ("não perturbe", "deixa o volume em 50"): atende
            return
        if r in SIM or r.startswith("sim") or re.fullmatch(_ACEITE, r):
            if antigo is not None:
                mem.substituir(antigo, s["texto"], via="sugestao", frase=s.get("frase", ""))
            else:
                mem.adicionar(s["texto"], s["assunto"], origem={"via": "sugestao", "frase": s.get("frase", "")})
            self._falar(self.executor.persona.falar(Evento("memoria.guardou", "Pode deixar, vou lembrar.")))
        elif re.fullmatch(r"(?:nao|n)(?: .*)?|deixa(?: .*)?|nem precisa|pode deixar pra la", r):
            mem.recusar(s["texto"])
        else:
            self._atender(resposta)  # era um pedido novo: atende normalmente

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
        if getattr(self, "corvo", None):
            self.corvo.iniciar()
        threading.Thread(target=self._limpar_historico, daemon=True).start()
        if getattr(self, "painel_ao_iniciar", False):
            self.abrir_painel("config")  # voltou de um "Reiniciar" do painel
        eventos.canal.publicar("assistant.started")
        self._saudar()
        while True:
            self.acordar.clear()
            if self.sair:
                return
            self._dar_avisos()
            if self.guia_pendente:  # pedido pelo painel
                self.guia_pendente = False
                self.primeiros.rodar()
                continue
            if self.voz_pendente is not None:  # "Aprender uma voz" no painel
                alvo, self.voz_pendente = self.voz_pendente, None
                self.aprender_voz.rodar(alvo)
                continue
            dito = self._pegar_interrupcao()  # sobrou de uma fala fora de um pedido ("pronta", "guardei")
            if dito:
                self._atender(dito)
                continue
            if self.pedido_atalho:
                self.pedido_atalho = False
                self._atender(self._ouvir_pedido())
                continue
            audio = self.cortador.proxima_fala(self.mic, pausar=self.voz.falando, interromper=self.acordar)
            if audio is None or modo == "atalho":
                continue
            texto = self.ouvido.transcrever(audio)
            confianca = getattr(self.ouvido, "confianca", None)
            chamou, resto = acordou(texto, self.cfg.palavras_ativacao, confianca)
            log.info("fundo: %r (chamou=%s, confiança=%s)", texto, chamou,
                     "?" if confianca is None else f"{confianca:.2f}")
            if not chamou:
                continue
            if self._chamado_de_fora(audio, resto):
                continue  # a TV ou uma visita chamando: ela não atende
            if self.em_silencio():
                cmd = interpretar(resto) if resto else None
                if not (cmd and cmd.acao == "nao_perturbe" and not cmd.valor):
                    continue  # em silêncio só atende "Morrigan, pode voltar"
            if not resto:  # só chamou o nome: espera o pedido
                resto = self._ouvir_pedido()
            elif len(resto) >= 3:
                self._chamou_com_pedido()  # "Morrigan, abre o Chrome" de uma vez
            if len(resto) < 3:  # sobra sem sentido ("com br")
                eventos.canal.publicar("assistant.not_understood")
                self._estado("esperando")
                continue
            self._atender(resto)
            self._estado("esperando")  # nenhum estado fica preso depois do pedido

    def _saudar(self) -> None:
        """Primeira abertura: o guia. Nas outras (e depois de reiniciar): "Morrigan pronta"."""
        if not self.reiniciado and self.primeiros.precisa():
            self.primeiros.rodar()
            return
        nome = self.executor.memoria.nome()
        self._falar(self.executor.persona.falar(Evento(
            "morrigan.pronta", f"Oi, {nome}. Morrigan pronta." if nome else "Morrigan pronta.")))

    def pedir_primeiros_passos(self) -> None:
        """Do painel (outra thread): o laço principal conduz o guia."""
        if self.primeiros.rodando:
            return  # já está guiando (clique duplo ou pedido por voz)
        self.guia_pendente = True
        self.acordar.set()

    def _chamou_com_pedido(self) -> None:
        """Nome e pedido numa frase só: avisa que ouviu (o corvo ergue a cabeça) e dá o bipe."""
        self._estado("ouvindo")
        self._bipe_entendi()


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
    m.painel_ao_iniciar = "--abrir-painel" in sys.argv
    m.reiniciado = "--reiniciado" in sys.argv
    try:
        m.rodar()
    except (Encerrar, KeyboardInterrupt):
        m.voz.falar("Até mais.")
    finally:
        eventos.canal.publicar("assistant.stopped")
        if getattr(m, "corvo", None):
            m.corvo.parar()  # fim da entrada: o corvo vai embora junto
        if getattr(m, "painel", None):
            m.painel.parar()  # o painel fecha junto
        if m.bandeja:
            m.bandeja.parar()
        log.info("encerrada")
        logging.shutdown()
        # Garante que o processo termina (e solta a trava) mesmo se alguma thread de
        # biblioteca ficar presa. Lembretes e memória já são salvos a cada mudança.
        os._exit(0)


if __name__ == "__main__":
    main()
