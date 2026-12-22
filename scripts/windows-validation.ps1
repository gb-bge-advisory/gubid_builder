param(
    [string]$Output = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$tempNames = @("TEMP", "TMP", "TMPDIR")
$previousTemp = @{}
foreach ($name in $tempNames) {
    $previousTemp[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
}
Push-Location $root
try {
    $launcherTemp = Join-Path $root "build\windows-validation\launcher-temp"
    New-Item -ItemType Directory -Force -Path $launcherTemp | Out-Null
    foreach ($name in $tempNames) {
        [Environment]::SetEnvironmentVariable($name, $launcherTemp, "Process")
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $runner = "py"
        $arguments = @("-3", "scripts/windows_validation.py")
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        $runner = "python"
        $arguments = @("scripts/windows_validation.py")
    } else {
        throw "Python 3 is required on PATH."
    }
    if ($Output) {
        $arguments += @("--output", $Output)
    }
    & $runner @arguments
    exit $LASTEXITCODE
} finally {
    foreach ($name in $tempNames) {
        [Environment]::SetEnvironmentVariable($name, $previousTemp[$name], "Process")
    }
    Pop-Location
}
