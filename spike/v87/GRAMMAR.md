# Haro v0.87 -- the math family answers a float, whatever the value

Fixtures first (`fixtures.json`, `court.py`, haro ac5ed01), this note second, the code third. The
court is `court.py`; the plants are `plants.py`. One row answered: HARO-NUMBERFORMS-01 (a) (stzlib-general, found building
stzlib's statistics classes; routed by Central 2026-12-21). The decision is D109, on the Principal's "Yes, build it".

**What it did.** v0.86 (D107) gave a float answer to a float argument. An integer or decimal argument kept the older rule: the
answer was computed as a float, and a whole answer was given back as an integer. So `Sqrt(2)`, `Sqrt(3)` and `Sqrt(5)` were floats
and `Sqrt(4)` the integer 2, and a line reading `fRatio * Sqrt(iN)` ran for n = 2, 3, 5 and was refused as NUMBER_MIX at n = 4, 9
and 16. The type of the answer followed the value it met, so a small test walked past it and a large one failed on one input.

**The rule now.** In a `.haro` file:
- `Sin`, `Cos`, `Tan`, `ASin`, `ACos`, `ATan`, `ATan2`, `SinH`, `CosH`, `TanH`, `Sqrt`, `Exp`, `Log`, `Log10` and `Pow` answer a
  float for every argument -- an integer, a decimal or a float. `Sqrt(4)` and `Sqrt(4.0)` are the float 2, as `Sqrt(2)` is a float.
- One exception: `Pow` of an integer to a non-negative integer power is the exact integer. `Pow(2, 10)` is 1024 and `Pow(2, 62)` is
  4611686018427387904; past 64 bits it is INTEGER_OVERFLOW, as `*` is (`Pow(2, 63)`). An integer to a negative power is a float:
  `Pow(2, -1)` is 0.5.
- Outside a function's domain the answer is R51, as before: `Sqrt(-1)`, `Pow(0, -1)`.
- To use an answer as an integer, ask for it: `Integer(Sqrt(16))`. `1 + Sqrt(4)` is NUMBER_MIX.

A `.ring` file reads as Ring reads: its `sqrt(4)` is still the integer 2 (K03).

`Ceil` and `Floor` are not in the family: they make a whole number, and give an integer.

**What it supersedes.** v0.86's K01 to K03 pinned the rule this changes (an integer or decimal argument keeping a whole answer as an
integer); they are retired from `v86/fixtures.json`, and this court carries their new answers (N02, N05, P05). v0.86's `plants.py`
switched off lines this rung rewrites, so its plants no longer apply; this rung's plants cover the family whole.

**What reads it.** A line that gave the whole answer of an integer or decimal argument to an `i` or `d` name, or met it with an
integer, ran before and is refused now. Before the shared haro.exe changes, every repository of this machine that tracks `.haro`
files is counted, and each desk with a call whose answer changes is told in its mailbox.
