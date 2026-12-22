# Symbols leave the language -- `:` keeps one meaning

**HARO-SYMBOL-RETIRE-01. RULED by the Principal 2026-12-22, "Yes to SYMBOLS.md as proposed" (D111); nothing built.** Asked by the Principal the same day, in this desk's chat: "I don't want the Ring heritage to be a constraint against buidling a clean new languge made for clarity and precision !",
then "Yes, write the proposal". The spellings are this desk's to choose (D84); they are written here so that the design can be
ruled whole. It revises D55's row `k` (TYPES.md) and D72, and spells D4.

---

## 1. What a symbol is today, measured

In a `.haro` file `:Name` is the text `"Name"`. It is kept as written (D54), `Type(:Name)` answers `STRING`, and no letter checks it.
It has one special behaviour (D72): where a symbol is written in a comparison, the other side is compared with it by its text, case
ignored. So a value compares differently depending on where the symbol was written:

    "name" = :Name           # true: the symbol is written in the comparison
    tA = :Name
    tA = "name"              # false: tA holds a text, and two texts compare exactly

**A value that answers differently depending on how it reached a comparison is the defect.** The rule exists so that a `.ring`
caller's `:to`, which arrives lowered as `"to"`, still matches a `.haro` file's `:To`.

**Counted on 2026-12-22**, by `study/symbols/count_symbols.py` (`study/symbols/count.txt`), at origin/main of every repository of
this machine that tracks `.haro` files (HEAD where a repository has no remote). It reads the text with comments and texts blanked,
and places each symbol by the first pattern that holds where it stands. The job is read from the place, not from the intent, and
every figure is to be recounted from the parse tree at rung S0:

| job | written | stzlib 760c77342 | all 14 repositories | what does the job better |
|---|---|---:|---:|---|
| keyed read | `vMeta[:source]` | 4,799 | 5,683 | a map read, `mMeta["source"]`, or a record field, `rMeta.tSource` |
| a pair's key | `[:id, 7]` | 5,348 | 5,716 | a map, `["id": 7]`, or a record |
| a named-parameter test | `pxNew[1] = :with` | 1,541 | 1,541 | a named argument, checked when compiling |
| compared | `pxReturnNth = :last` | 593 | 612 | a choice, compared with a value of its own type |
| a call's argument | `AddCharacterClass(:word)` | 745 | 765 | a choice value, or a named argument |
| a list's item | `[:multiline, :dotmatchesall]` | 1,758 | 1,766 | a vector of choice values |
| a case | `case :slow` | 309 | 309 | a case on a choice |
| assigned | `tMode = :slow` | 98 | 106 | a choice value, or a text |
| other | returned, joined | 454 | 457 | a text |
| **all** | | **15,645** | **16,955** | |

Eight repositories write none. Two thirds of all symbols (11,399) do a map's work: lists of pairs read by a key. 3,934 distinct
words are written, case ignored.

**And `:` has five meanings in a `.haro` file today**, each measured on haro.exe v0.88:

| written | meaning | stzlib |
|---|---|---:|
| `:Name` | a symbol | 15,645 |
| `["ada": 36]`, `[:]` | a map's key and its value; the empty map (D79) | -- |
| `1:4` | a range | about 600 (a rough count; S0 recounts) |
| `class B : A` | the parent class, also written `from` and `<` | 0 (`from` 238, `<` 0) |

---

## 2. The proposal

**(a) No symbol in a `.haro` file.** `:Name` is refused there, by name, and its todo names what the place it stands in should be
written as. A `.ring` file reads its symbols as it does today, and nothing in it changes.

**(b) Named arguments, D4 carried out.** A parameter may have a default, written in the header with `=`. At the call, a parameter
is named by its name without `p` and its letter, followed by `:`:

    def FindNext(ptSub, piStartingAt = 1, pbCaseSensitive = true)
        ...
    end

    iAt = oText.FindNext("x", StartingAt: 5)
    iAt = oText.FindNext("x", CaseSensitive: false, StartingAt: 5)

- Positional arguments come first, named ones after, in any order, each at most once (ARGUMENT_TWICE).
- A name the function does not have is refused when compiling (UNKNOWN_NAMED_ARGUMENT), and its todo lists the names it has.
- A parameter without a default must be given (ARGUMENT_MISSING); a parameter with one may be left out.
- **One name per parameter.** The library's synonyms (`:by` or `:with` for one parameter) are not kept: the function's author
  chooses one name.
- A late call (`Eval`, a method on an `x` receiver) is checked by the same rules when it runs, with the same codes.
- A `.ring` caller gives its arguments by position, and a default fills what it leaves out.

**(c) Choice types: a closed set, declared once.** The letter is `k`, which D55 gave to the symbol:

    choice Direction
        Up
        Down
        Left
        Right
    end

    def Move(pkDir of Direction)
        if pkDir = Direction.Up
            ...
        end
    end

    oRobot.Move(Direction.Up)
    kDir = Direction.Named(tGiven) else Direction.Up      # a text to its value: a maybe, exact case

- A value is always written with its choice's name: `Direction.Up`. A misspelt value (`Direction.Upp`) is refused when compiling.
- `k = k` compares values of one choice. A choice compared with a text, or with a value of another choice, is refused
  (TYPE_MISMATCH, CHOICE_OF_ANOTHER). Nothing is equal to a choice value by accident.
- `case Direction.Up` branches on a choice. A `switch` on a choice that names some of its values and has no `else` is a warning
  that names the missing values.
- `Text(kDir)` and `print kDir` give its name, `Up`. `Direction.Values()` gives every value, in declared order.
- `of` in a header already names what a value belongs to (`psLamp of signal`, D86); here it names the choice.
- **At the `.ring` boundary only:** a text given by a `.ring` caller where a `.haro` parameter is `of` a choice becomes the value it
  names, case ignored, as a boolean (D65) and a decimal (D75) cross today. A text that names none is CHOICE_UNKNOWN.

**(d) `:` keeps one meaning: a label and its value.** That is the map's `"ada": 36` and `[:]`, and the call's `StartingAt: 5`.
The other two meanings go:

- **a range is written with `to`**, the word a `for` loop already uses: `vR = 1 to 4`, `for iI = 1 to Len(vRows)`. `1:4` is refused.
- **a class's parent is written with `from`**, the one spelling stzlib uses (238 times). `class B : A` and `class B < A` are
  refused (D67, one form per construct).

**(e) The declaration altitude.** TYPES.md section 5 maps the seat types `ident` and `name` to `symbol`, `namelist` to `vector of
symbol` and `pairlist` to `map of symbol to symbol`. They become `text`, or a choice where the declaration names its set. A
declaration's `SYMBOL` element is a word of its own grammar, not `:Name`, and nothing in it changes.

---

## 3. The rungs, in order

Each takes the next free version number when it starts, and each follows this desk's discipline: fixtures first, both builds the
same bytes, plants caught, and every refusal counted on every repository that tracks `.haro` files before it is installed, with a
notice in each affected desk's mailbox.

| rung | what | what it refuses |
|---|---|---|
| S0 | the exact count, from the parse tree (`haro twin --old` gives it), by job, per repository; the figures above replaced | nothing |
| S1 | named arguments and defaults, (b) | nothing that runs today: `Name: value` in a call is new |
| S2 | choice types, (c) | nothing that runs today: `choice` is new |
| S3 | ranges with `to`, a parent with `from` only, (d) | `a:b`, `class B : A`, `class B < A` |
| S4 | the symbol retired, (a); haroport converts what is mechanical | `:Name` |

**S3 and S4 are installed only when the estate is ready for them.** haroport (`port/haroport.py`) converts what is mechanical:
a range to `to`, a parent to `from`, and a symbol whose job is a key, a pair's key, a list's item, an assignment or "other" to its
text, `"Name"` -- the same value, since D54 keeps a symbol as written. **It does not convert a comparison, a named-parameter test or
a case**, about 2,500 places: each of those is a choice or a named argument, and only the library's desks can say which. Until
they have, S4's refusal is counted and announced, not installed.

**The work this gives the library's desks**, said plainly: stzlib's named-parameter style becomes named arguments in its functions'
headers, and its closed sets of words become declared choices. That is a change in how its functions are written, not only in how
they are spelled, and it is theirs to plan. Haro's part is to build S1 and S2 first, so that every replacement exists before
anything is refused.

---

## 4. What the Principal rules -- one row, HARO-SYMBOL-RETIRE-01, five parts

- **(a)** No symbol in a `.haro` file.
- **(b)** Named arguments: `Name: value` at the call, `= value` for a default in the header, one name per parameter.
- **(c)** Choice types: `choice ... end`, values written `Direction.Up`, the letter `k`, a text crossing from a `.ring` caller
  converted at the boundary.
- **(d)** `:` keeps one meaning: a range is written `1 to 4`, a parent with `from` only.
- **(e)** The order S0 to S4, with S3 and S4 installed only when the estate is ready.
