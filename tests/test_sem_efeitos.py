"""E6: a suíte não abre programas, sites nem pastas de verdade no seu PC."""

import os
import subprocess
import webbrowser

from morrigan import pc


def test_suite_nao_abre_nada_de_verdade(monkeypatch):
    chamadas = []
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: chamadas.append(a))
    pc.abrir_app(pc.App("Bloco de Notas", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"))
    assert chamadas == []
    assert pc.listar_apps() == []  # sem ler o menu Iniciar de verdade
    assert os.startfile.__module__ != "nt" and webbrowser.open.__module__ != "webbrowser"


def test_suite_nao_desliga_nem_bloqueia_de_verdade(monkeypatch):
    chamadas = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: chamadas.append(a))
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: chamadas.append(a))
    pc.desligar()
    pc.desligar(reiniciar=True)
    pc.bloquear()
    pc.cancelar_desligar()
    assert chamadas == []
    assert pc.desligar.__module__ != "morrigan.pc" and pc.bloquear.__module__ != "morrigan.pc"
