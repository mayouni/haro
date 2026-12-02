# Haro v0.81 -- a COURT names one file

Fixtures first (`gen_fixtures.py`, `fixtures.json`, `cases/`, `court.py`, haro 31ffd05), this note second, the code third.
The court is `court.py`; the plants are `plants.py`.

## What the clause was on v0.80

A LANGUAGE declaration names its court cases with `COURT "<path>"`. The meta-court required the clause, stored its text and
printed it, and nothing ever opened the file. Of the 43 declarations on this machine that wrote one (v0.80's count), 28 named
no file: 27 of Haro's own, written for folders of the time before the cut (`zing/conformance/fixtures.json`,
`ringflex/fixtures`, two paths joined by a comma), and 1 of iris's. Of the 15 that named a file, 6 were read from the
declaration's folder and 9 from the repository's root.

## The rule

- **COURT names one file, read from the declaration's own folder.** `COURT "cases.json"` is the file beside the declaration;
  `COURT "court/cases.json"` and `COURT "../cases.json"` are read from that folder too.
- **The forge refuses a COURT that names no file there**, at the COURT clause's own line:
  `haro (line 5): COURT "cases.json" names no file, read from the declaration's folder`. A folder is no file; an empty
  path, two paths and a path written from the repository's root or from the folder the forge runs in name no file.
- **An absolute path is refused even where its file exists**:
  `COURT "D:/x/cases.json" is an absolute path: COURT is written from the declaration's folder`. A declaration is moved with
  its cases, and an absolute path would hold it to one machine.
- **A program's `load` of a declaration forges it**, so the same rule holds there: the program is refused when it is compiled,
  in the forge's words.
- **The meta-court judges a declaration's form alone**, as before (`haro.haro lamp.haro` answers `ok` for a declaration whose
  COURT names no file).

No code is new: a refusal is the meta-court's own `haro (line N): ...`, written by the forge.

## Why the forge, and not the meta-court

Counted before any code, by a probe over the whole 85-stage guard (`runtime/v80/courtprobe.log`): of 2,267 judgments of a
declaration, about 2,200 met a COURT naming no file. Almost all of them are the earlier rungs' embedded fixtures, which the
courts write into folders holding nothing else and judge with the meta-court (`COURT "x"` alone, 818 times). A refusal in
the meta-court would change thirty rungs' recorded answers. The forge is where a declaration becomes a court that judges
sentences, which is the one place where its cases belong with it. There, the guard met a dozen of Haro's declaration files,
the two languages of v0.70's programs, and the copies the courts make of them.

## What moved

- Haro's 31 declarations in `spike/` that named no file, or named one from the root, each name their own rung's cases now,
  written from their folder (`a_v09.haro`: `v09/a_cases.json`; `doors.haro`: `v72/fixtures.json`; `v15/*.haro`:
  `multi_cases.json`).
- v0.70's three languages and v0.71's two copies name `../fixtures.json`; the two courts' kept-image case copies the rung's
  fixtures above the cases' folder, as the cases stand in the spike.

## The court

17 cases, on haro and on its checked build, the same bytes on both: 13 forge, 2 meta, 2 load. Each case's folder is copied
before it runs, so every case is also a declaration judged away from where it was written. On v0.80, 8 of 17 passed; each
fixture that differs says what v0.80 answered (`was`).

## The plants

`plants.py` copies spike's libraries into a temporary folder, switches off one protection at a time, and runs the court on the
copy. 6 of 6 caught, each by the fixture it exists for: an absolute path read as written (F12); a COURT naming no file forged
(F06, F07, F10, F11, L02); the path read from the folder the forge runs in (F02, F08, F09); a folder taken for a file (F07); the
refusal put at the LANGUAGE's first line (F13); the forge not asking (F06, L02).
