"""Ícone na bandeja do Windows: mostra o estado e tem o menu da Morrigan."""

from __future__ import annotations

import logging
import os
import webbrowser
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

from . import __version__
from .config import RAIZ

log = logging.getLogger(__name__)

ESTADOS = {
    "esperando": ((90, 100, 130), "esperando"),
    "ouvindo": ((40, 180, 90), "ouvindo"),
    "pensando": ((230, 170, 30), "pensando"),
    "falando": ((150, 80, 200), "falando"),
    "jogo": ((60, 60, 60), "modo jogo"),
}

ATALHO_INICIAR = (Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu"
                  / "Programs" / "Startup" / "Morrigan.lnk")


def _imagem(cor: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 62, 62), fill=cor + (255,))
    try:
        fonte = ImageFont.truetype("segoeuib.ttf", 40)
    except OSError:
        fonte = ImageFont.load_default()
    d.text((32, 33), "M", fill="white", font=fonte, anchor="mm")
    return img


def inicia_com_windows() -> bool:
    return ATALHO_INICIAR.exists()


def definir_inicio_com_windows(ligar: bool) -> None:
    """Cria/remove o atalho na pasta Inicializar (só para este usuário)."""
    if not ligar:
        ATALHO_INICIAR.unlink(missing_ok=True)
        return
    import comtypes.client
    shell = comtypes.client.CreateObject("WScript.Shell", dynamic=True)
    lnk = shell.CreateShortcut(str(ATALHO_INICIAR))
    lnk.TargetPath = str(RAIZ / ".venv" / "Scripts" / "pythonw.exe")
    lnk.Arguments = "-m morrigan"
    lnk.WorkingDirectory = str(RAIZ)
    lnk.Description = "Morrigan, assistente de voz"
    lnk.Save()


class Bandeja:
    def __init__(self, sair: Callable[[], None], reiniciar: Callable[[], None] | None = None,
                 proximos: Callable[[], list[str]] | None = None,
                 corvo: tuple[Callable[[], bool], Callable[[bool], None]] | None = None,
                 painel: Callable[[], None] | None = None,
                 versao: Callable[[], tuple[str, str] | None] | None = None) -> None:
        import pystray
        from pystray import Menu, MenuItem as Item

        self._icones = {k: _imagem(cor) for k, (cor, _) in ESTADOS.items()}
        self._estado = "esperando"

        def alternar_inicio(_icone, _item):
            try:
                definir_inicio_com_windows(not inicia_com_windows())
            except Exception as e:
                log.warning("não consegui mudar o início com o Windows: %s", e)

        def itens_lembretes():
            # Montado na hora em que o menu abre.
            try:
                textos = proximos() if proximos else []
            except Exception:
                textos = []
            if not textos:
                yield Item("Nenhum lembrete", None, enabled=False)
            for t in textos[:8]:
                yield Item(t, None, enabled=False)

        def nova():
            try:
                return versao() if versao else None
            except Exception:
                return None

        def baixar():
            # Abre a página da Release; quem baixa e roda o instalador é você
            v = nova()
            if v:
                webbrowser.open(v[1])

        menu = Menu(
            Item("Abrir o painel", lambda: painel and painel(), default=True, visible=painel is not None),
            Item(lambda _: f"Morrigan {__version__}: {ESTADOS[self._estado][1]}", None, enabled=False),
            Item(lambda _: f"Baixar a Morrigan {(nova() or ('', ''))[0]}", baixar, visible=lambda _: nova() is not None),
            Item("Próximos lembretes", Menu(itens_lembretes)),
            Menu.SEPARATOR,
            Item("Abrir configuração", lambda: os.startfile(RAIZ / "config.toml")),
            Item("Abrir guia", lambda: os.startfile(RAIZ / "GUIA.md")),
            Item("Abrir registro", lambda: os.startfile(RAIZ / "morrigan.log")),
            Item("Iniciar com o Windows", alternar_inicio, checked=lambda _: inicia_com_windows()),
            Item("Mostrar o corvo", lambda: corvo and corvo[1](not corvo[0]()),
                 checked=lambda _: bool(corvo and corvo[0]()), visible=corvo is not None),
            Menu.SEPARATOR,
            Item("Reiniciar (aplica a configuração)", lambda: reiniciar() if reiniciar else None,
                 visible=reiniciar is not None),
            Item("Sair", lambda: sair()),
        )
        self.icone = pystray.Icon("Morrigan", self._icones["esperando"], "Morrigan: esperando", menu)
        self.icone.run_detached()

    def estado(self, nome: str) -> None:
        if nome == self._estado:
            return
        self._estado = nome
        try:
            self.icone.icon = self._icones[nome]
            self.icone.title = f"Morrigan: {ESTADOS[nome][1]}"
        except Exception:  # bandeja indisponível não pode derrubar a Morrigan
            pass

    def atualizar_menu(self) -> None:
        """No Windows o menu fica montado: remonta quando muda o que ele mostra (versão nova)."""
        try:
            self.icone.update_menu()
        except Exception as e:
            log.warning("menu do ícone não atualizou: %s", e)

    def notificar(self, texto: str) -> None:
        """Notificação do Windows (canto da tela), para lembretes."""
        try:
            self.icone.notify(texto, "Morrigan")
        except Exception as e:
            log.warning("notificação falhou: %s", e)

    def parar(self) -> None:
        import time
        # Parar antes de o ícone terminar de aparecer deixa o laço dele vivo: espera até 2 s.
        fim = time.monotonic() + 2
        while not self.icone.visible and time.monotonic() < fim:
            time.sleep(0.05)
        try:
            self.icone.stop()
        except Exception:
            pass
