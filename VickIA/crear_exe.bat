@echo off
setlocal
cd /d "%~dp0"
py -m pip install --upgrade pyinstaller
py -m PyInstaller --noconfirm --clean --onefile --windowed --name VickIA --icon icono.ico --add-data "icono.ico;." vickia.py
if errorlevel 1 (
  echo.
  echo No se pudo crear VickIA.exe.
  pause
  exit /b 1
)
echo.
echo Aplicacion creada en dist\VickIA.exe
pause
