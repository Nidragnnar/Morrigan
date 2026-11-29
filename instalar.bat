@echo off
rem Instala a Morrigan (dois cliques). Pode rodar de novo se algo der errado.
cd /d "%~dp0"
title Instalador da Morrigan
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ferramentas\instalar.ps1"
echo.
pause
