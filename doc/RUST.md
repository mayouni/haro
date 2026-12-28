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
| U6 | the other targets: Linux, macOS, the browser | each target's own court |
| U7 | a sweep of stzlib's guards, then the switch | the Principal's word, after the other three repositories have moved |

- **The interface with the engine does not change**: `rpp_init`, `rpp_abi_version` 3. Every library loads as it is.
- **The speed asked of it**: on the programs U0 names, no more than 5% slower than the Zig build, the best of repeated runs.
- **A limit of steps** (RADAR-STEPLIMIT-01), chosen by whoever runs a program an agent wrote, is measured in U0 with the loop and written in the
  Rust machine alone. It is off unless asked for.
- **The targets to add** are downloads of rustup, recorded as the download rule asks: `x86_64-unknown-linux-gnu`, `aarch64-apple-darwin`,
  `wasm32-wasip1`. `zig cc` stays as the C compiler and the linker: a tool, not Zig code.
- **The Zig is deleted last**, after the Rust program has served every desk.

## 6. The date

The engine's desk measured 850 Zig lines an hour, checks included, on its first four groups; it had proposed April 2027 and was done on
2026-12-12. Neither figure describes a compiler. Writing is the short part: at this desk's speed, about an hour and a half for the whole. Reading
the differences, the builds, the guard (23 minutes a run) and the sweeps are the long part, and they are not measured yet. **U0 and U1 give the
rate, and the date is proposed from it.**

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
