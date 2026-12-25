# Haro v0.95 -- FSeek and FTell reach every position of a file

**HARO-FSEEK-2GB-01, D121.** The security desk of the library found it on a model file of 5 GB: `FSeek(hF, 0, 2)` then `FTell(hF)`
answered -1, and `FSeek(hF, 5368709120, 0)` was refused as out of range. Model files are often longer than 2 GB, and a program that
reads one part of such a file had to walk there in steps of 1 GB.

## The cause

C's `fseek` and `ftell` take and answer a `long`. On Windows a `long` is 32 bits, and so it is in the browser build. Haro declared the two
functions with that type and refused any offset past 2,147,483,647 before it reached them.

## The rule

| | what holds | cases |
|---|---|---|
| E1 | `FTell(hF)` answers the position as one whole number, wherever the file stands | F01, F07, F13 |
| E2 | `FSeek(hF, iOffset, iOrigin)` takes an offset of any size a file has, from the start (0), from where the file stands (1) and from the end (2), forward and back | F02 to F06 |
| E3 | The largest offset is 9,007,199,254,740,991, the last whole number a float holds exactly; an offset past it is refused in the words FSeek always used, `Bad parameters value, error in range!` | F10 |
| E4 | A small file is as it was, and so is everything FSeek refused: an origin that is none of the three, an offset that is no number; a position before the start still answers -1 and moves nothing | F08, F09 |
| E5 | A `.ring` file reaches the same positions with `fseek` and `ftell` | F11 |
| E6 | A position kept with `FGetPos` and given back with `FSetPos` is one `FTell` names, past 4 GB too | F12 |

On every platform the position is a 64-bit number: `_fseeki64` and `_ftelli64` on Windows, `fseeko` and `ftello` elsewhere, the browser
build included (`vm/src/main.zig`, `fileSeek` and `fileTell`).

## What it changes for a program

Nothing below 2 GB. Past it, a call that answered -1 or was refused now answers the position. A `.ring` file gets the same reach, which is
past what the retired runtime gives it: a divergence, named here, that no program below 2 GB can see.

## The court

`v95/court.py` makes one file of 5 GB and one byte for its cases, with a letter at four positions (the last byte a 32-bit position names,
the first it cannot, the first past 4 GB, and the last byte) and nothing between them. On Windows it marks the file sparse first, measures
what the file takes on the disk, and stops over 16 MB: the file took 131,072 bytes when the fixtures were written. It removes the file
after each build's cases.

The court runs on this machine's Windows builds. A Linux build passes the same 13 cases under WSL, where `HARO_V95_WORK` names a folder
of WSL's own file system for the cases. The browser build compiles the path Linux takes (`fseeko`, `ftello`) and its own court passes.

## The plants

`v95/plants.py`, one build, four plants: an offset cut to 32 bits; FTell answering through 32 bits; the old bound of 2 GB; a bound past
what a float holds exactly. Each must fail the fixtures written for it.
