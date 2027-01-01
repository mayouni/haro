# Haro's VM and compiler, from Zig to Rust -- the map and the order (HARO-RUSTMOVE-01)

**Status: RULED 2026-12-28, "Yes, as proposed" (D136): the four parts of section 7 hold.** The direction was ruled first: on 2026-12-28, in the compass chat, the
Principal said "yes to no new Zig, share wave 4. Also I want us to move the other Zig code too (Haro engine, Harobanda, Harobanda Edge, and
Harobase (leave Zin for future)." (COMPASS-RUSTMOVE-01 (a) and (c), relayed by the compass). How Haro moves, in what order and by when is
this desk's to propose; section 7 holds what was asked. Read at haro 6a7fbf3. The method is the engine's, whose move is done for 97 of 97
groups (softanza `memos/2026-12-28-zig-to-rust-method.md`).

## 1. What there is

33 Zig files, 51,281 lines. A quarter of `vm/src` is comments or blank lines (12,882 of 50,565).

| part | files | lines |
|---|---|---:|
| numbers and small tables | decimal, numlit, sig, plat, version | 593 |
| reading a file, and laying it out | ts, lift, parse, dumpjson, twin, fmt, layout | 6,569 |
| the compiler | compile, builtins | 16,070 |
| the machine that runs a program | main, native, handles, syscmd, web, page, httpd | 13,397 |
| the checker | check, types, universe, facts, graph, hook | 5,001 |
| the command line, the kept images and libraries | haro, image, prefix | 7,885 |
| **to port** | | **49,515** |
| compiled into nothing today | why | 1,050 |
| the build script | build.zig | 137 |
| the engine's backend for its Zig libraries | engine/ring_api_haro.zig | 579 |

- `why.zig` is imported by no file, and it embeds a text no build gives it. It is not ported.
- `ring_api_haro.zig` serves the engine's libraries that are still built by Zig (12 of 97). It leaves with the last of them.
- Three C libraries are linked: mimalloc, tree-sitter and the grammar of `.ring` files. They stay C. The grammar leaves when the last
  `.ring` file has moved (PARSER.md, P4): stzlib's main holds 6,582 today.

## 2. What the Rust version is compared with

Haro already prints its work at every border between two parts. So each part has a reference of its own, before the next one exists:

| border | what prints it | courts of the forge that use it |
|---|---|---:|
| the tree a file is read into | `haro dump --json` | 1 |
| the layout of a file | `haro fmt` | 32 |
| the instructions a program is compiled into | `haro dis` | 3 |
| what the program answers | a run: its output, its errors, its ending | every court |
| what the checker says | `haro check`, `haro check --facts` | 32 |
| the calls of a program | `haro graph` | 4 |

**Measured 2026-12-28, haro v0.97.2, 42 of this repository's 740 `.haro` files**: the tree (1.8 MB), the layout, the instructions (8.0 MB) and
the checker's words are the same bytes on the two builds, and on two runs of one build. The graph differs in one way alone: it prints the
folder of a forged court, which carries the build's own mark. The comparison reads that folder as one name.

The courts rarely look at the tree and the instructions by themselves (1 court and 3). So the whole corpus is compared there, not a
sample: every `.haro` file of this machine (1,973 distinct texts on 2026-12-23) and every `.ring` file of stzlib's main.

## 3. Two whole programs, not one mixed program

Two ways were weighed.

- **Rust parts inside the Zig program**, one file at a time. The parts of Haro share their memory: the tree's text, the instruction
  tables and the values pass from one to the next as they are. Each file moved would need a border written for it, then removed.
- **A second program, `haro` in Rust, grown from the first border to the last**, beside the Zig one. At each border it prints what the Zig
  program prints. Nothing of it is thrown away, and nobody runs it before it is whole.

**Recommended: the second.** It lives in `vm/rust/`, and the shared `haro.exe` is untouched until the switch.

## 4. What needs care

1. **The loop that runs a program.** The machine has 110 instructions, and in Zig each one jumps straight to the next (465 places write
   `continue :dispatch`). Rust writes this differently, and how fast it is must be measured first. This is the one unknown that can change
   the plan, so it is the first unit.
2. **The C runtime.** `haro.exe` takes its number printing, its sines and its powers from Windows' Universal C Runtime (12 of its DLLs are named
   in the file). Rust's usual Windows target here uses an older one, whose digits can differ. The target is `x86_64-pc-windows-gnullvm`, the
   one the engine's Rust libraries already use. On Linux the same functions are taken from the system's own library by name, as today.
3. **Numbers that do not fit.** The engine's rule holds: every conversion that can lose something is checked and refused by name. Rust's
   plain `as` is never used to narrow a number.
4. **The order of a table.** Nine places in the largest files walk a table whose order can reach what is printed. Rust's own tables change
   their order at every run, so these use one that keeps it.
5. **Memory held by hand.** The machine counts references itself. The Rust file that does it carries its count of `unsafe` lines, and the
   parts around it (reading, layout, compiler, checker) are expected to need none.
6. **The checked build** is Rust with its overflow checks and assertions on. The two builds print the same bytes, as today (D41).

## 5. The order

Each unit starts with its comparison, committed before its code, and ends when every file and every court it covers is the same.

| unit | what is written | it is done when |
|---|---|---|
| U0 | the project, the C libraries, the numbers, the instruction table, and a loop that runs twenty instructions | the loop is measured against Zig's on the same programs, and the way of writing it is chosen |
| U1 | reading and layout | the tree and the layout of every file of the corpus |
| U2 | the compiler | the instructions of every file of the corpus |
| U3 | the machine, and what it opens: libraries, commands, the web | every court's program answers the same |
| U4 | the command line, kept images and libraries, the page's program | the forge, whole, on both builds, with its planted faults still caught |
| U5 | the checker | its words and its facts on every file of the corpus |
| U6 | the other targets: Linux on x86-64 and on 64-bit ARM (`aarch64-unknown-linux-musl`, static, for the Maqeen box: MAQEEN-FIRSTBOX-HARO-01), macOS, the browser | each target's own court; on Linux without glibc, `Sin` and its family answer from the C library the program holds, as the Zig program does since D139 (`spike/v103/musl/court.py`, which starts an ARM build on an emulated Raspberry Pi 4). That haro opens no library that holds pointers of its own yet: it crashes (harobase fe8746a, AICHA-BOXDATA-01), and U6 answers it: section 15 |
| U7 | a sweep of stzlib's guards, then the switch | done: the sweep 2026-12-31, the switch 2027-01-01 (D148, D149; section 17) |

- **The interface with the engine does not change**: `rpp_init`, `rpp_abi_version` 3. Every library loads as it is.
- **The speed asked of it**: on the programs U0 names, no more than 5% slower than the Zig build, the best of repeated runs.
- **A limit of steps** (RADAR-STEPLIMIT-01), chosen by whoever runs a program an agent wrote, is measured in U0 with the loop and written in the
  Rust machine alone. It is off unless asked for.
- **The targets to add** are downloads of rustup, recorded as the download rule asks: `x86_64-unknown-linux-gnu`, `aarch64-unknown-linux-musl`,
  `aarch64-apple-darwin`, `wasm32-wasip1`. `zig cc` stays as the C compiler and the linker: a tool, not Zig code.
- **The Zig is deleted last**, after the Rust program has served every desk.

## 6. The date

**RULED 2026-12-29, "Yes, go on" (D137): the Rust program is whole and compared by 2027-01-10.** The switch of the shared `haro.exe` keeps its own word, after the
other three repositories.

| | what it is | this desk's working time |
|---|---|---:|
| measured, U0 | the numbers, the table, the loop | 21 minutes |
| measured, U1 | reading and layout: 6,730 lines of Zig, its comparison and its planted faults included | 98 minutes |
| measured, U2 | the compiler: 16,160 lines of Zig, its comparison and its planted faults included | 2 hours and 20 minutes |
| measured, U3 | the machine: 13,100 lines of Zig, its comparison, its planted faults and the repair of two faults of the Zig program included | 3 hours and 20 minutes |
| measured, U4 and U5 | the command line, kept images and libraries, the forge, the checker: 13,000 lines of Zig, two comparisons, U4's planted faults, and the repair of four faults of the Zig program included | about 5 hours |
| measured, `haro resident` | one running program given files: about 1,800 lines of Zig, its comparison, its planted faults, a limit of steps, and the repair of five faults of the Zig program included | about 2 hours |
| measured, U6 | Linux, 64-bit ARM and the browser: about 400 lines of Zig that are the page's and the platforms', their comparison on three machines, their planted faults, and the repair of one fault of the Zig program included | about 5 hours, much of it waiting for the machine, which other desks' programs shared |
| measured, U7 | the sweep of stzlib's tests, twice for those that parted, the repair of three things the Rust program did slowly or held, and the guard whole on it | about 6 hours, most of it the machine's |

- **Half of U1's rate is counted on, not U1's rate.** A tree is compared file by file in seconds; a compiler and a machine hold far more that
  hangs together, and the whole forge takes 23 minutes a run.
- **Twenty-one hours of work were three days, and the date gave twelve**, since the desk works when it is called, and U6 waits for the engine's forty
  modules in Rust for the browser.
- **Looked at again after U2, 2026-12-29: the date stays.** The compiler, the first unit of the hard kind, went at 1.7 times U1's rate, so the counted
  half is safe. The machine is the next hard one, and what it gives a program is asked by the courts, which are slower to run than a listing.
- **Looked at again after U3, 2026-12-29: the date stays.** The machine was the last of the two hard ones. What is left before the browser is the
  command line and the checker, then the other targets.
- **Looked at again after U5, 2026-12-30: the date stays.** The units went at about the rate counted on. What is left is `haro resident`, the other targets and the sweep; the
  browser still waits for the engine's forty modules in Rust.
- **Looked at again after U6, 2026-12-31: the date stays.** The Rust program is whole and compared on four of its five places, ten days before the date; the fifth is a
  Mac. The browser does not wait for the forty modules: it takes the ones Zig compiles until stzlib's are there.
- **Looked at again after U7, 2026-12-31: the Rust program is ready, ten days before the date.** What is left is a Mac, and the word for the switch.

## 7. What was asked: HARO-RUSTMOVE-01, one row with parts; RULED whole (D136)

- **(a) The way**: a second, whole program compared border by border (section 3). Recommended: yes.
- **(b) The start**: U0 and U1 now; the switch stays last of the four repositories. Recommended: yes. (Changed by D148, 2027-01-01, "Yes, move it first".)
- **(c) The language during the move**: no new form, built-in or refusal until the Rust program is the shared one, so nothing is written
  twice. A wrong answer in the Haro everybody uses is still repaired, in the fewest lines of Zig, and in Rust the same day. This is the one
  exception to "no new Zig" that is asked for. Recommended: yes.
- **(d) What is built and not installed**, v0.98 to v0.103, was written before the ruling. It is installed as planned, when the desks'
  reports are in, and the Rust program is compared with the version the desks run on the day.

One finding for the engine's desk, through Central: Haro's browser build holds forty modules of the engine, compiled from Zig by
`engine/build_web.py`. U6 needs those forty in Rust for `wasm32-wasip1`.

## 8. U0, done 2026-12-28

`vm/rust/` holds the project: Rust 1.99.1's standard library alone, the C of `vm/vendor` compiled by `build.rs` with `zig cc`, 2,460 lines. The
comparison was committed first (72536aa) and is `spike/rust/u0/`: three scripts, each with a planted fault that makes it fail.

| what | what was compared | result |
|---|---|---|
| the numbers | 67,052 questions and 3,029 literals, asked of haro v0.103 (Zig) and answered by Rust, on the build and on the checked one | the same |
| the instructions | 110 names in their order, an instruction of 8 bytes, a value of 16 | the same |
| the loop | six programs, their instructions as `haro dis` prints them | the same answers |

**One difference was found and repaired in the numbers.** When two shortest digits stand equally far from a float, Zig writes the even one and
Rust the upper one: 2^-25 ends in 312 in Zig, in 313 in Rust. `number.rs` takes the even one.

**The loop, the best of five runs, a whole process less an empty program's; haro v0.103 (Zig) is 1.00, and more is slower:**

| | sum | fib | sieve | orbit | money | walk |
|---|---:|---:|---:|---:|---:|---:|
| one `match` in a `loop` | 0.64 | 0.50 | 0.93 | 0.46 | 0.47 | 0.50 |
| a table of functions, each calling the next one last | 0.45 | 0.44 | 0.84 | 0.43 | 0.43 | 0.43 |

- **What the figures say**: the loop asked for no more than 1.05 and is at 0.46 to 0.93. **What they do not say**: the Rust loop holds the
  thirty-four instructions these programs use, and Zig's holds all 110. It is timed again in U3, when it holds them all.
- **The way chosen is the first.** The second is quicker by 5 to 30 parts in a hundred, but no word of stable Rust promises that a last call is a jump:
  the unoptimised build overflows its stack within a thousand instructions. It stands at 6092577 for the day Rust promises it (`become`).
- **What keeps it quick**, and is a rule for U3: nothing in the `match` has an address. The rare part of an instruction is a function of its own,
  never inlined, which takes its place as plain numbers and writes its answer itself.

**A limit of steps, measured** (RADAR-STEPLIMIT-01), against the same loop with none:

| what is counted | sum | fib | sieve | orbit | money | walk |
|---|---:|---:|---:|---:|---:|---:|
| every instruction | +10% | +8% | +2% | +7% | +11% | +11% |
| the places a program can go back: a jump to an earlier instruction, a call | 0% | +1% | -2% | +1% | +3% | +1% |

The second is taken. It costs what the runs vary by, because the Zig loop already looks at a watchdog in those places and one counter serves both.
Its number is turns and calls, not instructions: a program without a loop or a call ends by itself.

## 9. U1, done 2026-12-29: reading and layout

Thirteen files of `vm/rust/src`, 5,700 lines, take the place of 6,730 lines of Zig: Haro's own parser and its token pass (`parse.rs`, `plan.rs`), the
grammar of `.ring` files and the reading of one (`grammar.rs`, `lift.rs`), the tree both make (`tree.rs`, `kind.rs`), `haro fmt` (`layout.rs`,
`fmt.rs`), `haro dump` and `haro twin --own` (`dump.rs`, `twin.rs`), and the names of a loaded language (`sugar.rs`). The comparison was
committed first (d4ac906) and is `spike/rust/u1/`.

**The corpus is 10,949 texts, 65 MB**: the 2,166 `.haro` texts of this machine's repositories, the 6,292 `.ring` texts of stzlib's main (ad5355c44),
2,392 programs damaged on purpose, so that refusals are asked as often as readings, and 99 fixtures. Haro v0.103 answered first, and the Rust
program must give the same bytes:

| what was asked | answers | the same, on the build and on the checked one |
|---|---:|---:|
| the tree of a `.haro` file, every node with its kind, its field, its place and its text | 4,652 | 4,652 |
| `haro fmt`: the text it writes, or the words of its refusal | 10,949 | 10,949 |
| `haro dump --json`: the grammar's tree, with every byte of the file | 8,556 | 8,556 |
| every `not` that the reading of a `.ring` file puts in parentheses, and the counts of `catch e`, `within` and `using` | 6,297 files | 6,295 |

- **One text of the 8,556 was asked of the build alone**: a chain of 50,000 operators, over which the C grammar takes nine minutes
  (`--slow`). The checked build answered the other 8,555.
- **Three texts have no answer to compare, because the Zig program dies on them**: the two `.ring` files of HF-213, and a program of 50,000 nested
  parentheses whose tree `haro dump` cannot walk.
- **Every protection is asked for.** The Rust program is built a second time with 21 plants, each of which switches one protection off; each makes the
  comparison fail (`plants.py`). Two of the printer's were asked for by no file of the estate, and `cases/written_back.ring` was written for them.
- **Changed in the fixtures after they were committed**: the plants `rangeword` and `ofrow` move to U2, because the printed tree shows neither a
  range's word as the compiler reads it nor the row of a check. Seven plants of the printer were added.
- **One tree for both parsers.** In Zig the compiler asks a node which parser made it; here the grammar's tree is copied once into the tree of Haro's
  own parser, and everything after it reads one kind of node. A check over every file of the corpus finds no field named otherwise than the
  grammar names it (`u1 fields`).
- **Nothing is kept in a global table.** In Zig the token pass leaves what it found in tables by file name; here it is returned with the tree. All of
  the `unsafe` lines of the thirteen files are the eight that call the C grammar.
- **The time**, the least of five runs of each program in turn: the 2,166 `.haro` texts, 30 MB, are read in 0.62 s against 1.31 s, 0.47 of Zig's;
  `haro fmt` over half of them, the whole command, takes 0.99 s against 2.03 s. On 1,048 `.ring` files `haro fmt` takes 1.90 s against 2.03 s: there
  the time is the C grammar's, the same in both.

**What is not carried into Rust**, because it compared the old reading of `.haro` files with the new one and its work is done: `HARO_PARSER`, `haro
twin`'s comparison and its `--old`, and the half of the lift that read `.haro` files through the grammar. `haro twin --own` stays, for the comparison.

## 10. U2, done 2026-12-29: the compiler

Twenty-one files of `vm/rust/src`, 8,060 lines, take the place of 16,160 lines of Zig (`compile.zig`, `builtins.zig`, `sig.zig`): sixteen of
`compile/`, and the built-ins' names, a function's signature, the words of a refusal, the texts a program keeps and the table names are found in
(`builtin.rs`, `sig.rs`, `say.rs`, `keep.rs`, `hash.rs`). They hold no `unsafe` line. The comparison was committed first (46a7b63) and is
`spike/rust/u2/`.

**Two questions are asked of each program of U1's corpus, and of 27 whole programs with all they load, Softanza's library from its two roots among
them** (787 files, 1.6 million instructions). Haro v0.103 answered first, and the Rust program must give the same bytes:

| what was asked | programs | the same, on the build and on the checked one |
|---|---:|---:|
| `haro dis`: every function's entry, frame, mask, answer and locals, and every instruction of the finished program | 10,826 | 10,826 |
| `haro prefix`: what a kept library holds -- the instructions with their lines and files, the names, the constants, the functions, the classes | 10,828 | 10,828 |

- **Left out, by name**: 151 declarations and the programs of `spike/` that load one, because the forge reads a declaration, and that is U4's; the
  two `.ring` files of HF-213, over which the Zig program dies, in the first question.
- **Written and not yet compared**: what compiles an `Eval`'s text (`eval.rs`, 320 lines). It is asked for only while a program runs, so U3 asks it.
- **Every protection is asked for.** The program is built again with 22 plants, each of which switches one protection off, and each makes the
  comparison fail; with none switched off it is the same (`plants.py`, 75 seconds).
- **Changed in the comparison after it was committed**: a load's path that climbs with `..` is asked as `?`, since Windows found files of this machine
  behind it, and the Zig program answered those 6,137 programs again; declarations are left out, their number printed; three programs are added
  (`cases/`), two of them because no file of the estate asks for `misread`, one a file they load; `ofrow` moves to U4, since only a program that loads a
  declaration holds such a check; and each run of the comparison writes a list file of its own, because two runs at once shared one and made a
  protection look asked for when it was not.
- **The time**, a whole process that reads, compiles and writes the kept form, the least of five runs, two for the library, each program in turn, another desk's program
  running beside them:

| | haro v0.103 (Zig) | Rust | |
|---|---:|---:|---:|
| the 25 programs of `spike/` that load others | 1.45 s | 0.68 s | 0.47 |
| Softanza's library, from `stzBase` | 47.1 s | 4.3 s | 0.09 |
| Softanza's library, from `stzLib` | 51.3 s | 4.6 s | 0.09 |

- **Where the library's time went** (HF-214): since names are spelled one way, each call written in a `.haro` file goes through every function of the
  program, 51,495 of them, and each member through every method. Compiled the same way, the Rust program took 55 to 79 seconds, and it was measured
  function by function; with a table for the names it takes 4. The instructions are the same bytes before and after.

## 11. U3, done 2026-12-29: the machine, and what it opens

Twenty-five files of `vm/rust/src/run`, 7,690 lines, and three beside them, 460 lines (`exec.rs` runs a program from its files, `refuse.rs` refuses one before
it starts, `c.rs` holds the C runtime's functions) take the place of 13,100 lines of Zig: `main.zig`, `native.zig`, `handles.zig`, `syscmd.zig`,
`web.zig` and `httpd.zig`. The comparison was committed first (1c2c38a) and is `spike/rust/u3/`.

**Each program runs in a folder of its own, on both programs.** What it writes on the standard output and on the standard error, the number it ends
with, and every file it makes, changes or removes must be the same, on the build and on the checked one:

| what was run | programs | the same, on both builds |
|---|---:|---:|
| the program files of the rungs and of the port | 721 | 721 |
| the programs written inside the rungs' fixtures, with their input and their environment | 338 | 338 |
| the programs of the site | 31 | 31 |
| programs written for what the others leave out: files, folders, time, the console, an `Eval`, native libraries, commands, doors | 41 | 41 |
| generated calls: each built-in with values of every type, each operator between every two values, reads and writes by index, loops | 763 | 763 |
| each error, where nothing catches it | 184 | 184 |
| programs that serve a page, and every byte their visitor receives | 3 | 3 |
| the forge on each declaration of `spike/` | 30 | 30 |
| the meta-court on each declaration of the fixtures | 413 | 413 |
| the forged courts on their sentences: check, world, diagnose, narrate | 452 | 452 |
| tests of Softanza's library, on the shared engine | 48 tests in 2 programs | the same |

(The 48 tests are gathered into two programs, since the library takes the Zig program a minute to compile, and a test gathered so finds some names
changed: 16 of their 1,472 checks fail, the same 16 on both programs. U7 asks the library's tests one by one.)

- **Left out, by name**: the generated calls over which the Zig program crashes or reads memory that is not its own (HF-216, `left.json`); the
  106 programs that load a declaration, which are U4's; and three programs that answer another thing at each run, or do not end.
- **Everything the machine has is reached, or its reason is written.** 365 of its 391 instructions, built-ins and errors are met by a
  program of the comparison. The other 26 are fourteen built-ins of `haro resident` (U4), and twelve instructions that no program can reach
  (`fixtures.json`, `unreached`).
- **Every protection is asked for.** The program is built again with 30 plants, each of which switches one protection off, and each makes the
  comparison fail; with none switched off it is the same (`plants.py`, three minutes).
- **Two faults of the Zig program were found by it and repaired in both programs the same day** (D136 (c)). A list of eight pairs or more, read by its
  key, could miss a pair added later or renamed, and answered the empty text (HF-217). A refusal named a very long float `0f` (HF-218). So the program
  asked first is haro v0.103 with those two repairs, `runtime/v103k`.
- **Changed in the comparison after it was committed**: the courts number 452 and not 456, since the four left out load a declaration; four rung
  programs and nine written by hand are added, for the repairs and for what no program had reached; and the time of six programs
  (`spike/rust/u0/loop.py`) is taken from the whole Rust program, which now reads and compiles them itself.
- **Two runs of one kind wait for each other**, since a program runs at the same path every time; and the visitor of a program that serves waits for its
  sign. Before that, four programs of 2,977 seemed to differ when two comparisons ran at once.
- **What is `unsafe`** stands where the machine meets C, a native library or a counted value: 110 lines in 12 files.
- **The time**, the six programs of U0, the best of seven runs, a whole process less an empty program's; haro v0.103 (Zig) is 1.00, and more is slower:

| | sum | fib | sieve | orbit | money | walk |
|---|---:|---:|---:|---:|---:|---:|
| Rust | 0.52 | 0.54 | 1.00 | 0.67 | 0.62 | 0.47 |

  It loads and compiles faster too: the 48 tests with the whole library take 14 seconds and took 89; the forge and the courts, whose programs are
  small, take 0.82 to 0.98 of the time. Two floats and two decimals had first been answered far from the loop (1.04 and 0.96); they are answered
  before anything else is asked now.
- **The programs that ran before U3 on the first loop** (U0) are run by this machine now, and that loop is deleted.
- **A limit of steps** (RADAR-STEPLIMIT-01) comes with U4, since it is asked on the command line; the place where it counts is in the loop already, where
  `HARO_WATCHDOG` looks at the clock.

## 12. U4, done 2026-12-30: the command line, and what it keeps

`vm/rust` is a program of its own now, `haro.exe`: it runs a file, keeps it, compiles it on a kept library, forges the court a program loads, and
prints a tree, a listing, a layout and a graph. Its comparison (`spike/rust/u4/commanding.py`) was committed before its code (7dc3008). A sequence is
one or more runs of haro in one folder, with files written, changed, damaged or removed between them; what is compared is every byte of both
outputs, the number each run ends with, and the files that are left.

| what is asked | sequences | the same, on the build and on the checked build |
|---|---:|---:|
| a program or a library kept and used again: a file changed, gone, damaged, another build of haro, a full folder | 160 | 160 |
| each command: on a file, on none, on what it cannot read; the limit of steps | 44 | 44 |
| every program of U3 whose first statement is a load, compiled on its kept library | 96 | 96 |
| every program that loads a declaration: the court forged by the program itself, then found forged | 105 | 105 |
| every program of U3 run twice, the second time from what the first run kept | 1,131 | 1,131 |
| `haro call` on the functions of the program files | 424 | 424 |
| `haro graph` on every program of U3 and a tenth of U1's corpus | 2,225 | 2,225 |
| Softanza's library kept, and its tests run on it, each twice, in one sequence | 1 | 1 |
| tests of Softanza's library, one by one, on the kept library | 454 | 432 the same, 14 that answer another thing at each run, 8 that pass the time limit |

- **Left out, by name**: the programs that do not end, or that crash the Zig program (`left out` in each run's own words), and three programs whose
  functions `haro call` cannot run in Zig (`fixtures.json`, `left_out`).
- **Twelve sequences hold answers written by hand**, since the Zig program answers them wrongly or not at all (`fixtures.json`, `differs`): what
  `haro call` prints and how it fails (HF-220), a kept file with a damaged letter in a text, and the limit of steps. Two of these answers were corrected after
  the program had spoken, each a slip of the hand: the empty text that `haro call` says, and which argument stands fourth.
- **Every protection is asked for.** 18 plants, each of which switches one protection off, and each makes the comparison fail; with none switched
  off it is the same (`plants.py`).
- **What a kept library forgets was found by it** (HF-219): 27 programs said another thing on a kept library than compiled whole, in the shared
  haro.exe too. The repair is in both programs (D142), so the program asked first is haro v0.103 with it, `runtime/v103s`.
- **A kept file is summed now.** The Zig program looks at the length and the head of what it kept; a letter changed inside was run as it stood. The Rust
  program compiles again. The two programs keep their files apart, since each names the build that wrote it.
- **A limit of steps** (RADAR-STEPLIMIT-01): `haro --steps 1000000 prog.haro`. A turn of a loop is a step, and a call of a function is one; at the limit the run ends with 1
  and says the line it had reached, `Error (STEP_LIMIT)`. No `catch` and no `finally` of the program sees it. The count is exact, so the same program
  stops at the same place each time. A built-in is no step however long it works, and a program that the program starts has no limit of its own.
- **A program that is given no more memory says so** (HF-221). Three programs are run under sixteen limits of memory, from 16 to 232 MB, and each run does all it was
  asked, or prints what it had to print, says that no memory is left, and ends with 1 (`spike/rust/u4/memory.py`). Before that both programs could die of an access
  violation: the memory library handed out a block that Windows had refused. It is repaired there, for both. The Zig program still ends such a run
  with a panic and 3.
- **A court was changed after it had spoken**: v0.82's reads the files that a kept image names, and it knew one program's way of writing them. It reads both now.
- **`haro twin <file>` is not in the Rust program**: it compares two parsers, and the Rust program has one. `haro twin --own` prints that one's tree. Four
  stages of the guard ask the first form (90, 95, 97, 98), so they go on asking the Zig program.
- **What this unit leaves**: `check`, `census` and the hook come with U5. `resident`, with its limit for each file admitted, and the page's program come after it.
  Eight tools of the Zig program's own building (`time`, `poison`, `usable`, `migrate`, `shadows`, `attrs`, `bench`, `run`) are not written; the
  Rust program says so when it is asked for one. Whether they are wanted is the Principal's to say (HARO-RUSTTOOLS-01).
- **The guard was run on these builds**, before U5: 81 stages of 109 passed. The 28 others: 24, 44, 50, 55, 74 to 84, 87, 90, 91, 94, 95, 97 to 99 and 104 to 108. Nearly all of them ask
  `haro check`, which this unit did not hold; four ask `haro twin` of both parsers. The court of 87 now reads what each program keeps, and passes on both. The 28 were
  run again on the program of U5 and U5b, 2026-12-30: 23 pass, and the five that do not ask what the Rust program does not hold. Four ask `haro twin` (90, 95, 97, 98, the last one
  through `port/ranges.py` too, which reads a tree of the old parser). In 99 the court passes, 81 cases on each build, and its ten plants change the Zig program's own parser; the Rust
  parser's protections are U1's plants. U7 says what becomes of these five at the switch.
- **The time**, measured on a quiet machine on 2026-12-30 with the program of U5b, the six programs of U0, the best of nine runs, a whole process less an empty program's; haro v0.103
  (Zig) is 1.00, and more is slower:

| | sum | fib | sieve | orbit | money | walk |
|---|---:|---:|---:|---:|---:|---:|
| Rust | 0.53 | 0.56 | 1.09 | 0.70 | 0.65 | 0.49 |

  Each is 2 to 9 per cent above the figure of U3. `sieve`, which reads and writes a list by its place and does nothing else, is above the 1.05 that U0 asked for. Whether that
  is so at every run, and what takes it, is still to be looked for.

## 13. U5, written 2026-12-30: the checker

`haro check` in each of its forms, the hook that an assistant runs after an edit, the facts of a program for a recorder, and `haro census`. The code is in
`vm/rust/src/check/`, one file for each thing: the rules that look at the shape of the code, those that look at types and names, what the files of a program
declare together, the words of each rule, the facts, the hook, the report, the census. The program asked first is haro v0.103 as repaired, `runtime/v103v`.

| what is asked | programs | the same, on the build and on the checked build |
|---|---:|---:|
| the programs of the checker's own tests, each as a `.ring` and as a `.haro` file, and those written by hand | 129 | 129 |
| what an assistant's hook gives on the standard input | 42 | 42 |
| every code file of every rung's fixtures, checked in four forms | 452 | 452 |
| every program that loads a declaration | 106 | 106 |
| a program checked on its library kept, and after | 96 | 96 |
| every program of the rungs, the port, the site and U3 with all it loads: four forms, and its census | 1,134 | 1,134 |
| one in three of U1's corpus, each file alone, every rule on | 3,569 | 3,569 |
| Softanza's library checked whole, in two forms | 2 | 2 |

- **Every rule and every closing line of a report is in an answer**, but three, each with its reason (`fixtures.json`, `not_reached`): two that the
  program can no longer say, and the one that is said when the memory runs out, which v0.83's court asks.
- **Left out, by name**: the declarations of the corpus, 51 in that third. A declaration is no program. The Zig program reads one that is named to it through the
  grammar and the lift, which go (D116), and what it then says of it has no use. The Rust program reads it as a `.ring` file. That `haro check` should judge a
  declaration by its court is for after the move (HARO-CHECKDECL-01). And 23 files of the corpus that load another by a full path of this
  machine, since that file changes under the comparison, and 5 that load
  `../../../engine`, a folder that stands beside one build and not the other. And 2 that load Softanza's whole library from another desk's folder: the Zig program does not end
  on them within the limit.
- **Every protection is asked for**: 22 plants (`plants.py`), each of which switches one off, and each makes the comparison fail. At the first run one did not, that `Del` of a map takes any
  key where `Del` of a list takes a place, and a program was written for it (`written.py`, `a-key-of-a-map`).
- **Asked again whole on 2026-12-30**, of a Zig program with the repairs of HF-221 to HF-227: 5,532 sequences, the same on both builds. One answer of the Zig program had
  changed, for the better: a file that could not be read past a `()` has one error now, where it had three (HF-226).
- **The stages of the guard that ask `haro check`** pass on the Rust program (section 12).
- **A fault of the Zig program was found by it**: the explanation under a name alone on its line was printed from memory already given back (HF-222). It is
  repaired there in one word.
- **Changed in the comparison after the code had spoken**: natives that are called as often as each other are compared in the order of their letters, since the
  Zig program lists them in the order of a table; the declarations are left out; and the list of protections was written with the code.
- **What this unit leaves**: `resident`, with its limit for each file admitted, which is section 14, and the page's program, which is U6's.

## 14. `haro resident`, written 2026-12-30: files given to a program while it runs

One program, and each file admitted into it: `haro resident a.haro b.haro --replace c.haro --release Name`, and the same asked by a program itself (`AdmitCode`,
`ReplaceFile`, `AdmitApp`, `AdmitStart` and the seven others). `doc/FROM-RINGPP.md` says what it does. The code is three files: `compile/admit.rs` compiles a file onto the
program that runs, `run/addition.rs` puts what was compiled into it, or takes it out, and `run/resident.rs` is the command, the built-ins, and the thread on which a
file compiles beside the program. The program asked first is haro v0.103 as repaired, `runtime/v103v`, built from 37ddf61.

| what is asked | sequences | the same, on the build and on the checked build |
|---|---:|---:|
| files admitted: what they declare, what they see, each refusal | 25 | 25 |
| files replaced: functions, classes, the objects that stand | 24 | 24 |
| files released | 12 | 12 |
| code that a program admits itself, inside a function, a method, a loop, a `try` | 14 | 14 |
| apps, which show a program the names they export and no other | 7 | 7 |
| an admission compiled beside the program | 8 | 8 |
| harder ones: records, choices, maps, errors, packages, doors, files that are odd as files | 68 | 68 |
| a limit of steps for each file, which the Rust program alone has | 10 | 10 |

- **Every protection is asked for**: 20 plants (`spike/rust/u5b/plants.py`), each of which switches one off, and each makes the comparison fail. At the first run one did
  not, that a class is no ancestor of itself, and a sequence was written for it. After each admission of the harder sequences the program checks itself
  (`HARO_RESIDENT_CHECK=1`).
- **A program held whole**: one running program is given Softanza's library, then 1,033 of the library's own tests, one after the other, and each refused one again as a
  replacement (`spike/rust/u5b/softanza.py`). The two programs print the same 13,732 lines. 104 tests of seventeen other folders print the same too, but for the times
  that a test measures.
- **The time.** The library is admitted in 4.0 s against 44 s. With the 1,033 tests after it, the whole takes 12.6 s against 57.6 s. At its peak the program that holds the library takes 1.4 GB against 3.0 GB. A small file is admitted in 2 to
  30 ms, as before. These were taken while other programs ran, so they are a measure of one program against the other and of nothing else.
- **A limit of steps for each file** (RADAR-STEPLIMIT-01, its second half): `haro resident --steps 100000 prog.haro`. Each file named after the option has that many steps
  of its own, and so has each code that a program admits itself. What a program asks for is no part of its own count. At the limit the top of that file ends, and no `catch` and no
  `finally` of it sees it. On the command line the program carries on with the next file. Where a program asked, its `AdmitCode` raises `Error (STEP_LIMIT)`, which it can
  catch, and it goes on. A host that is named before the option has no limit of its own, and what it admits has one: `haro resident host.haro --steps 50000`. A file that is
  stopped had joined the program already, so what it declared stays; one that is refused changes nothing. The words of `haro` alone name neither limit until
  the switch, since they are compared with the Zig program's.
- **Five faults of the Zig program were found by it**, each by asking the Rust program the same question, and each is repaired there in the fewest lines, with its court (`spike/v103/late`,
  `spike/v103/held`): a class taken in after one that names it as its parent (HF-223); what one file declared, a record, or an answer that may be none, unknown to the
  next (HF-224); a class that is its own ancestor, on which the compiler did not end (HF-225); an empty pair of parentheses as a statement, on which it crashed (HF-226); and names kept in
  memory already given back (HF-227).
- **A sixth fault was in both programs**, and no comparison could see it, since the Rust program was written from the Zig one: an error that left an `Eval` gave back a list
  that a call only held to write into (HF-228). stzlib-haroport found it with a program of 300 failing calls. Both are repaired by the rule that an admitted file followed already,
  with a court (`spike/v103/lent`), a sequence with its answer by hand and a plant (U4's comparison, `lent-in-an-eval`, `lent`).
- **A seventh, in both programs too**: a run named a line that was not the refused statement's (HF-229, D146), found while the site's first page was written. Repaired in both on
  2026-12-31, the same bytes on the 563 programs of `spike/v103/line`, with three plants: `ownline` and `ownbranch` in U2's comparison, `held` in U3's. Since then every
  comparison of this plan asks `runtime/v103x` first, which is main as it stands, where U2 to U5b asked `v103s` or `v103v`. The answer that U4 held by hand for `lent-in-an-eval` is the
  Zig program's own now, so it is no longer written there, and U3's list says why its programs never meet `Error (STEP_LIMIT)`: U4's do.
- **One thing is not the same, and stays so.** When no memory is left while a file compiles, the Rust program says so and ends; the Zig program refuses that file and
  carries on.
- **The code of an app is read by the rules of a `.ring` file**, in both programs. An app written by a `.haro` file's rules is for after the move.
- **Changed in the comparison after it was committed** (62cc97a, 90 sequences): the harder sequences and the limit were added; the program asked first is the one with the five repairs; the
  list of protections was written with the code; and two kept files whose names differ in numbers alone are compared as one, since they were taken for each other.
- **What this unit leaves**: nothing of its own. The page's program comes with U6.


## 15. U6, written 2026-12-31: Linux, the Raspberry Pi and the browser

The Rust program, on the three other places where haro runs. Nothing of the language changes from one to the other: what differs is how a program is linked, what a file and a
folder are, and, in a browser, how a program waits. The code of this unit is small beside the others: `page.rs` is the page (278 lines), `tools/link.py` and three
scripts are the linkers, `build.rs` names what each target is linked with, and the rest is a line here and there where a file, a command or a thread is asked for.

| the target | the program | what it holds of its own |
|---|---|---|
| Linux, `x86_64-unknown-linux-gnu`, for glibc 2.28 and later | one file, 5,546,128 bytes | nothing: it asks the system's C library, as the Zig program does |
| 64-bit ARM, `aarch64-unknown-linux-musl`, for the Maqeen box | one file, 5,136,136 bytes, that opens nothing | its C library, with the `Sin` family |
| the browser, `wasm32-wasip1` | 1,630,285 bytes, 633,434 as a page receives it | its C library; no reader of `.ring` files, as before |
| the browser, with the engine's forty modules | 4,334,092 bytes, 1,381,992 as a page receives it | the forty, compiled by Zig (HARO-RUSTWEB-01) |

- **The comparison** (`spike/rust/u6/away.py`) gathers on Windows the programs and the sequences of U3 to U5b, 7,991 of them, writes them into one file, and runs them where the target
  is: in WSL's Linux as a user who can write nowhere else, in Node behind the interface a page uses, and on a board. The board is QEMU's Raspberry Pi 4, started with one program of
  its own (`vm/rust/examples/board.rs`) that reads the programs from its memory card and writes each answer back. The Zig program of the same target is asked twice first; what it
  answers differently each time is left out, by name.

| what is asked | Linux | the Raspberry Pi 4, emulated | the browser |
|---|---:|---:|---:|
| the machine (U3) | 2,981 | 2,037 | 2,228 |
| the command line and what it keeps (U4) | 4,202 | 1,413 | 2,128 |
| the checker (U5) | 623 | 621 | 622 |
| `haro resident` (U5b) | 168 | 158 | 168 |
| all, and the same on the build and on the checked build | **7,974** | **4,229** | **5,146** |

- **On Windows every unit was compared again**, since its files are shared: U1's reading and U2's 10,828 programs, U3's 2,987 programs, 4,215 sequences of U4 (all its kinds but `library`),
  5,539 of U5 and 168 of `haro resident`, on both builds, with no difference.
- **What each target is not asked** is in `spike/rust/u6/fixtures.json`, with its reason: `.ring` files, commands and the web's server in a browser; on the board the
  programs that run for long, those whose input comes a part at a time, and two that wait on a clock which the emulated board's kernel does not give (HF-231).
- **Three places where the Zig program's page falls short**, and the Rust page answers as every other build does: it reads no file once the program has gone into another folder; it
  admits no file from there either; and it never stands on a kept library, since it reads the library a second time by another name of the same file. There the Rust page is
  compared with the Zig program of this machine.
- **Two mistakes of the Rust page were found by the comparison, and repaired.** A page's positions are 32 bits wide, and an index of 64 bits was cut to fit:
  `vAll[9007199254740993]` answered the first item. And after `ChDir` a file was still named from the first folder, so one file could be admitted twice. A program of
  indexes was added to U3's by hand for the first (`spike/rust/u3/cases/indexes.haro`).
- **One fault was in both programs**: `haro check` said nothing of a program that stands in the top folder of a disk (HF-232). It is repaired in both, with a court.
- **`haro resident` in a page** compiles each file on the program's own thread, since a page has one. `AdmitStart` says there that no thread is started, as before.
- **Every protection is asked for**: ten plants (`spike/rust/u6/plants.py`). Seven are of the page and are caught by v0.100's court, two by the comparison, one by the court of
  the top folder.
- **The page's build has a profile of its own**, `page`, which asks for a small program: 96% of the Zig one's size as a page receives it. It is no slower for it, and on five
  programs of U0 it takes between 0.32 and 0.62 of the time of the Zig page, the best of two runs in Node.
- **The courts of each target**: v0.100's in a page (34 of 34, with the engine) and v0.83's (12 of 12). The court of `Sin` and its family
  (`spike/v103/musl/court.py`) passes on Linux and on the board, 223 answers and v0.103's 23 cases on each of the four builds. The court of the top folder passes on the
  Zig program and on both builds of the Rust one. These two need WSL, so they stay outside the guard, which runs on Windows.
- **AICHA-BOXDATA-01**: the program for the box holds its C library, and that C library opens no other. `LoadLib` refuses there by name, `Error (R38)`, which a program can catch, and the program goes
  on; the Zig program opened the library without placing its pointers and crashed at the first call. `spike/rust/u6/library.py` asks both, with a library of three names made for it. On a Linux with glibc a library opens
  as on Windows. What the box needs from a library is compiled into its program, as the browser's forty modules are, or asked of a haro built for a system with glibc.
- **macOS is written and not run.** `build.rs` links it as the Zig program is linked; the target was not downloaded, and no Mac is here. It is compared when one is, as the
  release's macOS build is.
- **Three targets were downloaded** by rustup 1.99.1 on the Principal's "Yes, download", from `static.rust-lang.org/dist/2026-10-15`, under Rust's own licences (MIT or Apache 2.0):

| file | bytes | SHA-256 |
|---|---:|---|
| `rust-std-1.99.1-x86_64-unknown-linux-gnu.tar.xz` | 31,563,228 | `109b074225bf5b9ea3820890876bfdf4ed161adbfaf94b2b4b5984c85ee5d958` |
| `rust-std-1.99.1-aarch64-unknown-linux-musl.tar.xz` | 31,162,764 | `2f3eb0d0610e2b7f6b2121d106e2490ac648decfa0c09b30873bdfc60de6c1ab` |
| `rust-std-1.99.1-wasm32-wasip1.tar.xz` | 24,470,880 | `d498fbff3fd032f2f5fabc299e5cbf7bc9d64abac6e389fc1a315b69821b48c4` |

- **What this unit leaves**: macOS, for the first Mac; and the forty modules in Rust, which stzlib's move gives. `vm/rust/tools/web_engine.py` compiles them from the same Zig sources
  as the Zig program's page until then, and a page does not see the difference.

## 16. U7, written 2026-12-31: Softanza's own tests on both programs

Softanza's library brings 5,821 test files, and its desks run them on the shared `haro.exe` every day. Each was run on that program (v0.97.6) and on the Rust one, at stzlib
1586e3dd5, and what the two printed was compared (`spike/rust/u7/sweeping.py`). A test runs in its own folder of a copy of the library that belongs to the program, on the library kept
once, with nothing of the person's screen, speakers or camera in its engine. 151 files are left out, each with its reason (`spike/rust/u7/fixtures.json`).

| 5,670 tests asked | tests |
|---|---:|
| the two print the same, the first time | 5,317 |
| the same, asked again with the time and the memory it needs | 41 |
| the same but for what changes at each run: a time, a random value, the speed of the graphics card | 303 |
| only the Rust program has time or memory enough | 3 |
| another verdict on v0.103, in Zig and in Rust: the decimal named below | 1 |
| the graphics library stops all three programs at the same place, and prints their addresses | 1 |
| neither ends in four minutes: not compared | 4 |

- **No wrong answer of the Rust program was found.** Of the 353 tests that parted or did not end the first time, each was read or asked again until its reason was known; 4 end on neither program in four minutes, and are not compared.
- **The checks the tests count themselves**: 1,672 of them do, 41,781 checks in all, and the two programs give each the same verdict but where a line above says why.
- **The time of all of them**: 11,060 s on the shared program and 5,671 s on the Rust one, each test a process of its own. The most memory one test held: 3,857 and 3,618 MB.
- **How a difference is settled.** The test is asked again, of both programs at once, and of the Zig program of main too, which is the version the Rust one is: that tells a difference
  between v0.97.6 and v0.103 from a fault of the move. Then each is asked twice, which tells a number that changes each time (a time, a random value, the speed of the graphics card) from
  one that a program holds to. A plant changes one number in one answer of each of eight kinds, and all eight are seen.
- **Three things the Rust program did slowly or held were found by it, and are repaired** (HF-233): a call into an engine library took 6 microseconds, a program that loads an absent file was
  refused after 34 s on the whole library, and 726 MB stayed with a program after it had compiled the library. Now a fifth of a microsecond, 5 s and 212 MB. No comparison of answers could
  see them, since every answer was right: a sweep keeps the time and the memory of each run for this.
- **What the desks' own files say to the Rust program** (`spike/rust/u7/estate.py`): it was given every `.haro` file of the 14 repositories that track some, beside the shared program. No file
  that passed `haro check` fails on it. It adds a warning, that a function takes a built-in's name (`haro/builtin-replaced`), 11 times: marbooha 5, maqeen 4, zindara 1, aicha 1.
- **A whole-number built-in given a decimal** is refused from v0.98 on (D126), so by the Rust program too. The shared program notes each such call in a file when it is asked to
  (`HARO_WHOLE_LOG`). Softanza's tests gave three, all in one file, `stzModelFile.haro`, whose line 278 divides with `/`: one test, `model_file_shape`, passes on v0.97.6 and fails on v0.103.
  With `Integer(...)` on that line it passes on both, 37 of 37 (HARO-MODELFILE-INTEGER-01, sent to stzlib-security). The first run had not named it: it stops a test at 60 seconds, and this one took 49
  alone and more beside others.
- **Every comparison was made again after the repairs**, on both builds, with no difference: 2,987 programs of U3, 4,216 sequences of U4 with the whole library among them, 5,540 of U5 and 168 of
  `haro resident`; and, on the new builds for Linux and for a page, 586 and 195 of U6's.
- **The guard, whole, with the Rust program as the one judged** and its two pages as the browser's: 104 of 109 stages pass, in 693 s. The five that do not are those section 12 names (90, 95, 97, 98 and 99):
  they compare the Zig program's two parsers, or plant a fault in its source. At the switch they go on asking the Zig program for as long as it is kept, and leave with it.
- **The time, on a quiet machine**, the best of nine runs, a whole process less an empty program's; haro v0.103 (Zig) is 1.00, and more is slower. The seventh program calls an engine library three
  million times. `sieve` was above 1.05 in section 12's table, taken beside other work; it is not:

| | sum | fib | sieve | orbit | money | walk | engine |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rust | 0.56 | 0.56 | 0.96 | 0.70 | 0.64 | 0.50 | 0.89 |

- **What this unit leaves**: macOS, for the first Mac; and the switch, on the Principal's own word, before the other three repositories (D148, 2027-01-01). What it changes for a desk is what v0.98 to v0.103 changed:
  a decimal refused where an integer is wanted, and warnings of `haro check`. It needs a count again on the day, on the version the desks run then, and a notice to every desk.

## 17. The switch, done 2027-01-01: the shared haro.exe is this program

Since 2027-01-01 08:29:50 the `haro.exe` that every desk of this machine runs is Haro in Rust, v0.103, built from haro d7001c6, at the same path. Its checked build and haro.wasm changed with it
(D149). The three files of v0.97.6 stay beside them, and one command puts them back; both directions were tried on a copy first.

- **The one line of Softanza that v0.98 refuses** was repaired by its desk on stzlib's main before (bda56d56e). Seven more tests of that desk pass on both programs.
- **Every repository again, by `haro check`**, on the program that was installed: no file that passed fails. Softanza's library whole, at 62e860df7: nothing that was named is gone, and 15 lines are newly
  named as errors. They are faults of today, which stop v0.97.6 too where a program reaches them; their desk has the list.
- **The tests of the desks, on both programs**: 239 of Softanza's (system, security, the application server, the reactive part, Testoor), with no wrong answer, in 989 s on v0.97.6 and 397 s on this
  one; Aicha's 28 guards, where one line of `a7_ear` is refused (INTEGER_EXPECTED) and the 27 others pass; ten of Gobrar's with the same counts. Radar's own desk compared 13 outputs, the same.
- **The guard asks the Zig program what only it can answer.** Stages 90, 95, 97, 98 and 99 compare two parsers or plant a fault in the Zig source. They take that program from `runtime/v103x`, or from
  HARO_ZIG and HARO_ZIG_TWIN, and judge the Rust one for the rest.
- **The guard on the shared path, after the switch**: 109 stages owned, 109 run, 0 failed, in 618 s on four lanes, with nothing named but the page that holds the engine (stage 106). A sentence edited in a declaration's court is judged in 14.8 ms, and a court compiled from nothing in 33.0 ms, under its ceilings of 50 and 150.
- **What a desk sees**: a built-in that counts takes an integer (INTEGER_EXPECTED), `haro check` names more, a program starts and runs faster, and a kept library is kept again once.
- **What is left**: macOS, for the first Mac; a release built from this program, and the site's haro.wasm with it; the forty engine modules of a page, built from Rust too (HARO-RUSTWEB-01); and
  the removal of the Zig program, when the Principal asks for it.

### What the comparisons leave out since v0.105

The Zig program is frozen at v0.103, and the language goes on in this one, so each comparison names what it no longer asks of both (2027-01-01, D151):

- **Reading** (`spike/rust/u1/reading.py`): a file that writes `of` is counted apart. 28 of 4,652 files of the corpus do, and give another tree or are laid out where they were refused.
- **The resident** (`spike/rust/u5b/residing.py`): seven of the 168 sequences do not compare how many instructions ran. An attribute written in its class takes one instruction fewer.
- **The checker and the machine** (U3, U5): v0.105 was compared with v0.104, the last version before it, and no longer with Zig. HARO_ZIG, HARO_ZIG_CHECKED, HARO_RUST_FAST and HARO_RUST_CHECKED name the
  two programs. A version after this one is compared so too, with the version before it.
- **A taken draw** (U3): `taken.ring` made every name that one seed draws, and the seed came by a variable which v0.106 no longer reads (D152). The cases T03 and T04 of `spike/v84` hold it. Six of v0.96's cases went with it: four are given a clock, which no version before can be, and two were about the variable. Two programs of v0.62 load a declaration since v0.104, and their court asks them.
