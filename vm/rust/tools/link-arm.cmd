@echo off
rem The linker of Haro in Rust for aarch64-linux-musl (link.py says what it changes)
python -I "%~dp0link.py" aarch64-linux-musl %*
