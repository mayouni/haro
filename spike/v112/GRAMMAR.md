# Haro v0.112 -- a function says which doors it uses, and that it ends

**HARO-USES-01; D56 (f) and (h), D51, D81, D108; D158. The first rung of `doc/PROOF.md` section 6.** A door is a way out of the program: its files, another
program, the network, the clock. A function says on its header's line which doors it uses, and whether every call of it ends. Haro holds it to both.

    func Mean(pvMarks) uses [] total
        dSum = 0.0
        for nMark in pvMarks
            dSum = dSum + nMark
        end
        return Divide(dSum, Len(pvMarks), 2)
    end

    func Report(pvMarks) uses [filesystem]
        Write("report.txt", Text(Mean(pvMarks), 2))
    end

`uses []` says that `Mean` opens no door: it reads no file, asks no clock, starts nothing. `total` says that it ends. Someone who reads the header knows both
without reading the body, and without reading what the body calls. A door that the header does not name is refused:

    func Mean(pvMarks) uses [] total
        Note("mean asked")
        ...
    end
    func Note(ptText)
        Write("log.txt", ptText)
    end

    Haro refused this statement (DOOR_NOT_DECLARED -- `Mean` uses [], and `Note` needs filesystem: Write, line 6 of marks.haro;
    written `Note`, line 2 of marks.haro)

`haro check` says the same words at the same line, without running the program.

## What is written

    header  (func | def) Name [ "(" parameters ")" ]  [ of X ] [ maybe ] [ unjudged ] [ uses "[" [ door { "," door } ] "]" ] [ total ]
    door    filesystem | process | network | environment | dynamic_load | gpio | threads | clock | inference

Each word stands once, in this order, on the header's line. The nine doors are D51's, and they are written in any order. `uses` and `total` are names
everywhere else: a function, a method or a variable may be called `Uses` or `Total`.

| door | what opens it |
|---|---|
| filesystem | `Read`, `Write`, `FOpen` and all that takes an open file, `FExists`, `DirExists`, `Dir`, `Remove`, `Rename`, `MakeDir`, `ChDir`, `CurrentDir`, `TempName`, `TempFile` |
| process | `System`, `SystemCmd`, `Run` and `RunReading` of a declared command, `Shutdown` |
| network | `WebServe`, `WebWait`, `WebDone`, `WebBye`, every `rpp_http_` function |
| environment | `SysGet`, `SysSet`, `SysUnset`, `ExeFileName`, `ExeFolder` |
| dynamic_load | `LoadLib`, and every function of a loaded library |
| clock | `Clock`, `Date`, `Time`, `TimeList`, `SysSleep`, `Random` |
| gpio, threads, inference | nothing that Haro holds itself: a library of the engine that reaches one is counted as `dynamic_load` |

What a program prints, the words of its command line and its standard input open no door: whoever starts the program holds them already.

## The rule: the doors

| | what holds | cases |
|---|---|---|
| D1 | A function that says `uses [...]` opens no other door, and nothing it calls does either, however far down | U01 to U05, U07 to U09, U37 to U39 |
| D2 | A function that says what it uses answers for what it calls: a caller is held to its header, and not to its body | U06, U42 |
| D3 | A function that says nothing is held to nothing, and what it opens counts for those that call it | U36, U35, U33, U34 |
| D4 | What the text shows is refused when the program is compiled, and the function is replaced whole: nothing of it runs. A statement that is never reached counts, for the text is what is promised | U32, U40, U47 |
| D5 | The refusal says the way to the door, one call after another, and the line where it is opened | U04, U05, K03 |
| D6 | What only the run knows is refused when it happens, before the door opens: `Error (DOOR_NOT_DECLARED)`, which a `try` catches. So it is for a method that several classes have, a function that a value names, a text given to `Eval`, a method given by `AddMethod`, an object's own way to read an attribute | R01 to R09, R12, R13, R15, U43 |
| D7 | The promise holds while the function is open, and ends when it answers or when an error leaves it | R10, R11 |
| D8 | The standard input, output and error output are no door; a file that is given open is | U30, U31, U45, R14 |
| D9 | The files of Haro itself (what judges a sentence, what answers a question of rules) open none of the program's doors, but for the one that starts a declared command | J01 to J04, J06, J07 |
| D10 | A `.ring` file promises nothing, and its doors count | G01 to G04 |

## The rule: the end

A function that says `total` ends at every call, by its answer or by an error. Haro holds it to a rule that it can check, and which is narrower than the truth:

| | what holds | cases |
|---|---|---|
| E1 | It holds no `while` and no `do`. Its loops are `for` over a list, a map or a text, and `for` from a number to a number | E01 to E04 |
| E2 | The name that counts a loop is not written in its turns | E05 to E08 |
| E3 | It comes back to itself by no way | E09, E10, E32, E33, E35, K13 |
| E4 | All that it calls is total: a function, a method, the first values of a class and its `init`, an operator of an object | E11 to E18, E29, E30, E36 to E39 |
| E5 | It waits for no one outside the program: no `give`, no `WebWait`, no `TUIKey`, and it starts no other program | E19 to E22, L10, L11, J05 |
| E6 | It runs no text, calls no function that a value names, and none of a loaded library: what those do is not known when it is compiled | E23 to E25, E28 |
| E7 | What only the run knows is refused when it happens, `Error (MAY_NOT_END)`: a loop that counts with a float, a count that would pass 64 bits, a list that grows under its own loop | L01 to L09, L15 to L19 |
| E8 | What ends sooner is free: `exit`, `loop`, `return`, `try`, `using`, `switch`, a raised error | E26, L12, L13 |

A `while` whose measure goes down at every turn ends too. Saying so is a later form (D108): `total` is one word today, and the function is written with a `for`.

`total` says nothing of how long. A count from 1 to a thousand billion ends.

## Where a promise stands

- **Both together**, `uses [] total`: a function whose answer comes from what it was given and from nothing else, and which comes. When both are broken, the
  doors are said first (U41).
- **A kept image, a kept library**: the same words at the same lines (K01 to K08, K16 to K18).
- **A running program** (`haro resident`): a file that joins it keeps its own promises. What takes the place of a total function must be total, and so must
  a new method that a total function may find by its name; otherwise the file is refused and the program goes on as it was (K09 to K15).
- **`haro check`** names a refusal as an error, at the run's line. It warns of a door that is named and that nothing needs (`haro/door-unused`), and is silent
  where the run alone knows (C01 to C06).
- **A method with a built-in's name** takes its place in its class and in braces alone: outside them `haro check` speaks of the built-in, for a text from outside
  that directs a door (`haro/unjudged`, v0.104) and for what a built-in answers (`haro/no-coercion`), on a kept library too (C11 to C15).
- **`haro check --facts`** gives each function what it says, `"uses"` and `"total"`, and what it is known to reach, `"reaches"`, whether it says so or not. Where
  that is not known the field is absent, and `"reaches_open"` says why and at which line (C07 to C10). A promise that is refused is no fact.
- **`haro fmt`** leaves the header as it is (F19).

## What this is not

It is not a proof, and nothing prints the word *proved* (D108). A refusal when compiling is certain. A function that passes is held when it runs, at each door and
at each turn, so its promise is kept in every run; what is left for the proof profile is to know before the run that no error will be raised.

## How it is built

- **`vm/rust/src/promise.rs`**: the nine doors, which built-in opens which, and which of them wait for someone outside.
- **`vm/rust/src/compile/promise.rs`**: the compiler asks its own code, once every function is written. From each function that promises something it follows the
  calls. Where a name may be one of several methods, only the doors that all of them open are certain; the run decides the rest.
- **`vm/rust/src/run/promise.rs`**: the machine asks at each door, and at each call that a total function makes of something the compiler could not know. The
  instruction `held` stands before a loop of a total function.
- **A program that promises nothing** is asked nothing, when it is compiled or when it runs.

## Two judges

`twin.py` writes random programs, works out by another method which functions cannot keep their word, and compares with haro: the same functions, with the same
codes. It then calls every function that was admitted as total, and each must end within a number of steps.

## To run it

    python -I spike/v112/court.py --vm <haro.exe>
    python -I spike/v112/twin.py --vm <haro.exe>
    bash runtime/rust/cargo.sh build --example planted --release --features plants
    python -I spike/v112/plants.py
