# Windows PowerShell 5.1+ or PowerShell 7. Stock Android, USB only.
# No install, reboot, root, account enumeration, device-policy or settings change.
[CmdletBinding()]
param([string]$AdbPath)
$ErrorActionPreference = 'Stop'
if (-not $AdbPath) {
    $AdbPath = Join-Path $env:USERPROFILE 'AppData\Local\Android\Sdk\platform-tools\adb.exe'
    if (-not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
        $AdbPath = (Get-Command adb.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    }
}
if (-not $AdbPath -or -not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
    throw 'ADB introuvable. Indiquer -AdbPath avec le chemin vers adb.exe du SDK Android.'
}
$AdbPath = (Get-Item -LiteralPath $AdbPath).FullName
if ([IO.Path]::GetFileName($AdbPath) -ne 'adb.exe') { throw 'Fichier attendu : adb.exe' }
function Read-CompanionAdb([string]$Command) {
    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo.FileName = $AdbPath
    $proc.StartInfo.Arguments = $Command
    $proc.StartInfo.UseShellExecute = $false
    $proc.StartInfo.CreateNoWindow = $true
    $proc.StartInfo.RedirectStandardOutput = $true
    $proc.StartInfo.RedirectStandardError = $true
    try {
        $null = $proc.Start()
        $outTask = $proc.StandardOutput.ReadToEndAsync()
        $errTask = $proc.StandardError.ReadToEndAsync()
        if (-not $proc.WaitForExit(12000)) { try { $proc.Kill() } catch {}; return '' }
        if ($proc.ExitCode -ne 0) { return '' }
        return $outTask.GetAwaiter().GetResult().Trim()
    } finally { $proc.Dispose() }
}
function Get-CompanionResult([string]$Value, [string]$Pattern) {
    if ($Value -match $Pattern) {return $Matches[1]}
    return 'indetermine'
}
# Pin one USB transport. Its identifier stays in memory and is never printed.
$target = Read-CompanionAdb '-d get-serialno'
if (-not $target -or $target -notmatch '^[A-Za-z0-9._-]{2,100}$' -or $target -eq 'unknown') {
    Write-Output 'Aucun appareil USB unique et autorise. Verifier le cable de donnees et la connexion ADB. Aucune conclusion sur le mode kiosque.'
    return
}
function Read-CompanionDevice([string]$Query) {
    return Read-CompanionAdb ("-s " + $target + " shell " + $Query)
}
function Get-CompanionFeature([string]$Name) {
    if ($featureList -notmatch '(?m)^feature:') {return 'indetermine'}
    if ($featureList -match ('(?m)^feature:' + [regex]::Escape($Name) + '(?:=|\s|$)')) {return 'declare'}
    return 'non declare'
}
$featureList = Read-CompanionDevice 'pm list features'
$owners = Read-CompanionDevice 'dpm list-owners'
$policy = 'indetermine - commande indisponible ou reponse inconnue'
if ($owners -match '(?i)\b(no owners?|0 owners?)\b') {$policy='aucun signale'}
elseif ($owners -match '(?i)\bDeviceOwner\b|\bDevice Owner\b') {$policy='administrateur global deja present'}
elseif ($owners -match '(?i)\bProfileOwner\b|\bProfile Owner\b|\b[1-9]\d* owners?\b') {$policy='gestion existante a examiner'}
$resolvedHome = Read-CompanionDevice 'cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME'
$argosy = Read-CompanionDevice 'cmd package resolve-activity --brief -a android.intent.action.VIEW -d argosy://launch?romm_id=1 -p com.nendo.argosy'
$mem = Read-CompanionDevice 'cat /proc/meminfo'
$ram = 'indetermine'
if ($mem -match '(?m)^MemTotal:\s+([0-9]+)\s+kB') {$ram = [Math]::Round(([double]$Matches[1] / 1048576), 2)}
$launch = 'non confirme'
if ($argosy -match '(?m)^com\.nendo\.argosy/') {$launch='gestionnaire declare - lancement non teste'}
[PSCustomObject][ordered]@{
    Modele = Get-CompanionResult (Read-CompanionDevice 'getprop ro.product.model') '^([\w .()/-]{1,70})$'
    Android = Get-CompanionResult (Read-CompanionDevice 'getprop ro.build.version.release') '^([0-9.]{1,12})$'
    API = Get-CompanionResult (Read-CompanionDevice 'getprop ro.build.version.sdk') '^(\d{1,3})$'
    Correctif = Get-CompanionResult (Read-CompanionDevice 'getprop ro.build.version.security_patch') '^(\d{4}-\d{2}-\d{2})$'
    RAM_visible_Gio = $ram
    Accueil_resolu = Get-CompanionResult $resolvedHome '(?m)^([a-zA-Z0-9_.]+)/'
    Device_admin = Get-CompanionFeature 'android.software.device_admin'
    Managed_users = Get-CompanionFeature 'android.software.managed_users'
    Gestion = $policy
    Argosy_URI = $launch
} | Format-List
$known = [ordered]@{Kiosk='io.github.tmoreleng.kiosk';Argosy='com.nendo.argosy';Companion='io.github.tmoreleng.rp6companion';Dolphin='org.dolphinemu.dolphinemu';PPSSPP='org.ppsspp.ppsspp';PPSSPPGold='org.ppsspp.ppssppgold';Azahar='org.azahar_emu.azahar';Cemu='info.cemu.cemu';Eden='dev.eden.eden_emulator';AetherSX2='xyz.aethersx2.android';aPS3e='aenu.aps3e';Vita3K='org.vita3k.emulator'}
foreach ($app in $known.GetEnumerator()) {
    $raw = Read-CompanionDevice ('dumpsys package ' + $app.Value)
    $version = Get-CompanionResult $raw '(?m)^\s*versionName=([^\r\n]{1,90})'
    if ($version -ne 'indetermine') { Write-Output ("{0}  {1}" -f $app.Key,$version) }
}
Write-Output 'Seuls les paquets reconnus avec version lisible sont listes. Certaines variantes partagent un identifiant.'
Write-Output 'Ce releve ne prouve ni le mode Device Owner ni le verrouillage ni la jouabilite.'
