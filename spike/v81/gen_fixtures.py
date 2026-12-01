"""Haro v0.81's fixtures (HARO-COURT-CLAUSE-01), written BEFORE any code: a LANGUAGE's COURT names one file, read from the
declaration's own folder, and the forge refuses a COURT that names no file there.

Each case is a folder of spike/v81/cases/ holding a declaration of the lamp language (lamp.haro) and whatever its COURT names.
The court copies the case's folder into a folder of its own before it runs anything, so every case is also a declaration
judged away from where it was written. Four kinds of case:

  forge   forge.haro on the case's lamp.haro, run in `cwd` (`case`: the case's folder, the declaration given by its bare name;
          `spike`: the forge's own folder; `root`: the repository's root; the declaration given by its full path in both):
          `forged lamp` on the first line, or the first line holds `refusal`
  meta    haro.haro on the case's lamp.haro: `ok` on the first line (the meta-court judges a declaration's form alone)
  load    haro.exe runs the case's program.haro, which loads lamp.haro: its output is `prints`, or its output holds `refusal`
  line    as forge, and the first line starts with `starts` (the refusal stands at the COURT clause's own line)

`{ABS}` in a declaration is put back, when the case is copied, as the full path of the copied folder, and `{REL}` as its path
from the repository's root (forward slashes both), so a COURT can name an absolute path, or a path from the root, that exists.

What v0.80 answered is written beside each case where it differs (`was`), so the change is read off the fixtures alone.

  python spike/v81/gen_fixtures.py      writes spike/v81/fixtures.json and spike/v81/cases/
"""
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
CASES = os.path.join(HERE, 'cases')

STUB = '{"cases": []}\n'


def lamp(court):
    return ('-- lamp.haro -- a small language for v0.81\'s cases: a lamp shows a level from 1 to 9\n\n'
            'DEFINE LANGUAGE lamp AS (\n  VERSION "0.81", GRAMMAR "0.81",\n  COURT "' + court + '",\n  EXTENSION ".lamp"\n'
            ') RATIONALE "A lamp and its level: the court of v0.81\'s cases"\n\n'
            'DEFINE RANGE level AS (\n  MIN 1, MAX 9,\n  MESSAGE "A level is 1 to 9, and {value} is outside that",\n'
            '  CODE "LEVEL_OUT_OF_RANGE"\n) RATIONALE "A lamp has nine levels"\n\n'
            'DEFINE DECLARATION show AS (\n  VERB "SHOW",\n  SEATS [level: level]\n) RATIONALE "A lamp shows a level"\n')


PROGRAM = ('load "lamp.haro"\n'
           'sLamp = lamp.Judge(\'DEFINE SHOW hall AS (LEVEL 4) RATIONALE "evening"\')\n'
           'print sLamp\n')

# folder -> {file: text}; a value of None makes a folder
FOLDERS = {
    'beside':  {'lamp.haro': lamp('cases.json'), 'cases.json': STUB, 'program.haro': PROGRAM},
    'below':   {'lamp.haro': lamp('court/cases.json'), 'court/cases.json': STUB},
    'above':   {'inner/lamp.haro': lamp('../cases.json'), 'cases.json': STUB},
    'none':    {'lamp.haro': lamp('cases.json'), 'program.haro': PROGRAM},
    'folder':  {'lamp.haro': lamp('court'), 'court/README.md': 'a folder, not the court\'s cases\n'},
    'root':    {'lamp.haro': lamp('{REL}/cases.json'), 'cases.json': STUB},
    'cwd':     {'lamp.haro': lamp('forge.haro'), 'cases.json': STUB},
    'two':     {'lamp.haro': lamp('a.json, b.json'), 'a.json': STUB, 'b.json': STUB},
    'abs':     {'lamp.haro': lamp('{ABS}/cases.json'), 'cases.json': STUB},
    'empty':   {'lamp.haro': lamp(''), 'cases.json': STUB},
}

cases = []


def forge(id_, what, folder, cwd, refusal=None, decl='lamp.haro', was=None, starts=None):
    c = {'id': id_, 'kind': 'line' if starts else 'forge', 'what': what, 'folder': folder, 'cwd': cwd, 'declaration': decl}
    if refusal:
        c['refusal'] = refusal
    if starts:
        c['starts'] = starts
    if was:
        c['was'] = was
    cases.append(c)


# the convention: COURT is read from the declaration's own folder
forge('F01', 'a COURT naming a file beside the declaration is forged, the forge run in the declaration\'s folder', 'beside', 'case')
forge('F02', 'a COURT naming a file beside the declaration is forged, the forge run in its own folder', 'beside', 'spike')
forge('F03', 'a COURT naming a file beside the declaration is forged, the forge run at the repository\'s root', 'beside', 'root')
forge('F04', 'a COURT naming a file in a folder below the declaration\'s is forged', 'below', 'spike')
forge('F05', 'a COURT naming a file in the folder above the declaration\'s is forged', 'above', 'spike', decl='inner/lamp.haro')

# refused: a COURT that names no file, read from the declaration's folder
forge('F06', 'a COURT naming no file is refused, with the path it names', 'none', 'spike',
      refusal='COURT "cases.json" names no file, read from the declaration\'s folder', was='forged lamp')
forge('F07', 'a COURT naming a folder is refused: it names no file', 'folder', 'spike',
      refusal='COURT "court" names no file, read from the declaration\'s folder', was='forged lamp')
forge('F08', 'a COURT written from the repository\'s root is refused, though the forge runs at the root and the file is there',
      'root', 'root', refusal='/cases.json" names no file, read from the declaration\'s folder',
      was='forged lamp')
forge('F09', 'a COURT naming a file of the forge\'s own folder is refused, though the forge runs there', 'cwd', 'spike',
      refusal='COURT "forge.haro" names no file, read from the declaration\'s folder', was='forged lamp')
forge('F10', 'a COURT naming two files is refused: it names one file', 'two', 'spike',
      refusal='COURT "a.json, b.json" names no file, read from the declaration\'s folder', was='forged lamp')
forge('F11', 'an empty COURT is refused: it names no file', 'empty', 'spike',
      refusal='COURT "" names no file, read from the declaration\'s folder', was='forged lamp')
forge('F12', 'an absolute COURT is refused, though the file it names is there', 'abs', 'spike',
      refusal='is an absolute path: COURT is written from the declaration\'s folder', was='forged lamp')
forge('F13', 'the refusal stands at the COURT clause\'s own line', 'none', 'case', starts='haro (line 5): COURT "cases.json"',
      was='forged lamp')

# the meta-court judges a declaration's form alone: a COURT naming no file is still a declaration
cases.append({'id': 'M01', 'kind': 'meta', 'what': 'the meta-court judges a declaration whose COURT names no file: its form is whole',
              'folder': 'none', 'declaration': 'lamp.haro'})
cases.append({'id': 'M02', 'kind': 'meta', 'what': 'the meta-court judges a declaration whose COURT names a file',
              'folder': 'beside', 'declaration': 'lamp.haro'})

# a program that loads a declaration forges it: the same rule, the refusal in the program's own run
cases.append({'id': 'L01', 'kind': 'load', 'what': 'a program loads a declaration whose COURT names a file beside it, and judges',
              'folder': 'beside', 'program': 'program.haro', 'prints': 'DEFINE SHOW hall AS (LEVEL 4) RATIONALE "evening"\n'})
cases.append({'id': 'L02', 'kind': 'load', 'what': 'a program that loads a declaration whose COURT names no file is refused, '
              'in the forge\'s words', 'folder': 'none', 'program': 'program.haro',
              'refusal': 'COURT "cases.json" names no file, read from the declaration\'s folder',
              'was': 'DEFINE SHOW hall AS (LEVEL 4) RATIONALE "evening"'})

shutil.rmtree(CASES, ignore_errors=True)
for folder, files in FOLDERS.items():
    for name, text in files.items():
        p = os.path.join(CASES, folder, *name.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)

fx = {'rung': 'v0.81', 'subject': 'HARO-COURT-CLAUSE-01: a LANGUAGE\'s COURT names one file, read from the declaration\'s folder; '
      'the forge refuses one that names no file there', 'cases': cases}
with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(fx, f, indent=1, ensure_ascii=False)
    f.write('\n')
print(len(cases), 'cases;', len(FOLDERS), 'folders')
