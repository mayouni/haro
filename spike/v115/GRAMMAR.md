# v0.115: a rule reads a number by what it is worth, and a flag is yes or no

HARO-NUMBERTEXT-01, HARO-NUMBERSIGN-01 and HARO-FLAGWORD-01 (HF-245 to HF-247, D161). Libraries alone: the haro.exe that is shared runs them. The cases are in
`fixtures.json`, written before any code; `court.py` runs them, `twin.py` judges random sentences a second time, `plants.py` switches each part off.

## What a court said before

| A rule | A sentence | Before | Since v0.115 |
|---|---|---|---|
| `size = 7` refuses it | `SIZE 07`, `SIZE 7.0` | admitted | refused |
| `not port unique` refuses it | `PORT 80` and `PORT 080` | admitted | refused |
| `balance < 0` refuses it | `BALANCE -5` | admitted | refused |
| `frozen = yes` refuses it | `FROZEN true` | admitted | `FLAG`: FROZEN of ACCOUNT a is yes or no, not 'true' |
| a root that is `ANYWHERE no` and names no folder | | admitted, and stood at the top of the disk | `ROOT_NOWHERE` |

## The rules

| | |
|---|---|
| R1 | `=` and `!=` compare what two numbers are worth, where one of the two was written as a number in the sentence, without quotes: 7, 07 and 7.0 are one number, and so are 0 and -0 |
| R2 | Two texts are two texts, digits or not: a postcode `"05"` is not `5` |
| R3 | `unique` reads numbers in the same way: one port in two writings is taken once |
| R4 | `<` and `>` read a sign: -5 is under 0. What is no number (`"-"`, `"--5"`, `"word"`) is neither under nor over anything |
| R5 | A number is compared by its digits, of any length: no number is too long to be compared |
| R6 | A `flag` is `yes` or `no`, wherever it stands: a seat, a pair of a list, a shape of a UNION. Any other word is refused, `FLAG` |
| R7 | The grammar that holds a language model writes `flag ::= "yes" \| "no"`, where the language has a flag |
| R8 | A MENU, a RANGE, a FORMAT, a UNION, a FORM, an EXPRESSION, a SYMBOL or a SENTENCE that is named as a type that every language has (`name`, `text`, `number`, `flag`, `ref`) is refused when it is declared: a seat would take the type, and the rule would be asked of nothing |
| R9 | In Haro's own doors a flag that says `no` is as one that is not written: `ANYWHERE no` wants a folder, and `ITSELF no` wants `RUNS` |
| R10 | A step of a workflow (the language F) that says `IRREVERSIBLE no` must say what takes it back |
| R11 | `Example`, `Never` and `Findings` answer by the same rules, numbers under zero included |

## What it does not do

- On the right of `<` and `>` a condition writes a whole number with no sign, as before; `=` takes any number between quotes, `balance = '-5'`.
- A flag in a pair of a list is held to its two words by the court, and the decoder's grammar writes any word there.
