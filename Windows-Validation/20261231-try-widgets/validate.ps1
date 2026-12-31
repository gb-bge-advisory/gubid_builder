# Try the widgets library on a real screen: build gubid, the graphics and widgets libraries and
# applications/notes.json from this working tree, start the window and record what you saw.
# SDL3 comes from the toolchain when it has it, else the official package is downloaded into
# build/sdl3 (nothing is installed). -DownloadSdl forces the download.
# -Check builds, saves a picture, starts the window, closes it and asks nothing (used by CI).
param(
    [string]$ToolchainBin,
    [switch]$DownloadSdl,
    [switch]$Check
)

$onWindows = $env:OS -eq "Windows_NT"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$id = [guid]::NewGuid().ToString("N").Substring(0, 8)
$work = Join-Path $root "build/try-widgets/$id"
$extension = ""
if ($onWindows) { $extension = ".exe" }
$report = New-Object System.Collections.Generic.List[string]
$sdlVersion = "3.4.22"
$sdlHash = "ae41d22d9ce52214e9d691415caaa1205d9e3eedd0a903a87b0202dba73975c0"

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

function Get-Sdl {
    $folder = Join-Path $root "build/sdl3"
    $prefix = Join-Path $folder "SDL3-$sdlVersion/x86_64-w64-mingw32"
    if (Test-Path (Join-Path $prefix "bin/SDL3.dll")) { return $prefix }
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    $archive = Join-Path $folder "sdl3.tar.gz"
    Note "Downloading SDL3 $sdlVersion from github.com/libsdl-org/SDL"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = "SilentlyContinue"
    Invoke-WebRequest -UseBasicParsing -OutFile $archive -Uri `
        "https://github.com/libsdl-org/SDL/releases/download/release-$sdlVersion/SDL3-devel-$sdlVersion-mingw.tar.gz"
    if ((Get-FileHash $archive -Algorithm SHA256).Hash -ne $sdlHash) {
        Remove-Item $archive
        throw "The downloaded SDL3 package does not have the expected checksum"
    }
    # Windows' own tar, run in the folder: other tars read "D:" as a remote host.
    Push-Location $folder
    try { Run "Unpack SDL3" "$env:SystemRoot\System32\tar.exe" @("-xzf", "sdl3.tar.gz") } finally { Pop-Location }
    Remove-Item $archive
    return $prefix
}

$failure = $null
$startLocation = Get-Location
$oldPath = $env:PATH
$oldCpath = $env:CPATH
$oldLibraryPath = $env:LIBRARY_PATH
try {
    Note "Widgets trial $id"
    if ($onWindows) {
        if (-not $ToolchainBin) { $ToolchainBin = $env:GUBID_TOOLCHAIN_BIN }
        if (-not $ToolchainBin) { $ToolchainBin = "C:\msys64\ucrt64\bin" }
    }
    if ($ToolchainBin) {
        if (-not (Test-Path $ToolchainBin)) { throw "Toolchain folder not found: $ToolchainBin (use -ToolchainBin)" }
        $env:PATH = $ToolchainBin + [IO.Path]::PathSeparator + $env:PATH
    }
    Note "Commit: $(git -C $root rev-parse --short HEAD 2>$null)"

    $headers = @(Join-Path $root "libraries")
    if ($onWindows) {
        $toolchain = Split-Path $ToolchainBin -Parent
        if ($DownloadSdl -or -not (Test-Path (Join-Path $toolchain "include/SDL3/SDL.h"))) {
            $sdl = Get-Sdl
            $headers += Join-Path $sdl "include"
            $env:LIBRARY_PATH = Join-Path $sdl "lib"
            $env:PATH = (Join-Path $sdl "bin") + [IO.Path]::PathSeparator + $env:PATH
            Note "SDL3: $sdl"
        } else {
            Note "SDL3: from the toolchain"
        }
    }
    if ($env:CPATH) { $headers += $env:CPATH }
    $env:CPATH = $headers -join [IO.Path]::PathSeparator

    New-Item -ItemType Directory -Force -Path $work | Out-Null
    $gubid = Join-Path $work "gubid$extension"
    Set-Location $root
    Run "Build gubid" "gcc" @("-std=c99", "-O2", "-o", $gubid, "@bootstrap/sources.txt", "-lm")

    Set-Location $work
    Run "Library graphics (store)" $gubid @("store-init", "graphics-source")
    Run "Library graphics (source)" $gubid @("graph-apply", "graphics-source", (Join-Path $root "libraries/graphics.json"), "--brief")
    Run "Library graphics (build)" $gubid @("library-build", "graphics-source", "--name", "graphics")
    Run "Library widgets (store)" $gubid @("store-init", "widgets-source")
    Run "Library widgets (source)" $gubid @("graph-apply", "widgets-source", (Join-Path $root "libraries/widgets.json"), "--brief")
    Run "Library widgets (build)" $gubid @("library-build", "widgets-source", "--name", "widgets",
        "--library", "build/compiled-data/graphics.library.json")
    Run "Program (store)" $gubid @("store-init", "notes-source")
    Run "Program (source)" $gubid @("graph-apply", "notes-source", (Join-Path $root "applications/notes.json"), "--brief")
    Run "Program (build)" $gubid @("build", "notes-source", "--name", "notes",
        "--library", "build/compiled-data/widgets.library.json",
        "--library", "build/compiled-data/graphics.library.json")

    $program = Get-ChildItem (Join-Path $work "build/test-versions") |
        Where-Object { $_.BaseName.EndsWith("notes") -and $_.Extension -eq $extension } |
        Select-Object -First 1
    if (-not $program) { throw "The built program was not found" }
    Note "Program: $($program.FullName)"

    Run "Save a picture of the window" $program.FullName @("--shot", "notes.png")
    Note "Picture: $(Join-Path $work 'notes.png')"

    $errors = Join-Path $work "program-errors.txt"
    $process = Start-Process -FilePath $program.FullName -WorkingDirectory $work -PassThru -NoNewWindow `
        -RedirectStandardError $errors
    $null = $process.Handle  # keeps the exit code readable after the program ends
    if ($Check) {
        $seen = $false
        for ($i = 0; $i -lt 60 -and -not $process.HasExited; $i++) {
            Start-Sleep -Milliseconds 500
            $process.Refresh()
            if (-not $onWindows) { $seen = $i -ge 4 } else { $seen = $process.MainWindowTitle -eq "GUBID notes" }
            if ($seen) { break }
        }
        if ($process.HasExited) {
            Note "$(Get-Content $errors -Raw)"
            throw "The program ended by itself with exit code $($process.ExitCode)"
        }
        $title = $process.MainWindowTitle
        $process.Kill()
        if (-not $seen) { throw "No window titled 'GUBID notes' appeared (title seen: '$title')" }
        Note "The window appeared."
    } else {
        Write-Host ""
        Write-Host "The window 'GUBID notes' should be open. Try this, then close it with Quit or its cross:"
        Write-Host "  1. type a note in the field and press Add (and try Enter)"
        Write-Host "  2. click a note, then Remove"
        Write-Host "  3. check Dark; move around with Tab, Shift+Tab, Space and the arrow keys"
        Write-Host "  4. use the File and Help menus (also F10 and the arrows, Ctrl+N, F1), close About with Escape"
        $process.WaitForExit()
        Note "Program exit code: $($process.ExitCode)"
        $text = Get-Content $errors -Raw
        if ($text) { Note "Program errors: $text" }
        foreach ($question in "Did the window open with readable text (y/n)", "Did Add and Remove work (y/n)",
                              "Did the Dark box and the keyboard work (y/n)",
                              "Did the menus, their shortcuts and the About box work (y/n)",
                              "Anything that looked wrong, blurry, too small or ugly (empty if nothing)") {
            $report.Add("$question : $(Read-Host $question)")
        }
    }
} catch {
    $failure = "$_"
    Note "FAILED: $failure"
} finally {
    Set-Location $startLocation
    $env:PATH = $oldPath
    $env:CPATH = $oldCpath
    $env:LIBRARY_PATH = $oldLibraryPath
}

if (-not $Check) {
    $inbox = Join-Path $root "autopilot_piloting"
    New-Item -ItemType Directory -Force -Path $inbox | Out-Null
    $message = Join-Path $inbox "widgets-trial-$id.txt"
    [IO.File]::WriteAllText($message, ($report -join "`n") + "`n")
    Write-Host "Result written to $message"
}
if ($failure) { exit 1 }
Write-Host "Done."
exit 0
