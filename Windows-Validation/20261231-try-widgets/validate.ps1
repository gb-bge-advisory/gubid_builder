# Try the widgets library on a real screen: build gubid, the graphics and widgets libraries and
# applications/notes.gub from this working tree, start the window and record what you saw.
# SDL3 comes from the toolchain when it has it, else the official package is downloaded into
# build/sdl3 (nothing is installed). -DownloadSdl forces the download.
# -Check builds, saves a picture, starts the window, closes it and asks nothing (used by CI).
# -App showcase tries applications/showcase.gub (every widget) instead of the notes program.
param(
    [ValidateSet("notes", "showcase", "viewer3d")]
    [string]$App = "notes",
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
    Run "Library graphics (source)" $gubid @("text-apply", "graphics-source", (Join-Path $root "libraries/graphics.gub"), "--brief")
    Run "Library graphics (build)" $gubid @("library-build", "graphics-source", "--name", "graphics")
    Run "Library widgets (store)" $gubid @("store-init", "widgets-source")
    Run "Library widgets (source)" $gubid @("text-apply", "widgets-source", (Join-Path $root "libraries/widgets.gub"), "--brief")
    Run "Library widgets (build)" $gubid @("library-build", "widgets-source", "--name", "widgets",
        "--library", "build/compiled-data/graphics.library.json")
    $libraries = @("widgets", "graphics")
    if ($App -eq "showcase") {
        foreach ($name in "text", "charts", "files", "dates", "picker", "calendar", "richtext") {
            Run "Library $name (store)" $gubid @("store-init", "$name-source")
            Run "Library $name (source)" $gubid @("text-apply", "$name-source", (Join-Path $root "libraries/$name.gub"), "--brief")
            $needed = @()
            if ($name -eq "charts") { $needed = @("graphics") }
            if ($name -eq "picker") { $needed = @("graphics", "widgets", "text", "files") }
            if ($name -eq "calendar") { $needed = @("graphics", "widgets", "dates") }
            if ($name -eq "richtext") { $needed = @("graphics", "widgets") }
            $needs = @()
            foreach ($other in $needed) { $needs += @("--library", "build/compiled-data/$other.library.json") }
            Run "Library $name (build)" $gubid (@("library-build", "$name-source", "--name", $name) + $needs)
        }
        $libraries = @("charts", "richtext", "calendar", "dates", "picker", "files", "widgets", "text", "graphics")
    }
    if ($App -eq "viewer3d") {
        foreach ($name in "text", "three") {
            Run "Library $name (store)" $gubid @("store-init", "$name-source")
            Run "Library $name (source)" $gubid @("text-apply", "$name-source", (Join-Path $root "libraries/$name.gub"), "--brief")
            $needs = @()
            if ($name -eq "three") {
                $needs = @("--library", "build/compiled-data/graphics.library.json",
                    "--library", "build/compiled-data/text.library.json")
            }
            Run "Library $name (build)" $gubid (@("library-build", "$name-source", "--name", $name) + $needs)
        }
        $libraries = @("three", "text", "graphics")
    }
    Run "Program (store)" $gubid @("store-init", "$App-source")
    Run "Program (source)" $gubid @("text-apply", "$App-source", (Join-Path $root "applications/$App.gub"), "--brief")
    $manifests = @()
    foreach ($name in $libraries) { $manifests += @("--library", "build/compiled-data/$name.library.json") }
    Run "Program (build)" $gubid (@("build", "$App-source", "--name", $App) + $manifests)

    $program = Get-ChildItem (Join-Path $work "build/test-versions") |
        Where-Object { $_.BaseName.EndsWith($App) -and $_.Extension -eq $extension } |
        Select-Object -First 1
    if (-not $program) { throw "The built program was not found" }
    Note "Program: $($program.FullName)"

    Run "Save a picture of the window" $program.FullName @("--shot", "$App.png")
    Note "Picture: $(Join-Path $work "$App.png")"

    $errors = Join-Path $work "program-errors.txt"
    $process = Start-Process -FilePath $program.FullName -WorkingDirectory $work -PassThru -NoNewWindow `
        -RedirectStandardError $errors
    $null = $process.Handle  # keeps the exit code readable after the program ends
    if ($Check) {
        $seen = $false
        for ($i = 0; $i -lt 60 -and -not $process.HasExited; $i++) {
            Start-Sleep -Milliseconds 500
            $process.Refresh()
            if (-not $onWindows) { $seen = $i -ge 4 } else { $seen = $process.MainWindowTitle -eq "GUBID $App" }
            if ($seen) { break }
        }
        if ($process.HasExited) {
            Note "$(Get-Content $errors -Raw)"
            throw "The program ended by itself with exit code $($process.ExitCode)"
        }
        $title = $process.MainWindowTitle
        $process.Kill()
        if (-not $seen) { throw "No window titled 'GUBID $App' appeared (title seen: '$title')" }
        Note "The window appeared."
    } else {
        if ($App -eq "notes") {
            $steps = "type a note in the field and press Add (and try Enter)", "click a note, then Remove",
                "check Dark; move around with Tab, Shift+Tab, Space and the arrow keys",
                "use the File and Help menus (also F10 and the arrows, Ctrl+N, F1), close About with Escape"
            $questions = "Did Add and Remove work (y/n)", "Did the Dark box and the keyboard work (y/n)",
                "Did the menus, their shortcuts and the About box work (y/n)"
        } elseif ($App -eq "viewer3d") {
            $steps = "watch the box, ball and cylinder turn smoothly on the floor",
                "press Left, Right, Up, Down and Space; drag an .obj file onto the window if you have one; Escape quits"
            $questions = "Do the 3D shapes look right, lit and smooth (y/n)", "Did the keys work (y/n)"
        } else {
            $steps = "click each tab; drag the Level slider (also use its arrow keys) and watch the progress bar",
                "press Greet, choose a size, check Dark, choose Tea or Coffee",
                "open the tree branches, click a table header to sort, double-click a cell and change it",
                "edit the text; on Chart choose Lines and Pie; use the File menu (About, Quit)",
                "on Reading drag a fruit onto the line below the list, drop a file from Explorer there, click the link and scroll"
            $questions = "Did the tabs, slider and progress bar work (y/n)",
                "Did the inputs, lists, tree, table and text work (y/n)",
                "Did the charts and the menu work (y/n)",
                "Did drag and drop and the rich text page work (y/n)"
        }
        Write-Host ""
        Write-Host "The window 'GUBID $App' should be open. Try this, then close it with Quit or its cross:"
        for ($i = 0; $i -lt $steps.Count; $i++) { Write-Host "  $($i + 1). $($steps[$i])" }
        $process.WaitForExit()
        Note "Program exit code: $($process.ExitCode)"
        $text = Get-Content $errors -Raw
        if ($text) { Note "Program errors: $text" }
        $all = @("Did the window open with readable text (y/n)") + $questions +
            @("Anything that looked wrong, blurry, too small or ugly (empty if nothing)")
        foreach ($question in $all) {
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
