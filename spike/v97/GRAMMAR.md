# Haro v0.97 -- a loop counts exactly through decimals, and a report before a refusal

**HARO-FORBOUND-DECIMAL-01, HARO-WHOLE-REPORT-01; D123.** The first was found on 2026-12-25 by a probe written for something else: the
count of calls that give a built-in a fraction. The second prepares the refusal that LEDGER 559 rules.

## The loop: three faults, one cause

A `for` loop held two ways of counting, integers and floats, and a decimal fell between them. Measured on v0.96, in a `.haro` file:

| what is written | what it did | what it does |
|---|---|---|
| `for i = 1 to 2.5` | 25 turns | 2 turns |
| `for i = 1 to 7 / 2` | 35 turns | 3 turns |
| `for i = 1 to 2.0` | 20 turns | 2 turns |
| `for i = 5 to 2.5 step -1` | no turn | 5, 4, 3 |
| `for d = 0.1 to 0.5 step 0.1` | 0.1, 0.2, 0.30000000000000004, 0.4, 0.5, as floats | 0.1, 0.2, 0.3, 0.4, 0.5, as decimals |
| `dSum + d` inside that loop | refused, a decimal and a float (NUMBER_MIX) | 0.6 |
| a loop from 0.5 to 2.5 whose body gives its counter the integer 1 | ran past its bound | stops at it |

**The bound.** An integer counter is compared with an integer bound without looking at types. A float bound was made whole when the
loop started; a decimal bound was left as it was, and the counter was compared with its digits: 2.5 holds the digits 25.

**The counter.** A start or a step that was not an integer made the counter a float, a decimal included.

**The body.** The quick comparison trusted the bound to be an integer whenever the counter was one. A body that gave an integer to
the counter of a decimal or a float loop made that false.

## The rule

| | what holds | cases |
|---|---|---|
| F1 | A loop whose start, bound and step hold no float counts exactly | L01 to L16 |
| F2 | An integer counter by an integer step goes to the last integer at or below a decimal bound; going down, at or above it | L01 to L08 |
| F3 | A decimal start or a decimal step makes the counter a decimal, from its first value. It holds as many places as its start and its step do: `for d = 1 to 2 step 0.25` counts 1.00, 1.25, 1.50, 1.75, 2.00 | L09 to L14 |
| F4 | The loop reads its bound's type each turn: a body that changes its counter's type does not change where the loop stops | L15, L16 |
| F5 | Integer loops and float loops are as they were, a step of 0 still runs nothing, and a `.ring` file loops as Ring loops | L17, L18, L20 |
| F6 | A loop that mixes a decimal with a float counts in floats, as it did. Refusing that mix, as `+` refuses it, is a refusal and is not in this version | L19 |

The browser build counts the same way (B01).

## The report

LEDGER 559 rules that the built-ins which take a whole number refuse a number with a fraction. A refusal lands after the calls have
moved (its condition 2), so this version refuses nothing and reports instead.

With `HARO_WHOLE_LOG=<file>` set, haro adds one line to that file for each call site, in a `.haro` file, that gives one of these
built-ins a decimal or a float:

    Left Right Copy SubStr FRead FGets Char Hex List NewList Insert Del Find Sort List2Str Random SRandom AddDays Int2Bytes SysSleep

and `FSeek`, which already refuses a fraction (v0.96). A line has six fields with a tab between them:

    fraction   Left   count   decimal 2.5   main.haro   12
    whole      Left   count   decimal 4     lib.haro    7

| | what holds | cases |
|---|---|---|
| R1 | `fraction`: the number holds a fraction, and the built-in cuts it today. `whole`: it is a decimal or a float that holds none | R01 to R22 |
| R2 | The line names the built-in, its argument, the number and its type, the file that holds the call and the line | R01 to R20, R27 |
| R3 | An integer is not reported; a `.ring` file is not reported; without the variable nothing is written | R23, R24, R25 |
| R4 | A call site is written once in a run; the file is added to, so the runs of a test suite gather in one file | R26, R29 |
| R5 | Nothing a program does changes: every answer of the cases is the answer of v0.96 | R01 to R29 |

`fraction` lines are calls that either form of the refusal will stop. `whole` lines are calls that only a refusal by type will stop:
they give the cost of that form, which reading the source could not count.

## What it changes for a program

A loop to a decimal bound with digits after its point runs the turns it was written for, where it ran ten or a hundred times as many.
A loop from a decimal, or by a decimal step, counts in decimals where it counted in floats: its counter adds to a decimal, and it no
longer adds to a float. Counted on the estate before the install: of 8,569 loops, none is written with a decimal start or step, and
8 have a quotient for bound (D123 has the count). Nothing new is refused.

## The court

`v97/court.py` runs the native cases on haro and its checked build, the same bytes on both, and the browser case on haro.wasm. A case
may say which file its run must leave and with what text, and which it must not leave: that is how the report is judged.

## The plants

`v97/plants.py`, one build, twelve plants. For the loop: the bound left a decimal and its type not read; its type not read; a decimal
counter made a float where the loop starts; stepped through floats by ones; stepped through floats by a step; a bound floored going
down. For the report: a `.ring` file reported; a whole decimal called a fraction; a site written each time it runs; the file replaced;
the built-ins not reported; Insert and Del not reported. Each must fail the fixtures written for it.
