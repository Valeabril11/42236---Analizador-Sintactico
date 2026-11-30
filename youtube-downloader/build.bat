@echo off
REM Compilar YTDescargador.exe (ejecutar en Windows con Python instalado)
cd /d "%~dp0"
python -m pip install -r requirements.txt
python -m PyInstaller --onefile --noconsole --name YTDescargador --hidden-import yt_dlp --noconfirm --clean main.py
echo.
echo Ejecutable: dist\YTDescargador.exe
dir dist\YTDescargador.exe
pause
