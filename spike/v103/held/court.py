"""HF-224 to HF-227, four faults found while `haro resident` was compared with the Rust program, each repaired in both programs.

  HF-224  a file given to a running program did not know that an earlier one had declared a record, or a function `maybe`
  HF-225  a class that names itself, or its own child, as its parent never let the compiler end: it has no parent
  HF-226  empty parentheses as a statement of a `.ring` file (`Bye()` is `Bye`, then `()`) ended the compiler with a crash: they are refused
  HF-227  a file given after one that loads a library of judged declarations could end the program with a crash

The answers are written by hand: what each file says is what one program written whole says.

  python -I spike/v103/held/court.py                 haro and the checked build, as paths.py finds them
  python -I spike/v103/held/court.py <haro.exe>...   these builds
  --plant                                            one answer doctored, so the court must fail
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
import paths

FILES = {
    'record.haro': 'record User\n\ttName\n\tiAge\nend\n',
    'user.haro': 'rAda = User("ada", 36)\nprint rAda.tName + " " + String(rAda.iAge)\n',
    'find.haro': 'func Find(kId) maybe\n\tif kId = "a"\n\t\treturn 7\n\tend\n\treturn none\nend\n',
    'found.haro': 'print Find("a") else 0\nprint Find("b") else 0\n',
    'broken.haro': 'func Other(kId) maybe\n\treturn none\nend\nprint (\n',
    'self.haro': 'class Own from Own\n\tdef Go\n\t\treturn 1\n\tend\nend\noOwn = new Own()\nprint oOwn.Go()\n',
    'ring.haro': 'class First from Second\n\tdef Go\n\t\treturn 1\n\tend\nend\nclass Second from First\n\tdef Stop\n\t\treturn 2\n\tend\nend\noTwo = new Second()\nprint oTwo.Stop()\n',
    'code.haro': 'try\n\tAdmitCode("given", "Bye()")\ncatch e\n\tprint "refused"\nend\nprint "goes on"\n',
    'app.haro': 'load "doors.haro"\nsDoors = doors\'DEFINE ROOT data AS (AT "data", ALLOWS [read]) RATIONALE "the data of this court"\'\n',
    'place.haro': 'try\n\tsDoors.Place("data", "../out")\ncatch e\n\tprint e.Code()\nend\n',
    'judged.haro': 'load "doors.haro"\nsMore = doors\'DEFINE ROOT more AS (AT "more", ALLOWS [read]) RATIONALE "more"\'\nprint "judged"\n',
}
# what is asked, the files given to `haro resident` or one file run alone, what the program says, and how many of its files it refuses
CASES = [
    ('a record of an earlier file', ['resident', 'record.haro', 'user.haro'], ['ada 36'], 0),
    ('a maybe function of an earlier file', ['resident', 'find.haro', 'found.haro'], ['7', '0'], 0),
    ('both, after a file that is refused', ['resident', 'record.haro', 'find.haro', 'broken.haro', 'user.haro', 'found.haro'], ['ada 36', '7', '0'], 1),
    ('a class that is its own parent', ['self.haro'], ['1'], 0),
    ('two classes, each the parent of the other', ['ring.haro'], ['2'], 0),
    ('the same, given to a running program', ['resident', 'self.haro', 'ring.haro'], ['1', '2'], 0),
    ('empty parentheses as a statement', ['resident', 'code.haro'], ['refused', 'goes on'], 0),
    ('a file after one that declares its doors', ['resident', 'app.haro', 'place.haro'], ['PLACE_ESCAPES'], 0),
    ('a sentence of the same language, judged in a later file', ['resident', 'app.haro', 'judged.haro', 'place.haro'], ['judged', 'PLACE_ESCAPES'], 0),
]
if '--plant' in sys.argv:
    CASES[0][2].append('planted')
exes = [a for a in sys.argv[1:] if not a.startswith('--')] or [paths.HARO_VM, paths.TWIN]
d = os.path.join(ROOT, 'runtime', 'v103', 'held')
shutil.rmtree(d, ignore_errors=True)
os.makedirs(d)
for name, text in FILES.items():
    with open(os.path.join(d, name), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
ENV = dict(os.environ, HARO_RESIDENT_CHECK='1', HARO_NOIMAGE='1')
ENV.setdefault('HARO_HOME', os.path.join(ROOT, 'spike'))
bad = 0
for exe in exes:
    for what, given, says, refused in CASES:
        try:
            r = subprocess.run([os.path.abspath(exe), *given], cwd=d, stdin=subprocess.DEVNULL, capture_output=True, timeout=20, env=ENV)
            out = (r.stdout + b'\n' + r.stderr).decode('utf-8', 'replace').replace('\r', '').split('\n')
        except subprocess.TimeoutExpired:
            out = ['it never ends']
        got = [l for l in out if l.strip() and not re.match(r'admitted |refused  |resident: |  +-- program unchanged|  +\w+\.haro:\d', l)]
        said = sum(l.startswith('refused  ') for l in out)
        if got != says or said != refused:
            bad += 1
            print(f'  FAIL {what}, on {exe}: it says {got[:6]} and refuses {said}, not {says} and {refused}')
n = len(CASES) * len(exes)
print(f'v0.103 held: {n - bad} of {n} programs keep what each file gave them')
sys.exit(1 if bad else 0)
