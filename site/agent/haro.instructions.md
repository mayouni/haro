---
applyTo: '**/*.haro'
description: How to write, check and run a program in the Haro language (files ending with .haro). Read it before you write or edit any .haro file.
---

# Writing Haro

Haro is a programming language made for AI agents to write and for people to govern. A Haro program is a text file whose name ends with `.haro`. This page gives an AI assistant what it needs to write Haro right the first time: the loop to follow, one finished program, and the rules of the language.

## The loop

1. Write or edit the file.
2. Check it: `haro check prog.haro`. The check reads the program without running it, and it ends with 1 when it counts an error. Each finding gives its line and column, the name of its rule, and what to write instead.
3. Correct each finding and check again, until the report says `0 error`.
4. Run it: `haro prog.haro`. A refusal during the run gives its line, a code in capitals such as `NO_COERCION`, and what to write instead.

`haro version` says which Haro is installed. Haro 0.103 for Windows and Linux is at https://github.com/mayouni/haro/releases/tag/v0.103-47d896e

## One finished program

```haro
# A shop's orders: a record, a choice, exact money,
# a value that may be absent, a map, and a refusal
# that the program catches and reads.

record Order
    tClient
    iQuantity
    dPrice
    kState
end

choice State
    Paid
    Waiting
end

func Total(pvOrders)
    dSum = 0.00
    for rOrder in pvOrders
        dSum += rOrder.iQuantity * rOrder.dPrice
    end
    return dSum
end

func FirstWaiting(pvOrders) maybe
    for rOrder in pvOrders
        if rOrder.kState = State.Waiting
            return rOrder.tClient
        end
    end
    return none
end

func Share(pdAmount, piPeople)
    if piPeople < 1
        Raise("a share needs at least one person")
    end
    return Divide(pdAmount, piPeople, 2)
end

vOrders = [
    Order("ada", 3, 12.50, State.Paid),
    Order("lin", 1, 7.25, State.Waiting)
]
dTotal = Total(vOrders)
tWaiting = FirstWaiting(vOrders) else "nobody"
print "orders   " + String(Len(vOrders))
print "total    " + String(dTotal)
print "waiting  " + tWaiting
print "a third  " + String(Share(dTotal, 3))

mStock = ["pen": 40, "ink": 0]
for tItem in Keys(mStock)
    iLeft = mStock[tItem] else 0
    if iLeft > 0
        print tItem + ": " + String(iLeft) + " left"
    else
        print tItem + ": none left"
    end
end

try
    print Share(dTotal, 0)
catch eRefusal
    print "refused: " + eRefusal.Message()
end
```

It prints:

```
orders   2
total    44.75
waiting  lin
a third  14.92
pen: 40 left
ink: none left
refused: a share needs at least one person
```

## The rules

### One form for each construct

- A comment begins with `#`.
- Every block ends with `end`: `if`, `for`, `while`, `switch`, `try`, `func`, `def`, `class`, `record` and `choice`. Haro has no braces, no `then` and no `do`.
- `if ... elseif ... else ... end`. A `switch x` holds `case 1` on a line of its own, then `else`, then `end`.
- `for iStep = 1 to 10`, with `step 2` when needed; `for tItem in vItems`; `while bOpen`. In a loop, `exit` leaves it and `loop` goes to its next turn.
- A function is `func Name(piA, piB)`, with its header alone on its line. A method is `def Name(...)`, inside a `class`. Functions, classes and the program's own statements stand in any order in the file.
- Equality is `=`, in an assignment and in a comparison, and `==` is refused. The other comparisons are `!=`, `<`, `<=`, `>` and `>=`. The words `and`, `or` and `not` join conditions.
- `print x` writes `x` and ends the line.
- A statement goes on to the next line after an operator such as `+`, or inside open brackets.
- Another file of the program is loaded with `load "tools.haro"`.

### A name begins with the letter of its type

| letter | holds | example |
|---|---|---|
| `t` | a text | `tName = "Ada"` |
| `i` | an integer | `iCount = 3` |
| `d` | an exact decimal | `dPrice = 12.50` |
| `f` | a float | `fRatio = 0.5f` |
| `n` | any number | `nValue` |
| `b` | a boolean | `bOpen = true` |
| `v` | a vector | `vNames = ["ada", "lin"]` |
| `m` | a map | `mAges = ["ada": 36]` |
| `r` | a record | `rOrder` |
| `o` | an object of a class | `oAccount` |
| `k` | a value of a choice | `kState` |
| `e` | an error, in a `catch` | `eRefusal` |
| `x` | any value | `xAnswer` |

- After the letter comes a capital: `tName`. Haro refuses `name`, and it refuses `tname` once `tName` is declared: a name has one spelling.
- A parameter begins with `p`, then its letter: `ptName`, `piCount`, `pvOrders`.
- Haro checks the letter. `iCount = "three"` is refused, and so is an integer given to a `d` name: write `2.0` for a decimal, or letter the name `n` to take any number.
- A built-in function begins with a capital: `Len`, `String`, `Upper`. Give your own functions, records, classes and choices a capital too, and a name that no built-in carries.

### A value changes type only when asked

- `"total " + 3` is refused (`NO_COERCION`). Write `"total " + String(3)`.
- `String(x)` makes a text of any value. `Integer(t)` and `Decimal(t)` read a number from a text. `Float(n)` makes a float of a number.
- A condition takes a boolean: write `if iCount > 0`. `if iCount` is refused (`BOOLEAN_EXPECTED`). The booleans are `true` and `false`.

### Numbers are exact

- An integer is exact to 64 bits, and a sum past that is refused (`INTEGER_OVERFLOW`).
- A number written with a point is an exact decimal: `0.1 + 0.2` is `0.3`. Write money as decimals.
- `7 / 2` is `3.5`. A division with no exact answer, such as `10 / 3`, is refused (`DECIMAL_INEXACT`): `Divide(10, 3, 2)` gives it to two places, and `Round(dValue, 2)` rounds a decimal.
- Where a count, a place or an index is wanted, give an integer: `Floor(iLength / 2)`, `Ceil(nValue)`, `Integer(tDigits)`. The remainder is `10 % 3`.
- A float is written with `f`, as in `0.5f`. It mixes with no other kind of number (`NUMBER_MIX`), and two floats are compared with `Near(fA, fB, fTolerance)`.

### Absence is declared

- Haro has no null. The empty text is `""`, and `IsEmpty(tText)` tests it.
- A function that may find nothing says `maybe` after its header and answers `return none`. The caller says what stands then: `tWho = FirstWaiting(vOrders) else "nobody"`.
- Reading a key of a map may find nothing too: `iAge = mAges["eve"] else 0`.

### Vectors, maps, records, choices, classes

- A vector: `[5, 3, 9]`. Its first place is 1: `vNumbers[1]`. `Len(v)`, `Add(v, x)`, `Del(v, iPlace)`, `Sort(v)`, `Find(v, x)`.
- A map: `["ada": 36]`, and `[:]` for an empty one. `mAges["lin"] = 41`, `Keys(m)`, `Values(m)`, `HasKey(m, tKey)`, `Del(m, tKey)`.
- A record names its fields, one a line, each with its letter. It is built by its name, with the fields in their order: `Order("ada", 3, 12.50, State.Paid)`. A field is read as `rOrder.dPrice`.
- A choice lists its values, one capital name a line. A value is written `State.Paid`, and `Text(kState)` gives its name.
- A class holds its attributes with their first values, then its methods. An object is made with `new Account`, and `this` is the object inside a method.
- A parameter may have a default, `ptGreeting = "Hello"`. An argument may be given by its parameter's name, without the `p` and the letter: `Greet("Ada", Greeting: "Salam")`.

### Text, files and errors

- Text: `Len`, `Upper`, `Lower`, `Trim`, `Left(t, iCount)`, `Right(t, iCount)`, `SubStr(t, iStart, iCount)`. `SubStr(t, tPart)` gives the place of a part, and `SubStr(t, tOld, tNew)` changes one part for another. `nl` is the end of a line, and `Str2List(t)` gives the lines of a text.
- Files: `Read(tPath)`, `Write(tPath, tText)`, `FExists(tPath)`, `Remove(tPath)`.
- A path that a person, a file or an AI gives is judged before it is used. The program declares a folder in the language of doors, and `Read(sDoors.Place("notes", tGiven))` reads beneath that folder alone: https://mayouni.github.io/haro/learn-doors.html
- `Raise("why")` raises an error. `try ... catch eName ... end` catches one: `eName.Message()` gives its words, and `eName.Code()` gives the code of a refusal of Haro's own. A `finally` part runs on every way out of the `try`.

## Read further

- The whole reference, every built-in and every refusal with its answer: https://mayouni.github.io/haro/agent/REFERENCE.md
- Every form above, in one program that runs: https://github.com/mayouni/haro/blob/main/site/examples/forms.haro
- The language, with programs to run in a browser: https://mayouni.github.io/haro/
- A team's own language, declared in Haro and judged by its court: https://mayouni.github.io/haro/languages.html
- A change written as a refinement and judged before it lands: https://mayouni.github.io/haro/refinement.html
