# Function values (language version 27) and the Python freeze: gubid import, export, graph-apply
# replace_body, gubid test and the behaviour cases, run by the full suite on the committed snapshot
# (which includes the authoring guide the tests read and keeps the program JSON as LF).
param([string]$ToolchainBin)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$arguments = @((Join-Path $root "scripts\windows_step_validation.py"), "--step-script", $PSCommandPath,
               "--autopilot-message")
if ($ToolchainBin) {
    $arguments += @("--toolchain-bin", $ToolchainBin)
}
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 @arguments
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python @arguments
} else {
    $errorText = "Python 3 is required on PATH."
    try {
        $inbox = Join-Path $root "autopilot_piloting"
        $staging = Join-Path $inbox ".pending-validation"
        New-Item -ItemType Directory -Force -Path $staging | Out-Null
        $name = "windows-validation-$([guid]::NewGuid().ToString('N')).txt"
        $temporary = Join-Path $staging $name
        $destination = Join-Path $inbox $name
        [System.IO.File]::WriteAllText($temporary, "Windows validation result`nLauncher: $PSCommandPath`nSnapshot: not prepared`nExit code: 2`nLauncher error: $errorText`n")
        [System.IO.File]::Move($temporary, $destination)
        Write-Host "Autopilot message: $destination"
    } catch {
        Write-Host "Cannot write autopilot message: $_"
    }
    Write-Host $errorText
    exit 2
}
exit $LASTEXITCODE
