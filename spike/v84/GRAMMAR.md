# Haro v0.84 -- TempName drawn afresh, and hex and exponent literals

Fixtures first (`fixtures.json`, `court.py`, haro a8d79c5), this note second, the code third. The court is `court.py`; the plants are
`plants.py`. Two rows answered: HARO-TEMPNAME-01 (stzlib-haroport) and HARO-HEXFLOAT-01 (stzlib-rust).

## TempName

`TempName()` answers a path in the temporary folder that nothing holds, for a program to write a file at.

**What it did.** It drew from one generator with one fixed seed, so every process drew the same names in the same order, and it
tried a hundred of them. Each run that wrote at a name and left it there took that name from every later run. On this machine the
temporary folder held exactly 100 `ringtemp` folders, the first hundred names of the fixed seed; the hundredth try then answered a
taken name, and `Write` to it failed (R35) -- `meta/pycodegraph` stopped at its line 136 on stzlib's main for this reason.

**The rule now.**
- The draw is seeded once in each process, from the clock and the process: two runs draw different names.
- A name is free only when nothing is there. A file, a folder, or a path that could not be asked about is taken.
- When the hundred names drawn are all taken, `TempName` raises `TEMPNAME_TAKEN` and names the folder, instead of answering one.
- A test that must make two runs draw alike gives both one clock, with a `SEED` (`haro --standins`, v0.106, D124 (d)). Until then the
  variable `HARO_TEMPNAME_SEED` did it, which no haro reads any more; `plants.py` here switches off protections of the Zig program, which did.

## Hex and exponent literals in a .haro file

The spellings are this desk's, under D84; they follow D64, the number rules of v0.52.

- **A hex literal is an exact integer**: `0xD800` is `55296`, an `i` name holds it, it equals the integer it writes. Digit separators
  read (`0x1_F` is `31`). One past 64 bits is refused, as any integer literal past them is. Before, it was a float: `0xD800 = 55296`
  raised NUMBER_MIX.
- **An exponent literal** -- `1e3`, `1.5e-3`, `2E3` -- is read by the rule every number literal follows. Without `f` it is exact:
  an integer when it is written without a point and its exponent is not negative (`1e3` is `1000`), otherwise a decimal (`1.5e3` is
  `1500.0`, `1e-3` is `0.001`). With `f` it is a float (`1e300f`, `6.62607015e-34f`). An exact value past its digits is refused, and
  the refusal gives the float spelling: `1e300` -- "written as a float it is 1e300f". Before, `1e300` was read as a name (R24),
  `1.5e3` as `1.5` followed by a name, and `1e-3` as a name minus 3.
- **In a .ring file** a hex literal is the number it was, and an exponent literal is refused by name: Ring never read one as a number.

The grammar's `number` gained one form, the exponent (`vm/vendor/tree-sitter-ring/NOTES.md`); the parser was regenerated with
tree-sitter 0.25.10, which first regenerated the unchanged grammar byte for byte. `vm/src/numlit.zig` turns a .haro file's hex or
exponent literal into the plain digits every reader of a literal already reads.

## Counted before

On stzlib's main, 24 lines of hex in code, in 4 `.haro` files (`Char(0x..)`); no exponent literal in code on this machine (12 lines
of the exponent's shape stand in long texts). `haro check` on stzlib's 37 `.haro` files that hold a hex literal reports the same on
v0.83 and v0.84.

## The court

19 cases on haro and its checked build, the same bytes on both: 4 of TempName, 6 of hex, 9 of exponents. On v0.83, 6 of 19 passed --
E08 among them only because `1.5e3` was read as `1.5` and a name, and `1.5` reached the letter check.

## The plants

`plants.py`: no seed per process (T01); the seed variable not read (T02); a taken name answered when the hundred are taken (T04); a
.haro literal read as written (H01, H02, E01 to E04, E06, E07); a .ring file reading an exponent as a number (E09); a point lost in
`1.5e3` (E02); the float spelling left out of the refusal (E05); a hex literal past 64 bits wrapped (H05).
