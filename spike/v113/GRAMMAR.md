# Haro v0.113 -- the proof profile, a strict mode that a file declares on its first line

**HARO-PROOFPROFILE-01; D56, D81 (a), D88 (b), D108, D124 (d), D158 (a); D159. The second rung of `doc/PROOF.md` section 6.** In an ordinary file a function
that says nothing about its doors is held to nothing, and some of what a program does is known to the run alone. A file in the proof profile is read by a
stricter rule: what it does not say, it may not do, and what the text does not show is refused.

    profile proof needs [filesystem]
    load "doors.haro"
    $sDoors = doors'DEFINE ROOT notes AS (AT "notes", ALLOWS [read]) RATIONALE "what the program reads"'

    print Shout(First("one.txt"))

    func First(ptName) uses [filesystem]
        return Read($sDoors.Place("notes", ptName))
    end
    func Shout(ptText)
        return Upper(ptText)
    end

The first line says that the program needs its files and nothing else. `First` says that it uses them. `Shout` says nothing, and so it uses nothing. Someone who
reads the first line and the headers knows all that the program may do outside itself, without reading a body.

Let `Shout` write what it was asked into a log, and the program is refused before it runs:

    Haro refused this statement (DOOR_NOT_DECLARED -- `Shout` says no `uses`, which is none in the proof profile, and `Note` needs filesystem:
    Write, line 2 of log.haro; written `Note`, line 11 of main.haro)

`haro check` says the same words at the same line.

A profile adds no form to the language: it refuses what an ordinary file may write. Take its line away, and the program does what it did.

## What is written

    line    profile proof [ needs "[" [ door { "," door } ] "]"  |  of language ]
    door    filesystem | process | network | environment | gpio | threads | clock | inference

It is the file's first statement: only comments and empty lines stand before it, and nothing else stands on it. `dynamic_load` is no door here, since a loaded
library is not something Haro reads. `language` is one that the file loads. `profile`, `proof` and `needs` are names everywhere else.

## The rule: what is said

| | what holds | cases |
|---|---|---|
| P1 | A function or a method that says no `uses` uses nothing outside the program. What it opens, and what it calls may open, is refused: `DOOR_NOT_DECLARED` | A01 to A07, A12, A13 |
| P2 | The first values of a class have no header. What they open counts for whoever makes the object | A08, A09 |
| P3 | `needs [...]` bounds the file: what its statements open, and what its functions say they use. A file that says no `needs` needs nothing: `DOOR_NOT_NEEDED` | N01 to N04, N16 |
| P4 | `profile proof of station` bounds it by the declaration of the language `station`: its `NEEDS`, and nothing more. A language that says none needs nothing | N05 to N09 |
| P5 | The program's first file speaks for every statement of the program, whatever file it stands in, and for its `Main` | N10, N11, N17, K07 |
| P6 | Each file speaks for its own functions. One that says no profile is held to nothing, and what it opens counts for those in the profile that call it | A03, N12 to N15, C13, K06, K09 |
| P7 | What a program prints opens no door, and neither does what Haro's own judge of places asks of the disk | A10, A11 |

## The rule: what is known before the run

An ordinary promise (v0.112) is refused when compiling where the text shows that it is broken for certain, and the run decides the rest. In the profile nothing
is left to the run: what *may* be is asked.

| | what holds | cases |
|---|---|---|
| C1 | Where a name may be one of several methods, each of them is held to what the function says. An object that the function has just made is known, and its method is one | M01 to M05, M08, M09, C16 |
| C2 | So it is for an object's operator, and for its own way to read or write an attribute | M06, M07 |
| C3 | What only the run knows is refused, `NOT_CLOSED`: a text run as code, a function that a value names, a library that is loaded while the program runs, and so a function that no file declares, a method given to an object by `AddMethod` | C01 to C07, C09, C17, C18 |
| C4 | It is refused wherever it is reached, in files that say no profile too, and the refusal says the way there | C08, K08 |
| C5 | A `.ring` file is outside the profile: a function of it is not called, and it adds no statement to the program | C11, C12 |
| C6 | What nothing in the profile reaches is nothing to it | C10, C14 |
| C7 | A function that breaks both rules is told of the door first, and of both by `haro check` | C15, G01 |

## The rule: what a door takes

| | what holds | cases |
|---|---|---|
| D1 | A built-in that opens a file takes a place: what `sDoors.Place(root, text)` answers, a name lettered `h`, a function that says `of place`. A text is refused, the program's own too: `UNJUDGED_DOOR` | D01 to D11, D21 |
| D2 | A command is an invocation of one that the program declared. A command line is refused, though it is written at the call | D16 to D18, D22 |
| D3 | A variable of the environment is named by a text at the call | D19, D20 |
| D4 | A root is a folder: one that is `ANYWHERE` is refused, in the program's own declaration when compiling, and where another file's place comes in when it runs: `ROOT_ANYWHERE` | D12 to D14, D23 |
| D5 | The program writes its doors as a literal, `doors'DEFINE ROOT ...'`, so that they are read with it | D15 |

## The rule: how it is run

| | what holds | cases |
|---|---|---|
| R1 | `haro --standins` refuses a program in the profile: what it may open is what it says, in every run | S01, S02 |
| R2 | A running program that takes files while it runs (`haro resident`) is not closed: a file in the profile joins none | S03, S04 |
| R3 | The refusals are the same from a kept image and on a kept library | K01 to K08, G02, G07 |
| R4 | When a statement of the program is refused, none of it runs | N01, C03, K06, K07, K10 |
| R5 | `haro check` warns of a door that the first line names and that nothing in the file needs (`haro/door-unused`), where all that the file does is known | G03, G04, G08 |
| R6 | `haro check --facts` gives the file `"profile": "proof"` and `"needs": [...]` | G05, G06 |

## The line itself

F01 to F24: another name than `proof`, another case, a second line, a line after a statement or a `load`, a list that is not closed, a door that is none of the
nine, a door named twice, a list and a language together, a language that the file does not load: each is refused in words of its own. A comment may stand before
the line and at its end. `haro fmt` leaves it as it is.

**Found on the way (HF-244).** A `.haro` file that begins with a byte order mark, which some editors write, was refused when its first line opened a function or a
choice. It is read now, in the profile and out of it (F22, F23).

## What this is not

It is not a proof, and nothing prints the word *proved* (D108). It is the ground that proof needs: a program whose every function can be found in its text, whose
every way out is written at its head, and whose doors take judged values alone. `total` and contracts are asked beside it.

## How it is built

- **`vm/rust/src/plan.rs`**: the first line, read with the file's other marks.
- **`vm/rust/src/compile/promise/proof.rs`**: the strict walk. It asks the code that the compiler wrote, as v0.112's promises do, and follows every function that the
  file's functions and the program's statements may reach.
- **`vm/rust/src/compile/call.rs`**: what stands at a door is asked where it is written.
- **`vm/rust/src/run/outside.rs`**: what the machine asks at a door that a file in the profile opens: that the value is a place, and its root a folder.
- **A program of which no file says a profile** is asked nothing.

## Two judges

`twin.py` writes random programs of three files, works out by sets over the whole program what the profile refuses, and compares with haro: the same functions and
files, with the same codes. Then it runs each, and no run opens a door that the first line does not name.

## To run it

    python -I spike/v113/court.py --vm <haro.exe>
    python -I spike/v113/twin.py --vm <haro.exe>
    bash runtime/rust/cargo.sh build --example planted --release --features plants
    python -I spike/v113/plants.py
