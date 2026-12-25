@echo off
cd /d "%~dp0"
title Instalador - Transcricao de exames
echo Instalando o programa. Nao feche esta janela.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalador\instalar.ps1"
echo.
pause
