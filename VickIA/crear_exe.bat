@echo off
setlocal
cd /d "%~dp0"
py generar_icono.py
if errorlevel 1 (
  echo No se pudo generar el icono.
  pause
  exit /b 1
)
py -m pip install --upgrade pyinstaller
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "Launcher VickIA" --icon icono.ico --add-data "icono.ico;." vickia.py
if errorlevel 1 (
  echo.
  echo No se pudo crear Launcher VickIA.exe.
  pause
  exit /b 1
)
echo.
echo Aplicacion creada en dist\Launcher VickIA.exe
pause
