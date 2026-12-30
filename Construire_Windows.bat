@echo off
setlocal
cd /d "%~dp0"
set "ENV=%TEMP%\rp6-build-%RANDOM%-%RANDOM%"
if exist "%ENV%" exit /b 1
py -3.12 -m venv "%ENV%" || goto :error
"%ENV%\Scripts\python.exe" -m pip install --only-binary=:all: pyinstaller==6.22.3 || goto :error
"%ENV%\Scripts\python.exe" -X utf8 -m unittest discover -q || goto :error
"%ENV%\Scripts\python.exe" -X utf8 construire_windows.py || goto :error
echo Portable archive created.
echo Archive portable creee. Dossier temporaire de compilation : %ENV%
pause
exit /b 0
:error
echo Build failed. Check Python 3.12 x64 with Tk and the messages above.
echo Verification echouee. Installer Python 3.12 x64 avec Tcl/Tk sur le PC de compilation.
pause
exit /b 1
