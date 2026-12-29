"""HARO-KEYINDEX-01 (HF-217): a list read by key sees every pair, however it came, and every key, however it was written. A list of eight pairs or
more that was read by its key keeps an index; the index was not told of a pair added with `+` or Add, nor of a key written over in its pair, and
the read answered "" for a pair that stood in the list. The programs beside this file, on haro and on its checked build, against the
answers written beside them by hand; far.haro is a float of 301 digits in a refusal, which said `the float 0f`.

  python -I spike/v103/keys/court.py                 haro and the checked build, as paths.py finds them
  python -I spike/v103/keys/court.py <haro.exe>...   these builds
  --plant                                            one answer doctored, so the court must fail
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
import paths

exes = [a for a in sys.argv[1:] if not a.startswith('--')] or [paths.HARO_VM, paths.TWIN]
bad = 0
for exe in exes:
    for name in ('keys.ring', 'maps.haro', 'far.haro'):
        r = subprocess.run([os.path.abspath(exe), name], cwd=HERE, stdin=subprocess.DEVNULL, capture_output=True, timeout=60, env=dict(os.environ, HARO_NOIMAGE='1'))
        said = (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n').splitlines()
        with open(os.path.join(HERE, name.split('.')[0] + '.txt'), encoding='utf-8') as f:
            owed = f.read().splitlines()
        if '--plant' in sys.argv and name == 'maps.haro':
            owed[1] = '100'
        wrong = [(i + 1, a, b) for i, (a, b) in enumerate(zip(said, owed)) if a != b]
        if wrong or len(said) != len(owed) or r.returncode:
            bad += 1
            print(f'  FAIL {name} on {exe}: ended with {r.returncode}, {len(said)} lines of {len(owed)}, ' + '; '.join(f'line {n} is {a!r}, not {b!r}' for n, a, b in wrong[:6]))
print(f'v0.103 keys: {3 * len(exes) - bad} of {3 * len(exes)} programs answer what is written beside them')
sys.exit(1 if bad else 0)
