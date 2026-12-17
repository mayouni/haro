# Haro v0.86 -- a float argument keeps a float answer

Fixtures first (`fixtures.json`, `court.py`, haro 9aa16af), this note second, the code third. The court is `court.py`; the plants are
`plants.py`. One row answered: HARO-MATHWHOLE-01 (stzlib-math, found while building stzPlanePath, stzlib 5ac76762d; routed by
Central 2026-12-17). The decision is D107.

**What it did.** `Sin`, `Cos`, `Sqrt` and the rest of the family computed their answer as a float and then turned a whole answer into
an integer, as Ring reads a number. In a `.haro` file a float mixes with no other number (D64), so the type of the answer decided
whether the next line ran: `2.0f * Sin(0.5f)` multiplied, and `2.0f * Sin(0.0f)` was refused as NUMBER_MIX. `fS = Sin(0.0f)` was
refused as TYPE_LETTER, a float name given an integer.

**The rule now.** In a `.haro` file:
- `Sin`, `Cos`, `Tan`, `ASin`, `ACos`, `ATan`, `SinH`, `CosH`, `TanH`, `Sqrt`, `Exp`, `Log` and `Log10` of a float answer a float,
  whatever its value: `Sin(0.0f)` is the float 0, `Sqrt(4.0f)` the float 2.
- `Pow` and `ATan2` answer a float when either argument is a float: `Pow(2, 3.0f)` is the float 8.
- An integer or a decimal argument keeps its answer: an integer when the result is whole, a float otherwise. `Sqrt(4)` and
  `Sqrt(4.0)` are the integer 2; `Sqrt(2)` is a float.
- Outside a function's domain the answer is R51, as before: `Sqrt(-1.0f)`.

A `.ring` file reads as Ring reads: its `sin(x)` of a float passed from a `.haro` file is still the integer 0 (K05).

`Ceil` and `Floor` are not in the family: they make a whole number, and give an integer.

**What reads it.** A line that gave a float argument's whole answer to an `i` name, or mixed it with an integer, ran before and is
refused now (F04 to F07). Before the shared haro.exe changes, every repository of this machine that tracks `.haro` files is counted
on the old and the new build, and each desk with a file whose answer changed is told in its mailbox.
