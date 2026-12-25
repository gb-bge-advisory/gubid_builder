param([string]$ToolchainBin)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$arguments = @((Join-Path $root "scripts\windows_step_validation.py"), "--step-script", $PSCommandPath)
if ($ToolchainBin) {
    $arguments += @("--toolchain-bin", $ToolchainBin)
}
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 @arguments
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python @arguments
} else {
    throw "Python 3 is required on PATH."
}
exit $LASTEXITCODE
