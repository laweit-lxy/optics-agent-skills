<#
.SYNOPSIS
Set up the core two-engine Python 3.12 environments for lens analysis,
independent cross-checking, and discrepancy diagnosis on Windows.
Download the pinned RefractiveIndex.INFO database if it is missing.

.EXAMPLE
.\scripts\setup-core.ps1
.\scripts\setup-core.ps1 -WithMcp
.\scripts\setup-core.ps1 -Python 'C:\Path\To\Python312\python.exe'
#>
[CmdletBinding()]
param(
    [string]$Python = "",
    [switch]$WithMcp
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "git not found on PATH (required to install pinned RayOptics)."
}

$pyExe = $null
$pyArgs = @()
if ($Python) {
    $pyExe = $Python
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3.12 -c "import sys; assert sys.version_info[:2] == (3, 12)" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $pyExe = "py"
        $pyArgs = @("-3.12")
    }
}
if (-not $pyExe) {
    $cand = Get-Command python -ErrorAction SilentlyContinue
    if ($cand) {
        & $cand.Source -c "import sys; assert sys.version_info[:2] == (3, 12)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $pyExe = $cand.Source
        }
    }
}
if (-not $pyExe) {
    throw "Python 3.12 not found. Install Python 3.12 or pass -Python 'C:\path\to\python.exe'."
}

foreach ($skill in @("design-optical-systems", "cross-check-optical-designs")) {
    $venv = Join-Path $Root ".venv-$skill"
    Write-Host "==> Creating $venv"
    & $pyExe @pyArgs -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "Failed creating venv $venv" }
    $venvPy = Join-Path $venv "Scripts\python.exe"
    & $venvPy -m pip install -r (Join-Path $Root "skills\$skill\requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "Failed installing requirements for $skill" }
}

$crossPy = Join-Path $Root ".venv-cross-check-optical-designs\Scripts\python.exe"
& $crossPy -I (Join-Path $Root "skills\cross-check-optical-designs\scripts\setup_rii_database.py")
if ($LASTEXITCODE -ne 0) { throw "Failed preparing the pinned RefractiveIndex.INFO database" }

if ($WithMcp) {
    $venv = Join-Path $Root ".venv-mcp"
    Write-Host "==> Creating $venv"
    & $pyExe @pyArgs -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "Failed creating venv $venv" }
    $venvPy = Join-Path $venv "Scripts\python.exe"
    & $venvPy -m pip install -e "${Root}[mcp]"
    if ($LASTEXITCODE -ne 0) { throw "Failed installing MCP server environment" }
}

Write-Host ""
Write-Host "Core environments ready. Try the Cooke triplet diagnosis:"
Write-Host "  .venv-design-optical-systems\Scripts\python.exe skills\diagnose-optical-discrepancies\scripts\diagnose.py ``"
Write-Host "    --input-zmx `"$Root\tests\data\cooke\cooke-6cd4da4.zmx`" ``"
Write-Host "    --reference-json `"$Root\tests\data\cooke\cooke-native-reference.json`" ``"
Write-Host "    --output-dir `"$Root\out\cooke-diagnosis`""
