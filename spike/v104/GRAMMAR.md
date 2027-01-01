# Haro v0.104 -- text from outside is judged before it acts

**HARO-UNJUDGED-01; D55 (h), D87, D88; D150. `doc/DOORS.md` rung 4.** A text that came into a program from outside carries where it came
from. In a `.haro` file such a text is not run as code, and it directs no door: a root judges it, and the door takes the place.

    print Read(sysargv[3])

    Error (UNJUDGED_DOOR) : Read's path came from the command line, and no root judged it -- sDoors.Place(root, text) judges it

    load "doors.haro"
    sDoors = doors'DEFINE ROOT notes AS (AT "notes", ALLOWS [read]) RATIONALE "the notes of this program"'
    print Read(sDoors.Place("notes", sysargv[3]))

## The rule

| | what holds | cases |
|---|---|---|
| M1 | A text has a mark when it came from a file, the command line, the environment, the standard input, a program that was run, a folder's names, a web request, or a function whose header ends with `unjudged` | S01 to S13 |
| M2 | What the program makes itself has none: what it writes, a number, a date, the folder it stands in, a name it draws, a letter made from a number | N01 to N12 |
| M3 | The mark goes where the text goes: a join, a letter, a built-in that answers a part of it, a list, a loop, an attribute, a record, a map, a call, an error's message, a letter written into another text | T01 to T28, T32, G05 |
| M4 | It goes through Softanza's engine: what a function of the engine answers from such a text is from outside, and so is what a thing of the engine that was given one answers later | T29, T30, T31 |
| M5 | It never leaves a text. It ends where the text becomes another thing: a place, a sentence, a value of a choice, a number, or one of the program's own texts chosen by it | P01 to P09, C06 |
| M6 | A door refuses it, `Error (UNJUDGED_DOOR)`: the path of `Read`, `Write`, `FOpen`, `FReopen`, `FExists`, `DirExists`, `Dir`, `Remove`, `Rename` (both), `MakeDir`, `ChDir`, `GetPathType`; the library of `LoadLib`; the name of `SysGet`, `SysSet`, `SysUnset` | D01 to D18 |
| M7 | What runs text refuses it, `Error (UNJUDGED_RUN)`: `Eval`, and a function called by its name, `call tName()` | R01 to R08 |
| M8 | A door takes a place, as its root allows: `read` for `Read`, `FExists`, `DirExists`, `GetPathType`; `list` for `Dir`, `ChDir`; `write` for `Write`, `MakeDir`; `remove` for `Remove`; both for `Rename`; what it opens for, for `FOpen`; and `load`, new, for `LoadLib` | P01 to P09 |
| M9 | A root stands in one of four ways: `AT "folder"`; `VARIABLE "NAME"`, where a variable of the environment says; `ARGUMENT n`, where the person who starts the program says; `ANYWHERE yes`, read only. `ROOT_UNSET` when the variable or the argument is not there | L01 to L12 |
| M10 | A `.ring` file reads as it did. What it answers keeps its mark in the `.haro` file that called it | G01 to G05 |
| M11 | `func Ask unjudged`: every text that the function answers came from outside, however deep in a list. `unjudged` is a word of that place alone | H01 to H07 |
| M12 | `haro check` names, `haro/unjudged`, what the file alone shows: a door or `Eval` given such a text at the call, or through names, built-ins, branches and loops. What only some paths of the program give is not said; the run refuses it | C01 to C11 |
| M13 | The court of a language that a program loaded judges texts: a file that a sentence from outside names is not read | P13, P14 |

## Why the mark is on the value

A rule on a variable's name, or on a parameter, ends where the next function begins. The mark is part of the text, so it needs nothing from the
functions between the reading and the door: a library written before today passes it on unchanged. Only what acts refuses.

## What a place is not

A place's path, asked as a text with `Path()`, is a text from outside again: the door takes the place.

## Haro's own programs

The forge, the meta-court and every forged court read the files that the person who runs them names. They cannot load the language of doors,
which is one of the languages they judge, so they take such a file by `HaroNamed`, in `spike/place_lib.haro`: a text that a door takes is given back
as it is, and a text from outside becomes a place. The compiler refuses `HaroNamed` outside that folder, in an `Eval` and by its name too (P10 to P12).
A court may stand in a folder of its own beside its libraries, and load a language whose court stands in Haro's: the program then holds
the libraries twice, and a place of either is a place (P15).

**These libraries run on v0.103 too, and do there what they did.** The shared haro.exe of a machine reads them from this repository's working
tree, so a commit reaches it before the program is installed. That is why what `HaroNamed` makes is a class of its own: v0.103 lets one file make
a `HaroPlace`, and lets a program hold that class once.

## To count what a program does

`HARO_OUTSIDE_LOG=<file>` writes one line for each place of the program where the rule refuses: `door` or `run`, the built-in, the argument, where the
text came from, the file and the line. `estate.py` counts every repository of this machine: with `haro check`, and with Softanza's own tests run on
the build of the plants, the rule off and its log on.

## Programs that start together -- HARO-FORGERACE-01

A declaration is forged once and its court is kept. Two programs that forged the same one at the same moment wrote into one folder, and one could
read a part of a file: a literal was refused, "the court answered nothing that can be read" -- 3 programs of 40, four at a time, on the shared v0.103.
What is kept is now written beside its place and moved in whole. `together/court.py`: 96 of 96, eight at a time.

## What is changed in earlier rungs' cases

- **v0.72**, D07: the words of `ROOT_NOWHERE` and of `UNKNOWN_PERMISSION` name the new clauses and the new permission.
- **v0.62** (B04, B05) and **v0.100** (E02, E03, E04) took the engine's folder from the environment as a text. A root `VARIABLE "STZ_ENGINE_DIR"`
  judges it now. E01 read the names of its libraries from a file; the program holds them.
- **v0.73**: `where.haro`, the program that V20 starts, read the path it is given. A root judges it.
- **v0.94, v0.101, v0.102, v0.103**: the cases of `haro version` name this version, as each rung does.
- **v0.83** (W07, W08, W11), **v0.100** (E05) and the live gate of **v0.20** run another desk's program at a commit. Where that program still gives a door a
  text from outside, the check says NOT RUN, with the file, the line and the words, until its desk has converted it.

## The court and the plants

`v104/court.py` runs each case on haro and its checked build, the same bytes on both, and on haro.wasm but for the cases that need what a browser has not:
a second program, a folder outside its own, the engine, a `.ring` file. 120 cases were committed before any code (c73bdab). Five of them were wrong about
Haro and were corrected before that commit. Thirteen were written after, as the protections were switched off in turn: S13, T32, G05, P10 to P15, R08,
L11, L12 and C11. One of them found a fault: a built-in's refusal that repeats the text it was given lost its mark (T32).

`v104/plants.py`: every protection switched off alone, and the cases each exists for fail. `v104/time/timing.py` times what the mark touches
against the program of before.
