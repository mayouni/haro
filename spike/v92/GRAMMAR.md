# Haro v0.92 -- a range is written `1 to 4`

S3 of `doc/SYMBOLS.md` (D111 (d), ruled 2026-12-22). Fixtures first (`fixtures.json`, `court.py`, haro 8e71658), this note second, the code
third. The courts are `court.py` and, for the converter `port/ranges.py`, `ranges_court.py`; the plants are `plants.py`. The desk's readings
are D115.

| line | what | cases |
|---|---|---|
| R1 | `a to b` is the range from a to b, wherever a value stands: an argument, an index, a list's item, a `for ... in`; down when b is less, letters too | F01, F03, F04, F06 |
| R2 | its ends are whole expressions of arithmetic: `1 to n - 1` ends at n - 1; `=`, `and`, `else` stand outside it. `1:n - 1` was (1:n) - 1 | F02, F05 |
| R3 | a `for`'s own `to` is as it was, `step` with it | F03 |
| R4 | a range has two ends: `1 to 2 to 3` is refused | F07 |
| R5 | `haro check` names each range written `1:4` in a `.haro` file, with what it becomes, as a note (haro/old-range); it runs as before | F08, F09, K01 |
| R6 | a class's parent is written with `from` and nothing else, whatever the class holds | F14, F15 |

**The two halves of S3** (D111 (e)). What the estate has none of is refused now: a parent written with `:` or `<`. v0.55 refused it where
the class held a method and passed it where it held none, so D111's own table, which said the two forms were accepted, was right of an empty
class only. What the estate has is not: 75 ranges written with `:` (stzlib 74, in 14 files). They run, are named by `haro check`, and are
refused by a later version once no repository writes one.

**`port/ranges.py`** converts a tree: from the parse tree, so a map's key, a name of an argument or a symbol is never taken for a range; with
parentheses where the old tight `:` stood beside arithmetic; and what it writes is read again and must be the same tree. On a copy of stzlib
it converts the 74 in 14 files, none refused.

**How it is built.** The token pass gives the grammar `<<` for the word, a token that binds where a range should, and puts the word back in
the text the compiler holds; `opText` tells the two apart. No grammar rule changes, and no offset moves.
