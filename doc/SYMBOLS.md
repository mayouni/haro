# Symbols leave the language -- `:` keeps one meaning

**HARO-SYMBOL-RETIRE-01. RULED by the Principal 2026-12-22, "Yes to SYMBOLS.md as proposed" (D111); S0, S1, S2 and the first half of S3 built.** Asked by the Principal the same day, in this desk's chat: "I don't want the Ring heritage to be a constraint against buidling a clean new languge made for clarity and precision !",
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

**Counted from the parse tree, rung S0, 2026-12-23** (`study/symbols/count_tree.py`, `study/symbols/s0.txt`): each `.haro` file of
the 14 repositories of this machine that track them, at origin/main (HEAD where a repository has no remote), parsed by
`haro twin --old`, each symbol placed by its parent node. 56 declarations are not code and are counted apart; 3 files (stzlib's
`core/doc` and `core/test`) hold a parse error, and what their tree holds is counted.

| job | written | stzlib 4760d0adf | all 14 repositories | what does the job better |
|---|---|---:|---:|---|
| keyed read | `vMeta[:source]` | 5,423 | 6,317 | a map read, `mMeta["source"]`, or a record field, `rMeta.tSource` |
| a pair's key | `[:id, 7]` | 5,421 | 5,781 | a map, `["id": 7]`, or a record |
| two symbols in a list | `[:kind, :slow]` | 608 | 624 | a pair or a set of two: the tree cannot say which |
| a list's item | `[:a, :b, :c]` | 2,009 | 2,009 | a vector of choice values, or of texts |
| a named-parameter test | `pxNew[1] = :with` | 1,556 | 1,556 | a named argument, checked when compiling |
| compared | `pxReturnNth = :last` | 567 | 579 | a choice, compared with a value of its own type |
| a case | `case :slow` | 312 | 312 | a case on a choice |
| a call's argument | `HasKey(mX, :id)` | 841 | 861 | a text, a choice value, or a named argument |
| returned | `return :ascending` | 95 | 95 | a choice value, or a text |
| assigned | `tMode = :slow` | 73 | 82 | a choice value, or a text |
| other | the refused `:key = value`, joined, printed | 7 | 17 | -- |
| **all** | | **16,912** | **18,233** | |

Eight repositories write none. Two thirds of all symbols (12,098) do a map's work: lists of pairs read by a key.

**The named parameters are gathered in one place.** stzlib has 1,224 helper functions that test for one
(`StzIsUsingOrWithOrByOrWhereNamedParamList`), called 1,184 times. **410 functions, in 61 files, accept a named parameter**, by a
helper or by a test of their own: those headers are the library desks' work at S1, and the calls of the helpers go with it. stzTable (73), stzList (71) and stzFuncs (33) hold the most.

**And `:` has five meanings in a `.haro` file today**, each measured on haro.exe v0.88:

| written | meaning | stzlib | all 14 |
|---|---|---:|---:|
| `:Name` | a symbol | 16,912 | 18,233 |
| `["ada": 36]` | a map's key and its value (D79) | 5 | 24 |
| `[:]` | the empty map | 30 | 39 |
| `1:4` | a range | 74 | 75 |
| `class B : A` | the parent class, also written `from` | 0 (`from` 259) | 1 (`from` 268) |

`class B < A` is accepted too, and nobody writes it.

*What S0 corrected.* The proposal's own figures were read from the text (`count_symbols.py`): 16,955 symbols, of which stzlib 15,645
at an earlier commit (760c77342), and "about 600" ranges in stzlib. **The range figure was wrong**: its pattern also took `case :last`
for a range. On the same bytes the two ways of counting symbols differ by 361 in 27 files, and the tree is right in the ones read:
the text count took symbols inside `/* */` comments of several lines, and missed `:@number`.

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
- **a class's parent is written with `from`**, the one spelling stzlib uses (259 times). `class B : A` and `class B < A` are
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
| S0 | the exact count, from the parse tree, by job, per repository. **DONE 2026-12-23**, section 1 | nothing |
| S1 | named arguments and defaults, (b). **BUILT 2026-12-23**, v0.89 (D112): a default is a literal | nothing that runs today: `Name: value` in a call is new |
| S2 | choice types, (c). **BUILT 2026-12-23**, v0.91 (D114): `k` is checked where a parameter is `of` a choice | nothing that runs today: `choice` is new |
| S3 | ranges with `to`, a parent with `from` only, (d). **FIRST HALF BUILT 2026-12-23**, v0.92 (D115): `1 to 4`, the old parent refused; `1:4` waits for the estate | `a:b`, `class B : A`, `class B < A` |
| S4 | the symbol retired, (a); haroport converts what is mechanical | `:Name` |

**S3 and S4 are installed only when the estate is ready for them.** haroport (`port/haroport.py`) converts what is mechanical:
a range to `to`, a parent to `from`, and a symbol whose job is a key, a pair's key, a list's item, an assignment, an argument or a returned value to its
text, `"Name"` -- the same value, since D54 keeps a symbol as written. **It does not convert a comparison, a named-parameter test or
a case**, 2,447 places: each of those is a choice or a named argument, and only the library's desks can say which. Until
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
