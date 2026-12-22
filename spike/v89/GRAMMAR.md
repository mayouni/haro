# Haro v0.89 -- named arguments and defaults

S1 of `doc/SYMBOLS.md` (D111 (b), ruled 2026-12-22), which carries out D4. Fixtures first (`fixtures.json`, `court.py`, haro d33a2e7), this
note second, the code third. The court is `court.py`; the plants are `plants.py`.

    func FindNext(ptSub, piStartingAt = 1, pbCaseSensitive = true)
        ...
    end

    iAt = FindNext("x", StartingAt: 5)
    iAt = oText.FindNext("x", CaseSensitive: false, StartingAt: 5)

| line | what | cases |
|---|---|---|
| N1 | an argument may be given by its parameter's name -- without `p`, its type's letter and a vector's letter of its elements: `piStartingAt` is StartingAt, `pviPos` is Pos -- spelled as it is declared | F01, F02, F20 |
| N2 | positional arguments come first (POSITIONAL_AFTER_NAMED); named ones follow in any order; each parameter once (ARGUMENT_TWICE) | F07, F08, F11 |
| N3 | a name the function has not is UNKNOWN_NAMED_ARGUMENT, and the words list the names it has; two parameters of one name are named by neither (ARGUMENT_AMBIGUOUS), and their function runs by position as before | F05, F06, F22 |
| N4 | a parameter may have a default; one without must be given (ARGUMENT_MISSING, naming it) | F01, F09, F10 |
| N5 | **a default is a literal**: a number, a text, `true`, `false`, `[]` or `[:]`, of its parameter's type; a vector or a map is made new at each call | F03, F04, F18, F19 |
| N6 | arguments are evaluated in the order they are written | F13 |
| N7 | a call of a function the compiler knows is refused when compiling; one found when the program runs -- a method, `call tF(...)`, an `Eval` -- raises the same code with the same words | F02, F06, F08, F10, F16 |
| N8 | constructors, `super`, a class's own method called bare, a brace's call, a record built by its fields' names | F12, F15, F25 |
| N9 | a `.ring` caller gives its arguments by position, and a default fills what it leaves out | F17 |
| N10 | a built-in, and a function of a `.ring` file, take their arguments by position | F21 |

**The desk's readings** (D84, delegated). *A default is a literal*: SYMBOLS.md says "written in the header with `=`" and shows `1` and
`true`; read so, a call that leaves an argument out runs nothing the reader does not see, and needs no order between defaults. *A
parameter without a default may follow one with*: a name reaches it. *A call by position of a function without defaults keeps R19 and
R20* (K02): the new codes are of the new forms. *A capital before `:` where an argument begins is a name*: a value's name begins with a
small letter in a `.haro` file, so `F(iA:5)` stays the range it was (K01) until S3 writes it `1 to 5`.

**How it is built.** The token pass (`lift.zig`) blanks `StartingAt:` and `= 1` for the grammar, keeping their places: no grammar rule
changes, and every byte offset is the file's. A function's signature is one text constant, named by a `sig` word that stands just before
its code, so a kept image, a kept library and a resident program carry it with nothing added to their tables (image version 9). Where an
argument goes is decided by one function, `place` in `vm/src/sig.zig`, which the compiler asks for a call it knows and the VM for a call
it finds.

**A precaution no case reaches.** Where a call names an argument or leaves one out, the compiler infers nothing of the function's
parameters (`promoteCallArgs`). Switched off, every case still passed and six programs written to need it answered the same: the VM asks
each value's tag and lets go what it overwrites. It is kept, since a wrong inference is the unsafe side, and it is no plant.

**Found beside it, and fixed.** *A long `+` chain in a `.ring` file's `return` was read by the rules of the file compiled before it*: a
re-read piece kept the last file's name, so `"x-" + p[2] + " " + len(p)` raised NO_COERCION in a `.ring` file and named the wrong file
(F29). *An `Eval` was not given the token pass*, so `print` and a map literal in its text were refused or misread; it is now read as a file
is (F30).

**Found, and left.** *An `Eval`'s code in a `.haro` program runs by a `.ring` file's rules*: `Eval("return 'a' + 1")` gives `a1` where the
file refuses it, although D54 has an eval read by its program's root (HARO-EVAL-RULES-01: closing it refuses what runs today, so it is
counted on the estate first). For that reason an `else` in an Eval's text is refused by name: a missing key reads as `""` there and the
`else` would never be taken. *`haro fmt`* prints a `.haro` file without its definitions' `end`: it was not taught the forms of v0.55 to v0.58.
