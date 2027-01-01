@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || goto :invalid
call ".\Start_Windows.bat" --build
set "result=%errorlevel%"
popd
if not "%result%"=="0" goto :failed
echo Ready. Open RP6-Companion.exe in the RP6-Companion folder.
echo Pret. Ouvrir RP6-Companion.exe dans le dossier RP6-Companion.
start "" "%SystemRoot%\explorer.exe" "%~dp0RP6-Companion"
exit /b 0
:failed
echo No existing copy was replaced. See the messages above.
echo Aucune copie existante remplacee. Voir les messages ci-dessus.
pause
exit /b %result%
:invalid
echo Extract the entire project first. / Extraire tout le projet avant le lancement.
pause
exit /b 1
