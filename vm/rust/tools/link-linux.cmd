@echo off
rem The linker of Haro in Rust for x86_64-linux-gnu.2.28 (link.py says what it changes)
python -I "%~dp0link.py" x86_64-linux-gnu.2.28 %*
