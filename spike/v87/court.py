"""Haro v0.87 (HARO-NUMBERFORMS-01, D109): every case of v87/fixtures.json on haro and on its checked build, the same bytes on both. A case's
folder is runtime/v87/court/<build>/<id>/; its files are written there, `haro <args>` runs in `cwd` (the case folder when absent), and
the case passes when the exit code is the fixture's and every `has` is in the output (standard output and standard error together).

  python spike/v87/court.py                haro and the checked build, as paths.py finds them
  python spike/v87/court.py --vm X.exe      one build only (the plants)
  python spike/v87/court.py --plant         the guard's own plant: one fixture's exit doctored, so the court must fail
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

WORK = os.path.join(ROOT, 'runtime', 'v87', 'court')


def write(d, files):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)


def judge(exe, tag, fx):
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    env = dict(os.environ)
    env['HARO_NOIMAGE'] = '1'
    env.pop('HARO_PATH', None)
    for c in fx['cases']:
        d = os.path.join(base, c['id'])
        os.makedirs(d)
        write(d, c['files'])
        cwd = os.path.join(d, *c['cwd'].split('/')) if 'cwd' in c else d
        try:
            r = subprocess.run([exe] + c['args'], capture_output=True, env=env, timeout=300, cwd=cwd)
            said = (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')
            rc = r.returncode
        except subprocess.TimeoutExpired:
            said, rc = 'TIMEOUT', None
        missing = [h for h in c['has'] if h not in said]
        bad = []
        if rc != c['exit']:
            bad.append(f'ended with {rc}, not {c["exit"]}')
        if missing:
            bad.append('lacks ' + ', '.join(repr(m) for m in missing))
        # the checker's commit is baked into --facts; the case folder differs between the builds
        shown = said.replace(d, '<case>').replace(d.replace('\\', '/'), '<case>')
        shown = '\n'.join(l for l in shown.split('\n') if '"checker":' not in l)
        out[c['id']] = (not bad, '; '.join(bad) + ('' if not bad else f' -- said {said[-300:]!r}'), f'{rc}|{shown}')
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'N01':
                c['exit'] = 1
    builds = [('vm', VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins()))
    results = [(tag, judge(exe, tag, fx)) for tag, exe in builds]
    fails = 0
    for c in fx['cases']:
        line, good = [], True
        for tag, r in results:
            ok, why, _ = r[c['id']]
            good = good and ok
            line.append(f'{tag} {"pass" if ok else "FAIL"}' + ('' if ok else f' ({why})'))
        if len(results) == 2 and results[0][1][c['id']][2] != results[1][1][c['id']][2]:
            good = False
            line.append('D41 FAIL: the two builds differ')
        fails += 0 if good else 1
        print(f"{c['id']} {'pass' if good else 'FAIL'}  {c['what']}" + ('' if good else '  -- ' + '; '.join(line)))
    n = len(fx['cases'])
    print(f'v0.87: {n - fails} of {n} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
