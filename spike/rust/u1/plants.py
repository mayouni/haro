"""U1 of doc/RUST.md: every protection of Haro's own parser in Rust is asked for by a text of the corpus.

  python -I spike/rust/u1/plants.py [name ...]

The Rust program is built a second time with its plants (`--features plants`, the example u1p): HARO_PLANT names one protection, and that one is
off. For each name of fixtures.json's `plants` the comparison of the trees and of the layout must then FAIL; with no name it must pass.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
names = sys.argv[1:] or ['none'] + list(json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))['plants'])
bad = 0
for n in names:
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'reading.py'), '--only', 'tree,fmt', '--with', n], capture_output=True, text=True, encoding='utf-8')
    m = re.search(r'(?m)^NOT the same: (\d+) answers$', r.stdout)
    off = int(m.group(1)) if m else 0 if re.search(r'(?m)^the same$', r.stdout) else None
    ok = off is not None and (off == 0) == (n == 'none')
    bad += not ok
    print('%-14s %s%s' % (n, 'the comparison did not run: ' + (r.stdout + r.stderr)[-300:] if off is None else '%d answers differ' % off, '' if ok else '   <-- WRONG'), flush=True)
print('every protection is asked for' if not bad else '%d of %d are NOT as they must be' % (bad, len(names)))
sys.exit(1 if bad else 0)
