"""Haro v0.81, a LANGUAGE's COURT names one file (HARO-COURT-CLAUSE-01): every case of v81/fixtures.json on haro and on its
checked build. Each case's folder of v81/cases/ is copied into runtime/v81/court/<build>/<id>/ first, `{ABS}` and `{REL}` put
back in its declaration, and the case is run on the copy:

  forge  forge.haro on the declaration, run in `cwd` (case, spike or root): `forged lamp` first, or the first line holds `refusal`
  line   as forge, and the first line starts with `starts`
  meta   haro.haro on the declaration: `ok` on the first line
  load   haro.exe runs the case's program: its output is `prints`, or holds `refusal`
  D41    the two builds print the same bytes, case by case, once each build's own folder is read as one name

  python spike/v81/court.py                haro and the checked build, as paths.py finds them
  python spike/v81/court.py --vm X.exe      one build only (the plants)
  python spike/v81/court.py --spike DIR     the libraries of DIR in place of spike/ (the plants)
  python spike/v81/court.py --plant         the guard's own plant: one fixture's refusal doctored, so the court must fail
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

WORK = os.path.join(ROOT, 'runtime', 'v81', 'court')


def run(exe, args, cwd, timeout=120):
    env = dict(os.environ)
    env['HARO_NOCACHE'] = '1'
    env['HARO_HOME'] = LIBS
    try:
        r = subprocess.run([exe] + args, capture_output=True, env=env, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        return 'TIMEOUT'
    return (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')


def slash(p):
    return p.replace('\\', '/')


def copy_case(base, c):
    d = os.path.join(base, c['id'])
    shutil.copytree(os.path.join(HERE, 'cases', c['folder']), d)
    for dp, _, fs in os.walk(d):
        for f in fs:
            if f.endswith('.haro'):
                p = os.path.join(dp, f)
                t = open(p, encoding='utf-8').read()
                t = t.replace('{ABS}', slash(d)).replace('{REL}', slash(os.path.relpath(d, ROOT)))
                open(p, 'w', encoding='utf-8', newline='\n').write(t)
    return d


def judge(exe, tag, fx):
    """{id: (passed, why, bytes)} for one build; the build's folder is read as <case> in the bytes compared"""
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    for c in fx['cases']:
        d = copy_case(base, c)
        k = c['kind']
        if k in ('forge', 'line'):
            outdir = os.path.join(d, '_forged')
            os.makedirs(outdir)
            decl = os.path.join(d, *c['declaration'].split('/'))
            if c['cwd'] == 'case':
                got = run(exe, [os.path.join(LIBS, 'forge.haro'), c['declaration'], outdir], os.path.dirname(decl))
            else:
                cwd = LIBS if c['cwd'] == 'spike' else ROOT
                got = run(exe, [os.path.join(LIBS, 'forge.haro'), decl, outdir], cwd)
            first = got.split('\n')[0]
            if 'starts' in c:
                ok = first.startswith(c['starts'])
            elif 'refusal' in c:
                ok = not first.startswith('forged') and c['refusal'] in first
            else:
                ok = first.startswith('forged lamp')
        elif k == 'meta':
            got = run(exe, [os.path.join(LIBS, 'haro.haro'), os.path.join(d, c['declaration'])], d)
            first = got.split('\n')[0]
            ok = first == 'ok'
        elif k == 'load':
            got = run(exe, [c['program']], d)
            first = got.split('\n')[0]
            ok = (c['refusal'] in got) if 'refusal' in c else (got == c['prints'])
        else:
            got, first, ok = '', 'unknown kind ' + k, False
        said = got.replace(slash(d), '<case>').replace(d, '<case>').replace(slash(os.path.relpath(d, ROOT)), '<case>')
        out[c['id']] = (ok, first[:200], said)
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'F06':
                c['refusal'] = 'COURT "cases.json" is read from the repository\'s root'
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
    print(f'v0.81: {n - fails} of {n} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
