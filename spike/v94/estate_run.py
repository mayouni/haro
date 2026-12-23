"""v0.94's run-time estate check: every one of stzlib's own .haro tests, run on v0.93 and on v0.94 with the shared engine, the whole output
compared (numbers and temporary paths masked). stzlib is kept compiled once per build (`haro prefix`), so a test costs a fraction of a
second and not the minute the library takes to compile. A test that differs is run again on v0.93 at the end: when v0.93 does not agree
with itself, the test says nothing. One process at a time; a test over 20 seconds is named as not run.

  python -I spike/v94/estate_run.py OLD.exe NEW.exe OUT.txt [old|new|compare]      a part alone, its outputs kept in runtime/v94/estate/
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import paths

OLD, NEW, OUT = (os.path.abspath(x) for x in sys.argv[1:4])
PARTS = sys.argv[4:] or ['old', 'new', 'compare']
KEEP = os.path.join(ROOT, 'runtime', 'v94', 'estate')
main, sha = paths.stzlib_main()
base = os.path.join(main, 'libraries', 'stzlib', 'base', 'test')
tests = sorted(os.path.join(d, n) for d, _, ns in os.walk(base) for n in ns if n.endswith('.haro')
               and not n.startswith(('os_boundary', 'node_supervisor_bounded')))   # they write real access rules under fixed names
env = dict(os.environ, STZ_ENGINE_DIR='C:/haro-engine', HARO_NOIMAGE='1')
env.pop('HARO_PATH', None)
MASK = re.compile(r'\d+(?:[.,]\d+)*|0x[0-9a-fA-F]+|[A-Za-z]:[\\/]\S*(?:Temp|tmp)\S*')


def run(exe, t):
    try:
        r = subprocess.run([exe, os.path.basename(t)], cwd=os.path.dirname(t), env=env, capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
        return [r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')]
    except subprocess.TimeoutExpired:
        return [None, 'OVER 20 s']


def library(exe):
    r = subprocess.run([exe, 'prefix', os.path.join(main, 'libraries', 'stzlib', 'base', 'stzBase.ring')], capture_output=True, env=env, timeout=600)
    if r.returncode:
        sys.exit('no kept library: ' + r.stderr.decode('utf-8', 'replace')[-300:])


def part(tag, exe):
    library(exe)
    out = {os.path.relpath(t, base): run(exe, t) for t in tests}
    os.makedirs(KEEP, exist_ok=True)
    json.dump(out, open(os.path.join(KEEP, tag + '.json'), 'w', encoding='utf-8'))
    print(tag, len(out), 'tests', flush=True)


if 'old' in PARTS:
    part('old', OLD)
if 'new' in PARTS:
    part('new', NEW)
if 'compare' in PARTS:
    A, B = (json.load(open(os.path.join(KEEP, x + '.json'), encoding='utf-8')) for x in ('old', 'new'))
    same = masked = 0
    over, noisy, bad = [], [], []
    differ = []
    for f, a in A.items():
        b = B[f]
        if a[0] is None or b[0] is None:
            over.append(f + ('' if a[0] is None and b[0] is None else ' (on one build only)'))
        elif a == b:
            same += 1
        elif a[0] == b[0] and MASK.sub('N', a[1]) == MASK.sub('N', b[1]):
            masked += 1
        else:
            differ.append(f)
    if differ:
        library(OLD)
    for f in differ:
        a, b, c = A[f], B[f], run(OLD, os.path.join(base, f))
        if c[0] != a[0] or MASK.sub('N', c[1]) != MASK.sub('N', a[1]):
            noisy.append(f)
            continue
        la, lb = a[1].split('\n'), b[1].split('\n')
        k = next((i for i in range(min(len(la), len(lb))) if MASK.sub('N', la[i]) != MASK.sub('N', lb[i])), min(len(la), len(lb)))
        bad.append((f, a[0], b[0], (la + [''])[min(k, len(la))][:160], (lb + [''])[min(k, len(lb))][:160]))
    with open(OUT, 'w', encoding='utf-8', newline='\n') as o:
        print(f'stzlib {sha}: {len(A)} .haro tests on v0.93 and v0.94; ended with 0 on v0.93: {sum(1 for a in A.values() if a[0] == 0)}', file=o)
        print(f'the same bytes {same}, the same but for numbers {masked}, unstable on v0.93 itself {len(noisy)}, over 20 s {len(over)}, DIFFER {len(bad)}', file=o)
        for f, ra, rb, x, y in bad:
            print(f'  {f}: exit {ra} / {rb}\n    v0.93 {x!r}\n    v0.94 {y!r}', file=o)
        for w, l in (('unstable', noisy), ('over 20 s', over)):
            for f in l:
                print(f'  {w}: {f}', file=o)
    print(open(OUT, encoding='utf-8').read())
