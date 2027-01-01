# Haro v0.107 -- a test gives a program a folder

**HARO-STANDINROOT-01; D124, D153. `doc/DOORS.md` rung 7.** A program says where its files are, once, in its doors:

    load "doors.haro"
    sDoors = doors'DEFINE ROOT data AS (AT "data", ALLOWS [read, write]) RATIONALE "The orders of the day"'
    print Read(sDoors.Place("data", "orders.txt"))

A test wants the same program to read orders that the test wrote, and to leave the real ones alone. Whoever starts the run gives the name `data`
another folder:

    haro --standins day.standins main.haro

    DEFINE ROOT data AS (AT "tests/day1") RATIONALE "three orders, one of them empty"

The program's text does not change. Every place beneath `data` is a place beneath `tests/day1`, and the same doors open it. The run says what stands in
before the program begins, and when it ends it says what it reached where nothing stood in:

    stand-in: ROOT data AT "tests/day1"
    stand-in: reached outside: Read "notes.txt", line 9 of main.haro
    stand-in: reached outside: ROOT logs by Write, line 12 of main.haro

## The rule

| | what holds | cases |
|---|---|---|
| R1 | A stand-in for a root has the root's name and a folder, `AT`. Every door that takes a place of that root opens it in that folder: reading, writing, listing, renaming, removing, making a folder, giving a run its input | F01 to F04, F12, F18, C03 |
| R2 | It is a folder on the disk, and the same checks hold: a path that leaves it, and a link that leads out of it, are `PLACE_ESCAPES` | F06, F07 |
| R3 | What may be done in it is what the program's own root `ALLOWS`. A stand-in has no such word, so it can widen nothing | F05, N03 |
| R4 | Where the program's root stands by a `VARIABLE` or an `ARGUMENT`, that is not asked while a folder stands in | A01 to A03 |
| R5 | A root that says `ANYWHERE` has no folder, so none stands in for it: its first place is `STANDIN_ANYWHERE` | A04 |
| R6 | A command that stands `IN` the root stands in the folder, and a place it is given is a path of the folder | C01, C02 |
| R7 | The folder is read from where the run is started, as the program's own is. One that is not there yet is said, and the program may make it | F08 to F11 |
| R8 | It holds in a library, in an `Eval`, in doors judged as the program runs, and in the doors of each file that declares the name | F14, F15, F17 |
| R9 | At its end, whatever way it ends, the run says each line of the program that reached a file where nothing stood in: the door, and the path or the root. A line is said once, with its first path; twenty lines at most, and how many more there were | S01 to S08, S10 to S13, S16, C05 |
| R10 | A door that refused reached nothing, and the names of the environment's variables are no file | S14, S15 |
| R11 | A stand-in whose root no place was ever asked of is said: most often its name is written wrong | F16, S05, S11 |
| R12 | The program cannot ask. The question is the judge's own, and a program that writes it is refused | P01 to P03 |
| R13 | Two folders for one name, an empty one, a name with a sign of control in it, a word a stand-in does not have: the run ends with 2, says why, and nothing of the program runs | N01 to N09 |
| R14 | A clock and folders stand in the same file, one clock at most | F13, N06, N07 |
| R15 | It is given to one run. What is kept of a program or of a library does not hold it, and a program started by that one has its own doors | K01 to K03, K05, C04 |
| R16 | Without a folder that stands in, nothing is said and nothing changes | S09, K04, A05 |

## Why the end of a run speaks

A stand-in reaches the doors that take a place. A path that the program wrote itself goes straight to its door (D88 (b)), and there the test holds
nothing. A test that did not know it would trust a run that read the real file. So the run names the line, and the one who writes the test either
declares a root there or knows that this file is the real one.

## What it does not reach

- **A program that this one starts** has its own doors. A place it is given is a path of the folder that stands in (C01, C02).
- **A library opened by `LoadLib`** opens its own files itself. That the library was opened is said, as any file is.
- **A run that ends because no memory is left** says nothing at its end.
- **A place's own path.** `Path()` answers where the place stands, because a program gives that path to another (F04). A program that compares it with
  its own declaration can see that another folder stands there; no built-in answers the question, and nothing else of the run tells it.

## How it is built

- `spike/standins.haro` has a second kind, `ROOT`, and `spike/standin_lib.haro` tells haro one line for each thing that stands in.
- `spike/judge_lib.haro`, the judge of places, asks where a root stands: `HaroStandsIn(ptRoot)`. That file holds a function of this name which answers
  the empty text, and a haro older than v0.107 calls it, so nothing changes there. From v0.107 on, haro answers the call itself, in a file of that name
  alone: Haro's own, or the copy of it that a program holds (K05).
- `vm/rust/src/run/roots.rs` holds the folders of a run and what it reached outside them. `at_a_door`, where every door that takes a path is already
  asked whether a root judged it, tells it what was opened.
