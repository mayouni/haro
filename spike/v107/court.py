"""Haro v0.107 (HARO-STANDINROOT-01; D124, doc/DOORS.md rung 7): every case of v107/fixtures.json -- on haro and on its checked build, the same bytes on
both. None runs in the browser, whose haro takes no stand-ins (v0.107, B01).

A case's folder is runtime/v107/court/<build>/<id>/, and `<case>` in a file or in what is expected is its path. A case passes when its last run ends with
the fixture's number; when `out` and `err` are, whole, what it says on its standard output and its standard error (null: not asked); when every `has` is
in one of them and no `lacks` is; and when each file that `after` names holds what it says, null being a file that is not there. `link` makes a link in
the folder before the run.

  python spike/v107/court.py                 haro and the checked build as paths.py finds them
  python spike/v107/court.py --vm X.exe       one build only (a plant, a Linux build);  --only ID,ID  those cases
  python spike/v107/court.py --plant          the guard's own plant: one fixture's exit doctored, so the court must fail
"""
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
ONLY = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

WORK = os.environ.get('HARO_V107_WORK') or os.path.join(ROOT, 'runtime', 'v107', 'court')


def write(d, files):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text.replace('<case>', d.replace('\\', '/')))


def link(at, to):
    if os.name == 'nt':
        import _winapi
        _winapi.CreateJunction(to, at)
    else:
        os.symlink(to, at)


def one(argv_of, base, c):
    d = os.path.normpath(os.path.join(base, c['id']))
    os.makedirs(d)
    write(d, c['files'])
    for rel in c.get('copies', []):   # a library of Haro's that the program holds a copy of
        shutil.copyfile(os.path.join(os.environ.get('HARO_HOME') or SPIKE, rel), os.path.join(d, rel))
    if c.get('link'):
        link(*(os.path.join(d, *p.split('/')) for p in c['link']))
    env = {k: v for k, v in os.environ.items() if k not in ('HARO_PATH', 'HARO_IMAGE', 'HARO_NOCACHE', 'HARO_WHOLE_LOG', 'HARO_OUTSIDE_LOG', 'HARO_CLOCK_AGE', 'HARO_TEMPNAME_SEED', 'TZ')}
    env.update(HARO_NOIMAGE='1')
    for k, v in c.get('env', {}).items():
        env.pop(k, None) if v is None else env.update({k: v})
    if 'HARO_NOIMAGE' in c.get('env', {}):
        env['HARO_CACHE'] = os.path.join(d, 'kept')
    said = []
    try:
        for args in c['runs']:
            r = subprocess.run(argv_of(d, args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=d, timeout=120)
            said.append([b.decode('utf-8', 'replace').replace('\r\n', '\n').replace('\r', '') for b in (r.stdout, r.stderr)])
    except subprocess.TimeoutExpired:
        return c['id'], (False, 'no end in two minutes', 'TIMEOUT')
    # a path of this folder is said with the strokes of its system
    (out, err), bad = [t.replace(d + os.sep, '<case>/').replace(d.replace('\\', '/') + '/', '<case>/') for t in said[-1]], []
    if r.returncode != c['exit']:
        bad.append(f'ended with {r.returncode}, not {c["exit"]}')
    for what, got, want in (('says', out, c['out']), ('notes', err, c['err'])):
        if want is not None and got != want:
            bad.append(f'{what} {got[-400:]!r}, not {want!r}')
    bad += [f'lacks {h!r}' for h in c.get('has', []) if h not in out + err]
    bad += [f'holds {h!r}' for h in c.get('lacks', []) if h in out + err]
    for rel, text in c.get('after', {}).items():
        p = os.path.join(d, *rel.split('/'))
        there = open(p, encoding='utf-8').read() if os.path.isfile(p) else None
        if there != text:
            bad.append(f'{rel} is {there!r} after it, not {text!r}')
    if bad and (c.get('has') or c['out'] is None):
        bad.append(f'-- said {(out + err)[-500:]!r}')
    return c['id'], (not bad, '; '.join(bad), f'{r.returncode}|{out}{err}')


def judge(argv_of, tag, some):
    """argv_of(folder, args) -> the command of one run; -> {id: (passed, why, what it said)}"""
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    with ThreadPoolExecutor(4) as pool:
        return dict(pool.map(lambda c: one(argv_of, base, c), some))


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'F01':
                c['exit'] = 1
    some = [c for c in fx['cases'] if not ONLY or c['id'] in ONLY]
    native = [c for c in some if c.get('on') != 'windows' or os.name == 'nt']
    builds = [('vm', VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins()))
    results = [(tag, judge(lambda d, args, exe=exe: [exe] + args, tag, native)) for tag, exe in builds]
    fails = ran = 0
    for c in native:
        line, good = [], True
        for tag, r in results:
            ok, why, _ = r[c['id']]
            good = good and ok
            line.append(f'{tag} {"pass" if ok else "FAIL"}' + ('' if ok else f' ({why})'))
        said = [r[c['id']][2] for _, r in results]
        if len(results) == 2 and said[0] != said[1]:
            good = False
            line.append('D41 FAIL: the two builds differ')
        fails += 0 if good else 1
        ran += 1
        print(f"{c['id']} {'pass' if good else 'FAIL'}  {c['what']}" + ('' if good else '  -- ' + '; '.join(line)))
    left = [c['id'] for c in some if c not in native]
    if left:
        print('NOT RUN, cases of Windows: ' + ', '.join(left))
    print(f'v0.107: {ran - fails} of {ran} pass on ' + ' and '.join(t for t, _ in builds) + f' ({len(fx["cases"])} cases in all)')
    sys.exit(1 if fails or not ran else 0)


main()
