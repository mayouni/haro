"""port/ranges.py on one tree: what it writes, byte for byte, what it leaves alone, and that the program prints the same before and after.

  python spike/v92/ranges_court.py [--plant]
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
sys.argv = [sys.argv[0]]
import paths

WAS = ('iN = 3\nvR = 1:4\nprint Len(1:iN)\nmA = ["a": 1]\nprint "1:2" # 1:2\nfor i in iN:4\n\tprint i\nend\nif Len(1:2) = 2 and Len(1 : 2) != 3\n\tprint Len(-1:1)\nend\n'
       'func F(pvX, piB = 2)\n\treturn Len(pvX) + piB\nend\nprint F(X: 1:3)\nprint mA["a"] else 0\nvS = 1:2\nvS + 7\nprint Len((1:2) + 9)\nprint Len(1:2+9)\n')
NOW = ('iN = 3\nvR = 1 to 4\nprint Len(1 to iN)\nmA = ["a": 1]\nprint "1:2" # 1:2\nfor i in iN to 4\n\tprint i\nend\nif Len(1 to 2) = 2 and Len(1 to 2) != 3\n\tprint Len(-1 to 1)\nend\n'
       'func F(pvX, piB = 2)\n\treturn Len(pvX) + piB\nend\nprint F(X: 1 to 3)\nprint mA["a"] else 0\nvS = 1 to 2\nvS + 7\nprint Len((1 to 2) + 9)\nprint Len((1 to 2)+9)\n')
if PLANT:
    NOW = NOW.replace('1 to 4', '1:4')
d, o = (os.path.join(ROOT, 'runtime', 'v92', x) for x in ('ranges', 'ranges_out'))
for x in (d, o):
    shutil.rmtree(x, ignore_errors=True)
os.makedirs(os.path.join(d, 'sub'))
files = {'a.haro': WAS, 'sub/b.haro': 'mB = ["x": 1]\nprint Len(Keys(mB))\n', 'c.ring': 'x = 1:3\n', 'lamp.haro': 'DEFINE LANGUAGE lamp AS (\nA 1:2\n)\n'}
for n, t in files.items():
    open(os.path.join(d, n), 'w', encoding='utf-8', newline='\n').write(t)
r = subprocess.run([sys.executable, os.path.join(ROOT, 'port', 'ranges.py'), 'apply', d, '--out', o], capture_output=True)
bad = []
got = [os.path.relpath(os.path.join(a, f), o).replace('\\', '/') for a, _, fs in os.walk(o) for f in fs]
if r.returncode or got != ['a.haro']:
    bad.append(f'ended with {r.returncode}, wrote {got}: {(r.stdout + r.stderr).decode("utf-8", "replace")[-300:]}')
elif open(os.path.join(o, 'a.haro'), encoding='utf-8', newline='').read() != NOW:
    bad.append('wrote ' + repr(open(os.path.join(o, 'a.haro'), encoding='utf-8').read()))
if any(open(os.path.join(d, n), encoding='utf-8', newline='').read() != t for n, t in files.items()):
    bad.append('touched the tree it read')
for exe in paths.need_bins():
    a, b = (subprocess.run([exe, 'a.haro'], cwd=x, capture_output=True, env=dict(os.environ, HARO_NOIMAGE='1')) for x in (d, o if got else d))
    if (a.stdout, a.returncode) != (b.stdout, b.returncode) or a.returncode:
        bad.append(f'prints another thing: {a.stdout[-80:]!r} and {b.stdout[-80:]!r}, {(a.stderr + b.stderr)[-200:]!r}')
print('RANGES COURT ' + ('FAIL ' + '; '.join(bad) if bad else 'passes: 10 ranges, one file of four written, the same output before and after on both builds'))
sys.exit(1 if bad else 0)
