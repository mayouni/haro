# Haro v0.116 -- what a function asks for, what it gives back, what a loop keeps

**HARO-CONTRACTS-01; D62, D81, D108; D162. The third rung of `doc/PROOF.md` section 6.** A contract is a condition that a function's author writes down and
that Haro asks when the program runs. There are three. `requires` is what a function asks of its caller. `ensures` is what it gives back. `invariant` is what
a loop keeps at every turn.

    func Withdraw(pdBalance, pdAmount)
        requires pdAmount > 0.00
        requires pdAmount <= pdBalance
        ensures result >= 0.00
        return pdBalance - pdAmount
    end

    func Largest(pvMarks)
        requires pvMarks nonempty
        ensures pvMarks contains result
        ensures all nMark in pvMarks where nMark <= result
        nBest = pvMarks[1]
        for nOne in pvMarks
            invariant nBest >= pvMarks[1]
            if nOne > nBest
                nBest = nOne
            end
        end
        return nBest
    end

The three lines under `Withdraw` say what a caller must know, and they are true: a call that does not keep one of them is stopped there.

    print Withdraw(10.00, -5.00)

    Line 2 Error (CONTRACT_REQUIRES) : `Withdraw` requires `pdAmount > 0.00` (line 2 of bank.haro), and pdAmount is -5.00

The message names the function, the clause, its line, and the values that the clause read. It is an error as any other: `try` catches it, and `e.Code()` is
`CONTRACT_REQUIRES`, `CONTRACT_ENSURES` or `CONTRACT_INVARIANT`.

## What is written

    clause      (requires | ensures | invariant) condition               alone on its line
    condition   what an `if` takes, and:
                all Name in list where condition        every item of the list; true of an empty one
                some Name in list where condition       one item at least; false of an empty one
                value contains value                    a vector holds an item, a text holds a text
                value (empty | nonempty)                a vector, a map or a text
                value (absent | present)                a maybe is none, or is not
    list        a vector, or a range: 1 to Len(pvMarks) - 1

`where` takes what follows it to the end of the clause, or to the end of its parenthesis. These words are words of a contract alone: `contains`, `all` or
`requires` may name a function or a method anywhere, and `requires(x)` calls one.

| | the rule | cases |
|---|---|---|
| T1 | `requires` and `ensures` are the first lines of a function's or a method's body, `invariant` the first lines of a loop's. Comments may stand among them. Anywhere else the clause is refused, `CONTRACT_PLACE` | F01 to F05, F33, F34, K03, R15 |
| T2 | A `requires` is asked when the function is entered, before its first statement | R01 to R19 |
| T3 | An `ensures` is asked each time the function answers, with a `return` or at its `end`, after its `finally` blocks have run. `result` is the answer. An error that leaves the function asks nothing | E01 to E14 |
| T4 | An `invariant` is asked when each turn begins, and once more when the loop has ended by itself. `exit` and `return` ask nothing. A clause that reads the loop's own count or item is asked inside the turns alone: outside them that name has no value | I01 to I16 |
| T5 | A clause reads the parameters, the attributes, the globals, `result` in an `ensures`, its own items, and in an `invariant` every name of the function. Another name is refused, `CONTRACT_NAMES` | F13 to F16, F20, F28, C05 |
| T6 | A parameter that an `ensures` reads is given no other value in the body: what the clause says of it is what the caller gave | F16 |
| T7 | A clause changes nothing. It gives no name a value, makes no object, holds no function, calls no function of the program, and calls a built-in only when it reads what it is given. The rest is refused, `CONTRACT_ASKS` | F06 to F12, F25, F29 |
| T8 | What the text cannot show is refused when the program runs: an operator of an object, or a method that reads an attribute for the program, would run the program's code | F26, F32 |
| T9 | A clause that reads nothing but its own numbers says nothing of the function, and is refused, `EMPTY_CONTRACT` | F17 to F19 |
| T10 | A maybe is read in a clause that also asks whether it is there, `result absent or result > 0`, or that says what stands in for none, `(result else 1) > 0`. `absent` of what is never none is refused | E06 to E08, F21, F22, F36, F37 |
| T11 | The error shows at most six values, in the order the clause reads them, then the item that an `all` stopped at. A float is written with every digit, a text is cut at 60 bytes, a vector and a map say how many items they hold, a name that the clause did not come to is left out, and of a record it did not come to, the record alone is named | R17, R18, Q02, Q09, Q30 to Q36, I14, I16 |
| T12 | The error says something of a text that came from outside: it came from outside too, and is not run as code | Q31 |

A clause that is refused is refused as any statement is: `haro check` names it at its line, and the function that holds it never begins.

`haro check --facts` gives the clauses of each function: `"contracts": [{"kind": "requires", "text": "pdAmount > 0.00", "line": 2}]`. A tool that reads the
program reads there what each function promises, in the author's words (C03, C04).

## With what was there before

- `uses [...]` and `total` hold for the clauses too: a clause opens no door, and `all` and `some` turn over a list that is there, or count between two whole
  numbers (T01).
- The proof profile takes contracts as they are (T02).
- A kept library, a program run from its kept image, and a file that joins a running program keep their contracts (K01, K02, K05).
- A `.ring` file has none: there `requires` is a name (G02). It may call a `.haro` function that has one, and is held to it (G01).
- `haro check` no longer calls the word of a `within` or a `using` a name alone on its line (HF-248, C07).

## What stands behind it

- `vm/rust/src/parse.rs`: `contract_clause`, `quantifier`, `stated`. `vm/rust/src/compile/contract.rs` looks a clause over and writes it as a condition.
  `vm/rust/src/run/contract.rs` holds the words that only a clause has, and its error. One instruction was added, `clause`.
- `spike/v116/fixtures.json`, written before the code. `court.py` runs each case on haro, on its checked build and in the browser's.
- `plants.py`: each protection switched off in turn, and the cases that then fail.
- `twin.py`: random functions, each with clauses and a loop, run a second time in Python, which works out by itself the first clause that does not hold and
  the whole text of its error.

## What is left for later

- What a value was when the function began: `ensures iStock = before(iStock) - piCount`. Today the clause reads an attribute as it stands at the end.
- A contract of a class, true of its objects between two calls, and of a record.
- A clause that calls a function of the program that is known to open no door, to change nothing and to end.
- Proving a contract before the program runs, so that it is not asked again. It is the next step of `doc/PROOF.md`, and until then nothing prints `proved`
  (D108): a contract is checked at each call, on the values of that call.
