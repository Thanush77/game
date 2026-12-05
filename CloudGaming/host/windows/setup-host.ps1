# SPDX-License-Identifier: GPL-3.0-or-later
<#
.SYNOPSIS
  Turns a Windows 10/11 machine with an NVIDIA or AMD GPU into a HALLOW GPU host.

.DESCRIPTION
  Run once, in an elevated PowerShell, from a copy of the repository's CloudGaming folder:

    powershell -ExecutionPolicy Bypass -File .\host\windows\setup-host.ps1 `
        -BotToken $env:HALLOW_BOT_TOKEN -ApiId $env:HALLOW_TG_API_ID -ApiHash $env:HALLOW_TG_API_HASH

  It installs Sunshine (GPU-encoded streaming), Python, 7-Zip and the game runtimes;
  creates the non-administrator "player" account that games run in, signed in
  automatically so Sunshine has a desktop to capture; installs the HALLOW cloud
  service as a startup task running as SYSTEM, with its secrets readable only by
  SYSTEM and Administrators (never by the player account); and prints the ports to
  open and the certificate fingerprint HALLOW pins.
#>
param(
    [Parameter(Mandatory)] [string] $BotToken,
    [Parameter(Mandatory)] [int] $ApiId,
    [Parameter(Mandatory)] [string] $ApiHash,
    [string] $PublicAddress = "",
    [string] $CacheRoot = "",
    [string] $InstallDir = "C:\HallowCloud",
    [string] $PlayerName = "player",
    [string] $SunshineCertificate = "",
    [int] $ApiPort = 8443
)

$ErrorActionPreference = "Stop"
$Source = Resolve-Path (Join-Path $PSScriptRoot "..\..\server")

function Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function New-Secret([int] $bytes = 24) {
    $buffer = New-Object byte[] $bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
    return [Convert]::ToBase64String($buffer).TrimEnd("=").Replace("+", "A").Replace("/", "B")
}

function Confirm-HallowFreshHost([string] $InstallDir, [string] $PlayerName) {
    # Fresh-host bootstrap only: never turn setup into password recovery/upgrade.
    if (Test-Path -LiteralPath $InstallDir) {
        throw "Preserve the existing installation at '$InstallDir'. Use an unused InstallDir for a fresh host."
    }
    if (Get-LocalUser -Name $PlayerName -ErrorAction SilentlyContinue) {
        throw "Preserve the existing '$PlayerName' account. Select a new PlayerName for this fresh host."
    }
    if (Get-ScheduledTask -TaskName "HALLOW Cloud" -ErrorAction SilentlyContinue) {
        throw "Preserve the existing HALLOW Cloud task. Review that installation instead of bootstrapping over it."
    }
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "This bootstrap needs winget on the Windows host. No machine changes have been made."
    }
}

function New-HallowAPICertificate([string] $Python, [string] $ServerDirectory, [string] $Config, [string] $Name) {
    # hallow_cloud is copied source, not an installed Python distribution.
    Push-Location -LiteralPath $ServerDirectory
    try {
        $fingerprint = & $Python -m hallow_cloud --config $Config gencert --name $Name
        if ($LASTEXITCODE -ne 0) { throw "certificate generation failed" }
        return $fingerprint
    } finally {
        Pop-Location
    }
}

function Get-HallowCertificateSHA256([string] $CertificateFile) {
    $file = Get-Item -LiteralPath $CertificateFile
    if ($file.PSIsContainer -or $file.Length -gt 65536) { throw "Sunshine certificate file is invalid" }
    $pem = [IO.File]::ReadAllText($file.FullName)
    $certificates = [regex]::Matches($pem, "(?s)-----BEGIN CERTIFICATE-----\s*([A-Za-z0-9+/=\s]+?)\s*-----END CERTIFICATE-----")
    if ($certificates.Count -ne 1) { throw "Expected one Sunshine certificate" }
    try {
        $der = [Convert]::FromBase64String($certificates[0].Groups[1].Value)
        $certificate = [Security.Cryptography.X509Certificates.X509Certificate2]::new([byte[]] $der)
    } catch { throw "Sunshine certificate is invalid" }
    $hash = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($hash.ComputeHash($certificate.RawData))).Replace("-", "").ToLowerInvariant() }
    finally { $hash.Dispose(); $certificate.Dispose() }
}

function Write-HallowUTF8([string] $Path, [string] $Content) {
    # Windows PowerShell 5.1's Set-Content -Encoding UTF8 adds a BOM, which
    # tomllib rejects. Use the same explicit no-BOM encoding on both hosts.
    [IO.File]::WriteAllText($Path, $Content, [Text.UTF8Encoding]::new($false))
}

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script in an elevated PowerShell (Run as administrator)."
}

# This is a fresh-host bootstrap, not an upgrade/password-recovery command.
# Check before installing software or changing users, credentials or tasks.
Confirm-HallowFreshHost -InstallDir $InstallDir -PlayerName $PlayerName

Step "GPU"
$gpus = Get-CimInstance Win32_VideoController | Where-Object { $_.Name -match "NVIDIA|AMD|Radeon" }
if (-not $gpus) { throw "No NVIDIA or AMD GPU found. Sunshine needs one for hardware video encoding." }
$gpus | ForEach-Object { Write-Host "  $($_.Name), driver $($_.DriverVersion)" }

Step "Software (winget)"
$packages = @("LizardByte.Sunshine", "Python.Python.3.12", "7zip.7zip", "Microsoft.VCRedist.2015+.x64",
              "Microsoft.DirectX")
foreach ($id in $packages) {
    winget install --id $id --exact --silent --accept-package-agreements --accept-source-agreements | Out-Host
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne -1978335189) {   # -1978335189: already installed
        if ($id -in @("LizardByte.Sunshine", "Python.Python.3.12")) { throw "winget could not install $id" }
        Write-Warning "winget could not install $id (exit $LASTEXITCODE); install it manually if the game needs it."
    }
}
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")

Step "Player account '$PlayerName'"
$playerPassword = New-Secret
$secure = ConvertTo-SecureString $playerPassword -AsPlainText -Force
New-LocalUser -Name $PlayerName -Password $secure -PasswordNeverExpires -AccountNeverExpires `
    -Description "HALLOW games run here" | Out-Null
Add-LocalGroupMember -Group "Users" -Member $PlayerName
# Sysinternals Autologon keeps the password as an LSA secret instead of plain text in the registry.
$autologon = Join-Path $env:TEMP "Autologon64.exe"
Invoke-WebRequest "https://live.sysinternals.com/Autologon64.exe" -OutFile $autologon
& $autologon $PlayerName $env:COMPUTERNAME $playerPassword /accepteula | Out-Host
$playerHome = "C:\Users\$PlayerName"

Step "Sunshine credentials"
$sunshineExe = "C:\Program Files\Sunshine\sunshine.exe"
if (-not (Test-Path $sunshineExe)) { throw "Sunshine is not at $sunshineExe" }
$sunshinePassword = New-Secret
& $sunshineExe --creds hallow $sunshinePassword | Out-Host
Restart-Service -Name SunshineService -ErrorAction SilentlyContinue
if (-not $SunshineCertificate) {
    $SunshineCertificate = Join-Path (Split-Path -Parent $sunshineExe) "config\credentials\cacert.pem"
}
$certificateDeadline = [DateTime]::UtcNow.AddSeconds(15)
while (-not (Test-Path -LiteralPath $SunshineCertificate -PathType Leaf)) {
    if ([DateTime]::UtcNow -ge $certificateDeadline) {
        throw "Sunshine's certificate is unavailable. Supply its actual path with -SunshineCertificate."
    }
    Start-Sleep -Milliseconds 250
}
$sunshinePin = Get-HallowCertificateSHA256 -CertificateFile $SunshineCertificate

Step "Cache and service folders"
if (-not $CacheRoot) { if (Test-Path "D:\") { $CacheRoot = "D:\HallowCache" } else { $CacheRoot = "C:\HallowCache" } }
New-Item -ItemType Directory -Force -Path $CacheRoot, $InstallDir, "$InstallDir\data", "$InstallDir\server" | Out-Null
Copy-Item -Recurse -Force (Join-Path $Source "*") "$InstallDir\server" -Exclude ".venv", "data", "__pycache__"
# Service folder: SYSTEM and Administrators only (bot token, keys, Telegram session).
icacls $InstallDir /inheritance:r /grant:r "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" | Out-Null
# Game copies: the service writes them, the player account runs them.
icacls $CacheRoot /inheritance:r /grant:r "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" "${PlayerName}:(OI)(CI)M" | Out-Null

Step "Python environment"
if (Get-Command py -ErrorAction SilentlyContinue) { & py -3.12 -m venv "$InstallDir\server\.venv" }
else { & python -m venv "$InstallDir\server\.venv" }
if ($LASTEXITCODE -ne 0) { throw "could not create the Python environment" }
$venvPython = "$InstallDir\server\.venv\Scripts\python.exe"
& $venvPython -m pip install --disable-pip-version-check -q -r "$InstallDir\server\requirements.txt"
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
# Native AES makes Telegram downloads several times faster; optional, so a missing wheel is not fatal.
& $venvPython -m pip install --disable-pip-version-check -q --only-binary=:all: cryptg
if ($LASTEXITCODE -ne 0) { Write-Warning "cryptg is unavailable for this Python; Telegram downloads will be slower." }

Step "Configuration"
if (-not $PublicAddress) { $PublicAddress = (Invoke-RestMethod "https://api.ipify.org").Trim() }
$config = "$InstallDir\hallow-cloud.toml"
$configContent = @"
[service]
data_dir = "data"

[api]
bind = "0.0.0.0"
port = $ApiPort
public_url = "https://${PublicAddress}:$ApiPort"
tls_cert = "data/api-cert.pem"
tls_key = "data/api-key.pem"

[telegram]
api_id = $ApiId
api_hash = "$ApiHash"
bot_token = "$BotToken"
session = "data/bot.session"

[[hosts]]
id = "gpu-1"
address = "$PublicAddress"
cache_root = "$($CacheRoot.Replace('\', '/'))"
player_home = "$($playerHome.Replace('\', '/'))"
sunshine_url = "https://127.0.0.1:47990"
sunshine_user = "hallow"
sunshine_password = "$sunshinePassword"
sunshine_cert_sha256 = "$sunshinePin"
"@
Write-HallowUTF8 -Path $config -Content $configContent
$fingerprint = New-HallowAPICertificate -Python $venvPython -ServerDirectory "$InstallDir\server" `
    -Config $config -Name $PublicAddress

Step "Startup task"
$action = New-ScheduledTaskAction -Execute $venvPython -WorkingDirectory "$InstallDir\server" `
    -Argument "-m hallow_cloud --config `"$config`" serve"
$trigger = New-ScheduledTaskTrigger -AtStartup
$settings = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -StartWhenAvailable
Register-ScheduledTask -TaskName "HALLOW Cloud" -Action $action -Trigger $trigger -Settings $settings `
    -User "SYSTEM" -RunLevel Highest -Force | Out-Null
Start-ScheduledTask -TaskName "HALLOW Cloud"

Step "Firewall"
New-NetFirewallRule -DisplayName "HALLOW Cloud API" -Direction Inbound -Protocol TCP -LocalPort $ApiPort `
    -Action Allow -ErrorAction SilentlyContinue | Out-Null

Step "Display"
$monitors = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBasicDisplayParams -ErrorAction SilentlyContinue)
if ($monitors.Count -eq 0) {
    Write-Warning ("No monitor is attached. Cloud GPUs need a virtual display for Sunshine to capture, for example " +
                   "https://github.com/VirtualDrivers/Virtual-Display-Driver, set to 1920x1080 at 60 and 120 Hz.")
}

Write-Host @"

HALLOW GPU host is set up. Restart once so '$PlayerName' signs in automatically.

  API              https://${PublicAddress}:$ApiPort
  Certificate      sha256 $fingerprint  (HALLOW receives this from the bot)
  Game cache       $CacheRoot
  Open inbound     TCP $ApiPort, 47984, 47989, 48010   UDP 47998-48000, 48002, 48010
                   (cloud firewall / security group; Windows rules are already added)

Check it:  curl.exe -k https://127.0.0.1:$ApiPort/v1/health
"@ -ForegroundColor Green
