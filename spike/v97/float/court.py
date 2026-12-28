"""Haro v0.97.2: every case of v97/float/fixtures.json on haro and on its checked build, the same bytes on both. A case's program is written as
main.haro in a folder of its own, runtime/v97/float/<build>/<id>/, and run by `haro main.haro`, or with the case's `args`. The case
passes when the exit code is the fixture's, the whole output is `prints` or holds every `has`, and it took less than `under` seconds
(three times that on the checked build, which checks itself as it runs).

  python spike/v97/float/court.py                haro and the checked build, as paths.py finds them
  python spike/v97/float/court.py --vm X.exe      one build only (the plants; --tag <name> gives a run its own folder)
  python spike/v97/float/court.py --plant         the guard's own plant: one fixture's answer doctored, so the court must fail
"""
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
TAG = sys.argv[sys.argv.index('--tag') + 1] if '--tag' in sys.argv else 'vm'
sys.argv = [sys.argv[0]]
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import paths

WORK = os.path.join(ROOT, 'runtime', 'v97', 'float')


def judge(exe, tag, cases, slack):
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    env = dict(os.environ, HARO_NOIMAGE='1')
    env.pop('HARO_PATH', None)

    def one(c):
        d = os.path.join(base, c['id'])
        os.makedirs(d)
        with open(os.path.join(d, 'main.haro'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(c['program'])
        for name, text in c.get('files', {}).items():
            with open(os.path.join(d, name), 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
        t0 = time.perf_counter()
        try:
            r = subprocess.run([exe] + c.get('args', ['main.haro']), stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=120, cwd=d)
            said, rc = (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n'), r.returncode
        except subprocess.TimeoutExpired:
            said, rc = 'TIMEOUT', None
        took = time.perf_counter() - t0
        bad = []
        if rc != c['exit']:
            bad.append(f'ended with {rc}, not {c["exit"]}')
        if 'prints' in c and said != c['prints']:
            bad.append(f'printed {said[:160]!r}, not {c["prints"][:160]!r}')
        missing = [h for h in c.get('has', []) if h not in said]
        if missing:
            bad.append('lacks ' + ', '.join(repr(m) for m in missing) + f' -- said {said[-240:]!r}')
        if 'under' in c and took > c['under'] * slack:
            bad.append(f'took {took:.1f} s, over {c["under"] * slack} s')
        return c['id'], (not bad, '; '.join(bad), f'{rc}|{said}')

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        return dict(pool.map(one, cases))


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    cases = fx['cases']
    if PLANT:
        for c in cases:
            if c['id'] == 'F01':
                c['prints'] = '123456789.1234568\n'
    builds = [(TAG, VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins()))
    results = [(tag, judge(exe, tag, cases, 3 if tag == 'checked' else 1)) for tag, exe in builds]
    fails = 0
    for c in cases:
        line, good = [], True
        for tag, r in results:
            ok, why, _ = r[c['id']]
            good = good and ok
            line.append(f'{tag} {"pass" if ok else "FAIL"}' + ('' if ok else f' ({why})'))
        if len(results) == 2 and results[0][1][c['id']][2].replace('+uncommitted', '') != results[1][1][c['id']][2].replace('+uncommitted', ''):
            good = False
            line.append('D41 FAIL: the two builds differ')
        fails += 0 if good else 1
        print(f"{c['id']} {'pass' if good else 'FAIL'}  {c['what']}" + ('' if good else '  -- ' + '; '.join(line)))
    print(f'v0.97.2: {len(cases) - fails} of {len(cases)} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
