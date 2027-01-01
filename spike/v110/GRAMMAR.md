# Haro v0.110 -- what a sentence leaves to decide, and its solutions

**HARO-DECISIONS-01; D99, D156.** A language can say what is to be decided and what never holds. A program asks a sentence of it for a solution, and Haro
finds the values. Here is a school that wants its timetable. The file `school.haro`:

    DEFINE LANGUAGE school AS (VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".school") RATIONALE "the lessons of a day"
    DEFINE DECLARATION lesson AS (VERB "LESSON", SEATS [teacher: text, pupils: number]) RATIONALE "what is taught"
    DEFINE DECLARATION hour AS (VERB "HOUR", SEATS [at: number]) RATIONALE "an hour of the day"
    DEFINE DECLARATION room AS (VERB "ROOM", SEATS [places: number]) RATIONALE "where a lesson is given"

    DEFINE RELATION taught AS (OF [lesson, hour, room]) RATIONALE "what is decided"
    DEFINE DECISION timetable AS (
        FOR "lesson(name: L)", TAKE 1, FROM "hour(at: H) and room(name: R)", THEN "taught(L, H, R)"
    ) RATIONALE "a lesson is given once, at one hour, in one room"

    DEFINE RULE one_lesson_a_room AS (NEVER "taught(A, H, R) and taught(B, H, R) and A != B") RATIONALE "a room holds one lesson at a time"
    DEFINE RULE a_seat_for_each AS (NEVER "taught(L, _, R) and lesson(name: L, pupils: P) and room(name: R, places: N) and P > N") RATIONALE "every pupil has a seat"

    DEFINE RELATION teaches AS (OF [teacher, lesson, hour]) RATIONALE "who works when"
    DEFINE RULE who AS (WHEN "taught(L, H, _) and lesson(name: L, teacher: T)", THEN "teaches(T, L, H)") RATIONALE "a teacher works when a lesson of theirs is given"
    DEFINE RULE one_place AS (NEVER "teaches(T, A, H) and teaches(T, B, H) and A != B") RATIONALE "a teacher gives one lesson at a time"

The file `monday.school` names three lessons (maths and physics by amina, history by brahim), the hours 8 and 9, and two rooms of 40 and 15 places. The
program:

    load "school.haro"
    sMonday = school.Judge(Read("monday.school"))

    oPlan = sMonday.Solve() else Raise("no timetable keeps every rule")
    print oPlan.Text()
    print oPlan.Holds("teaches(amina, _, 9)")
    print oPlan.Why("teaches(brahim, _, _)") else "brahim does not work"
    print Len(sMonday.Solutions(100))

It prints the timetable, `true`, the reason, and how many timetables there are:

    taught(maths, 9, hall)
    taught(physics, 8, small)
    taught(history, 8, hall)
    true
    teaches(brahim, history, 8): a teacher works when a lesson of theirs is given (rule who)
      taught(history, 8, hall): a lesson is given once, at one hour, in one room (decision timetable)
      lesson(name: history, teacher: brahim): LESSON history, line 3
    2

## What is written

    decision    DEFINE DECISION name AS ([FOR "premises",] [TAKE number,] FROM "premises", THEN "relation(values)") RATIONALE "..."
    never       DEFINE RULE name AS (NEVER "premises") RATIONALE "..."
    seconds     DEFINE WORLD name AS (..., SECONDS number) RATIONALE "..."
    premises    premise { "and" premise }                      as in a rule (spike/v108/GRAMMAR.md)

    sentence.Solve()          a solution, or none
    sentence.Solutions(n)     every solution there is, n at most
    solution.Ask(question)    Ask, Holds and Why answer what the sentence says, what was decided, and what follows from both
    solution.Text()           what was decided, one fact on each line

## The rule

| | what holds | cases |
|---|---|---|
| R1 | A decision is made once for each way that its `FOR` holds, and once for the whole sentence when it has none | S01, S13, S31, S60 |
| R2 | Each time it takes exactly `TAKE` of the facts that `FROM` and `THEN` give, one when `TAKE` is left out. Where there are fewer, there is no solution | S11, S12, S32 |
| R3 | What `THEN` gives holds an unknown that `FROM` gives and `FOR` does not: that is what is decided | M18 to M21 |
| R4 | The facts of a decision come from that decision alone: no rule, no fact of the WORLD and no other decision gives them | M15 to M17 |
| R5 | A decision may rest on another, and on what rules conclude from it. It never rests on what it gives itself | M04, M24 to M26, S14, S27 |
| R6 | A rule that says `NEVER` forbids: no solution holds all its premises together. It rests on a decision, directly or through rules | M22, M23, S01, S08 to S10, S28, S29 |
| R7 | `Solve` answers a solution, or none when there is none. `Solutions(n)` answers all there are, n at most, from 1 to 1000 | S02, S03, S45, S53 |
| R8 | The same sentence has the same solutions in the same order, and the facts of each stand in the order of the sentence | S01, S46 |
| R9 | A solution is asked as a sentence is. In a reason, a fact that was decided says so, with the RATIONALE of its decision | S04 to S07, S47, S48 |
| R10 | A sentence is not asked what it leaves to decide. What does not rest on a decision is answered as before, and stands in every solution | S30, S40 to S42 |
| R11 | Values are compared as in a rule: numbers by what they are worth, then texts by their bytes, each number before each text. They come back as the sentence wrote them | S20 to S26, S34 |
| R12 | Every way that a decision or a rule may hold is counted first, in the `BUDGET` of the WORLD. Past it the search is not begun | S50, S57 to S59 |
| R13 | A search takes the `SECONDS` of the WORLD at most, 10 when it says none. Stopped before it found what was asked, it is refused, and never answers that there is none | S51, S52 |
| R14 | Each solution is asked of the logic engine before the program has it: each decision took as many as it says, and nothing forbidden holds | the plants `wrong-*` |

## The refusals

Said of a declaration, by the meta-court; those of v0.108 are said of `FOR`, `FROM`, `THEN` and `NEVER` too:

| code | what is refused |
|---|---|
| `RULE_FORM` | a rule that says `NEVER` beside `WHEN` or `THEN` |
| `TAKE_UNREADABLE` | a `TAKE` that is no whole number from 1 to 1000 |
| `SECONDS_UNREADABLE` | a `SECONDS` that is no whole number from 1 to 3600 |
| `DECIDED_TWICE` | a relation that a decision gives, and a rule, a fact of the WORLD or another decision too |
| `NOTHING_DECIDED` | a decision whose `THEN` holds nothing that `FROM` decides; a `NEVER` that rests on no decision |
| `DECISION_CYCLE` | a decision that rests on what it gives; the way back is named |
| `ARITY_OVER_LIMIT` | a decision whose `FOR` and `THEN` name more than 32 unknowns together |

Said of a program when it runs, and caught by a `try`:

| code | what is refused |
|---|---|
| `UNDECIDED` | a question to a sentence about what a decision gives |
| `NO_DECISION` | `Solve` or `Solutions` of a language that declares no DECISION |
| `MOST_UNREADABLE` | `Solutions(n)` where n is not from 1 to 1000 |
| `SEARCH_STOPPED` | a search that took all its `SECONDS` |
| `SOLUTION_WRONG` | an answer of the solver that is no solution; never expected, and asked each time |
| `BUDGET_EXCEEDED`, `ENGINE_ABSENT`, `ENGINE_REFUSED`, `NUMBER_TOO_LONG` | as for a question |

## How it is built

- **Two engines, each for its part.** The logic engine (`stz_logic`) works out what no decision can change, and counts the ways each decision and each rule
  may hold. The solver (`stz_asp`, answer set programming, which is clingo) then searches. Haro writes no search of its own (D99).
- The solver is given whole numbers alone. Each value of the sentence has one, in the order that rules put values in, so no text of a sentence is ever read
  by the solver, and the two engines compare alike (`spike/solve_lib.haro`).
- A solution is a sentence with facts added: the logic engine answers it as it answers a sentence (`spike/logic_lib.haro`).
- It is a rung of libraries alone: it needs no new haro. The cases pass on v0.103, which every desk runs, and on v0.108.

## How it was compared

`v110/twin.py` makes small problems at random, with one or two decisions, rules, and things that never hold. It finds every solution of each by trying every
choice, in Python, with nothing of Haro or of the engines in it. Haro answers the same solutions, and as many facts that follow from each: 2,700 problems of
2,700, 1,500 of them on the checked build. Sixty are asked at each run of the guard.

## Measured

On this machine at a third of its full speed: a 9 by 9 Sudoku is solved, and proved to have one solution, in 34 ms. A timetable, the rules as above:

| lessons | hours | rooms | the search, counted and checked |
|---|---|---|---|
| 10 | 10 | 3 | 10 ms |
| 40 | 20 | 4 | 150 ms |
| 60 | 30 | 6 | 940 ms |
| 100 | 40 | 10 | 6.7 s, and 740 MB of memory |

The first three pass with no `BUDGET` declared. The last needs one above the million facts that stand for a WORLD that declares none, and is refused by name
(`BUDGET_EXCEEDED`) until its WORLD says so.

## What it leaves for later

- **The best solution**: a solution keeps every rule, and none is said to be better than another.
- **Why there is none**: `Solve` answers none, without the rules that stand against each other.
- **From two to four**: a decision takes a fixed number.
- **SECONDS is time, and time is a machine's**: a search that ends on one machine may be stopped on a slower one. A bound in steps would be the same everywhere,
  and the engine has none to give today.
- **In a web page**: the solver is not among the modules of the browser build.
