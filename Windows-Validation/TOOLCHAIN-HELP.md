# Windows toolchain error

`Cannot prepare step validation: Toolchain bin directory does not exist`
means validation stopped before creating a snapshot or running any tests.
Adding a directory to `PATH` alone does not override an invalid
`GUBID_TOOLCHAIN_BIN` environment variable or an invalid `-ToolchainBin` argument.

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
.\Windows-Validation\20261224-gubid-metadata-updates\validate.ps1 -ToolchainBin 'C:\msys64\ucrt64\bin'
```

If the directory or tools are missing, install or locate an MSYS2 UCRT64
GCC toolchain and use its actual `bin` directory instead. A successful
native report is still required; an error or Linux cross-build is not a pass.
