"""A janela do corvo: transparente, por cima de tudo, sem roubar o foco; voa e pousa sozinha.

Só lê eventos (entrada) e só escreve três pedidos (saída): "painel" (clique), "ouvir" e "esconder" (menu).
Nunca executa comandos.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import os
import queue
import random
import threading
import time
import tkinter as tk
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, TextIO

from PIL import Image

from ..config import RAIZ
from . import sprites, win
from .estados import Maquina, Visual
from .mensagens import validar
from .voo import FPS, Planejador

log = logging.getLogger(__name__)

CHAVE = "#%02x%02x%02x" % sprites.COR_CHAVE
# quadros por segundo de cada animação pousada (voo é sempre 12)
RITMO = {"parado": 2, "ouvindo": 2, "falando": 6, "cabeca": 4}
# ordem dos quadros quando não é 0,1,2...: falando segura o bico aberto (no médio ele é pequeno)
SEQUENCIA = {"falando": (0, 1, 2, 2, 1, 2, 2, 1)}
ARRASTO = 4  # px: menos que isso é clique


@dataclass
class Opcoes:
    tamanho: int = 2
    velocidade: str = "normal"
    frequencia: str = "calmo"
    no_jogo: str = "canto"  # canto | esconder
    tela: str = "todas"     # todas | principal | ativa (o monitor da janela em que você está)
    olhar_cursor: bool = True  # pousado, vira para o lado do mouse quando ele chega perto
    posicao: Path = field(default_factory=lambda: RAIZ / "corvo.json")


def carregar_quadros(raiz: tk.Misc, nome: str, f: float, espelhar: bool) -> list[tk.PhotoImage]:
    """Quadros prontos para a tela: transparente vira a cor-chave da janela."""
    lista = []
    for q in sprites.quadros(nome, f, espelhar):
        fundo = Image.new("RGB", q.size, sprites.COR_CHAVE)
        fundo.paste(q, mask=q.getchannel("A"))
        buf = io.BytesIO()
        fundo.save(buf, "PNG")
        lista.append(tk.PhotoImage(master=raiz, data=base64.b64encode(buf.getvalue()), format="png"))
    return lista


class Posicao:
    """corvo.json: onde você deixou o corvo e se ele deve ficar quieto lá."""

    def __init__(self, arquivo: Path) -> None:
        self.arquivo = Path(arquivo)

    def ler(self) -> dict:
        try:
            d = json.loads(self.arquivo.read_text(encoding="utf-8"))
            if isinstance(d.get("x"), int) and isinstance(d.get("y"), int):
                return {"x": d["x"], "y": d["y"], "quieto": bool(d.get("quieto", False))}
        except (OSError, ValueError, AttributeError):
            pass
        return {}

    def gravar(self, x: int, y: int, quieto: bool) -> None:
        tmp = self.arquivo.with_suffix(".json.tmp")
        try:
            tmp.write_text(json.dumps({"x": x, "y": y, "quieto": quieto}), encoding="utf-8")
            os.replace(tmp, self.arquivo)
        except OSError as e:
            log.warning("não gravei a posição do corvo: %s", e)


class Corvo:
    MUDAR_DE_TELA = 3  # leituras seguidas (1 por segundo) no outro monitor antes de voar para lá

    def __init__(self, raiz: tk.Tk, entrada: TextIO | None, saida: TextIO, op: Opcoes,
                 monitores: Callable[[], list] = win.monitores, mostrar: bool = True,
                 relogio: Callable[[], float] = time.monotonic, rng: random.Random | None = None,
                 janela_ativa: Callable[[], tuple[int, int] | None] = win.ponto_da_janela_ativa,
                 cursor: Callable[[], tuple[int, int] | None] = win.posicao_cursor) -> None:
        self.raiz, self.saida, self.op = raiz, saida, op
        self.relogio = relogio
        self.rng = rng or random.Random()
        self.maq = Maquina()
        self._monitores = monitores
        self.plan = Planejador(monitores(), self.rng, op.velocidade, op.frequencia, op.tela)
        self._janela_ativa = janela_ativa
        self._cursor = cursor
        self._candidato: tuple | None = None  # outro monitor visto, ainda esperando confirmar
        self._vezes = 0
        if op.tela == "ativa":
            self._ler_janela_ativa()
        self.fila: queue.Queue = queue.Queue()
        self._cache: dict = {}
        self.posicao = Posicao(op.posicao)

        raiz.overrideredirect(True)
        raiz.configure(bg=CHAVE)
        raiz.attributes("-transparentcolor", CHAVE)  # cor-chave: transparente e o clique passa
        # o topmost do próprio Tk não: ele ativa a janela (rouba o foco); win.estilos_corvo põe por cima sem ativar
        self.rotulo = tk.Label(raiz, bd=0, highlightthickness=0, bg=CHAVE)
        self.rotulo.pack()
        self.rotulo.bind("<ButtonPress-1>", self._apertar)
        self.rotulo.bind("<B1-Motion>", self._arrastar)
        self.rotulo.bind("<ButtonRelease-1>", self._soltar)
        self.rotulo.bind("<ButtonPress-3>", self._abrir_menu)
        self.menu = tk.Menu(raiz, tearoff=0)
        self.menu.add_command(label="Ouvir", command=lambda: self._pedir("ouvir"))
        self.menu.add_command(label="Esconder o corvo", command=self._esconder)
        self.menu.add_command(label="Ficar quieto aqui", command=self._ficar_quieto)
        self.menu.add_command(label="Voar", command=self._voar_agora)

        # onde começa: onde você deixou, ou num poleiro do monitor principal
        agora = relogio()
        salvo = self.posicao.ler()
        self.f = 0.0
        self._escalar((salvo["x"], salvo["y"]) if salvo else self.plan.canto_jogo(1, 1))
        if salvo:
            self.pos = self.plan.dentro((salvo["x"], salvo["y"]), self.w, self.pe)
            self.quieto = salvo["quieto"]
        else:
            x, y = self.plan.canto_jogo(self.w, self.pe)
            self.pos = self.plan.dentro((x - self.w - 60, y), self.w, self.pe)
            self.quieto = False
        self.direita = True
        self.anim, self.q = "parado", 0
        self.fase: str | None = None  # decolando | voando | pousando | saindo
        self.trajeto: list[tuple[int, int]] = []
        self._visual = Visual.IDLE
        self._fez = False            # já voou por este "pensando"/"executando"
        self._escondido_no_jogo = False
        self._pousando_perto = False
        self._apertado: tuple | None = None
        self._arrastou = False
        self.proximo_voo = agora + self.plan.espera_ocio()
        self.proxima_cabeca = agora + self.rng.uniform(8, 20)
        self._tique_id = None
        if entrada is not None:
            threading.Thread(target=self._ler, args=(entrada,), daemon=True).start()
        if mostrar:
            self._desenhar()
            raiz.update_idletasks()
            win.estilos_corvo(int(raiz.wm_frame(), 16))  # antes de aparecer: nasce sem foco
            raiz.deiconify()
            self._tique()
            self._vigiar_fila()
            raiz.after(10_000, self._reler_monitores)
            if op.tela == "ativa":
                raiz.after(1000, self._seguir_janela_ativa)

    # ----- entrada (thread) -----

    def _ler(self, entrada: TextIO) -> None:
        try:
            for linha in entrada:
                try:
                    msg = validar(linha.strip())
                except Exception as e:  # uma linha estranha não pode parar a leitura
                    log.warning("mensagem ignorada: %s", type(e).__name__)
                    continue
                if msg:
                    self.fila.put(msg)
                else:
                    log.info("mensagem inválida ignorada (%d bytes)", len(linha))
        except (OSError, ValueError):
            pass
        finally:
            self.fila.put(None)  # fim da entrada: a Morrigan fechou (ou morreu)

    def _drenar(self, agora: float) -> None:
        while True:
            try:
                msg = self.fila.get_nowait()
            except queue.Empty:
                return
            if msg is None:
                self.maq.esconder()
                continue
            try:
                self.maq.receber(msg, agora)
            except Exception as e:
                log.warning("evento ignorado: %s", type(e).__name__)

    def _vigiar_fila(self) -> None:
        # a cada 100 ms: reage logo a "ouvindo"/"falando" mesmo pousado a 2 quadros/s
        try:
            if not self.fila.empty():
                agora = self.relogio()
                self._drenar(agora)
                if self.maq.atual(agora) is not self._visual and self._tique_id:
                    self.raiz.after_cancel(self._tique_id)
                    self._tique()
        except tk.TclError:
            return  # janela fechada
        except Exception:
            log.exception("vigiar fila")
        self.raiz.after(100, self._vigiar_fila)

    def _ler_janela_ativa(self) -> None:
        try:
            ponto = self._janela_ativa()
        except Exception as e:  # nunca derruba o corvo
            log.warning("janela ativa: %s", e)
            return
        if ponto is None:
            return
        atual = self.plan.ativo
        if atual is None or self.plan._monitor_de(ponto) == self.plan._monitor_de(atual):
            self.plan.ativo, self._candidato, self._vezes = ponto, None, 0
            return
        # Outro monitor: só muda depois de 3 leituras seguidas (3 s), para um alt-tab rápido não fazer voar.
        novo = self.plan._monitor_de(ponto)
        self._vezes = self._vezes + 1 if self._candidato == novo else 1
        self._candidato = novo
        if self._vezes >= self.MUDAR_DE_TELA:
            self.plan.ativo, self._candidato, self._vezes = ponto, None, 0

    def _seguir_janela_ativa(self) -> None:
        """Tela "ativa": a cada segundo vê em qual monitor você está (o voo para lá é no _passo)."""
        self._ler_janela_ativa()
        self.raiz.after(1000, self._seguir_janela_ativa)

    def _reler_monitores(self) -> None:
        try:
            self.plan.monitores = self._monitores()
            if not self.fase:
                self._escalar_mantendo_pes()
                self.pos = self.plan.dentro(self.pos, self.w, self.pe)
        except Exception as e:
            log.warning("monitores: %s", e)
        self.raiz.after(10_000, self._reler_monitores)

    # ----- escala e quadros -----

    def _escalar(self, ponto: tuple[int, int]) -> None:
        f = sprites.fator(self.op.tamanho, self.plan._monitor_de(ponto).escala)
        if f != self.f:
            self.f = f
            self.w = round(sprites.LARGURA * f)
            self.h = round(sprites.ALTURA * f)
            self.pe = round(sprites.PE * f)

    def _escalar_mantendo_pes(self) -> None:
        """Mudou de monitor (outra escala): o corvo muda de tamanho com os pés no mesmo lugar."""
        antigo = self.pe
        self._escalar(self.pos)
        if self.pe != antigo:
            self.pos = self.plan.dentro((self.pos[0], self.pos[1] + antigo - self.pe), self.w, self.pe)

    def _quadros(self, nome: str) -> list[tk.PhotoImage]:
        chave = (nome, self.f, not self.direita)
        if chave not in self._cache:
            self._cache[chave] = carregar_quadros(self.raiz, nome, self.f, not self.direita)
        return self._cache[chave]

    def _desenhar(self) -> None:
        qs = self._quadros(self.anim)
        seq = SEQUENCIA.get(self.anim)
        i = seq[self.q % len(seq)] if seq else self.q % len(qs)
        self.rotulo.configure(image=qs[i])
        x, y = self.pos
        self.raiz.geometry(f"{self.w}x{self.h}+{x}+{y}")

    # ----- laço -----

    def _ritmo(self) -> int:
        return FPS if self.fase else RITMO.get(self.anim, 2)

    def _tique(self) -> None:
        agora = self.relogio()
        self._drenar(agora)
        vis = self.maq.atual(agora)
        if vis is not self._visual:
            log.info("estado: %s", vis.name)
            self._visual, self._fez = vis, False
        try:
            if not self._passo(vis, agora):
                return  # foi embora
            self._desenhar()
        except tk.TclError:
            return
        except Exception:
            log.exception("tique")  # um erro não pode congelar o corvo
        self._tique_id = self.raiz.after(1000 // self._ritmo(), self._tique)

    def _passo(self, vis: Visual, agora: float) -> bool:
        if self._apertado:  # sendo arrastado: o mouse manda
            return self._pousado("parado")
        if self.fase == "voando" and vis in (Visual.LISTENING, Visual.SPEAKING) and not self._pousando_perto:
            # chamaram no meio do voo: desce ali mesmo, em vez de terminar o caminho
            self._pousando_perto = True
            base = self.plan._monitor_de(self.pos).area[3]
            alvo = self.plan.dentro((self.pos[0], base - self.pe), self.w, self.pe)
            self.trajeto = self.plan.trajeto(self.pos, alvo, self.w, self.pe)[1:]
        if self.fase:
            return self._voar_passo()
        if vis is Visual.DISABLED:
            self._sair()
            return True
        if vis is Visual.GAME_MODE:
            if self.op.no_jogo == "esconder":
                if not self._escondido_no_jogo:
                    self.raiz.withdraw()
                    self._escondido_no_jogo = True
                return True
            alvo = self.plan.canto_jogo(self.w, self.pe)
            if self.pos != alvo and not self._fez:
                self._fez = True
                self._voar_para(alvo)
                return True
            return self._pousado("parado")
        if self._escondido_no_jogo:
            self._escondido_no_jogo = False
            win.estilos_corvo(int(self.raiz.wm_frame(), 16))
            self.raiz.deiconify()
        if vis is Visual.LISTENING:
            return self._pousado("ouvindo")
        if vis is Visual.SPEAKING:
            return self._pousado("falando")
        if vis in (Visual.THINKING, Visual.EXECUTING) and not self._fez and not self.quieto:
            self._fez = True
            if vis is Visual.THINKING:
                self._decolar(self.plan.volta(self.pos, self.w, self.pe))
            else:
                self._voar_para(self._outro_poleiro())
            return True
        if vis is Visual.THINKING and self.quieto and not self._fez:
            self._fez = True  # quieto não voa: pensa virando a cabeça no lugar
            self.anim, self.q = "cabeca", 0
            return True
        # ócio: às vezes troca de poleiro, às vezes vira a cabeça
        if vis is Visual.IDLE and not self.quieto and agora >= self.proximo_voo:
            self.proximo_voo = agora + self.plan.espera_ocio()
            self._voar_para(self._outro_poleiro())
            return True
        if vis is Visual.IDLE and not self.quieto and self.plan.fora_de_casa(self.pos):
            alvo = self._outro_poleiro()  # você foi para outro monitor (ou ele foi arrastado para fora)
            if alvo != self.pos:
                self._voar_para(alvo)
                return True
        if self.anim == "cabeca":
            self.q += 1
            if self.q < sprites.ANIMACOES["cabeca"]:
                return True
            self.anim, self.q = "parado", 0
            self.proxima_cabeca = agora + self.rng.uniform(8, 20)
            return True
        if agora >= self.proxima_cabeca:
            self.anim, self.q = "cabeca", 0
            return True
        return self._pousado("parado")

    def _olhar_cursor(self) -> None:
        """Pousado: o mouse chegou perto (até 3 larguras) e ele vira para o lado dele. Lido no próprio tique."""
        if not self.op.olhar_cursor or self.fase or self._apertado:
            return
        try:
            p = self._cursor()
        except Exception:
            return
        if not p:
            return
        meio_x, meio_y = self.pos[0] + self.w / 2, self.pos[1] + self.h / 2
        dx = p[0] - meio_x
        if abs(dx) <= 3 * self.w and abs(p[1] - meio_y) <= 3 * self.h and abs(dx) > self.w / 4:
            self.direita = dx > 0  # em cima dele (até 1/4 da largura do meio) não fica virando à toa

    def _pousado(self, nome: str) -> bool:
        self._olhar_cursor()
        if self.anim != nome:
            self.anim, self.q = nome, 0
        else:
            self.q += 1
        return True

    def _outro_poleiro(self) -> tuple[int, int]:
        ps = [p for p in self.plan.poleiros(self.w, self.pe) if abs(p[0] - self.pos[0]) > self.w]
        return self.rng.choice(ps) if ps else self.pos

    # ----- voo -----

    def _voar_para(self, alvo: tuple[int, int]) -> None:
        self._decolar(self.plan.trajeto(self.pos, alvo, self.w, self.pe))

    def _decolar(self, pontos: list[tuple[int, int]]) -> None:
        if len(pontos) < 2:
            return
        self.direita = pontos[-1][0] >= pontos[0][0] if pontos[-1] != pontos[0] else self.direita
        self.trajeto = pontos[1:]
        self.fase, self.anim, self.q = "decolando", "decolando", 0

    def _voar_passo(self) -> bool:
        self.q += 1
        if self.fase == "decolando" and self.q >= sprites.ANIMACOES["decolando"]:
            self.fase, self.anim, self.q = "voando", "voando", 0
        if self.fase in ("voando", "saindo"):
            if self.trajeto:
                novo = self.trajeto.pop(0)
                if novo[0] != self.pos[0]:
                    self.direita = novo[0] > self.pos[0]
                self.pos = novo
                if self.fase == "saindo":
                    self.q = min(sprites.ANIMACOES["saindo"] - 1, self.q // 3)
            elif self.fase == "saindo":
                self.raiz.destroy()
                return False
            else:
                self.fase, self.anim, self.q = "pousando", "pousando", 0
        elif self.fase == "pousando" and self.q >= sprites.ANIMACOES["pousando"]:
            self.fase, self.anim, self.q = None, "parado", 0
            self._pousando_perto = False
            self._escalar_mantendo_pes()
        return True

    def _sair(self) -> None:
        """Esconder / Morrigan fechou: voa para cima e para fora, e o processo termina."""
        if self._escondido_no_jogo:
            self.raiz.destroy()
            return
        x, y = self.pos
        dx = 40 if self.direita else -40
        self.trajeto = [(x + dx * i, y - 45 * i) for i in range(1, 13)]
        self.fase, self.anim, self.q = "saindo", "saindo", 0

    # ----- mouse -----

    def _apertar(self, e) -> None:
        self._apertado = (e.x_root, e.y_root, self.pos)
        self._arrastou = False

    def _arrastar(self, e) -> None:
        if not self._apertado:
            return
        x0, y0, pos0 = self._apertado
        dx, dy = e.x_root - x0, e.y_root - y0
        if not self._arrastou and abs(dx) + abs(dy) < ARRASTO:
            return
        self._arrastou = True
        self.fase, self.trajeto = None, []
        self.anim, self.q = "parado", 0
        self.pos = (pos0[0] + dx, pos0[1] + dy)
        self._desenhar()

    def _soltar(self, e) -> None:
        if not self._apertado:
            return
        self._apertado = None
        if self._arrastou:
            self.fase, self.trajeto = None, []  # um voo que começou durante o arrasto não continua
            self._escalar(self.pos)
            self.pos = self.plan.dentro(self.pos, self.w, self.pe)
            self.quieto = True  # fica onde você soltou até "Voar"
            self.posicao.gravar(*self.pos, True)
            self._desenhar()
        else:
            self._pedir("painel")  # clique abre o painel; "Ouvir" fica no menu

    def _abrir_menu(self, e) -> None:
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def _esconder(self) -> None:
        self._pedir("esconder")
        self.maq.esconder()

    def _ficar_quieto(self) -> None:
        self.quieto = True
        self.posicao.gravar(*self.pos, True)

    def _voar_agora(self) -> None:
        self.quieto = False
        self.posicao.gravar(*self.pos, False)
        self.proximo_voo = self.relogio()

    def _pedir(self, pedido: str) -> None:
        try:
            self.saida.write(json.dumps({"pedido": pedido}) + "\n")
            self.saida.flush()
        except (OSError, ValueError):
            pass  # a Morrigan já fechou
