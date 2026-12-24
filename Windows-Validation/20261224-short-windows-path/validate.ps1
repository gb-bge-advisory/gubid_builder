$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 (Join-Path $root "scripts\windows_step_validation.py") --step-script $PSCommandPath
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python (Join-Path $root "scripts\windows_step_validation.py") --step-script $PSCommandPath
} else {
    throw "Python 3 is required on PATH."
}
exit $LASTEXITCODE
