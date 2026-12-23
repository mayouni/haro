# Haro v0.94 -- an `Eval` follows the rules of its file, and `haro version`

HARO-EVAL-RULES-01 (found writing v0.89) and HARO-VERSION-01 (asked by stzradar for the public release). Fixtures first (`fixtures.json`,
`court.py`, haro f3bf8fe), the code second, this note third. The plants are `plants.py`. The desk's readings are D117.

| line | what | cases |
|---|---|---|
| E1 | in a .haro program, the text given to an `Eval` written in a .haro file is read and run by a .haro file's rules: no value changes type unasked, a comparison gives a boolean, numbers are exact, a choice equals no text | F01 to F04, F10, F11, F13 |
| E2 | `else` resolves a maybe in it | F05, F12 |
| E3 | what Haro's parser does not read in it is refused in its words, as the file's own text is; an error of the `Eval`, so a `try` catches it | F06 |
| E4 | an `Eval` written in a .ring file is read and run as that file is, in a .haro program too | F07, F09, F14 |
| E5 | a program that begins with a .ring file is as it was, the .haro libraries it loads included: the text it gives them is its own | F08, K03 |
| E6 | `haro version`, `haro --version`: the version and the commit it was built from | V01 to V03 |

**Why E5.** The first build of this rung followed the file of the `Eval` alone. stzlib's conditions are evaluated in its .haro files and
written in its users' .ring programs, `:CS = FALSE` in them; `ring_run.py`, 325 of stzlib's .ring tests on both builds, showed one answer
0 0 0 0 0 for 1 0 1 0 1 with no error, and one stop on `TRUE`. F08 had asked for that and was changed, as its file says.

**How it is built.** The VM keeps, for each `Eval`'s code past the program's own, where it stands and by whose rules it runs (`eval_spans`);
`strictAt` asks it. The kept-`Eval` key holds the rules too, since one text may be asked for from both kinds of file.
`vm/src/version.zig` holds the version; the court reads it against the latest `spike/vNN`, so a rung that forgets it fails.
