# Try every widget on a real screen (applications/showcase.gub). Same options as the widgets trial.
param(
    [string]$ToolchainBin,
    [switch]$DownloadSdl,
    [switch]$Check
)
& (Join-Path $PSScriptRoot "../20261231-try-widgets/validate.ps1") -App showcase @PSBoundParameters
exit $LASTEXITCODE
