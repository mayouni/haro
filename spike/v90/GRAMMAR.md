# Haro v0.90 -- `haro fmt` lays a `.haro` file out, and touches nothing else

HARO-FMT-HARO-01, found writing v0.89. Fixtures first (`fixtures.json`, `court.py`, haro 565d96d), this note second, the code third. The
court is `court.py`, the plants `plants.py`, every file of this machine `estate.py`. The decision is D113.

**What it did.** The printer of `vm/src/fmt.zig` was ported from rung 18 and knows the constructs of a `.ring` file. On a `.haro` file it
left out the `end` of every definition, closed blocks with words v0.55 refuses, printed `print 1` as two statements, and refused a file
that writes a map, `maybe` or a resolving `else`. `--write` put that over the file.

**What it does now.** A `.haro` file has one form for each construct already (D67), so there is nothing to make canonical but its layout.
`vm/src/layout.zig` sets the blanks a line begins and ends with, and the line ends after the last line; it changes no other byte.

| line | what | cases |
|---|---|---|
| L1 | a tab for each open block; `end`, `else`, `elseif`, `case`, `catch`, `finally` and `again` stand at their block's level (`case` at its `switch`'s: 707 of the estate's 728) | F01, F02, F07, F10 |
| L2 | one level more for the lines inside brackets, counted by the line that opened them; a closing bracket at that line's level | F08, F10 |
| L3 | one level more for a line that goes on with the statement before it: an operator, a comma or a dot at that line's end, or a dot, `and`, `or` at this one's start | F09 |
| L4 | a line that begins inside a text or a comment is left as it is; so are the blanks before a line end a text holds | F06 |
| L5 | blanks at a line's end go, empty lines stay, the file ends with one line end, and a CRLF line keeps its CRLF | F11, F12 |
| L6 | nothing is printed or written, and the words say why, for a definition without its `end`, a block closed by an old word, a file the parser reads with an error, and a declaration | F13, F14, F15, F18 |

**Why it can be trusted with `--write`.** The blocks are those of the token pass that gives them to the compiler, so the two cannot
disagree. And the result is checked before it is given: its bytes without blanks are the file's, and its tree is the file's tree, or
nothing is printed.

**On the estate** (`estate.txt`): of 1,869 `.haro` files it lays out 1,758 -- 1,030 were so already -- and refuses 111, 56 of them
declarations. No byte lost, no file changed when laid out twice, no refused file touched. The 19 "other trees" are comments whose trailing
blanks went: the node is the same, its text shorter.

**A `.ring` file** is printed as it was. **What it does not take yet**: a file that loads a declaration and writes `of <language>` on a
header is refused (the loader, not the token pass, reads that), by the words of L6.
