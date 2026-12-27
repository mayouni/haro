# Haro v0.101 -- `haro check --hook`, the check an AI assistant's hook runs; and the types a call shows

Fixtures first (`fixtures.json`, `court.py`: haro 0d0de9a, changed at a21be45 before the final code, the second row's at the commit
after it), this note second, the code third. The court is `court.py`, the plants `plants.py`, the count over this machine's repositories
`estate.py`. Two rows answered.

- **HARO-HOOK-01**, the Principal's "Build it" of 2026-12-27, to this desk's question "Build the check that runs by itself after each
  edit in Claude Code?". It follows his sentence of the same day: "The langage is mainly made to be used by AIs, so this hsould be
  enhanced in the site and the features (how a programmer can easily adopt it in it's Claude Code or VS Code etc)".
- **HARO-CHECK-CALLTYPE-01**, found by the first row's own trial the same evening.

## `haro check --hook`

**What there was.** An assistant that writes Haro checks its file when it is told to: the guide says "check it", and the assistant
runs `haro check`. Nothing ran the check for it. An assistant's hook is the place for that: Claude Code runs a hook's command after
each tool, and gives it the event as one JSON object on the standard input. The edited file's path is inside that object, so a hook
that checks it needs a program that reads JSON, and the two shells a hook runs in (bash, PowerShell) share none. On haro 0.100,
`haro check --hook` read `--hook` as a file's name, said `nothing parsed` and ended with 0.

**The rule now.** `haro check --hook` takes no other argument and reads one JSON object from the standard input.

- The edited file is the text at **`tool_input.file_path`**. That is where Claude Code's Write, Edit and MultiEdit put it.
- **Left alone -- ends with 0, writes nothing:**
  - an event that names no file (no `tool_input`, or no `file_path` in it): a command that was run, a search, the end of a turn;
  - a file whose name does not end with `.haro`, exactly so written (D54);
  - a **declaration**, a `.haro` file whose first word is `DEFINE`. `haro check` reads one as a program and counts errors in it; its
    judge is the `load` that forges its court (v0.70).
- **Any other `.haro` file is checked as `haro check <file>` checks it**: the file's folder, the files it loads, the same rules.
  - A report that counts no error: **ends with 0, writes nothing**. A warning alone is no error (v0.85).
  - A report that counts an error, or one whose compile stopped (v0.78), is **the hook's answer**: one line of JSON on the standard
    output, `{"decision":"block","reason":"<the report>"}`, and the command ends with 0. The `reason` is byte for byte the report
    `haro check <file>` prints. The line is ASCII alone: every other character is written as a `\u` escape, and a byte that is no
    UTF-8 (a file saved in Latin-1, quoted by its refusal) as `\ufffd`.
- **One line on the standard error, and 1**, for what is the assistant's own trouble and no fault of a program:
  - `the standard input is not the JSON object a hook is given` (no JSON, nothing at all, or JSON that is no object);
  - `the standard input is over 64 MiB`;
  - `tool_input.file_path is not a text`;
  - `could not read <path> (<why>)` for a `.haro` file that cannot be read -- `haro check` of such a file says `nothing parsed`
    and ends with 0;
  - `haro check --hook takes no other argument`.

**Why an answer in JSON, and not an ending with 2.** Claude Code gives a hook's words to its model in two ways: the standard error of a
hook that ends with 2, or the `reason` of a JSON answer on the standard output of one that ends with 0. The first form of this rung
took the 2. Tried in Claude Code 2.1.229 on Windows, the hook ran, found the error and wrote the report -- and the hook's ending was
read as 1, so the model was shown nothing and said the file was ready. PowerShell ran the hook, and `powershell -Command <program>`
ends with 1 for every ending of the program but 0; `cmd /c exit 2` under it gives 1 as well. Every case of the court had passed: the
court starts haro itself, and a hook has a shell in between. The JSON answer does not lean on the ending, and passes both shells. It is
ASCII because the same shell reads a program's output in a code page of its own. `haro check <file>` keeps 0 and 1: a gate reads it.

**The hook's line.** One command, the same in bash and in PowerShell, which opens with a bare program name (CLAUDE-HOOK-SHELL-01):

    { "hooks": { "PostToolUse": [ { "matcher": "Edit|Write|MultiEdit",
        "hooks": [ { "type": "command", "command": "haro check --hook" } ] } ] } }

**What it leaves to a later rung.** Another assistant's hook may write the path elsewhere than `tool_input.file_path`; each such form
is a case of its own, counted with that assistant. A declaration is left alone, and judging one in a hook asks for the forge beside
haro.

## The type a call shows

**What there was.** `haro check` names a text joined to a number where the file alone shows both types (v0.79): a literal, a name's
letter, or a call of `String`, `Integer`, `Decimal` or `Float`. With the hook in place and no guide, an assistant wrote
`print("Count: " + Len(vFruits))`. The run refuses it, `NO_COERCION`; the check said `0 error`; the hook was silent, and the assistant
reported a finished program. Of the 40 calls measured on the run, the checker knew the answers of four.

**The rule now.** In a `.haro` file, a call of a built-in whose answer has one type, whatever it is given, shows that type:

| shows | the built-ins |
|---|---|
| an integer | `Integer Len Find Floor Ceil Ascii Clock IntegerPart Random Sign` |
| a decimal | `Decimal` |
| a number of the kind it is given | `Abs Round Divide Pow` |
| a float | `Float Sqrt Sin Cos Tan ASin ACos ATan ATan2 SinH CosH TanH Exp Log Log10` |
| a text | `String Upper Lower Trim Left Right Char Copy Type Date Time Hex Text CurrentDir` |
| a boolean | `FExists DirExists IsEmpty HasKey Near` |

- What the types were already used for reads them: `haro/no-coercion`, `haro/number-mix`, `haro/index-not-integer`,
  `haro/integer-expected`.
- **A text joined to a boolean** is `haro/no-coercion` too: a call above, `true` or `false`, or a name lettered `b`. The run refuses it.
- **A name the program defines is the program's**: a function, a method or a class of that name, in any file of the program, and the
  call shows nothing. Where the program's names are not all known, only the four of v0.79 show their type.
- A built-in that answers by what it is given shows nothing: `SubStr` answers a text or a place, `Max` what it compares.

**Fixtures changed before the court spoke on the final code.** H05 and H07 first held `x = 1` in a function, which a file read by the
older rules accepts; they hold `exit` outside a loop now, an error however the file is read, so the plant that checks any file fails
H05, H06 and H07. H02, H03, H10 and H19 to H23 asked for the first form's ending with 2; they ask for the JSON answer. H26 and H27
are new with it.

**Two faults of the instruments, found by the plants** (14 of 20 caught at their first run). The court could not print a failure whose
text holds a character outside its pipe's code page: it stopped at H26, and six plants read as missed. It writes UTF-8 now. H09's
declaration was one part long, and `haro check` counts no error in that; it holds two parts now, as H08's does.
