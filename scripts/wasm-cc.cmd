@echo off
rem C compiler for WebAssembly (WASI): pip install ziglang, then
rem   gubid build ... --cc scripts\wasm-cc.cmd
setlocal
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" -m ziglang cc -target wasm32-wasi -s %*
