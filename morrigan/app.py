"""Programa principal: ouve, entende, age e responde."""

from __future__ import annotations

import logging
import os
import queue
import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from . import pc
from .comandos import Comando, interpretar, normalizar, remover_ativacao
from .config import RAIZ, Config, carregar
# Reexporta o que antes morava aqui (testes e outros módulos usam app.X).
from .executor import (  # noqa: F401
    DIAS, MESES, SIM, SITES, Encerrar, Executor, data_falada, duracao_falada, hora_falada,
    termo_da_frase,
)

log = logging.getLogger("morrigan")


def corrigir_comando_do_cerebro(cmd: Comando | None, resposta: str, frase: str) -> tuple[Comando | None, str]:
    """Conserta escolhas tortas do modelo pequeno antes de executar."""
    if cmd is None:
        return cmd, resposta
    if cmd.acao in ("pesquisar", "youtube") and not cmd.alvo:
        return Comando(cmd.acao, termo_da_frase(frase)), resposta  # esqueceu o termo: usa a frase
    if cmd.acao == "pesquisar" and re.search(r"\byoutube\b", normalizar(cmd.alvo)):
        termo = re.sub(r"(?i)\s*\b(?:no |na )?youtube\b\s*", " ", cmd.alvo).strip()
        return Comando("youtube", termo), resposta  # "música animada youtube" era para o YouTube
    if cmd.acao == "calcular" and not re.search(r"\d", cmd.alvo):
        return None, resposta  # escolheu "calcular" sem a conta: fala a resposta do próprio cérebro
    return cmd, resposta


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
        # O cérebro grande só é carregado depois da 1ª checagem do modo jogo (em _vigiar_jogo):
        # se você já estiver jogando, ele nem ocupa a placa.
        self.executor = Executor(cfg, self.apps, self._perguntar, self._avisar,
                                 arquivo_agenda=RAIZ / "lembretes.json",
                                 arquivo_memoria=RAIZ / "memoria.json")
        self.executor.llm = self.cerebro.tarefa
        self.mic = Microfone(cfg.microfone)
        # Modo jogo: libera a placa de vídeo quando você joga.
        from .jogo import ModoJogo
        self.modo_jogo = ModoJogo()
        self._trava_cerebro = threading.Lock()  # não troca de modelo no meio de uma resposta
        self._jogo_forcado = False               # "Morrigan, modo jogo"
        self._jogo_pausa_ate = 0.0               # "sai do modo jogo": não religa sozinho por 30 min
        self._tamanho_cerebro = 6 * 2**30        # atualizado quando o Ollama informa
        threading.Thread(target=self._vigiar_jogo, daemon=True).start()

    # ----- estado e eventos -----

    def _estado(self, nome: str) -> None:
        if nome == "esperando" and getattr(self, "modo_jogo", None) and self.modo_jogo.ativo:
            nome = "jogo"
        if self.bandeja:
            self.bandeja.estado(nome)

    # ----- modo jogo -----

    def _aplicar_jogo(self, ligar: bool, motivo: str = "") -> str:
        with self._trava_cerebro:
            modelo = self.cerebro.modo_jogo(ligar, self.cfg.jogo_modelo_leve)
        log.info("modo jogo %s%s -> cérebro: %s", "ligado" if ligar else "desligado",
                 f" ({motivo})" if motivo else "", modelo)
        self._estado("esperando")
        if not ligar and self.tem_cerebro:
            threading.Thread(target=self.cerebro.aquecer, daemon=True).start()  # pronto para a próxima conversa
        return modelo

    def _vigiar_jogo(self) -> None:
        """A cada 15 s: entra no modo jogo se você estiver jogando; sai quando o cérebro couber de novo."""
        from . import jogo
        total = jogo.memoria_total_placa()
        primeira = True
        while not self.sair:
            try:
                if self.cfg.jogo_automatico and not self._jogo_forcado and time.time() >= self._jogo_pausa_ate:
                    motivo = jogo.verificar(self.cfg.jogo_processos)
                    m = jogo.memoria_placa()
                    if m.cerebro_na_placa + m.cerebro_na_ram > 2**30 and self.cerebro.modelo == self.cfg.ollama_modelo:
                        self._tamanho_cerebro = m.cerebro_na_placa + m.cerebro_na_ram  # tamanho real do grande
                    # A conta "cabe" é pessimista (o Windows tira coisas do Edge/papel de parede para
                    # abrir espaço): serve só para ajudar a SAIR do modo jogo, nunca para entrar.
                    cabe = jogo.cabe_o_cerebro(m.outros_na_placa, self._tamanho_cerebro, total)
                    acao = self.modo_jogo.atualizar(motivo, cabe, m.outros_na_placa, time.monotonic())
                    if acao:
                        self._aplicar_jogo(acao == "entrar", motivo)
            except Exception:
                log.exception("vigia do modo jogo")
            if primeira:
                primeira = False
                if self.tem_cerebro and not self.modo_jogo.ativo:
                    threading.Thread(target=self.cerebro.aquecer, daemon=True).start()
            for _ in range(15):
                if self.sair:
                    return
                time.sleep(1)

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
        fatos = self.executor.memoria.textos()
        if not self.voz.pode_falar_de_outra_thread:  # voz do Windows: jeito antigo
            with self._trava_cerebro:
                cmd, resposta = self.cerebro.pensar(frase, fatos)
            return cmd, resposta, False
        fila: queue.Queue[str | None] = queue.Queue()
        estado = {"falou": False, "cortada": False, "primeira": None}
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

        t = threading.Thread(target=falador, daemon=True)
        t.start()
        try:
            with self._trava_cerebro:
                cmd, resposta = self.cerebro.pensar_em_fluxo(frase, fatos, ao_falar=fila.put)
        finally:
            fila.put(None)
            t.join()
            self._estado("esperando")
        if estado["primeira"] is not None:
            log.info("primeira frase falada em %.2fs", estado["primeira"])
        return cmd, resposta, estado["falou"]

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
        if cmd.acao == "modo_jogo":
            if cmd.valor:
                self._jogo_forcado = True
                if not self.modo_jogo.ativo:
                    self.modo_jogo.ativo, self.modo_jogo.motivo = True, "pedido"
                    self._aplicar_jogo(True, "pedido")
                return "Modo jogo ligado. Liberei a placa de vídeo; para conversar uso o cérebro leve."
            self._jogo_forcado = False
            self._jogo_pausa_ate = time.time() + 30 * 60
            if self.modo_jogo.ativo:
                self.modo_jogo.ativo, self.modo_jogo.motivo = False, ""
                self._aplicar_jogo(False)
            return "Modo jogo desligado. O cérebro completo está voltando."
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
        if getattr(self, "modo_jogo", None) and self.modo_jogo.ativo:
            partes.append(f"Modo jogo ligado ({self.modo_jogo.motivo}): conversas usam {self.cerebro.modelo}.")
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
            ja_falou = False
            try:
                cmd, resposta, ja_falou = self._pensar_falando(frase)
            except Exception as e:
                log.warning("cérebro falhou: %s", e)
                cmd, resposta = None, "Tive um problema para pensar nisso. Tente de novo."
            log.info("cérebro (%.1fs): %s | %s", time.monotonic() - t0, cmd, resposta)
            conversa = cmd is None
            if ja_falou:  # a conversa já foi falada enquanto o cérebro escrevia
                self.ultima_fala = resposta
                resposta = ""
            cmd, resposta = corrigir_comando_do_cerebro(cmd, resposta, frase)
        if cmd is not None:
            log.info("comando: %s", cmd)
            try:
                resposta = self.executor.executar(cmd)
            except Encerrar:
                raise
            except Exception:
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
