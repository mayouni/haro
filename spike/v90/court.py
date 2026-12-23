"""Haro v0.90 (HARO-FMT-HARO-01, D113): every case of v90/fixtures.json on haro and on its checked build, the same bytes on both. What a
case asks is said in the fixtures' `about`.

  python spike/v90/court.py                haro and the checked build, as paths.py finds them
  python spike/v90/court.py --vm X.exe      one build only (the plants)
  python spike/v90/court.py --plant         the guard's own plant: one fixture's exit doctored, so the court must fail
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

WORK = os.path.join(ROOT, 'runtime', 'v90', 'court')


def judge(exe, tag, fx):
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    for c in fx['cases']:
        d = os.path.join(base, c['id'])
        os.makedirs(d)
        p = os.path.join(d, c['file'])
        open(p, 'wb').write(c['text'].encode('utf-8'))
        r = subprocess.run([exe] + c['args'], capture_output=True, timeout=60, cwd=d)
        so, se = r.stdout.decode('utf-8', 'replace'), r.stderr.decode('utf-8', 'replace')
        after = open(p, 'rb').read().decode('utf-8')
        bad = []
        if r.returncode != c['exit']:
            bad.append(f'ended with {r.returncode}, not {c["exit"]}')
        if c['out'] is not None and so != c['out']:
            bad.append(f'printed {so!r}')
        bad += [f'lacks {h!r}' for h in c['has'] if h not in so + se]
        if after != c['after']:
            bad.append(f'the file holds {after!r}')
        if len(os.listdir(d)) != 1:
            bad.append('left another file beside it')
        out[c['id']] = (not bad, '; '.join(bad) + (f' -- said {se[-200:]!r}' if bad else ''), f'{r.returncode}|{so}|{se}|{after}')
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        fx['cases'][0]['exit'] = 1
    builds = [('vm', VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins()))
    results = [(tag, judge(exe, tag, fx)) for tag, exe in builds]
    fails = 0
    for c in fx['cases']:
        rs = [(tag, r[c['id']]) for tag, r in results]
        why = [f'{tag} FAIL ({x[1]})' for tag, x in rs if not x[0]]
        if len({x[2] for _, x in rs}) > 1:
            why.append('D41 FAIL: the two builds differ')
        fails += bool(why)
        print(f"{c['id']} {'FAIL' if why else 'pass'}  {c['what']}" + ('  -- ' + '; '.join(why) if why else ''))
    n = len(fx['cases'])
    print(f'v0.90: {n - fails} of {n} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
