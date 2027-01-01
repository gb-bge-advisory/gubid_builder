@echo off
rem Archiver for WebAssembly libraries: gubid library-build ... --ar scripts\wasm-ar.cmd
setlocal
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" -m ziglang ar %*
