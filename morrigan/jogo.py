"""Modo jogo: percebe quando você está jogando para a Morrigan não disputar a placa de vídeo.

Sinais (qualquer um basta):
- tela cheia: o Windows avisa que há um app/jogo em tela cheia (inclui vídeo em tela cheia);
- placa cheia: parte do cérebro foi empurrada da memória da placa para a RAM comum
  (aconteceu com o Minecraft em janela: o cérebro ficou com metade da velocidade);
- um processo da lista [jogo] processos do config.
"""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

import psutil

from . import eventos

log = logging.getLogger(__name__)

# ---------- Tela cheia ----------

QUNS_BUSY = 2                   # app em tela cheia (inclui vídeo em tela cheia)
QUNS_RUNNING_D3D_FULL_SCREEN = 3  # jogo Direct3D em tela cheia exclusiva
QUNS_PRESENTATION_MODE = 4


def estado_tela() -> int:
    """SHQueryUserNotificationState do Windows (0 se falhar)."""
    estado = ctypes.c_int(0)
    try:
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(estado)) != 0:
            return 0
    except (AttributeError, OSError):
        return 0
    return estado.value


def em_tela_cheia() -> bool:
    return estado_tela() in (QUNS_BUSY, QUNS_RUNNING_D3D_FULL_SCREEN, QUNS_PRESENTATION_MODE)


# ---------- Memória da placa por processo (contadores do Windows, PDH) ----------

class _PDH_FMT_COUNTERVALUE(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("largeValue", ctypes.c_longlong)]


class _PDH_FMT_COUNTERVALUE_ITEM_W(ctypes.Structure):
    _fields_ = [("szName", wintypes.LPWSTR), ("FmtValue", _PDH_FMT_COUNTERVALUE)]


PDH_FMT_LARGE = 0x00000400
PDH_MORE_DATA = 0x800007D2


def _ler_contador(caminho: str) -> dict[int, int]:
    """Soma o contador por PID: '\\GPU Process Memory(*)\\Dedicated Usage' -> {pid: bytes}."""
    pdh = ctypes.windll.pdh
    consulta, contador = ctypes.c_void_p(), ctypes.c_void_p()
    if pdh.PdhOpenQueryW(None, None, ctypes.byref(consulta)) != 0:
        return {}
    try:
        if pdh.PdhAddEnglishCounterW(consulta, caminho, None, ctypes.byref(contador)) != 0:
            return {}
        if pdh.PdhCollectQueryData(consulta) != 0:
            return {}
        tamanho, quantos = wintypes.DWORD(0), wintypes.DWORD(0)
        r = pdh.PdhGetFormattedCounterArrayW(contador, PDH_FMT_LARGE, ctypes.byref(tamanho),
                                             ctypes.byref(quantos), None)
        # O ctypes devolve o código como int com sinal: compara os 32 bits.
        if (r & 0xFFFFFFFF) != PDH_MORE_DATA or tamanho.value == 0:
            return {}
        buf = ctypes.create_string_buffer(tamanho.value)
        if pdh.PdhGetFormattedCounterArrayW(contador, PDH_FMT_LARGE, ctypes.byref(tamanho),
                                            ctypes.byref(quantos), buf) != 0:
            return {}
        itens = ctypes.cast(buf, ctypes.POINTER(_PDH_FMT_COUNTERVALUE_ITEM_W))
        por_pid: dict[int, int] = {}
        for i in range(quantos.value):
            nome = itens[i].szName or ""
            if nome.startswith("pid_"):
                try:
                    pid = int(nome.split("_")[1])
                except (IndexError, ValueError):
                    continue
                por_pid[pid] = por_pid.get(pid, 0) + max(0, itens[i].FmtValue.largeValue)
        return por_pid
    finally:
        pdh.PdhCloseQuery(consulta)


def pids_do_cerebro() -> set[int]:
    """Processos do Ollama que seguram o modelo na placa (llama-server / ollama_llama_server)."""
    pids = set()
    for p in psutil.process_iter(["name"]):
        nome = (p.info.get("name") or "").lower()
        if "llama" in nome and nome.endswith(".exe"):
            pids.add(p.pid)
    return pids


@dataclass
class MemoriaPlaca:
    cerebro_na_placa: int = 0   # bytes do modelo na memória da placa
    cerebro_na_ram: int = 0     # bytes do modelo empurrados para a RAM comum (lento!)
    outros_na_placa: int = 0    # bytes da placa usados pelo resto (jogos, janelas...)


def memoria_placa() -> MemoriaPlaca:
    dedicada = _ler_contador(r"\GPU Process Memory(*)\Dedicated Usage")
    compartilhada = _ler_contador(r"\GPU Process Memory(*)\Shared Usage")
    cerebro = pids_do_cerebro()
    m = MemoriaPlaca()
    for pid, b in dedicada.items():
        if pid in cerebro:
            m.cerebro_na_placa += b
        else:
            m.outros_na_placa += b
    m.cerebro_na_ram = sum(b for pid, b in compartilhada.items() if pid in cerebro)
    return m


def memoria_total_placa() -> int:
    """Memória de vídeo da placa principal em bytes (registro do Windows; 0 se não achar)."""
    import winreg
    raiz = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    maior = 0
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, raiz) as k:
            for i in range(32):
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                try:
                    with winreg.OpenKey(k, sub) as s:
                        v, _ = winreg.QueryValueEx(s, "HardwareInformation.qwMemorySize")
                        if isinstance(v, int):
                            maior = max(maior, v)
                except OSError:
                    continue
    except OSError:
        pass
    return maior


# ---------- Decisão ----------

# Mais que isso do cérebro na RAM comum = placa apertada (normal é ~0; com o Minecraft deu 1,1 GB).
LIMITE_CEREBRO_NA_RAM = 300 * 1024 * 1024


def processos_de_jogo(lista: list[str]) -> list[str]:
    """Quais nomes da lista estão rodando ('javaw' acha 'javaw.exe')."""
    if not lista:
        return []
    alvo = {Path(n).stem.lower() for n in lista}
    achados = set()
    for p in psutil.process_iter(["name"]):
        nome = Path(p.info.get("name") or "").stem.lower()
        if nome in alvo:
            achados.add(nome)
    return sorted(achados)


def decidir(tela_cheia: bool, cerebro_na_ram: int, jogos_abertos: list[str]) -> str:
    """Motivo para entrar no modo jogo ('' = não está jogando). Função pura, testável."""
    if jogos_abertos:
        return "jogo aberto: " + ", ".join(jogos_abertos)
    if tela_cheia:
        return "app em tela cheia"
    if cerebro_na_ram > LIMITE_CEREBRO_NA_RAM:
        return f"placa cheia ({cerebro_na_ram / 2**30:.1f} GB do cérebro na RAM comum)"
    return ""


def cabe_o_cerebro(outros_na_placa: int, tamanho_cerebro: int, total: int,
                   folga: int = 400 * 1024 * 1024) -> bool:
    """O cérebro grande cabe na placa junto com o resto? (total 0 = não sei: assume que cabe)."""
    if total <= 0 or tamanho_cerebro <= 0:
        return True
    return outros_na_placa + tamanho_cerebro + folga <= total


LIBEROU_O_SUFICIENTE = int(0.8 * 2**30)  # um jogo fechando costuma soltar mais que isso


class ModoJogo:
    """Decide entrar/sair do modo jogo com histerese (sem ficar ligando e desligando).

    Entra na hora em que um sinal aparece. Sai depois de `confirmar` checagens seguidas sem sinal
    e com espaço (o cérebro cabe, ou os outros programas soltaram bastante memória da placa desde
    a entrada). Se a placa enche de novo logo depois de sair, volta e espera cada vez mais
    (10, 20, 40... até 60 min) antes de tentar sair de novo."""

    VOLTA_RAPIDA = 180            # s: voltar ao jogo menos que isso depois de sair = saiu cedo demais
    ESPERA_INICIAL = 600          # s
    ESPERA_MAXIMA = 3600          # s

    def __init__(self, confirmar: int = 2) -> None:
        self.ativo = False
        self.motivo = ""
        self.confirmar = confirmar
        self.outros_na_entrada = 0
        self._livre_seguidas = 0
        self._saiu_em = -1e9
        self._espera = 0.0
        self._sem_sair_ate = -1e9

    def espaco_ok(self, outros_na_placa: int, cabe: bool) -> bool:
        return cabe or (self.outros_na_entrada - outros_na_placa >= LIBEROU_O_SUFICIENTE)

    def atualizar(self, motivo: str, cabe: bool, outros_na_placa: int = 0, agora: float = 0.0) -> str:
        """Devolve 'entrar', 'sair' ou '' (nada muda)."""
        if motivo:
            self._livre_seguidas = 0
            if not self.ativo:
                self.ativo, self.motivo, self.outros_na_entrada = True, motivo, outros_na_placa
                if agora - self._saiu_em < self.VOLTA_RAPIDA:  # saiu cedo demais: espera mais
                    self._espera = min(self.ESPERA_MAXIMA, (self._espera * 2) or self.ESPERA_INICIAL)
                    self._sem_sair_ate = agora + self._espera
                return "entrar"
            return ""
        if not self.ativo or agora < self._sem_sair_ate:
            return ""
        self._livre_seguidas = self._livre_seguidas + 1 if self.espaco_ok(outros_na_placa, cabe) else 0
        if self._livre_seguidas >= self.confirmar:
            self.ativo, self.motivo, self._livre_seguidas = False, "", 0
            self._saiu_em = agora
            return "sair"
        return ""


def verificar(lista_jogos: list[str]) -> str:
    """Olha o PC agora e devolve o motivo do modo jogo ('' = não está jogando)."""
    try:
        na_ram = memoria_placa().cerebro_na_ram
    except Exception as e:  # contadores indisponíveis não podem derrubar a Morrigan
        log.warning("memória da placa: %s", e)
        na_ram = 0
    return decidir(em_tela_cheia(), na_ram, processos_de_jogo(lista_jogos))


# ---------- Controlador (vigia + troca de cérebro) ----------

class ControladorJogo:
    """Vigia o PC a cada 15 s e troca o cérebro quando você joga.

    ao_mudar(ligado, modelo) avisa o app (ícone, log). As leituras do PC podem ser trocadas nos testes."""

    INTERVALO = 15
    PAUSA_MANUAL = 30 * 60  # "sai do modo jogo": não religa sozinho por 30 min
    CONFIRMAR_FIM_DO_JOGO = 2  # checagens seguidas sem jogo para voltar do leve ao médio

    def __init__(self, cfg, cerebro, trava, ao_mudar=lambda ligado, modelo: None,
                 pode_aquecer=lambda: True, verificar=verificar, memoria=memoria_placa,
                 total=memoria_total_placa, relogio=None, em_fundo=None) -> None:
        import threading
        import time
        self.cfg, self.cerebro, self.trava = cfg, cerebro, trava  # trava: não troca no meio de uma resposta
        self.ao_mudar, self.pode_aquecer = ao_mudar, pode_aquecer
        self._verificar, self._memoria, self._total = verificar, memoria, total
        self._relogio = relogio or time.monotonic
        self._em_fundo = em_fundo or (lambda f: threading.Thread(target=f, daemon=True).start())
        self.modo = ModoJogo()
        self.forcado = False            # "Morrigan, modo jogo"
        self.pausa_ate = -1e9
        self.tamanho_cerebro = 6 * 2**30  # atualizado quando o Ollama informa
        self._total_placa: int | None = None
        self._sem_jogo = 0              # checagens seguidas sem jogo, ainda no modo jogo
        self._pico_no_jogo = 0          # maior uso da placa pelos outros programas durante o jogo
        self._medio_desceu = False      # o médio também não coube: usa o leve até o regime mudar
        self._parar = threading.Event()
        self._estado_trava = threading.Lock()  # vigia e pedidos por voz não mexem no modo ao mesmo tempo
        self._ligado_publicado = False

    @property
    def ativo(self) -> bool:
        return self.modo.ativo

    @property
    def motivo(self) -> str:
        return self.modo.motivo

    @property
    def jogando(self) -> bool:
        """Jogo de verdade (jogo aberto, tela cheia ou pedido), não só a placa sem espaço para o cérebro."""
        return self.modo.ativo and not self.modo.motivo.startswith("placa cheia")

    def aplicar(self, ligar: bool, motivo: str = "", jogo: bool = True) -> str:
        """Liga (jogo=True: leve; jogo=False, placa cheia: médio) ou desliga (grande)."""
        with self.trava:
            modelo = self.cerebro.modo_jogo(ligar, self.cfg.jogo_modelo_leve, self.cfg.ollama_modelo_medio, jogo)
        log.info("modo jogo %s%s -> cérebro: %s", "ligado" if ligar else "desligado",
                 f" ({motivo})" if motivo else "", modelo)
        if ligar != self._ligado_publicado:  # troca de regime (médio/leve) não é "modo jogo ligado" de novo
            self._ligado_publicado = ligar
            eventos.canal.publicar("assistant.game_mode_changed", ligado=ligar)
        self.ao_mudar(ligar, modelo)
        # Pronto para a próxima conversa: o grande ao sair, o médio (que faz ações) na placa cheia.
        medio = ligar and not jogo and modelo == self.cfg.ollama_modelo_medio
        if (not ligar or medio) and self.pode_aquecer():
            self._em_fundo(self.cerebro.aquecer)
        return modelo

    def passo(self) -> None:
        """Uma checagem: entra se você estiver jogando; sai quando o cérebro couber de novo."""
        with self._estado_trava:
            self._passo()

    def _passo(self) -> None:
        agora = self._relogio()
        if self.forcado:
            # Pedido por voz com o Ollama fora do ar: troca para o leve quando ele voltar.
            if self.modo.ativo:
                self._tentar_sair_do_processador()
            return
        if not self.cfg.jogo_automatico or agora < self.pausa_ate:
            return
        if self._total_placa is None:
            self._total_placa = self._total()
        motivo = self._verificar(self.cfg.jogo_processos)
        m = self._memoria()
        if m.cerebro_na_placa + m.cerebro_na_ram > 2**30 and self.cerebro.modelo == self.cfg.ollama_modelo:
            self.tamanho_cerebro = m.cerebro_na_placa + m.cerebro_na_ram  # tamanho real do grande
        # A conta "cabe" é pessimista (o Windows tira coisas do Edge/papel de parede para
        # abrir espaço): serve só para ajudar a SAIR do modo jogo, nunca para entrar.
        cabe = cabe_o_cerebro(m.outros_na_placa, self.tamanho_cerebro, self._total_placa)
        jogo_agora = bool(motivo) and not motivo.startswith("placa cheia")
        acao = self.modo.atualizar(motivo, cabe, m.outros_na_placa, agora)
        if acao:
            self._sem_jogo, self._medio_desceu = 0, False
            self._pico_no_jogo = m.outros_na_placa
            self.aplicar(acao == "entrar", motivo, jogo_agora)
        elif self.modo.ativo and not self._tentar_sair_do_processador():
            self._trocar_regime(motivo, jogo_agora, m, agora)

    def _tentar_sair_do_processador(self) -> bool:
        """Ollama fora do ar na entrada deixa o grande só no processador: quando o leve ou o médio
        aparecer, troca para ele. Devolve True se trocou."""
        c = self.cerebro
        if not (getattr(c, "so_processador", False) and c.modelo == self.cfg.ollama_modelo):
            return False
        instalados = getattr(c, "instalados", lambda: [])()
        medio = self.cfg.ollama_modelo_medio
        if self.cfg.jogo_modelo_leve in instalados or (medio != self.cfg.ollama_modelo and medio in instalados):
            self.aplicar(True, self.modo.motivo, self.jogando)
            return True
        return False

    def _trocar_regime(self, motivo: str, jogo_agora: bool, m: MemoriaPlaca, agora: float) -> None:
        """Já no modo jogo: placa cheia -> jogo na hora; jogo -> placa cheia só quando o jogo soltou a placa."""
        if jogo_agora:
            self._sem_jogo = 0
            if not self.jogando:
                self.modo.motivo, self._pico_no_jogo = motivo, m.outros_na_placa
                self.aplicar(True, motivo, jogo=True)
            else:
                self._pico_no_jogo = max(self._pico_no_jogo, m.outros_na_placa)
            return
        if not self.jogando:
            # Jogo em janela fora da lista só aparece como placa cheia: se nem o médio cabe, desce para o leve.
            if (not self._medio_desceu and self.cerebro.modelo == self.cfg.ollama_modelo_medio
                    and m.cerebro_na_ram > LIMITE_CEREBRO_NA_RAM):
                self._medio_desceu = True
                self.aplicar(True, "o cérebro médio também não coube", jogo=True)
            return
        # Alt-tab num jogo em tela cheia tira o sinal, mas o jogo segue segurando a placa: só volta
        # ao médio quando o jogo soltou memória (fechou) e fora da espera do ModoJogo.
        soltou = self._pico_no_jogo - m.outros_na_placa >= LIBEROU_O_SUFICIENTE
        if not soltou or agora < self.modo._sem_sair_ate:
            self._sem_jogo = 0
            return
        self._sem_jogo += 1
        if self._sem_jogo >= self.CONFIRMAR_FIM_DO_JOGO:
            self._sem_jogo, self._medio_desceu = 0, False
            self.modo.motivo = "placa cheia (depois do jogo)"
            self.aplicar(True, self.modo.motivo, jogo=False)

    def explicar(self) -> str:
        """Qual cérebro está em uso e por quê (diagnóstico por voz e no painel)."""
        modelo = self.cerebro.modelo
        # Nomes iguais no config: o leve vale mais que o médio, e o grande mais que os dois.
        nome = {self.cfg.ollama_modelo_medio: "médio", self.cfg.jogo_modelo_leve: "leve",
                self.cfg.ollama_modelo: "grande"}.get(modelo, "")
        texto = f"{nome} ({modelo})" if nome else modelo
        if getattr(self.cerebro, "so_processador", False):
            texto += " só no processador"
        if not self.modo.ativo:
            return texto
        if self.jogando:
            return f"{texto}, porque você está jogando ({self.modo.motivo})"
        return f"{texto}, porque a placa de vídeo está cheia"

    def _passo_seguro(self) -> None:
        try:
            self.passo()
        except Exception:
            log.exception("vigia do modo jogo")

    def primeira_volta(self) -> None:
        """O cérebro grande só é carregado depois da 1ª checagem: se você já estiver jogando, nem ocupa a placa."""
        self._passo_seguro()
        if self.pode_aquecer() and not self.ativo:
            self._em_fundo(self.cerebro.aquecer)

    def _vigiar(self) -> None:
        self.primeira_volta()
        while not self._parar.wait(self.INTERVALO):
            self._passo_seguro()

    def iniciar(self) -> None:
        self._em_fundo(self._vigiar)

    def parar(self) -> None:
        self._parar.set()

    def pausar(self, segundos: float) -> None:
        """Não checa por um tempo (a visão ocupando a placa não é um jogo). Nunca encurta uma pausa maior."""
        self.pausa_ate = max(self.pausa_ate, self._relogio() + segundos)

    def ligar_manual(self) -> None:
        with self._estado_trava:
            self._ligar_manual()

    def _ligar_manual(self) -> None:
        self.forcado = True
        if not self.jogando:
            self.modo.ativo, self.modo.motivo = True, "pedido"
            self._pico_no_jogo = 0
            self.aplicar(True, "pedido", jogo=True)

    def desligar_manual(self) -> None:
        with self._estado_trava:
            self._desligar_manual()

    def _desligar_manual(self) -> None:
        self.forcado = False
        self.pausa_ate = self._relogio() + self.PAUSA_MANUAL
        if self.modo.ativo:
            self.modo.ativo, self.modo.motivo = False, ""
            self.aplicar(False)
