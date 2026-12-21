# Haro v0.88 -- `x++` and `x--` end their statement

Fixtures first (`fixtures.json`, `court.py`, haro 5cb303c; the change ec0e360), this note second, the code third. The court is `court.py`; the plant is
`plants.py`; `tree_sweep.py` reads every file's tree on the old build and the new. One row answered: HARO-PLUSPLUS-01, found from
stzlib-general's probe of 2026-12-20, which Central routed as HARO-NUMBERFORMS-01 (b). The decision is D110; the spelling is this
desk's (D84).

**What it did.** `iN = 2 / while iN <= 5 / ? iN / iN++ / end` was refused, and `if iN = 0 / iN++ / else ... end` passed `haro check`
and then stopped at run time on R24, "Using uninitialized variable: else". The grammar's scanner turns a word that lowercases to `to`,
`in`, `from` or `step` into a name, so that `to = 5` is an assignment -- and `iN`, in any file, is such a word. Every rule that takes
a name took that one, except the two postfix rules. So `iN++` had no postfix reading, and the parser read the two `+` apart and took
the next line's first word as the operand of the second: `iN + +else`. A name that is no keyword in any case -- `nN`, `iCount` --
always read right, which is why most of the estate's 1,231 `++` and `--` at a line's end ran.

**The rule now.** `x++` and `x--`, as a statement, end there, wherever they stand -- a while's or a for's last line, before `else`,
before `end`, at the top level, in a function -- in a `.haro` file and in a `.ring` file, whatever the name. As a value, `iA++` is as
before: it gives the new value. `1 + +2` is still 3. `iN += 1` and `iN = iN + 1` are as before.

**What reads it.** No statement is refused that ran before. Of 8,887 `.haro` and `.ring` files on this machine (stzlib main
66cd931e9, the others at HEAD), 8,882 parse to the same tree; the 4 that differ are the prose header of two declarations
(`f_v08.haro`, `f_v10.haro`, each in two checkouts), which no compile reads; 1 neither build reads.

**Found beside it.** A kept image does not say which parser compiled it: a run with `HARO_PARSER=own` writes the image, and the next
run on the old pipeline uses it, so the two cannot be compared on a file without `HARO_NOIMAGE=1`.
