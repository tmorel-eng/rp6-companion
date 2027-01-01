@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem RP6 Companion - no admin rights, system Python, pip or PATH edits.
rem Pinned URL and SHA-256 from the official Astral uv manifest:
rem https://github.com/astral-sh/uv/blob/26bb5c78b06c26b55bf29f766eeb5ab703ad0f1d/crates/uv-python-managed/download-metadata.json#L82515-L82516
rem https://github.com/astral-sh/python-build-standalone/blob/20261215/pythonbuild/disttests/__init__.py#L396-L422
rem https://learn.microsoft.com/en-us/windows/tar
set "RP6_HOME=%~dp0."
set "RP6_MODE=gui"
set "RP6_OFFLINE=0"
if not "%~2"=="" goto :usage
if /i "%~1"=="--self-test" set "RP6_MODE=test"
if /i "%~1"=="--portable" set "RP6_MODE=export"
if /i "%~1"=="--build" set "RP6_MODE=build"
if not "%~1"=="" if "%RP6_MODE%"=="gui" goto :usage
if not exist "%~dp0retroid_audit.py" goto :incomplete
if not exist "%~dp0interface.py" goto :incomplete
if not exist "%~dp0windows_offline.py" goto :incomplete
if not exist "%~dp0windows_portable.py" goto :incomplete
if "%RP6_MODE%"=="build" if "%RP6_OFFLINE%"=="1" goto :incomplete
if "%RP6_MODE%"=="build" if not exist "%~dp0windows-build.txt" goto :incomplete
if "%RP6_MODE%"=="build" if not exist "%~dp0construire_windows.py" goto :incomplete
if /i not "%PROCESSOR_ARCHITECTURE%"=="AMD64" goto :unsupported
if not exist "%SystemRoot%\System32\tar.exe" goto :unsupported
if not exist "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" goto :unsupported
cd /d "%SystemRoot%\System32" || goto :unsupported
echo RP6 Companion / Windows x64
rem Use ordinary Windows PowerShell commands. No remote script is evaluated.
rem The command is split into quoted lines for readability in cmd.exe.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command ^
 "$ErrorActionPreference='Stop';" ^
 "$url='https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%%2B20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz';" ^
 "$pin='51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da';" ^
 "$fr=[Globalization.CultureInfo]::CurrentUICulture.TwoLetterISOLanguageName -eq 'fr';" ^
 "function Get-Rp6Message($en,$frText){ if($fr){return $frText} return $en };" ^
 "function Assert-Rp6Archive($stream){" ^
 "  $sha=[Security.Cryptography.SHA256]::Create();" ^
 "  try { $hash=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') } finally { $sha.Dispose() };" ^
 "  if($hash -ne $pin){throw (Get-Rp6Message 'SHA-256 mismatch. No extraction.' 'SHA-256 incorrect. Extraction refusee.')} };" ^
 "$result=1; $stage=$null;" ^
 "try {" ^
 "  $base=[Environment]::GetFolderPath('LocalApplicationData');" ^
 "  if(-not $base -or -not [IO.Path]::IsPathRooted($base)){throw 'LOCALAPPDATA'};" ^
 "  $cache=[IO.Path]::Combine($base,'RP6Companion');" ^
 "  $app=$env:RP6_HOME;" ^
 "  $filename='cpython-3.12.16-20261215-x64.tar.gz';" ^
 "  $archive=[IO.Path]::Combine($cache,$filename);" ^
 "  $local=[IO.Path]::Combine($app,'runtime');" ^
 "  if($env:RP6_OFFLINE -eq '1' -or [IO.File]::Exists([IO.Path]::Combine($app,'OFFLINE.txt')) -or [IO.Directory]::Exists($local)){" ^
 "    $archive=[IO.Path]::Combine($local,$filename);" ^
 "    if(-not [IO.File]::Exists($archive) -or ([IO.File]::GetAttributes($local) -band [IO.FileAttributes]::ReparsePoint)){throw 'Invalid offline bundle / Archive hors ligne incomplete'} };" ^
 "  $download=$env:RP6_OFFLINE -ne '1' -and -not [IO.File]::Exists($archive);" ^
 "  if($env:RP6_MODE -eq 'build'){" ^
 "    if([IO.File]::Exists([IO.Path]::Combine($app,'OFFLINE.txt'))){throw 'Source ZIP required'};" ^
 "    Write-Host (Get-Rp6Message 'Build the portable EXE with a private Python runtime from Astral and verified tools from PyPI.' 'Creer le logiciel autonome avec Python prive depuis Astral et les outils verifies de PyPI.');" ^
 "    if($env:GITHUB_ACTIONS -ne 'true'){" ^
 "      $ok=Read-Host (Get-Rp6Message 'Download and build locally? [y/N]' 'Telecharger et compiler sur ce PC ? [o/N]');" ^
 "      if($ok -notin @('Y','YES','O','OUI')){exit 2} } };" ^
 "  if($download){" ^
 "    Write-Host (Get-Rp6Message 'This app needs a private copy of Python 3.12.16 with Tk.' 'Cette application utilise une copie privee de Python 3.12.16 avec Tk.');" ^
 "    Write-Host $url; Write-Host ('SHA-256  '+$pin); Write-Host $archive;" ^
 "    Write-Host (Get-Rp6Message 'The verified archive is kept for offline use.' 'L''archive verifiee sera conservee pour une utilisation hors ligne.');" ^
 "    if($env:RP6_MODE -ne 'test' -and $env:RP6_MODE -ne 'build'){" ^
 "      $answer=Read-Host (Get-Rp6Message 'Download from Astral on GitHub? [y/N]' 'Telecharger depuis Astral sur GitHub ? [o/N]');" ^
 "      if($answer -notin @('Y','YES','O','OUI')){if($env:RP6_MODE -eq 'gui'){exit 0}; exit 2} } };" ^
 "  $dir=[IO.Directory]::CreateDirectory($cache);" ^
 "  if($dir.Attributes -band [IO.FileAttributes]::ReparsePoint){throw $cache};" ^
 "  $candidate=[IO.Path]::Combine($cache,[Guid]::NewGuid().ToString('N'));" ^
 "  if([IO.Directory]::Exists($candidate)){throw $candidate};" ^
 "  $stage=[IO.Directory]::CreateDirectory($candidate).FullName;" ^
 "  if($download){" ^
 "    Write-Host (Get-Rp6Message 'Downloading Python...' 'Telechargement de Python...');" ^
 "    $part=[IO.Path]::Combine($stage,'download.part');" ^
 "    [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;" ^
 "    $client=New-Object Net.WebClient;" ^
 "    try {" ^
 "      $client.Headers['User-Agent']='RP6-Companion/3.1';" ^
 "      $remote=$client.OpenRead($url);" ^
 "      try {" ^
 "        $file=[IO.File]::Open($part,'CreateNew','ReadWrite','None');" ^
 "        try { $remote.CopyTo($file); $file.Position=0; Assert-Rp6Archive $file } finally { $file.Dispose() }" ^
 "      } finally { $remote.Dispose() }" ^
 "    } finally { $client.Dispose() };" ^
 "    [IO.File]::Move($part,$archive) };" ^
 "  Write-Host (Get-Rp6Message 'Verifying Python and checking Tk...' 'Verification de Python et de Tk...');" ^
 "  if([IO.File]::GetAttributes($archive) -band [IO.FileAttributes]::ReparsePoint){throw $archive};" ^
 "  $guard=[IO.File]::Open($archive,'Open','Read','Read');" ^
 "  try {" ^
 "    Assert-Rp6Archive $guard;" ^
 "    $tar=[IO.Path]::Combine([Environment]::SystemDirectory,'tar.exe');" ^
 "    & $tar -xf $archive -C $stage;" ^
 "    if($LASTEXITCODE -ne 0){throw 'tar.exe'}" ^
 "  } finally { $guard.Dispose() };" ^
 "  $py=[IO.Path]::Combine($stage,'python','python.exe');" ^
 "  if(-not [IO.File]::Exists($py)){throw $py};" ^
 "  $runtime=[IO.Path]::GetDirectoryName($py);" ^
 "  $env:TCL_LIBRARY=[IO.Path]::Combine($runtime,'tcl','tcl8.6');" ^
 "  $env:TK_LIBRARY=[IO.Path]::Combine($runtime,'tcl','tk8.6');" ^
 "  $env:TCLLIBPATH=$null;" ^
 "  $probe='import sys,tkinter as tk; from tkinter import ttk; assert sys.version_info[:3]==(3,12,16) and sys.maxsize>2**32; root=tk.Tk(); root.withdraw(); ttk.Style(root); root.update_idletasks(); root.destroy()';" ^
 "  & $py -I -B -S -c $probe;" ^
 "  if($LASTEXITCODE -ne 0){throw 'Python / Tcl / Tk'};" ^
 "  if($env:RP6_MODE -eq 'gui'){" ^
 "    & $py -I -B -S -c 'import sys; sys.path.insert(0,sys.argv[1]); import retroid_audit; retroid_audit.gui()' $app" ^
 "  } elseif($env:RP6_MODE -eq 'build'){" ^
 "    & $py -I -B -S -X utf8 -c 'import sys; sys.path.insert(0,sys.argv[1]); import construire_windows; construire_windows.local_build(sys.argv[2])' $app $stage" ^
 "  } else {" ^
 "    & $py -I -B -S -X utf8 -c 'import sys; sys.path.insert(0,sys.argv[1]); import windows_offline; windows_offline.main()' $app $archive $stage $env:RP6_MODE };" ^
 "  if($LASTEXITCODE -ne 0){throw 'RP6 Companion'};" ^
 "  $result=0" ^
 "} catch { Write-Host $_.Exception.Message; if($archive){Write-Host $archive} }" ^
 "finally { if($stage){try {[IO.Directory]::Delete($stage,$true)} catch {Write-Warning $stage}} };" ^
 "exit $result"
if not errorlevel 1 exit /b 0
echo Could not launch RP6 Companion. Check the message above.
echo Echec du lancement de RP6 Companion. Voir le message ci-dessus.
echo If SHA-256 failed, move the cached archive aside before trying again.
echo Si le SHA-256 est incorrect, deplacez l'archive du cache avant de reessayer.
goto :failed
:incomplete
echo Extract the entire project first. / Extraire tout le projet avant le lancement.
goto :failed
:unsupported
echo Use a current Windows x64 with tar.exe and Windows PowerShell 5.1.
echo Utiliser Windows x64 a jour avec tar.exe et Windows PowerShell 5.1.
:failed
if "%RP6_MODE%"=="gui" pause
exit /b 1
:usage
echo Start_Windows.bat [--self-test ^| --portable ^| --build]
exit /b 2
