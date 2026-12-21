# tree-sitter-ring, vendored

The Ring grammar: `ysdragon/tree-sitter-ring` by Youssef Saeed, MIT
(`LICENSE` travels with it). `tree-sitter.json` says 0.2.0, which is not the
release tag; the copy here postdates the v1.1.1 fix, as the re-measurement
below was made on it. It
is the front end of `rnxc` -- every Ring source file the compiler reads
goes through `src/parser.c` and `src/scanner.c` here.

`SHA256SUMS` records every file; `tests/run-all.ps1` checks it on every
run under the gate `vendored grammar`, needing no network and no compiler.

Grammar findings reported upstream and their outcome are in
[`upstream/tree-sitter-ring-notes.md`](../../upstream/tree-sitter-ring-notes.md):
issue #2 was fixed by Youssef in `287afffb`, shipped as v1.1.1, and
re-measured here (wrongly rejected files 18 -> 11 across 10,233).

**The grammar is a lens, never the judge.** It locates spans and structure;
whether a program is valid Ring is decided by the oracle running it.

## Haro's change: one spelling per keyword (2026-11-06, HARO-SURFACE-01)

Haro no longer carries the grammar as Ring has it in one respect: `keyword()` is the lowercase word, exactly, where it was `ci()`, every case. A
`.haro` file is read with that grammar as it stands; any other file is read as Ring reads it, because the Haro VM's lift lowers its keyword-shaped
words before the parse is kept (`vm/src/lift.zig`, `ring_keywords`). `src/` was regenerated with tree-sitter 0.25.10 -- the version that made the
copy before it, which regenerating the unchanged grammar reproduced byte for byte. The author's ruling and the measurements: `spike/v41/GRAMMAR.md`.

## Haro's change: an exponent literal (2026-12-03, HARO-HEXFLOAT-01, v0.84)

`number` gains one form, `[0-9](_*[0-9])*(\.[0-9](_*[0-9])*)?[eE][+-]?[0-9](_*[0-9])*[fF]?` -- `1e3`, `1.5e-3`, `2E3`, `1e300f` --
which until then lexed as a name (`1e3`) or as a number and a name (`1.5e3`), and `1e-3` as a name minus 3. A `.haro` file reads it
by D64 and a `.ring` file refuses it by name (`vm/src/numlit.zig`). `src/` was regenerated with tree-sitter 0.25.10 (release
tree-sitter-windows-x64.gz, 5,413,120 bytes, sha256 c940b471683b9cd89b9efbe8697e14b5244cc09d2e2b889d04c9c76eea1a8db3), which first
regenerated the unchanged grammar byte for byte. `spike/v84/GRAMMAR.md` has the rule.

## Haro's change: a demoted name takes `++` and `--` (2026-12-21, HARO-PLUSPLUS-01, v0.88)

The scanner demotes a word that lowercases to `to`, `in`, `from` or `step` into a name (`_demoted_ident`), and every rule that takes a
name took it -- except `postfix_expression` and `_stmt_postfix_expression`. So `iN++` had no postfix reading, and GLR read the two `+`
apart with the next line's first word: `iN++` then `else` was `iN + +else`. Both rules now take `alias($._demoted_ident, $.identifier)`.
`src/` was regenerated with tree-sitter 0.25.10 (runtime/tools/tree-sitter.exe, sha256 742f962b7ba2c50c...), which first regenerated
the unchanged grammar byte for byte. `spike/v88/fixtures.json` has the cases.
