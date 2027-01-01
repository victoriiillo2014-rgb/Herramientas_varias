@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo No se encuentra el lanzador py de Python.
  echo Instala Python 3.12 de 64 bits y vuelve a intentarlo.
  pause
  exit /b 1
)
if not exist ".uia-recorder-venv\Scripts\python.exe" (
  py -3.12 -m venv ".uia-recorder-venv"
  if errorlevel 1 goto error
)
".uia-recorder-venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto error
".uia-recorder-venv\Scripts\python.exe" -m pip install -r "requirements-uia-recorder.txt"
if errorlevel 1 goto error
echo.
echo Instalacion aislada terminada.
echo No se ha modificado el entorno principal del Generador.
pause
exit /b 0
:error
echo.
echo No se pudo preparar el entorno UIA.
pause
exit /b 1
