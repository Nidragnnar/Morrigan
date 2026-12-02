"""Toca falas sorteadas da Morrigan na intensidade escolhida, para você ouvir o tom dela.

Não executa nada no PC: só monta as frases de exemplo (como se você tivesse pedido) e fala.

Uso: python ferramentas/ouvir_falas.py [discreta|afiada|sobria] [--so-texto]
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from morrigan.config import carregar  # noqa: E402
from morrigan.habilidades.base import Evento  # noqa: E402
from morrigan.persona import Persona  # noqa: E402

EXEMPLOS = [
    Evento("abrir.app", "Abrindo Google Chrome.", {"nome": "Google Chrome"}),
    Evento("pesquisa.google", "Pesquisando receita de bolo.", {"termo": "receita de bolo"}),
    Evento("pesquisa.youtube", "Procurando lofi no YouTube.", {"termo": "lofi"}),
    Evento("lembrete.agendado", "Certo, te lembro amanhã às 9 horas.", {"quando": "amanhã às 9 horas"}),
    Evento("lembrete.relativo", "Certo, te lembro em 10 minutos.", {"duracao": "10 minutos"}),
    Evento("timer.iniciado", "Timer arroz de 10 minutos começando agora.", {"duracao": "10 minutos", "nome": "arroz"}),
    Evento("memoria.guardou", "Pode deixar, vou lembrar."),
    Evento("volume.definido", "Volume em 30 por cento.", {"valor": 30}),
    Evento("print.ok", "Print salvo na pasta Imagens, Screenshots."),
    Evento("spotify.busca", "Abri a busca de Linkin Park no Spotify.", {"termo": "Linkin Park"}),
    Evento("tempo.hora", "São 22 horas e 15 minutos.", conteudo=True),
    Evento("info.clima", "Hoje, 24 graus e parcialmente nublado.", conteudo=True),
    Evento("silencio.desligado", "Voltei. Pode me chamar."),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cfg = carregar()
    cfg.personalidade = args[0] if args else cfg.personalidade
    p = Persona(cfg, aleatorio=random.Random())
    voz = None
    if "--so-texto" not in sys.argv:
        from morrigan.voz import Voz
        voz = Voz(cfg)
    print(f"Intensidade: {cfg.personalidade}\n")
    for _ in range(30):
        fala = p.falar(random.choice(EXEMPLOS))
        p._vezes.clear()  # exemplos soltos, sem contar repetição
        print(fala)
        if voz:
            voz.falar(fala)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
