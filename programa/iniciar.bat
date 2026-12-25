@echo off
cd /d "%~dp0"
if not exist ".instalado" (
  call "%~dp0INSTALAR.bat"
  if not exist ".instalado" exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" app.py
