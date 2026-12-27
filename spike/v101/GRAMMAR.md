# Haro v0.101 -- `haro check --hook`, the check an AI assistant's hook runs

Fixtures first (`fixtures.json`, `court.py`, haro 0d0de9a), this note second, the code third. The court is `court.py`; the plants are
`plants.py`. One row answered: HARO-HOOK-01, the Principal's "Build it" of 2026-12-27, to this desk's question "Build the check that
runs by itself after each edit in Claude Code?". It follows his sentence of the same day: "The langage is mainly made to be used by
AIs, so this hsould be enhanced in the site and the features (how a programmer can easily adopt it in it's Claude Code or VS Code etc)".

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
  - A report that counts an error, or one whose compile stopped (v0.78): the report is written **on the standard error**, byte for
    byte what `haro check <file>` prints on its standard output, and the command **ends with 2**.
- **One line on the standard error, and 1**, for what is the assistant's own trouble and no fault of a program:
  - `the standard input is not the JSON object a hook is given` (no JSON, nothing at all, or JSON that is no object);
  - `the standard input is over 64 MiB`;
  - `tool_input.file_path is not a text`;
  - `could not read <path> (<why>)` for a `.haro` file that cannot be read -- `haro check` of such a file says `nothing parsed`
    and ends with 0;
  - `haro check --hook takes no other argument`.
- Nothing is ever written on the standard output.

**Why 2, and why the standard error.** Claude Code reads a hook's ending: with 0 it goes on, and what the hook wrote stays out of
the model's sight; with 2 it gives the hook's standard error to the model, beside the tool's own result; any other code is shown to
the person as the hook's own failure and is not given to the model. So 2 is the one ending that puts Haro's refusal, with its line
and the form to write instead, in front of the assistant that made the edit. `haro check <file>` keeps 0 and 1: a gate reads it.

**The hook's line.** One command, the same in bash and in PowerShell, which opens with a bare program name (CLAUDE-HOOK-SHELL-01):

    { "hooks": { "PostToolUse": [ { "matcher": "Edit|Write|MultiEdit",
        "hooks": [ { "type": "command", "command": "haro check --hook" } ] } ] } }

**What it leaves to a later rung.** Another assistant's hook may write the path elsewhere than `tool_input.file_path`; each such form
is a case of its own, counted with that assistant. A declaration is left alone, and judging one in a hook asks for the forge beside
haro.

**A fixture changed before the court spoke.** H05 and H07 first held `x = 1` in a function, which a file read by the older rules
accepts; with the file's name no longer looked at they would still have passed. They hold `exit` outside a loop now, an error however
the file is read, so the plant that checks any file fails all three of H05, H06 and H07. The change was made after 0d0de9a and before
the code's first run.
