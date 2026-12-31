@echo off
rem The linker of Haro in Rust for wasm32-wasi, haro in a browser (link.py says what it changes)
python -I "%~dp0link.py" wasm32-wasi %*
