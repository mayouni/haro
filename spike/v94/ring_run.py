"""v0.94's second run-time check: stzlib's .ring tests that give the library a condition or an expression as text. The library's Evals
are written in .haro files, so since v0.94 that text follows a .haro file's rules whoever calls. Each test is run on both builds with
HARO_TRACE_EVAL (its lines go to the standard error, and say whether an Eval was reached); the exit code and the standard output are
compared, numbers and temporary paths masked. The library's tree is given, so that stzlib's main moving changes nothing half way.
One process at a time, 20 seconds a test; what is done is kept, and a run started again goes on from it.

  python -I spike/v94/ring_run.py old|new HARO.exe TREE          TREE: runtime/stzlib-main/<commit>
  python -I spike/v94/ring_run.py compare OUT.txt TREE
"""
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PART, ARG, TREE = sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
KEEP = os.path.join(ROOT, 'runtime', 'v94', 'ring')
os.makedirs(KEEP, exist_ok=True)
base = os.path.join(TREE, 'libraries', 'stzlib', 'base', 'test')
FORM = re.compile(r'W\(|WXT\(|W[A-Z]?Q\(|[Ww]here\w*\(|ListInString|stzTree|[Tt]ablex|\bYield\w*\(|\bPerform\w*\(|\b[Ee]val ?\(')
MASK = re.compile(r'(?:almost )?\d+(?:[.,]\d+)*|0x[0-9a-fA-F]+|\b[0-9a-f]{32}\b|[A-Za-z]:[\\/]\S*(?:Temp|tmp)\S*')
LIST = os.path.join(KEEP, 'tests.json')
if not os.path.exists(LIST):
    t = []
    for d, _, ns in os.walk(base):
        for n in ns:
            p = os.path.join(d, n)
            if n.endswith('.ring') and not re.search('boundary|supervisor', p, re.I) and FORM.search(open(p, encoding='utf-8', errors='replace').read()):
                t.append(os.path.relpath(p, base))
    json.dump(sorted(t), open(LIST, 'w', encoding='utf-8'))
tests = json.load(open(LIST, encoding='utf-8'))


def load(tag):
    p = os.path.join(KEEP, tag + '.jsonl')
    return {r[0]: r[1:] for r in map(json.loads, open(p, encoding='utf-8'))} if os.path.exists(p) else {}


if PART in ('old', 'new'):
    env = dict(os.environ, STZ_ENGINE_DIR='C:/haro-engine', HARO_NOIMAGE='1')
    r = subprocess.run([ARG, 'prefix', os.path.join(TREE, 'libraries', 'stzlib', 'base', 'stzBase.ring')], capture_output=True, env=env, timeout=600)
    if r.returncode:
        sys.exit('no kept library')
    env['HARO_TRACE_EVAL'] = '1'
    have = load(PART)
    with open(os.path.join(KEEP, PART + '.jsonl'), 'a', encoding='utf-8') as o:
        for f in tests:
            if f in have:
                continue
            t = os.path.join(base, f)
            try:
                r = subprocess.run([ARG, os.path.basename(t)], cwd=os.path.dirname(t), env=env, capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
                rec = [f, r.returncode, r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n'), r.stderr.count(b'eval: fid=')]
            except subprocess.TimeoutExpired:
                rec = [f, None, '', 0]
            o.write(json.dumps(rec) + '\n')
            o.flush()
    print(PART, 'done', len(tests))
else:
    a, b = load('old'), load('new')
    same, over, bad = 0, [], []
    for f in tests:
        x, y = a[f], b[f]
        if x[0] is None or y[0] is None:
            over.append(f)
        elif x[0] == y[0] and MASK.sub('N', x[1]) == MASK.sub('N', y[1]):
            same += 1
        else:
            la, lb = x[1].split('\n'), y[1].split('\n')
            k = next((i for i in range(min(len(la), len(lb))) if MASK.sub('N', la[i]) != MASK.sub('N', lb[i])), min(len(la), len(lb)))
            bad.append((f, x[0], y[0], (la + [''])[min(k, len(la))][:220], (lb + [''])[min(k, len(lb))][:220]))
    with open(ARG, 'w', encoding='utf-8', newline='\n') as o:
        print(f'stzlib {os.path.basename(TREE)}: {len(tests)} .ring tests, {sum(1 for f in tests if b[f][2] or a[f][2])} of them reach an Eval; ended with 0 on v0.93: {sum(1 for f in tests if a[f][0] == 0)}', file=o)
        print(f'the same but for numbers {same}, over 20 s {len(over)}, DIFFER {len(bad)}', file=o)
        for f, ra, rb, x, y in bad:
            print(f'  {f}: exit {ra} / {rb}\n    v0.93 {x!r}\n    v0.94 {y!r}', file=o)
        for f in over:
            print('  over 20 s: ' + f, file=o)
    print(open(ARG, encoding='utf-8').read()[:12000])
