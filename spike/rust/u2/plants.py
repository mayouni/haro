"""Each protection of the Rust compiler switched off in turn: compiled.py must then say NOT the same (fixtures.json, `plants`).

  python -I spike/rust/u2/plants.py [name ...]     from a build made with the plants in (runtime/rust: --example u2p --features plants)
"""
import concurrent.futures
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
KINDS = ('case', 'haro', 'ring')


def asked(name):
    """the first kind of program whose answers change, and what was said of each"""
    said = []
    for kind in KINDS:
        r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'compiled.py'), '--with', name, '--kind', kind],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        said += ['%s: %s %s of %s' % ((kind,) + m) for m in re.findall(r'(dis|state) +(\d+) of +(\d+) the same', r.stdout)] or [r.stderr[-300:]]
        if r.returncode == 1 and 'NOT the same' in r.stdout:
            return kind, said
    return None, said


names = sys.argv[1:] or list(FIX['plants'])
missed = []
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    # `none` names no protection: the build with plants must then be the same everywhere, or the others show nothing
    for name, (kind, said) in zip(['none'] + names, pool.map(asked, ['none'] + names)):
        ok = (kind is None) == (name == 'none')
        print('%-10s %s  (%s)' % (name, 'the comparison fails' if kind else 'the same', '; '.join(said)), flush=True)
        if not ok:
            missed.append(name)
print('every protection is asked for' if not missed else 'not asked for: ' + ', '.join(missed))
sys.exit(1 if missed else 0)
