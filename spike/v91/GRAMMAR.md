# Haro v0.91 -- choice types

S2 of `doc/SYMBOLS.md` (D111 (c), ruled 2026-12-22). Fixtures first (`fixtures.json`, `court.py`, haro 110a01a), this note second, the code
third. The court is `court.py`; the plants are `plants.py`. The desk's readings are D114.

    choice Direction
        Up
        Down
    end

    func Move(pkDir of Direction = Direction.Up)
        ...
    end

    Move(Direction.Down)
    kDir = Direction.Named(tGiven) else Direction.Up
    for kOne in Direction.Values()

| line | what | cases |
|---|---|---|
| C1 | `choice Name`, one value a line, `end`: each a name beginning with a capital, once; a choice holds one value at least; two files may not give one name two sets | F01, F18-F22 |
| C2 | a value is written with its choice's name; one the choice has not is refused when compiling (CHOICE_VALUE_UNKNOWN), and the words list the ones it has; the choice's name alone is no value | F01, F02, F31 |
| C3 | a value equals a value of its own choice. Compared with a text it is TYPE_MISMATCH, with a value of another choice CHOICE_OF_ANOTHER; it has no order, joins no text (NO_COERCION), is no `t`, no map's key, and `Find` meets it with nothing but itself | F03, F16, F17, F29, F30 |
| C4 | a parameter `of` a choice, lettered `k`, takes its values: CHOICE_EXPECTED, CHOICE_OF_ANOTHER; `of` a choice no file declares is CHOICE_UNDECLARED | F04, F23, F27 |
| C5 | a text given to it **by a `.ring` caller** becomes the value it names, case ignored, or CHOICE_UNKNOWN; in a `.ring` file a value is the text of its name | F05, F32 |
| C6 | `Named(tText)` gives the value a text names, in its exact case, and is a maybe; `Values()` gives them all, in order | F06-F08 |
| C7 | `Text(kDir)`, `String(kDir)` and `print` give its name; `Type` answers CHOICE | F01, F17, F33 |
| C8 | a value is a literal, so it may be a default (v0.89) | F12 |
| C9 | `haro check` warns (haro/choice-left-out) of a switch whose cases are all of one choice, that names some of its values and has no `else` | F10, F11 |

**The desk's readings.** *The letter `k` is checked where a parameter is `of` a choice, and nowhere else yet*: the estate writes 557 names
lettered k that hold something else (`$kRequest`, `kIdx`), and S2 refuses nothing that runs today; checking every k name comes with S4.
*`Text` of one value is a choice's alone*: `String(x)` makes a text of any other. *A built-in that takes a text reads a value's name*
(`Len(Direction.Up)` is 2). *`of` names a parameter's choice, not an answer's or an attribute's*, as SYMBOLS.md shows it.

**How it is built.** The token pass (`lift.zig`) blanks the declaration and `of Direction` for the grammar, keeping what they say: no
grammar rule changes. A value is a constant text whose `err` field -- which marks a caught error -- carries the mark of its choice; the
constants of a choice stand together after one of its name, so a kept image, a kept library and an `Eval` find them by the table alone
(image version 10, library version 6). One word, `choice`, serves a parameter's entry, `Named` and `Values`.

**What an `Eval` does not refuse**: `Eval("return kDir = 'Up'")` is 1, since an Eval's code runs by a `.ring` file's rules
(HARO-EVAL-RULES-01, open).
