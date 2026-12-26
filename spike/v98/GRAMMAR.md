# Haro v0.98 -- a whole-number built-in takes an integer

**HARO-WHOLE-FAMILY-01; LEDGER 559; D125 (the Principal's "Yes, both"), D126.** In a `.haro` file twenty built-ins took a number with
a fraction and cut it without a word: `Left("abcdef", 2.5)` answered `ab`. LEDGER 559 rules that they refuse it. The Principal ruled
the two points its words left open: all twenty, and refused by type.

## The rule

| | what holds | cases |
|---|---|---|
| I1 | In a `.haro` file each whole-number argument of the built-ins below takes an integer. A decimal or a float is refused, `Error (INTEGER_EXPECTED)`, naming the built-in, its argument, the number and its type | N01 to N28 |
| I2 | It is the type that is refused, never the value: the decimal `2.0`, the quotient `8 / 2` and the float `3.0f` are refused as `2.5` is | T01, T02, T03, T06, T11 |
| I3 | The source says what is meant: `Floor(x)` and `Ceil(x)` cut a fraction, `Integer(x)` takes a decimal or a float that is whole and refuses one that is not, by its own name | T04, T05 |
| I4 | Nothing has moved when a call is refused: the list is as it was, the file stands where it stood | N06 to N09, N18, N19 |
| I5 | A `.ring` file reads as Ring reads; what is no number is refused in the words it always was; `SubStr`'s forms that take a text are as they were | T08, T09, T10 |
| I6 | `haro check` names each such call where the file alone shows the type -- a decimal or a float written, a `d` or an `f` name, `Decimal(...)`, `Float(...)`, a quotient -- at the argument's place, and ends with 1 | C01 to C04 |
| I7 | `HARO_WHOLE_LOG` still writes a call that is refused, so a desk goes on counting what is left | T12 |

The refusal:

    Error (INTEGER_EXPECTED) : Left's count takes an integer, and this is the decimal 2.5 -- say what is meant: Floor(x), Ceil(x), or Integer(x) when it is whole

## The built-ins and their arguments

| built-in | argument | | built-in | argument |
|---|---|---|---|---|
| `Left`, `Right`, `Copy` | count | | `Insert`, `Del` | index |
| `SubStr` | start, count | | `Find`, `Sort` | column |
| `FRead`, `FGets` | count | | `List2Str` | start, end |
| `FSeek` | offset, origin | | `Random` | limit |
| `Char` | code | | `SRandom` | seed |
| `Hex`, `Int2Bytes` | number | | `AddDays` | days |
| `List`, `NewList` | size; rows, columns | | `SysSleep` | milliseconds |

The twenty were found by a probe of v0.96: each cut `2.5` without a word. `FSeek` joins them: it refused a fraction by its value since
v0.96, and took `2.0`; it is now one rule with the others (D122 (d) is amended by D125).

## Why by type

Refused by value, `Left(t, nLen / 2)` runs for an even length and stops for an odd one: the call works until somebody's data has an odd
length. Refused by type it stops at its first run, in the author's own test, and `haro check` names it before any run. A list's index
has worked this way since v0.79.

## What it changes for a program

A call that gave one of these arguments a decimal or a float stops with a named refusal. Where the fraction was cut on purpose the
call says so, `Left(t, Floor(nLen / 2))`; where the number is whole by construction it says that, `Left(t, Integer(nLen / 2))`.

**It is installed when the estate is ready** (LEDGER 559, condition 2: the calls move desk by desk). On the shared runtime, v0.97,
`HARO_WHOLE_LOG=<file>` lists every call to change while each desk runs its own tests, and from this version `haro check` names those
a file shows.

## What is changed in earlier rungs' cases

- **v0.96**: its `FSeek` cases refused by value. W01 to W05, W09 and B03 carry the new words; W06 and W08, which held that a whole
  decimal or float is taken, hold that an integer is taken however it is made.
- **v0.97**: its report cases held that a call given a fraction "answers as it did". R01 to R22, R24 and R26 to R29 hold that it is
  refused and still reported.

## The court

`v98/court.py` runs the native cases on haro and its checked build, the same bytes on both, and the browser case on haro.wasm. A case's
run is a program, or `haro check` on one.

## The plants

`v98/plants.py`, one build, thirty-three plants. Twenty-eight switch off one built-in's one argument each, and the case written for
that pair must fail: LEDGER 559's "one guard per native, each showing the refusal by name and by argument". Five more: a `.ring` file
refused too; the value read where the type should be; a refused call missing from the report; `haro check` silent; `haro check`
taking a quotient for an integer.
