# Try 3D drawing on a real graphics card (applications/viewer3d.gub). Same options as the widgets trial.
param(
    [string]$ToolchainBin,
    [switch]$DownloadSdl,
    [switch]$Check
)
& (Join-Path $PSScriptRoot "../20261231-try-widgets/validate.ps1") -App viewer3d @PSBoundParameters
exit $LASTEXITCODE
