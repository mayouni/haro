"""Haro v0.80, a RANGE compares exactly (HARO-RANGE-FRACTION-01): every case of v80/fixtures.json on haro and on its checked build.
The dose language (v80/dose.haro) is forged into a folder of each build's own, then:

  meta     haro.haro on the case's declaration: `ok` on the first line, or the first line holds the fixture's `refusal`
  court    `dose_court.haro check` of the sentence: `ok`, or not ok and `diagnose` giving the fixture's code with each of `says`
           in its message
  gbnf     the forged dose.gbnf holds each line of `has` and no line of `lacks`
  gbnf-other  another declaration of this repository, forged in a folder of its own: no line of `lacks` in its grammar
  engine   gbnf_engine.haro probe of the forged grammar on the sentence: `accepts: <n>` (needs STZ_ENGINE_DIR; a case that
           cannot reach the engine fails, by name)
  D41      the two builds print the same bytes, case by case

  python spike/v80/court.py                haro and the checked build, as paths.py finds them
  python spike/v80/court.py --vm X.exe      one build only (the plants)
  python spike/v80/court.py --spike DIR     the libraries of DIR in place of spike/ (the plants)
  python spike/v80/court.py --plant         the guard's own plant: one fixture's code doctored, so the court must fail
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
LIBS = os.path.abspath(sys.argv[sys.argv.index('--spike') + 1]) if '--spike' in sys.argv else SPIKE
sys.argv = [sys.argv[0]]
import paths

WORK = os.path.join(ROOT, 'runtime', 'v80', 'court')


def run(exe, args, cwd, timeout=120):
    env = dict(os.environ)
    env['HARO_NOCACHE'] = '1'
    env['HARO_HOME'] = LIBS
    try:
        r = subprocess.run([exe] + args, capture_output=True, env=env, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        return 'TIMEOUT'
    return r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


def judge(exe, tag, fx):
    """{id: (passed, why, bytes)} for one build"""
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    forged = run(exe, [os.path.join(LIBS, 'forge.haro'), os.path.join(HERE, fx['declaration']), base], base)
    if not forged.startswith('forged dose'):
        return {c['id']: (False, 'the forge did not forge dose: ' + forged[:200], forged) for c in fx['cases']}
    court = os.path.join(base, 'dose_court.haro')
    for c in fx['cases']:
        k = c['kind']
        if k == 'meta':
            p = os.path.join(base, c['id'] + '.haro')
            open(p, 'w', encoding='utf-8', newline='\n').write(c['source'])
            got = run(exe, [os.path.join(LIBS, 'haro.haro'), p], base)
            first = got.split('\n')[0]
            if 'refusal' in c:
                ok = not first.startswith('ok') and c['refusal'] in first
            else:
                ok = first == 'ok'
            out[c['id']] = (ok, first, got)
        elif k == 'court':
            p = os.path.join(HERE, c['file'])
            got = run(exe, [court, 'check', p], base)
            first = got.split('\n')[0]
            if 'code' not in c:
                out[c['id']] = (first == 'ok', first, got)
                continue
            diag = run(exe, [court, 'diagnose', p], base)
            try:
                d = json.loads(diag)['diagnostics'][0]
            except (ValueError, KeyError, IndexError, TypeError):
                d = {}
            ok = not first.startswith('ok') and d.get('code') == c['code'] and all(s in d.get('message', '') for s in c['says'])
            out[c['id']] = (ok, f"{d.get('code')}: {d.get('message', diag[:160])}", got + diag)
        elif k == 'gbnf':
            g = open(os.path.join(base, 'dose.gbnf'), encoding='utf-8').read().split('\n')
            missing = [h for h in c['has'] if h not in g]
            extra = [l for l in c['lacks'] if any(l in x for x in g)]
            out[c['id']] = (not missing and not extra, f'missing {missing} present {extra}', '\n'.join(g))
        elif k == 'gbnf-other':
            d = os.path.join(base, 'other')
            os.makedirs(d)
            got = run(exe, [os.path.join(LIBS, 'forge.haro'), os.path.abspath(os.path.join(HERE, c['declaration'])), d], d)
            gs = [f for f in os.listdir(d) if f.endswith('.gbnf')]
            if not gs:
                out[c['id']] = (False, 'nothing forged: ' + got[:200], got)
                continue
            g = open(os.path.join(d, gs[0]), encoding='utf-8').read()
            extra = [l for l in c['lacks'] if l in g]
            out[c['id']] = (not extra, f'present {extra}', g)
        elif k == 'engine':
            if not paths.engine_present():
                out[c['id']] = (False, 'the engine is not reached (STZ_ENGINE_DIR)', '')
                continue
            got = run(exe, [paths.GBNF_ENGINE, 'probe', os.path.join(base, 'dose.gbnf'), os.path.join(HERE, c['file'])], base)
            ok = f"accepts: {c['accepts']}" in got.split('\n')
            out[c['id']] = (ok, got.strip().replace('\n', ' | ')[:200], got)
        else:
            out[c['id']] = (False, 'unknown kind ' + k, '')
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'C08':
                c['code'] = 'PARSE'
    if VM:
        builds = [('vm', VM)]
    else:
        a, b = paths.need_bins()
        builds = [('haro', a), ('checked', b)]
    results = [(tag, judge(exe, tag, fx)) for tag, exe in builds]
    fails = 0
    for c in fx['cases']:
        line = []
        good = True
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
    print(f'v0.80: {n - fails} of {n} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
