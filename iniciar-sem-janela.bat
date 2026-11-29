@echo off
rem Inicia a Morrigan só com o ícone perto do relógio (sem janela preta).
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -m morrigan
