# SPDX-License-Identifier: GPL-3.0-or-later
<# Cross-platform bootstrap helper controls; never execute the Windows installer. #>
param(
    [Parameter(Mandatory)] [string] $Python,
    [Parameter(Mandatory)] [string] $Output
)
$ErrorActionPreference = "Stop"
$tokens = $null; $parseErrors = $null
$source = Join-Path $PSScriptRoot "setup-host.ps1"
$ast = [System.Management.Automation.Language.Parser]::ParseFile($source, [ref] $tokens, [ref] $parseErrors)
if ($parseErrors.Count) { throw "Bootstrap PowerShell parser rejected the source" }
$controls = [System.Collections.Generic.List[string]]::new()
function Check([bool] $Condition, [string] $Name) {
    if (-not $Condition) { throw "Control failed: $Name" }
    $controls.Add($Name)
}
Check $true "complete bootstrap source parses"
foreach ($name in @("Confirm-HallowFreshHost", "New-HallowAPICertificate", "Get-HallowCertificateSHA256", "Write-HallowUTF8")) {
    $nodes = @($ast.FindAll({ param($node)
        $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq $name
    }, $true))
    if ($nodes.Count -ne 1) { throw "Expected one helper named $name" }
    . ([scriptblock]::Create($nodes[0].Extent.Text))
}

# Only OS inventory cmdlets are doubles. No user/task/package mutation commands
# are defined or invoked, and the complete setup script is never dot-sourced.
$script:ExistingUser = $false; $script:ExistingTask = $false; $script:HasWinget = $true
function Get-LocalUser { [CmdletBinding()] param([string] $Name)
    if ($script:ExistingUser) { [pscustomobject] @{ Name = $Name } }
}
function Get-ScheduledTask { [CmdletBinding()] param([string] $TaskName)
    if ($script:ExistingTask) { [pscustomobject] @{ TaskName = $TaskName } }
}
function Get-Command { [CmdletBinding()] param([string] $Name)
    if ($Name -ne "winget") { throw "Unexpected inventory request" }
    if ($script:HasWinget) { [pscustomobject] @{ Name = "winget" } }
}
function Rejected([scriptblock] $Action, [string] $Pattern, [string] $Name) {
    $rejected = $false
    try { & $Action } catch { $rejected = $_.Exception.Message -match $Pattern }
    Check $rejected $Name
}

$root = Join-Path ([IO.Path]::GetTempPath()) ("hallow-bootstrap-" + [guid]::NewGuid().ToString("N"))
$oldDirectory = (Get-Location).ProviderPath
$oldPythonPath = $env:PYTHONPATH
try {
    New-Item -ItemType Directory -Path $root | Out-Null
    $existing = Join-Path $root "existing"
    New-Item -ItemType Directory -Path $existing | Out-Null
    $sentinel = Join-Path $existing "keep.txt"
    [IO.File]::WriteAllText($sentinel, "keep existing account/game state")
    Rejected { Confirm-HallowFreshHost $existing "player" } "existing installation" "existing installation refused"
    Check ([IO.File]::ReadAllText($sentinel) -eq "keep existing account/game state") "existing files preserved"
    $fresh = Join-Path $root "fresh"
    $script:ExistingUser = $true
    Rejected { Confirm-HallowFreshHost $fresh "player" } "existing.*account" "existing player account refused"
    $script:ExistingUser = $false; $script:ExistingTask = $true
    Rejected { Confirm-HallowFreshHost $fresh "player" } "existing HALLOW Cloud task" "existing startup task refused"
    $script:ExistingTask = $false; $script:HasWinget = $false
    Rejected { Confirm-HallowFreshHost $fresh "player" } "needs winget" "missing package manager refused before mutation"
    $script:HasWinget = $true
    Confirm-HallowFreshHost $fresh "player"
    Check (-not (Test-Path -LiteralPath $fresh)) "fresh host inventory has no install side effect"

    # Actual relocated service source and actual certificate CLI. Removing
    # PYTHONPATH makes this depend on the corrected working directory.
    $serviceSource = Join-Path $PSScriptRoot "..\..\server\hallow_cloud"
    $server = Join-Path $root "install/server"
    New-Item -ItemType Directory -Path $server | Out-Null
    Copy-Item -LiteralPath $serviceSource -Destination $server -Recurse
    $config = Join-Path $root "install/hallow-cloud.toml"
    Write-HallowUTF8 -Path $config -Content "[api]`ntls_cert = 'data/api-cert.pem'`ntls_key = 'data/api-key.pem'`n"
    $caller = Join-Path $root "caller"
    New-Item -ItemType Directory -Path $caller | Out-Null
    Set-Location -LiteralPath $caller
    Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
    $fingerprint = New-HallowAPICertificate -Python $Python -ServerDirectory $server -Config $config -Name "127.0.0.1"
    Check ($fingerprint -match "^[0-9a-f]{64}$" -and (Get-Location).ProviderPath -eq $caller) "real relocated certificate CLI succeeds and restores directory"
    $certificate = Join-Path $root "install/data/api-cert.pem"
    $privateKey = Join-Path $root "install/data/api-key.pem"
    $beforeCertificate = (Get-FileHash -LiteralPath $certificate -Algorithm SHA256).Hash
    $beforeKey = (Get-FileHash -LiteralPath $privateKey -Algorithm SHA256).Hash
    Check ((Get-HallowCertificateSHA256 $certificate) -eq $fingerprint) "certificate pin matches actual Python DER fingerprint"
    $badCertificate = Join-Path $root "bad.pem"
    [IO.File]::WriteAllText($badCertificate, "not a certificate")
    Rejected { Get-HallowCertificateSHA256 $badCertificate } "Expected one" "malformed certificate cannot supply a pin"
    [IO.File]::WriteAllText($badCertificate, [IO.File]::ReadAllText($certificate) + [IO.File]::ReadAllText($certificate))
    Rejected { Get-HallowCertificateSHA256 $badCertificate } "Expected one" "ambiguous certificate chain cannot supply a leaf pin"
    [IO.File]::WriteAllText($badCertificate, "-----BEGIN CERTIFICATE-----`nAQID`n-----END CERTIFICATE-----")
    Rejected { Get-HallowCertificateSHA256 $badCertificate } "certificate is invalid" "non-certificate DER cannot supply a pin"
    Rejected { New-HallowAPICertificate -Python $Python -ServerDirectory $server -Config $config -Name "127.0.0.1" 2>$null } `
        "certificate generation failed" "existing TLS identity cannot be overwritten"
    Check ((Get-FileHash -LiteralPath $certificate -Algorithm SHA256).Hash -eq $beforeCertificate -and
           (Get-FileHash -LiteralPath $privateKey -Algorithm SHA256).Hash -eq $beforeKey -and
           (Get-Location).ProviderPath -eq $caller) "failed certificate attempt preserves bytes and directory"
    $empty = Join-Path $root "empty-server"
    New-Item -ItemType Directory -Path $empty | Out-Null
    Rejected { New-HallowAPICertificate -Python $Python -ServerDirectory $empty -Config $config -Name "127.0.0.1" 2>$null } `
        "certificate generation failed" "missing module failure is propagated"
    Check ((Get-Location).ProviderPath -eq $caller) "module failure restores caller directory"
    @{ status = "PASS_LOCAL_BOOTSTRAP_HELPERS"; controlsPassed = $controls.Count; controls = @($controls)
       actualRelocatedCertificateCLI = $true; windowsAccountAPIsExecuted = $false
       hostProvisioned = $false; phoneBudgetQualified = $false; gameplay120FPS = $false
    } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $Output -Encoding utf8
} finally {
    Set-Location -LiteralPath $oldDirectory
    $env:PYTHONPATH = $oldPythonPath
    if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force }
}
