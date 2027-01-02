"""Haro v0.113 (HARO-PROOFPROFILE-01): every case of v113/fixtures.json -- on haro and on its checked build, the same bytes on both, and on haro.wasm under the
shim a page uses (vm/wasm/run.mjs in Node), but for the cases that ask what a page has not (`on` is "native").

A case's folder is runtime/v113/court/<build>/<id>/. A case passes when its last run's exit code is the fixture's, every `has` is in its output
(standard output and standard error together), no `lacks` is, every file of `reads` is left with its text, and no file of `absent` is left. `stdin`
is what the run is given to read, else nothing. An `engine` case loads a library of Softanza's engine: NOT RUN, by name, where STZ_ENGINE_DIR
names none.

  python spike/v113/court.py                 haro and the checked build as paths.py finds them; haro.wasm at $HARO_WASM, else
                                             vm/zig-out-wasm/bin/haro.wasm
  python spike/v113/court.py --vm X.exe       one native build only (a plant, a Linux build)
  python spike/v113/court.py --wasm X.wasm    that module;  --no-native  the browser's cases alone;  --only ID,ID  those cases
  python spike/v113/court.py --plant          the guard's own plant: one fixture's exit doctored, so the court must fail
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
NO_NATIVE = '--no-native' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
ONLY = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
ARG_WASM = os.path.abspath(sys.argv[sys.argv.index('--wasm') + 1]) if '--wasm' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

WORK = os.environ.get('HARO_V113_WORK') or os.path.join(ROOT, 'runtime', 'v113', 'court')
RUN_MJS = os.path.join(ROOT, 'vm', 'wasm', 'run.mjs')
WASM = ARG_WASM or (None if VM else (os.environ.get('HARO_WASM') or os.path.join(ROOT, 'vm', 'zig-out-wasm', 'bin', 'haro.wasm')))
# a loop that a plant leaves without its protection turns for ever
SECONDS = int(os.environ.get('HARO_V113_SECONDS') or 300)
# what a case starts by itself is its own: two programs that forge one language at the same moment may read half of its court (HF-235), so the
# cases that judge are run one after the other, and the others beside them
FORGES = re.compile(r'load "(signal|doors)\.haro"')


def write(d, files):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)


def one(argv_of, base, c):
    d = os.path.join(base, c['id'])
    os.makedirs(d)
    write(d, c['files'])
    env = dict(os.environ)
    for k in ('HARO_PATH', 'HARO_IMAGE', 'HARO_NOCACHE', 'HARO_WHOLE_LOG', 'HARO_OUTSIDE_LOG', 'HARO_CASE_V113', 'HARO_NOTES_V113'):
        env.pop(k, None)
    env['HARO_NOIMAGE'] = '1'
    for k, v in c.get('env', {}).items():
        if v is None:
            env.pop(k, None)
        else:
            env[k] = v
    try:
        for args in c['runs']:
            r = subprocess.run(argv_of(d, args), input=c.get('stdin', '').encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=d, timeout=SECONDS)
        said, rc = (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n'), r.returncode
    except subprocess.TimeoutExpired:
        said, rc = 'TIMEOUT', None
    bad = []
    if rc != c['exit'] or rc is None:
        bad.append(f'ended with {rc}, not {c["exit"]}')
    missing = [h for h in c['has'] if h not in said]
    if missing:
        bad.append('lacks ' + ', '.join(repr(m) for m in missing))
    if any(x in said for x in c.get('lacks', [])):
        bad.append('holds what it must not')
    left = ''
    for name, want in sorted(c.get('reads', {}).items()):
        p = os.path.join(d, name)
        got = open(p, encoding='utf-8', errors='replace', newline='').read() if os.path.exists(p) else None
        left += f'|{name}:{got}'
        if got != want:
            bad.append(f'{name} holds {got!r}')
    for name in c.get('absent', []):
        if os.path.exists(os.path.join(d, name)):
            bad.append(f'left {name}')
    shown = (said + left).replace(d, '<case>').replace(d.replace('\\', '/'), '<case>').replace(d.replace('\\', '\\\\'), '<case>')
    return not bad, '; '.join(bad) + ('' if not bad else f' -- said {said[-420:]!r}'), f'{rc}|{shown}'


def judge(argv_of, tag, some):
    """argv_of(folder, args) -> the command of one run; -> {id: (passed, why, what it said and left)}"""
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    forges = [c for c in some if any(FORGES.search(t) for t in c['files'].values())]
    others = [c for c in some if c not in forges]
    with ThreadPoolExecutor(4) as pool:
        alone = pool.submit(lambda: [one(argv_of, base, c) for c in forges])
        beside = list(pool.map(lambda c: one(argv_of, base, c), others))
        return {c['id']: r for c, r in zip(forges + others, alone.result() + beside)}


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'A01':
                c['exit'] = 0
    engine = os.path.isfile(os.path.join(os.environ.get('STZ_ENGINE_DIR') or '', 'zig-out', 'bin', 'stz_string.dll')) and os.name == 'nt'
    some = [c for c in fx['cases'] if (engine or not c.get('engine')) and (not ONLY or c['id'] in ONLY)]
    if not engine:
        print('NOT RUN, the engine cases (STZ_ENGINE_DIR names no engine): ' + ', '.join(c['id'] for c in fx['cases'] if c.get('engine')))
    native, browser = some, [c for c in some if c.get('on') != 'native']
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
            # how long a resident took to admit a file is no answer of the program
            said = [re.sub(r'\d+ ms', 'N ms', r[c['id']][2]) for _, r in results]
            if len(results) == 2 and said[0] != said[1]:
                good = False
                line.append('D41 FAIL: the two builds differ')
            fails += 0 if good else 1
            ran += 1
            print(f"{c['id']} {'pass' if good else 'FAIL'}  {c['what']}" + ('' if good else '  -- ' + '; '.join(line)))
    else:
        print('NOT RUN, the native cases (--no-native)')
    here = WASM and os.path.exists(WASM)
    if here:
        r = judge(lambda d, args: ['node', RUN_MJS, WASM, d] + args, 'wasm', browser)
        for c in browser:
            ok, why, _ = r[c['id']]
            fails += 0 if ok else 1
            ran += 1
            if not ok or NO_NATIVE:
                print(f"{c['id']} {'pass' if ok else 'FAIL'}  in the browser: {c['what']}" + ('' if ok else f'  -- wasm FAIL ({why})'))
    elif not VM:
        print('NOT RUN, the browser cases (no module at ' + str(WASM) + ')')
    on = [t for t, _ in builds] + (['haro.wasm'] if here else [])
    print(f'v0.113: {ran - fails} of {ran} pass on ' + ' and '.join(on) + f' ({len(fx["cases"])} cases in all)')
    sys.exit(1 if fails or not ran else 0)


main()
