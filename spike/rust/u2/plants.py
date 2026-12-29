"""Each protection of the Rust compiler switched off in turn: compiled.py must then say NOT the same (fixtures.json, `plants`).

  python -I spike/rust/u2/plants.py [name ...]     from a build made with the plants in (runtime/rust: --example u2p --features plants)
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
missed = []
for name in sys.argv[1:] or FIX['plants']:
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'compiled.py'), '--with', name, '--kind', FIX.get('asked_by', {}).get(name, 'haro,case,ring')],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    said = ', '.join('%s %s of %s' % m for m in re.findall(r'(dis|state) +(\d+) of +(\d+) the same', r.stdout))
    ok = r.returncode == 1 and 'NOT the same' in r.stdout
    print('%-10s %s  (%s)' % (name, 'the comparison fails' if ok else 'NOBODY ASKS FOR IT', said or r.stderr[-300:]), flush=True)
    if not ok:
        missed.append(name)
print('every protection is asked for' if not missed else 'not asked for: ' + ', '.join(missed))
sys.exit(1 if missed else 0)
