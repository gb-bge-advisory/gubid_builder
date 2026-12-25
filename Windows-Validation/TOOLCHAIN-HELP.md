# Windows toolchain error

When the launcher itself exits with
`Cannot prepare step validation: Toolchain bin directory does not exist`,
validation stopped before creating a snapshot or running any tests.
Adding a directory to `PATH` alone does not override an invalid
`GUBID_TOOLCHAIN_BIN` environment variable or an invalid `-ToolchainBin` argument.
Older snapshots may also print that message from a negative harness test.
If the outer run ends with `Validation passed` and its `report.json` says
`"native_windows": true` and `"status": "passed"`, that test output is not a
toolchain failure. Newer harness tests capture the expected error.

In PowerShell, check that the MSYS2 toolchain and its tools exist:

```powershell
Test-Path 'C:\msys64\ucrt64\bin'
$env:PATH = "C:\msys64\ucrt64\bin;$env:PATH"
Get-Command gcc, ar
```

If the directory and both tools exist, either clear the stale setting and
run the latest requested launcher without `-ToolchainBin`:

```powershell
Remove-Item Env:GUBID_TOOLCHAIN_BIN -ErrorAction SilentlyContinue
```

or pass the valid directory explicitly to the launcher:

```powershell
.\Windows-Validation\20261224-gubid-mixed-properties\validate.ps1 -ToolchainBin 'C:\msys64\ucrt64\bin'
```

If the directory or tools are missing, install or locate an MSYS2 UCRT64
GCC toolchain and use its actual `bin` directory instead. A successful
native report is still required; an error or Linux cross-build is not a pass.

Newer launchers such as `20261225-gubid-phased-updates/validate.ps1` automatically
write their snapshot, exit status, report and test output to a uniquely named
file in the repository's `autopilot_piloting` inbox. Older launchers do not
automatically create this message. If message creation fails, retain the
displayed report path and share the result manually.
