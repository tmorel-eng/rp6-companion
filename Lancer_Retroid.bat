@echo off
setlocal
cd /d "%~dp0"
py -3 -c "import sys,tkinter;sys.exit(sys.version_info[:2] < (3,10))" >nul 2>nul
if not errorlevel 1 (
  py -3 retroid_audit.py
  if errorlevel 1 pause
  exit /b
)
python -c "import sys,tkinter;sys.exit(sys.version_info[:2] < (3,10))" >nul 2>nul
if not errorlevel 1 (
  python retroid_audit.py
  if errorlevel 1 pause
  exit /b
)
echo Install Python 3.10+ with Tcl/Tk.
echo Installer Python 3.10+ avec Tcl/Tk depuis https://www.python.org/downloads/windows/
pause
