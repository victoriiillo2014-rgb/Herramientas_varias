@echo off
setlocal
cd /d "%~dp0"
if not exist ".uia-recorder-venv\Scripts\pythonw.exe" (
  echo Primero ejecuta instalar_prueba_uia.bat
  pause
  exit /b 1
)
start "" ".uia-recorder-venv\Scripts\pythonw.exe" "prueba_uia.py"
