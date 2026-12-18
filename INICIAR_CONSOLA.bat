@echo off
setlocal
cd /d "%~dp0"
title PROPY TV V26.1.0 (consola de depuracion)
if not exist ".venv\Scripts\python.exe" (
  echo No existe el entorno virtual. Ejecuta INSTALL.bat primero.
  pause
  exit /b 1
)
.venv\Scripts\python.exe main.py
if errorlevel 1 (
  echo.
  echo PROPY TV se cerro con error. Revisa logs\propy-tv.log
  pause
)
