# Try the window library on a real screen: build gubid, the window and text libraries and
# applications/expenses.json from this working tree, start the window and record what you saw.
# -Check builds, starts the window, closes it after it appeared and asks nothing (used by CI).
param(
    [string]$ToolchainBin,
    [switch]$Check
)

$onWindows = $env:OS -eq "Windows_NT"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$id = [guid]::NewGuid().ToString("N").Substring(0, 8)
$work = Join-Path $root "build/try-window/$id"
$extension = ""
if ($onWindows) { $extension = ".exe" }
$report = New-Object System.Collections.Generic.List[string]

function Note([string]$line) {
    Write-Host $line
    $report.Add($line)
}

function Run([string]$label, [string]$program, [string[]]$arguments) {
    Note "== $label"
    $output = & $program @arguments 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) {
        foreach ($line in $output) { Note $line }
        throw "$label failed with exit code $LASTEXITCODE"
    }
}

$failure = $null
$startLocation = Get-Location
$oldPath = $env:PATH
try {
    Note "Window trial $id"
    if ($onWindows) {
        if (-not $ToolchainBin) { $ToolchainBin = $env:GUBID_TOOLCHAIN_BIN }
        if (-not $ToolchainBin) { $ToolchainBin = "C:\msys64\ucrt64\bin" }
    }
    if ($ToolchainBin) {
        if (-not (Test-Path $ToolchainBin)) { throw "Toolchain folder not found: $ToolchainBin (use -ToolchainBin)" }
        $env:PATH = $ToolchainBin + [IO.Path]::PathSeparator + $env:PATH
    }
    if ($onWindows -and -not (Test-Path (Join-Path $ToolchainBin "tk86.dll"))) {
        throw "Tcl/Tk is missing. In the MSYS2 UCRT64 terminal run: pacman -S mingw-w64-ucrt-x86_64-tk"
    }
    Note "Commit: $(git -C $root rev-parse --short HEAD 2>$null)"

    New-Item -ItemType Directory -Force -Path $work | Out-Null
    $gubid = Join-Path $work "gubid$extension"
    Set-Location $root
    Run "Build gubid" "gcc" @("-std=c99", "-O2", "-o", $gubid, "@bootstrap/sources.txt", "-lm")

    Set-Location $work
    foreach ($library in "window", "text") {
        Run "Library $library (store)" $gubid @("store-init", "$library-source")
        Run "Library $library (source)" $gubid @("graph-apply", "$library-source", (Join-Path $root "libraries/$library.json"), "--brief")
        Run "Library $library (build)" $gubid @("library-build", "$library-source", "--name", $library)
    }
    Run "Program (store)" $gubid @("store-init", "expenses-source")
    Run "Program (source)" $gubid @("graph-apply", "expenses-source", (Join-Path $root "applications/expenses.json"), "--brief")
    Run "Program (build)" $gubid @("build", "expenses-source", "--name", "expenses",
        "--library", "build/compiled-data/window.library.json",
        "--library", "build/compiled-data/text.library.json")

    $program = Get-ChildItem (Join-Path $work "build/test-versions") |
        Where-Object { $_.BaseName.EndsWith("expenses") -and $_.Extension -eq $extension } |
        Select-Object -First 1
    if (-not $program) { throw "The built program was not found" }
    Note "Program: $($program.FullName)"

    $errors = Join-Path $work "program-errors.txt"
    $process = Start-Process -FilePath $program.FullName -WorkingDirectory $work -PassThru -NoNewWindow `
        -RedirectStandardError $errors
    $null = $process.Handle  # keeps the exit code readable after the program ends
    if ($Check) {
        $seen = $false
        for ($i = 0; $i -lt 60 -and -not $process.HasExited; $i++) {
            Start-Sleep -Milliseconds 500
            $process.Refresh()
            if (-not $onWindows) { $seen = $i -ge 4 } else { $seen = $process.MainWindowTitle -eq "expenses" }
            if ($seen) { break }
        }
        if ($process.HasExited) {
            Note "$(Get-Content $errors -Raw)"
            throw "The program ended by itself with exit code $($process.ExitCode)"
        }
        $title = $process.MainWindowTitle
        $process.Kill()
        if (-not $seen) { throw "No window titled 'expenses' appeared (title seen: '$title')" }
        Note "The window appeared."
    } else {
        Write-Host ""
        Write-Host "The window 'expenses' should be open. Try this, then close the window:"
        Write-Host "  1. type an item and an amount such as 2.5, press Add (and try Enter)"
        Write-Host "  2. add a second line: the total should be updated"
        Write-Host "  3. type a word as the amount: a message should refuse it"
        $process.WaitForExit()
        Note "Program exit code: $($process.ExitCode)"
        $text = Get-Content $errors -Raw
        if ($text) { Note "Program errors: $text" }
        foreach ($question in "Did the window open (y/n)", "Did Add and the total work (y/n)",
                              "Was a wrong amount refused with a message (y/n)",
                              "Anything that looked wrong or ugly (empty if nothing)") {
            $report.Add("$question : $(Read-Host $question)")
        }
    }
} catch {
    $failure = "$_"
    Note "FAILED: $failure"
} finally {
    Set-Location $startLocation
    $env:PATH = $oldPath
}

if (-not $Check) {
    $inbox = Join-Path $root "autopilot_piloting"
    New-Item -ItemType Directory -Force -Path $inbox | Out-Null
    $message = Join-Path $inbox "window-trial-$id.txt"
    [IO.File]::WriteAllText($message, ($report -join "`n") + "`n")
    Write-Host "Result written to $message"
}
if ($failure) { exit 1 }
Write-Host "Done."
exit 0
