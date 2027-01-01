@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || goto :invalid
call ".\Start_Windows.bat" --portable
set "result=%errorlevel%"
popd
if "%result%"=="0" echo Offline ZIP ready next to this file. / Archive hors ligne creee dans ce dossier.
if not "%result%"=="0" echo Export failed. See above. / Echec de la creation. Voir ci-dessus.
pause
exit /b %result%
:invalid
echo Extract the entire project first. / Extraire tout le projet avant le lancement.
pause
exit /b 1
