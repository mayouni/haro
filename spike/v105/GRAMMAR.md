# Haro v0.105 -- an attribute holds what it is declared to hold, wherever it is written

**HARO-OFHOLDS-01; D55 T7, D83 (5) and (8), D88, D111; D151. `doc/DOORS.md` rung 5.** A class or a record says what each of its attributes holds: by
the letter of its name, and now by `of`. Haro asks it at every write of a `.haro` file, in the class and outside it, and before the store: the
attribute keeps what it held when the write is refused.

    load "signal.haro"
    load "doors.haro"

    choice State
        Draft
        Sent
    end

    class Post
        sLamp of signal
        kState of State = State.Draft
        hNote of place

        def Keep(phNote of place) of place
            hNote = phNote
            return hNote
        end
    end

    oPost = new Post
    oPost.kState = Mode.Slow

    Error (CHOICE_OF_ANOTHER) : `kState` is of State, and is given a value of Mode

## The rule

| | what holds | cases |
|---|---|---|
| M1 | `of` stands in three places: after a parameter, after the header of a definition that answers, and after an attribute where its class or record declares it. Anywhere else it is refused by name | F08, F09, F12 |
| M2 | It names one of three things: a language that this file loads, a choice, or one of `place`, `endpoint`, `invocation`. A language of one of those three names, when the file loads one, is that language | A01, K01, H01, F05 to F07 |
| M3 | The letter is the kind's: `s` a sentence, `k` a value of a choice, `h` a handle. Another letter is refused when the file is read | F01 to F04 |
| M4 | A sentence of another language is `Error (SENTENCE_OF_ANOTHER)`; a value of another choice is `Error (CHOICE_OF_ANOTHER)`, and what is no value of a choice `Error (CHOICE_EXPECTED)`; another handle is `Error (HANDLE_OF_ANOTHER)`. A definition that answers anything else is `SENTENCE_EXPECTED`, `CHOICE_EXPECTED` or `HANDLE_EXPECTED` | A02 to A08, A14, K01 to K05, H02 to H06 |
| M5 | `of place` asks for no door to be loaded: a library that only passes a place on says so, and the program that loads it judges. What no door of the program judged is none of the three | H03, H07, H08 |
| M6 | An attribute is asked wherever it is written: by its bare name, by `this`, from outside, in braces, in a record's build, by `SetAttribute`, in an `Eval` of a `.haro` file | A02 to A08, K02, K03, H05, H06, E01 |
| M7 | **A letter is asked in the same places** (HF-237). Until v0.104 it was asked only inside the class: `rUser.tName = 5` left a number in a text's attribute | L01 to L09 |
| M8 | What is asked is what the object's class declares, and the `.haro` classes it comes from. Where the class is known when the program is compiled, a literal of another type is refused there, and `haro check` names it. A name at the program's top that holds a record is known too, so a field the record lacks is named there | A10 to A12, L01, L03, C02, C06, F13 |
| M9 | A class that comes from another may say the same `of` again, and not another | F10, F11 |
| M10 | The attributes of a `.ring` class are asked nothing, and a `.ring` file writes as it did | L10, L11, L13 |
| M11 | An attribute that has never been given a value holds none, as before; the empty text stands for no sentence and no handle yet, and is refused for a choice | A06, A09, F14, L09 |
| M12 | An `of` that names nothing is the file's fault: nothing of the program runs, and `haro check` names its line | F05 to F07, K06, K07, C03 |
| M13 | A kept image, a kept library and a resident ask the same. A class that a later file defines again is asked what it says now, and so is each class below it | E02 to E06 |
| M14 | `haro fmt` reads a file alone, and lays out an `of` whether or not what it names is there | C04, C05 |

## Why the attribute keeps what it held

A check after the store leaves the wrong value in the object, and a `catch` goes on with it. The value is asked first. In a value put together with the
old one, `oBox.iCount += "x"`, what is asked is the result (L06, L07).

## How it is built

- **The reader** (`vm/rust/src/plan.rs`) reads `of` in its three places and keeps the kind and the word beside the name. It no longer writes calls of
  `HaroOfGiven` and `HaroOfAnswer` into the tree, which v0.71 did; `judge_lib.haro` keeps the two functions, because the shared haro.exe of before
  calls them.
- **Two instructions**: `ofck` asks one value for one `of`, for a parameter and an answer; `asks` asks a value for an attribute of an object, by the
  attribute's name, from the table of the object's class.
- **The table** (`Class.asks`) holds an attribute's letter and its `of`, for the classes of `.haro` files. A class with none has an empty table.

## A check on a kept library

The count of this rung found a fault of `haro check`, and it is repaired here (HF-238). The check is silent about undefined functions when the program loads a
library of the engine or runs an `Eval`, which may bring names that no file shows. On a library kept by `haro prefix` it forgot that the library does so,
and called the engine's functions undefined. A kept library says now what its files do (C07 to C09).

## Programs written before

A program that gives an attribute from outside a value of another type than its letter says is refused now, at that line. The account in `doc/SPIKE.md`
says how many such lines this machine's repositories hold.

## To run it

    python spike/v105/court.py --vm <haro.exe>
    bash runtime/rust/cargo.sh build --example planted --release --features plants
    python -I spike/v105/plants.py
