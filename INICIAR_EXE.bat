@echo off
REM Compatibilidad de actualización: el nombre anterior era TVPlayoutPRO.exe.
setlocal EnableExtensions
cd /d "%~dp0"
title PROPY TV portable

if not exist "PropyTV.exe" (
  echo No se encontro PropyTV.exe en esta carpeta.
  echo Ejecuta build_exe.bat y copia la carpeta dist\PropyTV completa.
  pause
  exit /b 1
)

if not exist "ffmpeg.exe" echo [AVISO] No se encontro ffmpeg.exe: RTMP quedara deshabilitado.
if not exist "ffprobe.exe" echo [AVISO] No se encontro ffprobe.exe: el escaneo no tendra metadatos.

start "PROPY TV" "%~dp0PropyTV.exe"
exit /b 0
