# Haro v0.85 -- `haro check` ends with 1 when it reports an error

Fixtures first (`fixtures.json`, `court.py`, haro a82a2c8), this note second, the code third. The court is `court.py`; the plants are
`plants.py`. One row answered: HARO-CHECKEXIT-01 (the Takamba desk, 2026-12-02; routed by Central 2026-12-16).

**What it did.** `haro check <file>` printed its report and ended with 0 whatever the report counted. The only other ending was 1
when the compiler stopped before the unit's end (v0.78, HARO-COMPILE-EXIT-01). A file whose every statement the run refuses read
"6 error" and ended with 0, while running it ended with 1 at the first of them. A hook or a gate that reads the exit code passed it.

**The rule now.**
- `haro check` ends with **1** when its report counts one error or more, and with **0** when it counts none.
- A warning, a perf or a note does not change the ending: `0 error, 1 warn` ends with 0.
- The count is the report's own last line, `<n> error, ...`. A file loaded from outside the named file's folder is read for its
  names and is not reported, so its errors are not in the count; `--all` reports it, and then they are.
- A check whose compiler stopped ends with 1, as since v0.78; its report says `refused-form: NOT checked -- the compiler stopped`,
  so a reader tells the two apart by the report, and a gate needs only "not 0".
- `haro check --facts` ends with 0 on a unit it read. It prints data: a finding in it is a record for its reader, not a verdict.

**What reads it.** A gate written for v0.84 that runs `haro check` and stops on a non-zero exit now stops on every file whose report
counts an error. Before the shared haro.exe changes, every repository of this machine that tracks `.haro` files is counted
(`runtime/v85/count_exit.py`), and each desk with such a file is told in its mailbox.
