@echo off
rem Teste guiado: a Morrigan entende a sua voz? (nada é executado)
rem Feche a Morrigan antes (ícone M perto do relógio > Sair).
chcp 65001 >nul
cd /d "%~dp0.."
title Teste da sua voz - Morrigan
".venv\Scripts\python.exe" -X utf8 ferramentas\teste_minha_voz.py
echo.
pause
