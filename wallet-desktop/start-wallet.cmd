@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Installez Python 3.10 ou plus avec Tcl/Tk, puis relancez ce fichier.
  pause
  exit /b 1
)
py -3 app.py
if errorlevel 1 pause
