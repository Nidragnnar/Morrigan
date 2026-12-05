"""Onde o corvo pousa e por onde voa. Coordenadas da tela virtual (todos os monitores).

Posições são o canto de cima à esquerda da janela; `pe` é a altura da linha dos pés
dentro da janela (o que sobra embaixo é transparente e pode passar da área útil).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

FPS = 12


@dataclass(frozen=True)
class Monitor:
    x: int
    y: int
    w: int
    h: int
    area: tuple[int, int, int, int]  # área útil (sem a barra de tarefas): esq, topo, dir, base
    escala: float = 1.0
    principal: bool = False


class Planejador:
    VELOCIDADES = {"devagar": 250, "normal": 400, "rapido": 600}  # px/s a 100%
    ESPERAS = {"calmo": (30, 120), "normal": (20, 60), "agitado": (10, 30)}
    TELAS = ("todas", "principal", "ativa")

    def __init__(self, monitores: list[Monitor], rng: random.Random, velocidade: str = "normal",
                 frequencia: str = "calmo", tela: str = "todas") -> None:
        self.monitores = monitores
        self.rng = rng
        self.velocidade = velocidade if velocidade in self.VELOCIDADES else "normal"
        self.frequencia = frequencia if frequencia in self.ESPERAS else "calmo"
        self.tela = tela if tela in self.TELAS else "todas"
        self.ativo: tuple[int, int] | None = None  # meio da janela da frente (tela "ativa")

    def _principal(self) -> Monitor:
        return next((m for m in self.monitores if m.principal), self.monitores[0])

    def casa(self) -> list[Monitor]:
        """Onde ele pode pousar: todos os monitores, só o principal ou o da janela em que você está."""
        if self.tela == "todas":
            return list(self.monitores)
        if self.tela == "ativa" and self.ativo is not None:
            return [self._monitor_de(self.ativo)]
        return [self._principal()]

    def fora_de_casa(self, p: tuple[int, int]) -> bool:
        return self._monitor_de(p) not in self.casa()

    def poleiros(self, w: int, pe: int) -> list[tuple[int, int]]:
        """Pontos em cima da barra de tarefas (base da área útil) de cada monitor, cantos incluídos."""
        pontos = []
        for m in self.casa():
            esq, _, dir_, base = m.area
            livre = dir_ - esq - w
            if livre < 0:
                continue
            for frac in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
                pontos.append((esq + round(livre * frac), base - pe))
        return pontos

    def espera_ocio(self) -> float:
        return self.rng.uniform(*self.ESPERAS[self.frequencia])

    def _monitor_de(self, p: tuple[int, int]) -> Monitor:
        x, y = p

        def distancia(m: Monitor) -> float:
            esq, topo, dir_, base = m.area
            dx = max(esq - x, 0, x - dir_)
            dy = max(topo - y, 0, y - base)
            return math.hypot(dx, dy)
        return min(self.monitores, key=distancia)

    def dentro(self, p: tuple[int, int], w: int, pe: int) -> tuple[int, int]:
        """Traz o ponto para dentro do monitor mais próximo (monitor sumiu, resolução mudou)."""
        esq, topo, dir_, base = self._monitor_de(p).area
        x = min(max(p[0], esq), max(esq, dir_ - w))
        y = min(max(p[1], topo), max(topo, base - pe))
        return x, y

    def trajeto(self, de: tuple[int, int], para: tuple[int, int], w: int, pe: int) -> list[tuple[int, int]]:
        """Pontos a 12 quadros/s: acelera, freia e sobe numa curva leve."""
        dist = math.hypot(para[0] - de[0], para[1] - de[1])
        vel = self.VELOCIDADES[self.velocidade] * self._monitor_de(de).escala
        n = max(10, round(dist / vel * FPS * 1.5))  # 1,5: a curva suave anda mais devagar na média
        arco = min(140.0, dist * 0.25)
        pontos = [de]
        for i in range(1, n):
            t = i / n
            s = t * t * (3 - 2 * t)  # suave no começo e no fim
            x = de[0] + (para[0] - de[0]) * s
            y = de[1] + (para[1] - de[1]) * s - arco * math.sin(math.pi * s)
            pontos.append(self.dentro((round(x), round(y)), w, pe))
        pontos.append(para)
        return pontos

    def volta(self, p: tuple[int, int], w: int, pe: int, raio: int = 50) -> list[tuple[int, int]]:
        """Uma volta curta no ar e pousa no mesmo lugar ("pensando")."""
        n = 18
        pontos = [p]
        for i in range(1, n):
            a = 2 * math.pi * i / n
            x = p[0] + raio * math.sin(a)
            y = p[1] - raio * (1 - math.cos(a))
            pontos.append(self.dentro((round(x), round(y)), w, pe))
        pontos.append(p)
        return pontos

    def canto_jogo(self, w: int, pe: int) -> tuple[int, int]:
        """Canto de baixo à direita da casa dele (o principal, ou o da janela da frente): lá ele fica
        quieto durante o jogo."""
        esq, _, dir_, base = self.casa()[0].area
        return max(esq, dir_ - w - 8), base - pe
