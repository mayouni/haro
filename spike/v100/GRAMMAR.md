# Haro v0.100 -- a web page holds a whole Haro program

**HARO-WORKBENCH-01; D128.** Asked by the Principal on 2026-12-27, in this desk's chat: "We should add a Haro workbench to test the
languge in an online IDE. The webassembly target should be provided so Haro applications can be made in browser. Along with Softanza
Engine and selected modules when deployed to webassembly, the browser can be a full target platform for Haro applications and
solutions. Of course, the site should focus on Haro but show the hole vision. The fact of running on Harobanda should also be
explained."

## What stood before

Since v0.83 (D101) Haro builds for the browser: `haro.wasm`, run under a WASI shim with one folder in memory. It ran a program from
its first line to its last and could do nothing else. Three things a real application needs were refused or empty there:

- **A program could not wait.** A browser gives a script its turn and takes it back before a person can type. `give` read an input
  that was already over, and `WebWait` answered an empty list at once.
- **A program could not declare a language.** The forge is run as a second haro, and a module starts no program: a declaration's
  load was refused by name.
- **A program could not reach Softanza's engine.** The engine is a folder of library files, and a page opens no library.

## What a page gives now

The host says it is a page by one variable, `HARO_PAGE`. Without it, haro.wasm is what it was (P06, I05, L05, E06).

| | what holds | cases |
|---|---|---|
| W1 | `WebWait(tHtml)` shows the page and waits for its form. The program goes on at that instruction with the form, as on a desk, where the same program serves the page over HTTP | P01, P02, P03, L06 |
| W2 | What the program holds stands across a wait: its objects, its loops, its locals, a `try` and its `finally` | P02, P04 |
| W3 | What it printed is sent before it waits | P02, I01 |
| W4 | `give`, `FGets`, `FRead` and `FGetc` on the standard input wait for a line. A short read leaves the rest of its line. `FEOF(stdin)` is true once the host says the input is over and all of it is read | I01 to I04 |
| W5 | A wait in the text an `Eval` runs is refused, `Error (WAIT_IN_EVAL)`, and the program can catch it. That text runs inside the call that reads it, and a turn that ends keeps the place of the program's own code alone | P07 |
| W6 | `WebServe` answers 1: a page has one place to show a page, whatever the port | P09 |
| W7 | A wait leaves nothing behind: three thousand in a row | P05 |
| W8 | A program served from its kept image waits as a fresh one does | P08 |
| L1 | A program that loads a declaration judges with it. The host runs the forge in a second haro on the same folder, then starts the program again; the court is kept, so the next run forges nothing | L01, L04, L06, L07 |
| L2 | A sentence written in the program is judged when the program is compiled, by its court run the same way | L02 |
| L3 | A declaration the meta-court refuses stops the program at the declaration's line, in the meta-court's words | L03 |
| E1 | `haro engine` names the modules of Softanza's engine this haro holds. `LoadLib` finds one by its name or by the path a desktop's library has, so one program loads its module in both places | E01 |
| E2 | A module answers as its library does on a desk | E02, E03 |
| E3 | A function whose dictionary a page is not given is refused by its name, at its line | E04 |
| E4 | Softanza's core library loads from its own Haro files | E05 |
| F1 | The folder a program wrote is given back by the host, and a later run reads it | F01 |
| F2 | `haro check` and `haro fmt` answer in a page as on a desk | F02, F03 |
| M1 | haro.wasm asks its host for WASI and nothing else, with the engine and without it | M01, M02 |

## How a program waits

Nothing new is asked of the host's interface. What crosses is three files of the folder the host already gives: `.haro/page.html`
(the page), `.haro/form.txt` (the form, as a browser writes one), `.haro/start.txt` (a program to start). And two functions the
module offers: `haro_waiting`, which says what it waits for, and `haro_resume`, which lets it go on.

Where a program must wait, haro keeps the instruction it stands at and its frame and handler depths, and ends its turn with WASI's
`proc_exit`, which the host catches. No frame is unwound, so what the loader and the compiler keep on the stack stays where it is.
`haro_resume` sets the stack to where the program was started and enters the instruction loop at the saved place: the instruction
that waited runs again, and this time finds what it waited for. `vm/src/page.zig` has the whole account.

## Softanza's engine in a page

`engine/build_web.py` copies the engine's sources at a stated commit of stzlib and names the modules a page holds: 40, each Zig alone
or Zig over one of three C libraries (PCRE2, utf8proc, Snowball). They are compiled into haro.wasm, as a library of their own, so an
edit of the VM compiles the VM alone. The engine's code is not changed except in the copy, and each change is listed in the script:
a thread that cannot be started and a library that cannot be opened (the engine already answers both), five lines that hold only
where an address is 64 bits, two that lock a file, and nine functions of the text module that read 19 MB of dictionaries, which are not registered.

Softanza's core library is taken as it is, with one file written in its place: its loader of the engine's text module, which looks
for a library file by the name of the operating system.

## Haro on a Harobanda machine, measured

`site/examples/machine/haro_hello.machine`: a machine declared in Harobanda's language whose third service is `/haro /app/hello.haro`. Its image is
derived by Harobanda's `harb` (harobanda 6cb0d18), and its kernel settings are the ones `qemu_hello` derives, so that machine's
Linux 6.12 kernel is this one's. Haro is built for `x86_64-linux-musl`, one static file, reading `.haro` files alone. Booted in
QEMU under WSL: the Haro program prints, divides exactly, and reads `/etc/machine`; `harb` then judges the boot and says it matches
its expectation, 17 lines. `spike/v100/machine/boot.sh` does it again; `site/examples/machine/boot.txt` is what the console wrote, and the site's platform page shows it.

A program that loads a declaration is not run there in this rung: `harb image` packs the files a service's command names, and the
forge is twenty files.

## The court and the plants

`v100/court.py` runs each case in the places it names: `desk` (haro and its checked build; a form is sent over HTTP as a browser
sends it), `page` (haro.wasm held by `vm/wasm/haro-web.js`, the host a page uses, from Node), `plain` (a host that shows no page),
`module`. Every place must give the same bytes and the same exit code. `v100/plants.py`, one build, ten plants.

## Changed after the fixtures were committed, and why

The fixtures were committed in 82fde18, before any code. These were changed before the court passed, each for a mistake in the test
program and none in what is asked:

- **I02, I04**: the programs cut a line's end with `Trim`, which cuts blanks alone; they use `Left`. I02 held `FGets`'s answer in a
  `t` name, and at the end of the input that answer is 0: the name is `xLine`.
- **P07**: its second `Eval` ran `give`, which an `Eval`'s text does not take on any haro; it runs `FGets`.
- **P08**: it asked for `HARO_IMAGE`, which is no way to ask for a kept image; it runs twice with `HARO_PATH`, and the second run
  must say `path: kept image`.
- **E01, E06**: a library that cannot be opened is named on the output before the error is raised, as on a desk; the cases hold
  that line instead of forbidding it.
- **E02 to E05**: the engine's calls were written from memory and were wrong (the count of arguments, a handle held in an `h`
  name). They were run on the desk's engine first, then written.
- **P02** gained `seen`, what was printed before each wait, when the plants showed nothing held it for a page.
- **L07** is new: a declaration in a folder beneath the program. It was written with a piece of code that named a forged court
  from the declaration's own folder. The plant that switched that code off failed nothing, here and with the program itself in
  a folder: a load is found without it. The code was removed, and the case stays for what it shows.

## After the first push: a standard language in a page

- **L08**, written before its fix (e8555a6): a program that loads `doors.haro`, Haro's standard language of what a program may
  reach. On a desk the load is found in the forge's folder; in a page that folder was given only to a program holding a
  declaration of its own, so the load found no file. The host (`vm/wasm/haro-web.js`, `needsForge`) now gives it also when a
  program loads a file its own folder does not hold; and the forge's files carry, for a declaration among them, the file of its
  court's cases (`engine/build_web.py`, `forge_files`: doors names `v72/fixtures.json`). 34 cases.

## One fault of v0.83 found and mended

`haro fmt` answered `WriteFailed` in the browser build since v0.90: it wrote its text at a place of the standard output, and a
page's output has no places. It writes as the text comes (F03).
