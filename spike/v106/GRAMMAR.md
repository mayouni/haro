# Haro v0.106 -- a test gives a program its clock

**HARO-STANDINCLOCK-01; D124, D152. `doc/DOORS.md` rung 6.** A program that reads the day, waits an hour or draws at random answers another thing at
each run, and a test of it can hold nothing. Whoever starts the run can now give the program a clock:

    haro --standins day.standins report.haro

`day.standins` is a text of Haro's language `standins`, and its court judges it before anything of the program runs:

    DEFINE CLOCK fixed AS (AT "2026-01-01 00:00:00 UTC", OFFSET 60, STEP 0, SEED 7)
      RATIONALE "the day this report is written for"

The run says it on the first line of its standard error, and the program is not told:

    stand-in: CLOCK fixed AT "2026-01-01 00:00:00 UTC", OFFSET 60, STEP 0, SEED 7

## The rule

| | what holds | cases |
|---|---|---|
| C1 | `AT` is the instant the program finds when it starts, in UTC, in one form: `2026-01-01 00:00:00 UTC`, a real day of the years 1900 to 9999 | T01, T12 to T14, N04 to N09, N21 to N28 |
| C2 | `OFFSET` is the minutes east of UTC where the program lives, -840 to 840, 0 when it is not said. `Date`, `Time` and `TimeList` answer there | T03 to T06, N10, N29 |
| C3 | `STEP` is the milliseconds the clock moves after each reading, 0 when it is not said: a clock that stands still. Each of `Clock`, `Date`, `Time` and `TimeList` is one reading | T02, M01, M02, N11, N12 |
| C4 | `SysSleep` moves the clock, and nothing waits | M03 to M08, M11 |
| C5 | `Clock()` begins at 0 and counts in the platform's own unit, so `ClocksPerSecond()` answers what it answers without a stand-in | T02, M01 |
| C6 | `DiffDays` counts in the clock's zone, where every day has 24 hours | T08 to T10 |
| C7 | `Random` and `TempName` begin from `SEED`, and from the instant when no `SEED` is said. A name that is taken is still never given | R01 to R09, N13 |
| C8 | The run says each seat of the clock, those left out too, before anything else it says. The program cannot ask: its arguments are its own | S01 to S04, S07 |
| C9 | A file that cannot be read, a text that the court refuses, two clocks, or no clock: the run ends with 2, says why, and nothing of the program runs | N01 to N30 |
| C10 | It is given to one run. What is kept of a program does not hold it, and a program started by that one reads the machine's clock | S05, S06, P04 |
| C11 | A program declares no clock: the court of `doors` has no such word. A test written in Haro writes the text, has `standins` judge it, and starts its subject with it | P01 to P03 |
| C12 | `HARO_CLOCK_AGE` and `HARO_TEMPNAME_SEED` are read no more | V01, V02 |
| C13 | Without `--standins` the clock is the machine's, as before | T09, K01 to K03 |
| C14 | The browser's Haro takes no stand-ins, and says so | B01 |

## Why it is a language of its own

D124 says "a declaration in the doors language". A program writes its doors in that language, and a `CLOCK` there would be a word that a program
could write about itself and that did nothing. So the declaration has the form of a door, and a language of its own that stands beside `doors`:
`spike/standins.haro`. A program's doors then refuse `CLOCK` when the program is compiled (P01). Recorded as this desk's reading in D152.

## What it does not reach

- **A program that this one starts**, and **a library opened by `LoadLib`**, Softanza's engine among them, read the machine's clock.
- **`--steps` and `HARO_WATCHDOG`** count as before: a program that waits for a clock that stands still is stopped by them (M09).
- **The same draw on another platform.** `Random` is the C library's, which differs between Windows, Linux and the browser: one seed draws the same
  numbers on one platform.
- **The browser's time zone.** D124 counts `HARO_UTC_OFFSET` among the three variables that go. It is not a stand-in there: a browser's Haro has no
  other way to know where its reader lives, and the page gives it. It stays, read by the browser's build alone.

## How it is built

- `vm/rust/src/cli.rs` (`with`) takes `--standins` and `--steps`, each once and in either order.
- `vm/rust/src/standin.rs` has the court of `standins` judge the text, through `spike/standin_lib.haro`, in a small program of Haro's own, and holds the
  calendar's arithmetic: a given clock asks nothing of the C library, whose zone and whose years are the machine's.
- `vm/rust/src/run/times.rs`: a clock is the machine's or a given one, and each built-in that reads the time asks it.

The run begins 12 ms later with a stand-in, 21 ms against 9 (2027-01-01), which is the small program that judges; without one nothing is asked.
