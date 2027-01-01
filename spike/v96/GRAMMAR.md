# Haro v0.96 -- the clock is whole, and a file position is whole

**HARO-CLOCK-WIDE-01, HARO-CLOCK-BROWSER-01, HARO-FSEEK-WHOLE-01; D122.** Two of the three were seen beside v0.95 and written in its
finding (HF-204, point 5). The third was measured while the cases of this rung were written.

## The three causes

**The clock on Windows.** `Clock()` was the C library's `clock`, which answers a `long`. On Windows a `long` is 32 bits, so its largest
value is 2,147,483,647 milliseconds: 24.8 days of a program's life. A program that serves lives longer than that.

**The clock in the browser build.** There the C library counts its clock in nanoseconds, and `ClocksPerSecond()` answered 1,000,000.
Measured on v0.95: a loop of 2.3 seconds read 2,333,566,800 ticks, which `Clock() / ClocksPerSecond()` turns into 2,333 seconds.

**A file position with a fraction.** In a `.haro` file `FSeek(hF, 2.5, 0)` went to byte 2 and `FSeek(hF, 7 / 2, 0)` to byte 3, without
a word. A position is a count of bytes; a program that gives 3.5 has made an error, and the file answered from another byte.

## The rule

| | what holds | cases |
|---|---|---|
| K1 | `Clock()` is a whole number of 64 bits on every platform. On Windows it is the time since the program started, in milliseconds, and it goes on past 2,147,483,647 | C01, C02, C03, C05 |
| K2 | A young program reads the clock it read before: the same meaning on each platform, the same first answers | C04, C08 |
| K3 | `ClocksPerSecond()` says the unit `Clock()` counts in: 1,000 on Windows, 1,000,000 on Linux and macOS, 1,000,000,000 in the browser build. A second by the clock is a second by the watch | B01, B02, C08 |
| K4 | A court ages a program on a clock it gives it, and sleeps on (`haro --standins`, v0.106, D124 (d)). Until then the variable `HARO_CLOCK_AGE` did it, which no haro reads any more | C01 to C03, C05 |
| W1 | In a `.haro` file `FSeek`'s offset and its origin are whole. A number with a fraction is refused, `Error (NOT_WHOLE)`, naming what FSeek takes, the number it was given and its type; the file stays where it stood | W01 to W05, W09, B03 |
| W2 | A whole number is taken whatever its type: an integer, the decimal `2.0`, the quotient `8 / 2`, the float `3.0f` | W06, W08 |
| W3 | A `.ring` file reads as Ring reads: the fraction is cut | W07 |

The refusal uses the code `Integer(x)` refuses with, and says more:

    Error (NOT_WHOLE) : FSeek's offset is a whole number of bytes, and this one is the decimal 2.5 -- round it first: Decimal(d, 0)
    Error (NOT_WHOLE) : FSeek's offset is a whole number of bytes, and this one is the float 2.5f -- round it first: Round(f, 0)
    Error (NOT_WHOLE) : FSeek's origin is 0, 1 or 2, and this one is the decimal 1.5

## How the clock is made on Windows

The clock is the C clock's reading when the program starts, plus the time since, read from the system's performance counter: the meaning
the C clock has there (wall time since the program started, in milliseconds), the same first answers, and 64 bits. Every other platform's C
clock is 64 bits already and is read as it was (`vm/src/main.zig`, `startClock` and `clockNow`).

## What it changes for a program

On Windows and Linux, nothing a program younger than 24.8 days can see. In the browser build `ClocksPerSecond()` answers 1,000,000,000
where it answered 1,000,000: a program that divides the clock by it now reads seconds. In a `.haro` file a call of `FSeek` that gave a
fraction stops with a named refusal where it moved to another byte; every call the estate writes gives a whole number (D122 has the count).

## The court

`v96/court.py` runs the native cases on haro and its checked build, the same bytes on both, and the browser cases on haro.wasm under the
shim a page uses. A case may give its run variables (`env`), and may say how long its run takes at least by the court's own watch
(`least_ms`): that is how a clock that runs fast is caught.

No court waits 24.8 days. The court gives a program a clock, and the program sleeps on it: one 25 days old, one 30 years old, and one 647
milliseconds before the largest 32-bit number, which crosses it while it runs (since v0.106; a variable of the machine's clock before). What these cases prove is that a reading past that number
reaches the program whole. That the performance counter itself goes on is its width, 64 bits of nanoseconds, 584 years.

## The plants

`v96/plants.py`, two builds, seven plants: the clock cut to 32 bits; ClocksPerSecond answering 1,000,000 in the browser build; an offset
with a fraction cut again; an origin with a fraction cut again; a `.ring` file refused too; a whole decimal refused; a clock ten times as
fast as the watch. Each must fail the fixtures written for it.
