"""Haro v0.106 (HARO-STANDINCLOCK-01; D124, doc/DOORS.md rung 6): every case of v106/fixtures.json -- on haro and on its checked build, the same bytes on
both, and on haro.wasm under the shim a page uses (vm/wasm/run.mjs in Node), but for the cases whose `on` is "native" or "windows".

A case's folder is runtime/v106/court/<build>/<id>/. A case passes when its last run ends with the fixture's number; when `out` and `err` are, whole, what
it says on its standard output and its standard error (null: not asked); when every `has` is in one of them and no `lacks` is; when its last two runs say
the `same` or `differ`, as `pair` asks; and when it took no less than `least_ms` and no more than `most_ms` by this court's own watch.

  python spike/v106/court.py                 haro and the checked build as paths.py finds them; haro.wasm at $HARO_WASM, else
                                             vm/zig-out-wasm/bin/haro.wasm
  python spike/v106/court.py --vm X.exe       one native build only (a plant, a Linux build)
  python spike/v106/court.py --wasm X.wasm    that module;  --no-native  the browser's cases alone;  --only ID,ID  those cases
  python spike/v106/court.py --plant          the guard's own plant: one fixture's exit doctored, so the court must fail
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
NO_NATIVE = '--no-native' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
ONLY = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
ARG_WASM = os.path.abspath(sys.argv[sys.argv.index('--wasm') + 1]) if '--wasm' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

WORK = os.environ.get('HARO_V106_WORK') or os.path.join(ROOT, 'runtime', 'v106', 'court')
RUN_MJS = os.path.join(ROOT, 'vm', 'wasm', 'run.mjs')
WASM = ARG_WASM or (None if VM else (os.environ.get('HARO_WASM') or os.path.join(ROOT, 'vm', 'zig-out-wasm', 'bin', 'haro.wasm')))


def write(d, files):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)


def one(argv_of, base, c):
    d = os.path.join(base, c['id'])
    os.makedirs(d)
    write(d, c['files'])
    env = {k: v for k, v in os.environ.items() if k not in ('HARO_PATH', 'HARO_IMAGE', 'HARO_NOCACHE', 'HARO_WHOLE_LOG', 'HARO_OUTSIDE_LOG', 'HARO_CLOCK_AGE', 'HARO_TEMPNAME_SEED', 'TZ')}
    env.update(HARO_NOIMAGE='1')
    if c.get('temp'):
        env.update(TEMP=d, TMP=d, TMPDIR=d)
    for k, v in c.get('env', {}).items():
        env.pop(k, None) if v is None else env.update({k: v})
    if c['id'] in ('S05', 'S06'):
        env['HARO_CACHE'] = os.path.join(d, 'kept')
    said, ms = [], 0
    try:
        for args in c['runs']:
            t = time.time()
            r = subprocess.run(argv_of(d, args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=d, timeout=120)
            ms = (time.time() - t) * 1000
            said.append([b.decode('utf-8', 'replace').replace('\r\n', '\n').replace('\r', '') for b in (r.stdout, r.stderr)])
    except subprocess.TimeoutExpired:
        return c['id'], (False, 'no end in two minutes', 'TIMEOUT')
    (out, err), bad = said[-1], []
    if r.returncode != c['exit']:
        bad.append(f'ended with {r.returncode}, not {c["exit"]}')
    for what, got, want in (('says', out, c['out']), ('notes', err, c['err'])):
        if want is not None and got != want:
            bad.append(f'{what} {got[-400:]!r}, not {want!r}')
    if c.get('err_begins') and not err.startswith(c['err_begins']):
        bad.append(f'notes {err[:300]!r}, which does not begin with {c["err_begins"]!r}')
    bad += [f'lacks {h!r}' for h in c.get('has', []) if h not in out + err]
    bad += [f'holds {h!r}' for h in c.get('lacks', []) if h in out + err]
    if c.get('pair') and (said[-2][0] == said[-1][0]) != (c['pair'] == 'same'):
        bad.append(f'the two runs say {said[-2][0]!r} and {said[-1][0]!r}')
    if c.get('pair') and not out.strip():
        bad.append('says nothing')
    if ms < c.get('least_ms', 0) or ms > c.get('most_ms', 9e9):
        bad.append(f'took {ms:.0f} ms')
    if bad and (c.get('has') or c['out'] is None):
        bad.append(f'-- said {(out + err)[-500:]!r}')
    shown = (out + err).replace(d, '<case>').replace(d.replace('\\', '/'), '<case>')
    return c['id'], (not bad, '; '.join(bad), '' if c.get('pair') == 'differ' else re.sub(r'(path: ).*', r'\1', f'{r.returncode}|{shown}'))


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
            if c['id'] == 'T01':
                c['exit'] = 1
    some = [c for c in fx['cases'] if not ONLY or c['id'] in ONLY]
    native = [c for c in some if c.get('on') != 'wasm' and (c.get('on') != 'windows' or os.name == 'nt')]
    browser = [c for c in some if c.get('on') in (None, 'wasm')]
    builds = [] if NO_NATIVE else ([('vm', VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins())))
    results = [(tag, judge(lambda d, args, exe=exe: [exe] + args, tag, native)) for tag, exe in builds]
    fails = ran = 0
    if builds:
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
    else:
        print('NOT RUN, the native cases (--no-native)')
    if WASM and os.path.exists(WASM):
        r = judge(lambda d, args: ['node', RUN_MJS, WASM, d] + args, 'wasm', browser)
        for c in browser:
            ok, why, _ = r[c['id']]
            fails += 0 if ok else 1
            ran += 1
            if not ok or NO_NATIVE:
                print(f"{c['id']} {'pass' if ok else 'FAIL'}  in the browser: {c['what']}" + ('' if ok else f'  -- wasm FAIL ({why})'))
    else:
        print('NOT RUN, the browser cases (' + ('no module named: --wasm X.wasm' if not WASM else 'no module at ' + WASM) + '): '
              + ', '.join(c['id'] for c in browser))
    on = [t for t, _ in builds] + (['haro.wasm'] if WASM and os.path.exists(WASM) else [])
    print(f'v0.106: {ran - fails} of {ran} pass on ' + ' and '.join(on) + f' ({len(fx["cases"])} cases in all)')
    sys.exit(1 if fails or not ran else 0)


main()
