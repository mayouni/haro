@echo off
rem The linker of Haro in Rust for x86_64-pc-windows-gnullvm: `zig cc`, a clang driver over mingw's Universal C Runtime with lld. It is a
rem tool, not Zig code (doc/RUST.md 5). From Softanza's engine (stzlib, engine/rust/tools/zig-cc-gnullvm.cmd, MIT, the same authors);
rem its CPP-TARGET.md says why each argument is rewritten:
rem   -Wl,-O1         dropped: zig's lld ignores it with a warning
rem   -Wl,<file>.def  the file alone: zig takes it as an input
rem   -lmsvcrt        dropped: the C runtime is the UCRT, which zig links itself
rem Every argument goes to zig through a response file, its backslashes made slashes. HARO_ZIG_CC names another zig.
setlocal DisableDelayedExpansion
rem The same bytes on every build (RUST-REPRO-TIMESTAMP-01): zig's lld writes this as the link time; zig cc refuses
rem -Wl,--no-insert-timestamp, which the gnu target uses (.cargo/config.toml).
set "SOURCE_DATE_EPOCH=0"
set "ZIG=zig"
if defined HARO_ZIG_CC set "ZIG=%HARO_ZIG_CC%"
rem Two links started in one second draw the same %RANDOM%, so the name is taken by making its folder: the second one draws again.
rem A folder that can never be made ends the link with a message. The labels below need this file's line ends to be CRLF (.gitattributes).
set "TRIES=0"
:draw
set /a TRIES+=1
if %TRIES% gtr 500 (
  echo zig-cc-gnullvm: no folder can be made in "%TEMP%" 1>&2
  exit /b 1
)
set "OWN=%TEMP%\zig-cc-gnullvm-%RANDOM%%RANDOM%"
mkdir "%OWN%" 2>nul || goto draw
set "RSP=%OWN%\link.rsp"
type nul > "%RSP%"
:next
if "%~1"=="" goto link
set "A=%~1"
if "%A:~0,1%"=="@" (
  for /f "usebackq eol=| delims=" %%L in ("%A:~1%") do (
    set "A=%%L"
    call :unescape
  )
) else (
  call :emit
)
shift
goto next
:link
"%ZIG%" cc -target x86_64-windows-gnu -mcpu=x86_64_v2 "@%RSP%"
set "RC=%ERRORLEVEL%"
rd /s /q "%OWN%" 2>nul
exit /b %RC%

rem one line of rustc's response file: an escaped backslash is a slash, an escaped space a space
:unescape
set "A=%A:\\=/%"
set "A=%A:\ = %"
:emit
if /i "%A%"=="-lmsvcrt" goto :eof
if "%A%"=="-Wl,-O1" goto :eof
set "A=%A:\=/%"
if /i "%A:~-4%"==".def" if "%A:~0,4%"=="-Wl," set "A=%A:~4%"
>>"%RSP%" echo "%A%"
goto :eof
