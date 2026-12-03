# Haro v0.83 -- haro for the browser

Fixtures first (`fixtures.json`, `court.py`, `vm/wasm/run.mjs`, the vendored shim; haro adb591c), this note second, the code third.
The court is `court.py`; the plants are `plants.py`. The row answered: AICHA-LIVE-WASM-01, the Aicha desk's rung L2 (aicha
`doc/LIVE-DESIGN.md`), on the Principal's words in that desk's chat: a test bench where people talk to Aicha on its site, with the
program running in their own browser.

## What it is

`zig build -Dtarget=wasm32-wasi -Doptimize=ReleaseSmall` builds `haro.wasm`: the same VM, compiler and parser, as a WebAssembly module
that a browser runs under a WASI shim. WASI is the interface a WebAssembly module uses to reach files, its input and its output; a
shim is the JavaScript that answers those calls in a page. The page gives haro.wasm one folder, held in memory, as the only folder
it can open, the person's words as its standard input, and reads its standard output line by line.

What a program does there, it does as on haro.exe: it prints, reads its input line by line (`FGets(stdin, n)`, its end caught),
reads and writes files and folders in its folder (`Read`, `Write`, `Dir`, `DirExists`, `FExists`, `MakeDir`). What a browser has
no means for is refused by name: `System` and `SystemCmd` raise COMMAND_NOT_STARTED ("this haro runs where no program can be started
(a browser)"), and a program's `load` of a declaration is refused because no forge can be started. A native of the engine is not
there, so its name is unknown, as on a haro.exe with no engine. The person's local time is the page's to give: WASI has no time
zone, so haro.wasm reads `HARO_UTC_OFFSET`, minutes east of UTC (JavaScript's `-new Date().getTimezoneOffset()`); without it,
`Date` and `Time` say UTC.

## How the VM holds both

`vm/src/plat.zig` holds every difference, behind `plat.wasi`, a constant known when compiling: the code a target cannot hold is
never compiled for it, and every other target compiles what it compiled before. Cut at the places a first build for wasm32-wasi
named, file by file: a thread (the formatter, the resident compile), a dynamic library (the engine's DLLs), the path of the running
program, `realpath` (resolved by its words on WASI), sockets (the web and http natives are absent), starting a process (refused by
name), the crash handler, and two 64-bit values held in a 32-bit `usize`. One declaration was wrong on wasm32 and invisible
elsewhere: `clock()` was declared as returning a C `long`, 32 bits there, where WASI's C library returns 64; the module did not
validate. Three C functions WASI's library lacks and the VM still reaches (`tmpfile`, `tcgetattr`, `tcsetattr`) are defined on WASI
alone and answer as C does when it fails.

## Sizes, measured

haro.wasm with the parser: 4,215,973 bytes as built and installed, 826,324 under gzip -9, 592,500 under brotli -q 11 (corrected
2026-12-03 after the Aicha desk read the installed file: 4,215,735, 825,719 and 592,664 were a build of before the time zone). aicha.haro's whole run
under Node on this machine -- process start, module compile, aicha.haro compiled from source, two answers -- 1.86 s at best of
three. The budget for a module without the parser was 3 MB: the module WITH it is under a third of that, so the parser stays.

## The court

12 cases, on haro, its checked build and haro.wasm under `@bjorn3/browser_wasi_shim` 0.4.2 (vendored, unedited), run by
`vm/wasm/run.mjs` in Node: four programs the same on all three (a print, stdin by line, a file written and read, a folder listed);
two refused by name on haro.wasm (System, a declaration's load); aicha.haro at aicha f73116c (`turns` and `ask`) and the Aicha
desk's acceptance test at aicha e449ba1 (`converse`, scene 1 of its guard p5_converse: twelve lines in, twelve out, a fact
written to the folder and taken back), the same bytes and exit code on all three; the hour the same on all three; the module
imports WASI alone and is under its budget. Node's own WASI is not the judge: on Windows it has no `fd_readdir`.

Changed after the fixtures were committed, said so: W02 was corrected before the commit (Text takes two arguments; String);
W11 was added when the Aicha desk's L1 landed (aicha e449ba1), and W12 with the time zone it found -- the hour in Aicha's
transcript read UTC on haro.wasm. In W11 the minute of a time `YYYY-MM-DD HH:MM` is read as one name, so two runs a minute apart
compare; the hour is compared. The VM's seams were cut in a probe before any fixture existed.

## The plants

`plants.py` switches off one protection at a time in `vm/src`, builds haro.wasm into `runtime/v83/plant-build` and runs the court
with it: System not refused (W05); the forge looked for before the browser is named, so the refusal gives the wrong reason (W06);
`clock()` declared as a C long (the module does not validate: W01, W09); a C function WASI lacks left undefined (W09); the page's
offset not read (W11, W12).
