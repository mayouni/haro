"""Haro v0.84 (HARO-TEMPNAME-01, HARO-HEXFLOAT-01): every case of v84/fixtures.json on haro and on its checked build, the same
bytes on both. A case's folder is runtime/v84/court/<build>/<id>/.

  files      the program, run once: `prints` is its whole output, or `holds` a part of it
  tempname-two-runs      `print TempName()` run twice, TEMP the case folder: the two names differ
  tempname-seeded-same   `print TempName()` run twice with a clock whose SEED is 7 (v0.106): the two names are the same
  tempname-folder        tempname_program run with that clock after a FOLDER was made at the name the seed draws
                         first: the name it answers is another, and its Write and Read succeed
  D41        the two builds print the same bytes, a case's folder and any drawn name read as one name each

  python spike/v84/court.py                haro and the checked build, as paths.py finds them
  python spike/v84/court.py --vm X.exe      one build only (the plants)
  python spike/v84/court.py --plant         the guard's own plant: one fixture's output doctored, so the court must fail
"""
import json
import os
import re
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

WORK = os.path.join(ROOT, 'runtime', 'v84', 'court')


def run(exe, prog, cwd, seed=None):
    env = dict(os.environ)
    env['HARO_NOIMAGE'] = '1'
    env['TEMP'] = env['TMP'] = cwd
    given = []
    if seed is not None:
        write(cwd, {'seed.standins': f'DEFINE CLOCK seeded AS (AT "2026-01-01 00:00:00 UTC", SEED {seed}) RATIONALE "Two runs draw alike"\n'})
        given = ['--standins', 'seed.standins']
    try:
        r = subprocess.run([exe] + given + [prog], capture_output=True, env=env, timeout=120, cwd=cwd)
    except subprocess.TimeoutExpired:
        return 'TIMEOUT'
    # what the run says of its stand-in is no answer of the program
    return re.sub(r'^stand-in: .*\n', '', (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n'), flags=re.M)


def write(d, files):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)


def judge(exe, tag, fx):
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    for c in fx['cases']:
        d = os.path.join(base, c['id'])
        os.makedirs(d)
        k = c.get('kind')
        ok, why = True, ''
        if k == 'tempname-two-runs':
            write(d, {'t.haro': 'print TempName()\n'})
            a, b = run(exe, 't.haro', d), run(exe, 't.haro', d)
            said = 'two names'
            ok = a != b and 'ringtemp' in a and 'ringtemp' in b
            why = '' if ok else f'two runs answered {a.strip()!r} and {b.strip()!r}'
        elif k == 'tempname-seeded-same':
            write(d, {'t.haro': 'print TempName()\n'})
            a, b = run(exe, 't.haro', d, '7'), run(exe, 't.haro', d, '7')
            said = a + b
            ok = a == b and 'ringtemp' in a
            why = '' if ok else f'two seeded runs answered {a.strip()!r} and {b.strip()!r}'
        elif k == 'tempname-folder':
            write(d, {'p.haro': 'print TempName()\n', 't.haro': fx['tempname_program']})
            first = run(exe, 'p.haro', d, '7').strip()
            os.makedirs(first, exist_ok=True)
            b = run(exe, 't.haro', d, '7')
            said = b
            lines = b.split('\n')
            ok = lines[0] != first and lines[1:2] == ['x']
            why = '' if ok else f'a folder at {first!r}; the seeded run said {b[:160]!r}'
        elif k == 'tempname-exhausted':
            write(d, {'p.haro': 'for i = 1 to 100\n\tprint TempName()\nend\n', 't.haro': fx['tempname_program']})
            names = [l for l in run(exe, 'p.haro', d, '7').split('\n') if l.strip()]
            for nm in names:
                os.makedirs(nm, exist_ok=True)
            b = run(exe, 't.haro', d, '7')
            said = b
            ok = len(names) == 100 and 'TEMPNAME_TAKEN' in b
            why = '' if ok else f'{len(names)} names drawn; then said {b[:200]!r}'
        else:
            write(d, c['files'])
            prog = next(iter(c['files']))
            said = run(exe, prog, d)
            if 'prints' in c:
                ok = said == c['prints']
            else:
                ok = c['holds'] in said
            why = '' if ok else f'said {said[:200]!r}'
        said = said.replace(d, '<case>')
        said = re.sub(r'ringtemp[0-9a-f]{8}', 'ringtemp<name>', said)
        out[c['id']] = (ok, why, said)
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'H01':
                c['prints'] = '55296.0\n'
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
    print(f'v0.84: {n - fails} of {n} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
