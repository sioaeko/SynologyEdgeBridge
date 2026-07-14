param(
    [string]$Version = "1.1.0-105",
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
& $Python (Join-Path $PSScriptRoot "build_spk.py") --root $Root --version $Version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
