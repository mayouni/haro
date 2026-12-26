# Haro v0.99 -- the checker names a function that takes a built-in's place

**HARNESS-NEAR-SHADOW-01; D127.** Found by the harness-vision desk on 2026-12-26. Its probe named a helper `Near`. Softanza's library
calls the built-in `Near` in one of its own functions, and that call reached the helper, which refused the float it was given. The
program had changed library code it never touches, by naming a function.

## What Haro does, measured

A function of a program comes before a built-in of the same name, for the whole program: its own files and every library it loads. It
is the rule Haro has from its origin, and a `.ring` pair does the same. Measured on v0.97 with two files of nine lines; then with six
more built-ins -- `Left`, `Len`, `Upper`, `Floor`, `Abs`, `Keys` -- each replaced inside the library by the program's function.

Nothing said so. `haro check` reported 0 errors on such a program.

## The rule of this rung

It changes nothing a program does. In a `.haro` file `haro check` names such a function, as a warning:

    3:6  warn   haro/builtin-replaced
          the function `Near` takes the place of the built-in `Near` in every file of the program, the libraries it loads included

| | what holds | cases |
|---|---|---|
| B1 | A function (`func`) whose name is a built-in's is named at its name, with the built-in it replaces | K01, K06, K07, K09 |
| B2 | Letter case does not hide it: `near` takes the place of `Near`, since a name is found whatever its case | K02 |
| B3 | A method (`def`) is not named: it replaces nothing outside its class | K03 |
| B4 | Only a built-in haro.exe itself answers is named. `Lines`, `Space` and `Swap` stand in the old list of 258 names and haro.exe answers none of them: a function so named takes nothing's place | K05 |
| B5 | It is a warning: a check that finds nothing else ends with 0, and an error beside it decides as before | K01, K11 |
| B6 | A `.ring` file is not read by this rule; and a program runs as it ran | K08, K10 |

## What it does not decide

Who may give a built-in's name a new meaning, and for whom. Softanza's library does it on purpose in fourteen places (`Round`, `Abs`,
`Max`, `Min`, `Keys` and others), so the name cannot simply be refused. Three answers are put to the Principal (HARNESS-NEAR-SHADOW-01):
refuse the name; let a function replace a built-in only in its own file and the files loaded after it; or have the replacement said
with a word. Until one is ruled, the warning is how a desk learns of it.

## The court and the plants

`v99/court.py` runs its cases on haro and its checked build, the same bytes on both; a case's run is `haro check` on a file, or the
program itself. `v99/plants.py`, one build, six plants: the rule switched off; a method named too; a name haro.exe does not answer
named; only the exact spelling caught; a `.ring` file read; the finding made an error.

## One thing changed after the court spoke

The cases were written with two spaces after `warn`. The checker prints its kinds in a column five letters wide, so there are three.
The expected text was corrected once; the behaviour the cases ask for is as written.
