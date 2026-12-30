"""HF-223: a program that is given files while it runs (`haro resident`) holds a class with the attributes and the methods its parents gave it when it
came. A class that comes after one that names it as its parent is refused, and the program goes on as it was. The answers are written by hand:
what each file says is what a program written whole says of the same classes.

  python -I spike/v103/late/court.py                 haro and the checked build, as paths.py finds them
  python -I spike/v103/late/court.py <haro.exe>...   these builds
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

COUNTER = 'class Counter\n\tiCount = 1\n\tdef Up\n\t\tiCount++\n\t\treturn iCount\n\tend\nend\n'
LOUDER = 'class Louder from Counter\n\tiBy = 10\n\tdef By\n\t\treturn iBy\n\tend\nend\n'
THIRD = 'class Third from Louder\n\tiThird = 3\n\tdef Both\n\t\treturn [iBy, iThird]\n\tend\n\tdef All\n\t\treturn [iBy, iThird, iCount]\n\tend\nend\n'
FILES = {
    'plain.haro': 'print "starts"\n', 'counter.haro': COUNTER, 'louder.haro': LOUDER, 'third.haro': THIRD,
    'all.haro': 'oOne = new Third()\nprint oOne.All()\nprint oOne.Up()\n', 'both.haro': 'oOne = new Louder()\nprint oOne.By()\n',
    'whole.haro': 'oOne = new Third()\nprint oOne.All()\nprint oOne.Up()\n' + THIRD + LOUDER + COUNTER,
}
LATE = ('refused  counter.haro: class Counter: class Louder, admitted earlier, names it as its parent and was laid out without one', '')
# the files given, in their order; then what the program says, without the lines that count what was admitted
CASES = [
    ('each parent before its child', ['plain.haro', 'counter.haro', 'louder.haro', 'third.haro', 'all.haro'], ['starts', '10', '3', '1', '2'], []),
    ('a parent after its child', ['plain.haro', 'louder.haro', 'counter.haro', 'both.haro'], ['starts', '10'], [LATE[0]]),
    ('the first file holds the child', ['louder.haro', 'counter.haro', 'both.haro'], ['10'], [LATE[0]]),
    ('all three in one file, the child first', ['plain.haro', 'whole.haro'], ['starts', '10', '3', '1', '2'], []),
]
if '--plant' in sys.argv:
    CASES[1][2].append('planted')
exes = [a for a in sys.argv[1:] if not a.startswith('--')] or [paths.HARO_VM, paths.TWIN]
d = os.path.join(ROOT, 'runtime', 'v103', 'late')
shutil.rmtree(d, ignore_errors=True)
os.makedirs(d)
for name, text in FILES.items():
    with open(os.path.join(d, name), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
bad = 0
for exe in exes:
    for what, given, says, refused in CASES:
        r = subprocess.run([os.path.abspath(exe), 'resident', *given], cwd=d, stdin=subprocess.DEVNULL, capture_output=True, timeout=30, env=dict(os.environ, HARO_RESIDENT_CHECK='1'))
        out = (r.stdout + b'\n' + r.stderr).decode('utf-8', 'replace').replace('\r', '').split('\n')
        got = [l for l in out if l.strip() and not re.match(r'admitted |refused |resident: |  +-- program unchanged', l)]
        said = [l.strip() for l in out if l.startswith('refused ')]
        if got != says or said != refused:
            bad += 1
            print(f'  FAIL {what}, on {exe}: it says {got} and refuses {said}, not {says} and {refused}')
n = len(CASES) * len(exes)
print(f'v0.103 late: {n - bad} of {n} programs hold each class as it stood when it came')
sys.exit(1 if bad else 0)
