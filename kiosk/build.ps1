#Requires -Version 5.1
[CmdletBinding()]
param([switch]$InitKey, [string]$KeyDirectory = $env:KIOSK_KEY_DIR)
$ErrorActionPreference = 'Stop'

function Invoke-KioskTool([string]$Program) {
    & $Program @args
    if ($LASTEXITCODE -ne 0) { throw "$Program failed ($LASTEXITCODE)." }
}

$sdk = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, "$env:LOCALAPPDATA\Android\Sdk", "$HOME\AppData\Local\Android\Sdk") |
    Where-Object { $_ -and (Test-Path -LiteralPath "$_\platforms") } | Select-Object -First 1
if (-not $sdk) { throw 'Set ANDROID_HOME to an installed Android SDK.' }
$platform = Get-ChildItem -LiteralPath "$sdk\platforms" -Directory |
    Where-Object { $_.Name -match '^android-(\d+)(\.\d+)?$' -and [int]$Matches[1] -ge 35 -and
        (Test-Path -LiteralPath "$($_.FullName)\android.jar") } |
    Sort-Object { [version](($_.Name -replace '^android-', '') + '.0') } -Descending | Select-Object -First 1
$tools = Get-ChildItem -LiteralPath "$sdk\build-tools" -Directory |
    Where-Object { $_.Name -match '^\d+\.\d+\.\d+$' -and [version]$_.Name -ge [version]'35.0.0' } |
    Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
if (-not $platform -or -not $tools) { throw 'Install SDK platform 35+ and build-tools 35.0.0+.' }
$lib = Join-Path $platform.FullName 'android.jar'
$bt = $tools.FullName
$jdk = @($env:JAVA_HOME, "$env:ProgramFiles\Android\Android Studio\jbr") |
    Where-Object { $_ -and (Test-Path -LiteralPath "$_\bin\javac.exe") } | Select-Object -First 1
$bin = if ($jdk) { "$jdk\bin" } else { Split-Path (Get-Command javac.exe -CommandType Application).Source }
Write-Host "Building with $($platform.Name) and build-tools $($tools.Name)"

if (-not $KeyDirectory) { $KeyDirectory = Join-Path $HOME '.companion-kiosk-signing' }
$dir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($KeyDirectory)
$repo = (Split-Path $PSScriptRoot) + '\'
if (($dir + '\').StartsWith($repo, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Keep the signing directory outside the clone.'
}
$ks = Join-Path $dir 'kiosk.p12'
$pw = Join-Path $dir 'password.txt'
if ($InitKey) {
    if (Test-Path -LiteralPath $dir) { throw 'Signing directory exists. Omit -InitKey to reuse it.' }
    $null = New-Item -ItemType Directory -Path $dir
    $acl = Get-Acl -LiteralPath $dir
    $acl.SetAccessRuleProtection($true, $false)
    $id = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
        $id, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'))
    Set-Acl -LiteralPath $dir -AclObject $acl
    $bytes = [byte[]]::new(32)
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    [IO.File]::WriteAllText($pw, [Convert]::ToBase64String($bytes), [Text.Encoding]::ASCII)
    Invoke-KioskTool "$bin\keytool.exe" -genkeypair -storetype PKCS12 -keystore $ks '-storepass:file' $pw -alias kiosk -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=Companion Kiosk Prototype' -noprompt
}
if (-not (Test-Path -LiteralPath $ks -PathType Leaf) -or -not (Test-Path -LiteralPath $pw -PathType Leaf)) {
    throw 'Restore kiosk.p12 and password.txt. For the very first build use -InitKey.'
}

$tempRoot = [IO.Path]::GetTempPath()
$tmp = Join-Path $tempRoot ('kiosk-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $tmp
try {
    $null = New-Item -ItemType Directory -Path "$tmp\classes","$tmp\dex"
    $sources = @(Get-ChildItem -LiteralPath "$PSScriptRoot\src" -Recurse -File -Filter '*.java' |
        Select-Object -ExpandProperty FullName)
    if (-not ($sources -like '*\HomeActivity.java')) { throw 'HomeActivity.java missing.' }
    Invoke-KioskTool "$bt\aapt2.exe" compile --dir "$PSScriptRoot\res" -o "$tmp\res.zip"
    Invoke-KioskTool "$bt\aapt2.exe" link -I $lib --manifest "$PSScriptRoot\AndroidManifest.xml" -o "$tmp\base.apk" "$tmp\res.zip"
    Invoke-KioskTool "$bin\javac.exe" -encoding UTF-8 -source 8 -target 8 '-Xlint:-options' -bootclasspath "$bt\core-lambda-stubs.jar;$lib" -d "$tmp\classes" @sources
    Invoke-KioskTool "$bin\jar.exe" cfM "$tmp\classes.jar" -C "$tmp\classes" .
    Invoke-KioskTool "$bin\java.exe" -cp "$bt\lib\d8.jar" com.android.tools.r8.D8 --min-api 26 --lib $lib --output "$tmp\dex" "$tmp\classes.jar"
    Invoke-KioskTool "$bin\jar.exe" uf0M "$tmp\base.apk" -C "$tmp\dex" classes.dex
    Invoke-KioskTool "$bt\zipalign.exe" -f 4 "$tmp\base.apk" "$tmp\aligned.apk"
    $apk = "$tmp\Companion-Kiosk.apk"
    Invoke-KioskTool "$bin\java.exe" -jar "$bt\lib\apksigner.jar" sign --ks $ks --ks-key-alias kiosk --ks-pass "file:$pw" --v4-signing-enabled false --out $apk "$tmp\aligned.apk"
    Invoke-KioskTool "$bin\java.exe" -jar "$bt\lib\apksigner.jar" verify --verbose --print-certs $apk
    Invoke-KioskTool "$bt\zipalign.exe" -c 4 $apk
    Invoke-KioskTool "$bt\aapt2.exe" dump badging $apk
    $null = [IO.Directory]::CreateDirectory("$PSScriptRoot\out")
    Copy-Item -LiteralPath $apk -Destination "$PSScriptRoot\out\Companion-Kiosk.apk" -Force
    Get-FileHash -LiteralPath "$PSScriptRoot\out\Companion-Kiosk.apk" -Algorithm SHA256 | Format-List
} finally {
    $resolved = (Resolve-Path -LiteralPath $tmp).Path
    if ($resolved -eq $tmp -and (Split-Path $resolved) -eq $tempRoot.TrimEnd('\')) {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
