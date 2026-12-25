@echo off
cd /d "%~dp0"
if not exist ".instalado" (
  echo Rode primeiro o INSTALAR.bat.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install pyinstaller
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --windowed --name "Transcricao de Exames" --collect-all tkinterdnd2 --collect-all customtkinter --collect-all fpdf --collect-all pypdfium2 --collect-all pillow_heif app.py
if exist tessdata xcopy /E /I /Y tessdata "dist\Transcricao de Exames\tessdata" >nul
echo.
echo Pronto! O programa esta em: dist\Transcricao de Exames\Transcricao de Exames.exe
pause
