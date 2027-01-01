@echo off
setlocal
cd /d "%~dp0"
title Prueba UIA - Generador de tutoriales

echo ==========================================
echo   PRUEBA DE GRABACION DE CONTROLES (UIA)
echo ==========================================
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo No encuentro Python en este equipo.
  echo Instala Python 3.12 de 64 bits desde python.org
  echo y marca la opcion "Add Python to PATH".
  pause
  exit /b 1
)

if not exist ".uia-recorder-venv\Scripts\python.exe" (
  echo Preparando la herramienta por primera vez...
  py -3.12 -m venv ".uia-recorder-venv"
  if errorlevel 1 goto error
  ".uia-recorder-venv\Scripts\python.exe" -m pip install --upgrade pip
  if errorlevel 1 goto error
  ".uia-recorder-venv\Scripts\python.exe" -m pip install -r "requirements-uia-recorder.txt"
  if errorlevel 1 goto error
)

".uia-recorder-venv\Scripts\python.exe" -c "import pywinauto_recorder" >nul 2>nul
if errorlevel 1 (
  echo Reparando la instalacion de la herramienta...
  ".uia-recorder-venv\Scripts\python.exe" -m pip install -r "requirements-uia-recorder.txt"
  if errorlevel 1 goto error
)

echo.
echo Listo. Abriendo la ventana de prueba...
start "" ".uia-recorder-venv\Scripts\pythonw.exe" "prueba_uia.py"
exit /b 0

:error
echo.
echo No se pudo preparar la prueba.
echo Comprueba tu conexion a Internet y que tienes Python 3.12 de 64 bits.
pause
exit /b 1
