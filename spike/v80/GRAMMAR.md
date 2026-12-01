# Haro v0.80 -- a RANGE compares exactly

Fixtures first (`gen_fixtures.py`, `fixtures.json`, `dose.haro`, `cases/`, haro f83a00d), this note second, the code third.
The court is `court.py`; the plants are `plants.py`.

## What iris found on v0.79

iris's mission language (IRIS-NEED-HARO-03 (c), iris 3e080cc) declares `DEFINE RANGE seconds AS (MIN 1, MAX 999, ...)`. Its
sentence `SECONDS 1.5` was refused, but under the code PARSE, in the words of the runtime:
`Error (NUMBER_MIX) : float >= integer`. The forged court read the value with `Number()`, so "1.5" became a float, and since
v0.52 a float does not mix with an integer. The same defect was in three other places:

| where | on v0.79 | from v0.80 |
|---|---|---|
| the forged court, a value against its RANGE (`court_lib.haro`) | a value and its bounds read with `Number()`: a fraction against whole bounds, or a whole value against bounds with a point, stopped with NUMBER_MIX, reported as PARSE; two numbers a float cannot tell apart (2.5 and 2.5000000000000001) read as one | compared as exact decimals; where both bounds are written whole, a value written with a point is refused, in the RANGE's own MESSAGE and CODE |
| the meta-court, MIN against MAX (`haro_lib.haro`) | `MIN 0.5, MAX 10` stopped the meta-court with NUMBER_MIX; `MIN 0.30000000000000001, MAX 0.3` was accepted | compared as exact decimals: the first is declared, the second refused, `has MIN above MAX` |
| a condition, `rate > 2` (`cond_lib.haro`) | a value with a point was read as no number, so the comparison was false: `rate 2.25` passed a constraint that refuses a rate above 2 | a value of digits with one point is a number, compared as an exact decimal |
| the forged grammar (`forge.haro`) | every RANGE seat written `number ::= [0-9]+`: a decoder held to the grammar could not write a rate of 2.5 | a RANGE with a point in a bound is written `decimal ::= [0-9]+ ("." [0-9]+)?`; a RANGE with whole bounds stays `number`; a language with no such RANGE forges the grammar it forged before |

## The rule

- A RANGE's bounds and a seat's value are compared as exact decimals (`Decimal`), never as floats.
- **Where both bounds are written whole, a value is written whole.** `SECONDS 1.5` and `SECONDS 30.0` are refused with the
  RANGE's own MESSAGE and CODE (SECONDS_OUT_OF_RANGE in iris's language). This is the one-spelling rule: a whole count has
  one way to be written, and the grammar the forge writes for it already had no point.
- Where a bound has a point, a value may be written either way: `RATE 1` and `RATE 2.50` are inside 0.5 to 2.5.
- A condition's right side stays a whole number, as before; its left side may now be a value with a point.

No spelling is new. No code is new: every refusal is a RANGE's own, or the meta-court's existing `has MIN above MAX`.

## The count, before any code

Read at origin/main (HEAD where a repository has none) in every repository of this machine that tracks `.haro` files
(`runtime/v80/count.py`): 4 RANGE declarations (haro 3, iris 1; the constitution desk's worktree reads the same origin/main as
haro), **none with a point in a bound**.
So no declaration's grammar changes, and nothing admitted before is refused now: the change is in the code and the words of a
refusal that was already a refusal (PARSE becomes the RANGE's CODE), and in what a RANGE with a point in a bound admits. Such
a RANGE could not have been declared on v0.79 except with a point in both bounds.

## The court

26 cases, on haro and on its checked build, the same bytes on both: 6 meta, 16 court, 2 grammar, 2 engine (the forged grammar
given to the engine's decoder through `spike/gbnf_engine.haro`; they need STZ_ENGINE_DIR and fail by name without it). On the
installed v0.79, 11 of 26 passed; each fixture that differs says what v0.79 answered (`was`).

## The plants

`plants.py` copies spike's libraries into a temporary folder, switches off one protection at a time, and runs the court on the
copy. 7 of 7 caught, each by the fixture it exists for: a fraction admitted against whole bounds (C08, C09); the court
comparing as floats (C12); the meta-court comparing as floats (M05); a condition reading a value with a point as no number
(C13, C15); a condition comparing as floats (C15); the grammar writing every RANGE whole (G01, E01); the decimal rule written
for every language (G02).

A check written while the code was first written -- a RANGE value that is no number is refused in the RANGE's words -- was
taken out before the plants: the court refuses such a value at its clause (`Clause SECONDS takes a number`), so no sentence
reaches it, and a protection that nothing can reach is not kept.

## Left for the next rung

HARO-COURT-CLAUSE-01, on the Principal's "RANGE now, COURT next" (2026-12-01): the LANGUAGE's COURT path is required, stored and
printed, and never opened. Of the 43 declarations on this machine that write one, 28 name no file (27 of Haro's own, 1 of
iris's); of the 15 that do, 6 are read from the declaration's folder and 9 from the repository's root. The next rung picks
one convention, repoints Haro's own paths, and then refuses a path that names no file.
