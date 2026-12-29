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
| U6 | the other targets: Linux on x86-64 and on 64-bit ARM (`aarch64-unknown-linux-musl`, static, for the Maqeen box: MAQEEN-FIRSTBOX-HARO-01), macOS, the browser | each target's own court; on Linux without glibc, `Sin` and its family answer from the C library the program holds, as the Zig program does since D139 (`spike/v103/musl/court.py`, which starts an ARM build on an emulated Raspberry Pi 4) |
| U7 | a sweep of stzlib's guards, then the switch | the Principal's word, after the other three repositories have moved |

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
| to do, U4 and U5 | the command line, kept images and libraries, the forge, the checker: 13,000 lines | 3 hours at U1's rate, 6 at half of it |
| to do, U6 and U7 | the other targets, the sweep of stzlib's guards | not measured |

- **Half of U1's rate is counted on, not U1's rate.** A tree is compared file by file in seconds; a compiler and a machine hold far more that
  hangs together, and the whole forge takes 23 minutes a run.
- **Twenty-one hours of work were three days, and the date gave twelve**, since the desk works when it is called, and U6 waits for the engine's forty
  modules in Rust for the browser.
- **Looked at again after U2, 2026-12-29: the date stays.** The compiler, the first unit of the hard kind, went at 1.7 times U1's rate, so the counted
  half is safe. The machine is the next hard one, and what it gives a program is asked by the courts, which are slower to run than a listing.
- **Looked at again after U3, 2026-12-29: the date stays.** The machine was the last of the two hard ones. What is left before the browser is the
  command line and the checker, then the other targets.

## 7. What was asked: HARO-RUSTMOVE-01, one row with parts; RULED whole (D136)

- **(a) The way**: a second, whole program compared border by border (section 3). Recommended: yes.
- **(b) The start**: U0 and U1 now; the switch stays last of the four repositories. Recommended: yes.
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
| the program files of the rungs and of the port | 720 | 720 |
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
