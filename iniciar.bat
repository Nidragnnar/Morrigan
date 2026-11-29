@echo off
rem Inicia a Morrigan (duplo clique). Feche a janela para sair.
cd /d "%~dp0"
title Morrigan
".venv\Scripts\python.exe" -m morrigan
pause
