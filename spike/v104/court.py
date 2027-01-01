"""Haro v0.104 (HARO-UNJUDGED-01): every case of v104/fixtures.json -- on haro and on its checked build, the same bytes on both, and on haro.wasm under
the shim a page uses (vm/wasm/run.mjs in Node), but for the cases that ask a door the browser build has not (`on` is "native"). Where a case has a `request`, someone asks its server for it, at the port that `{port}` stands for.

A case's folder is runtime/v104/court/<build>/<id>/. A case passes when its last run's exit code is the fixture's (when it gives one), every `has` is in
its output (standard output and standard error together), no `lacks` is, every file of `reads` is left with the text the fixture gives, and no file
of `absent` is left. `stdin` is what the run is given to read, else nothing. An `engine` case loads a library of Softanza's engine: NOT RUN, by
name, where STZ_ENGINE_DIR names none.

  python spike/v104/court.py                 haro and the checked build as paths.py finds them; haro.wasm at $HARO_WASM, else
                                             vm/zig-out-wasm/bin/haro.wasm
  python spike/v104/court.py --vm X.exe       one native build only (a plant, a Linux build)
  python spike/v104/court.py --wasm X.wasm    that module;  --no-native  the browser's cases alone;  --only ID,ID  those cases
  python spike/v104/court.py --plant          the guard's own plant: one fixture's exit doctored, so the court must fail
  HARO_V104_WORK=/tmp/v104 python3 spike/v104/court.py --vm <a Linux haro>     on a Linux build
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time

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

WORK = os.environ.get('HARO_V104_WORK') or os.path.join(ROOT, 'runtime', 'v104', 'court')
RUN_MJS = os.path.join(ROOT, 'vm', 'wasm', 'run.mjs')
WASM = ARG_WASM or (None if VM else (os.environ.get('HARO_WASM') or os.path.join(ROOT, 'vm', 'zig-out-wasm', 'bin', 'haro.wasm')))


def write(d, files):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)


def call(port, request):
    """someone who asks the case's own server for a page, as soon as it listens"""
    for _ in range(400):
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=20) as s:
                s.sendall(request.encode())
                s.settimeout(20)
                while s.recv(4096):
                    pass
            return
        except OSError:
            time.sleep(0.05)


def judge(argv_of, tag, some):
    """argv_of(folder, args) -> the command of one run; -> {id: (passed, why, what it said and left)}"""
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    for c in some:
        d = os.path.join(base, c['id'])
        os.makedirs(d)
        write(d, c['files'])
        for rel in c.get('copies', []):   # a library of Haro's that the program holds a copy of
            shutil.copy(os.path.join(SPIKE, rel), os.path.join(d, rel))
        env = dict(os.environ)
        for k in ('HARO_PATH', 'HARO_IMAGE', 'HARO_CLOCK_AGE', 'HARO_WHOLE_LOG', 'HARO_OUTSIDE_LOG', 'HARO_CASE_V104'):
            env.pop(k, None)
        env['HARO_NOIMAGE'] = '1'
        env.update(c.get('env', {}))
        try:
            for args in c['runs']:
                if 'request' in c:
                    with socket.socket() as s:
                        s.bind(('127.0.0.1', 0))
                        port = s.getsockname()[1]
                    args = [a.replace('{port}', str(port)) for a in args]
                    threading.Thread(target=call, args=(port, c['request']), daemon=True).start()
                r = subprocess.run(argv_of(d, args), input=c.get('stdin', '').encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=d,
                                   timeout=300)
            said = (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')
            rc = r.returncode
        except subprocess.TimeoutExpired:
            said, rc = 'TIMEOUT', None
        missing = [h for h in c['has'] if h not in said]
        bad = []
        if rc != c['exit'] and (c['exit'] is not None or rc is None):
            bad.append(f'ended with {rc}, not {c["exit"]}')
        if missing:
            bad.append('lacks ' + ', '.join(repr(m) for m in missing))
        if 'lines' in c:
            at = sorted({int(n) for n in re.findall(r'^\s+(\d+):\d+\s+\w+\s+haro/unjudged', said, re.M)})
            if at != c['lines']:
                bad.append(f'says it of the lines {at}, not {c["lines"]}')
        if any(x in said for x in c.get('lacks', [])):
            bad.append('holds what it must not')
        left = ''
        for name, want in sorted(c.get('reads', {}).items()):
            p = os.path.join(d, name)
            if not os.path.exists(p):
                bad.append(f'left no {name}')
                continue
            got = open(p, encoding='utf-8', errors='replace', newline='').read().replace('\r\n', '\n')
            left += f'|{name}:{got}'
            if 'is' in want and got != want['is']:
                bad.append(f'{name} holds {got!r}, not {want["is"]!r}')
            if any(h not in got for h in want.get('has', [])) or any(x in got for x in want.get('lacks', [])):
                bad.append(f'{name} holds {got!r}')
        for name in c.get('absent', []):
            if os.path.exists(os.path.join(d, name)):
                bad.append(f'left {name}')
        shown = (said + left).replace(d, '<case>').replace(d.replace('\\', '/'), '<case>')
        out[c['id']] = (not bad, '; '.join(bad) + ('' if not bad else f' -- said {said[-300:]!r}'), f'{rc}|{shown}')
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'T01':
                c['exit'] = 1
    engine = os.path.isfile(os.path.join(os.environ.get('STZ_ENGINE_DIR') or '', 'zig-out', 'bin', 'stz_string.dll')) and os.name == 'nt'
    some = [c for c in fx['cases'] if (engine or not c.get('engine')) and (not ONLY or c['id'] in ONLY)]
    if not engine:
        print('NOT RUN, the cases that load a library of the engine (STZ_ENGINE_DIR): ' + ', '.join(c['id'] for c in fx['cases'] if c.get('engine')))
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
            if len(results) == 2 and results[0][1][c['id']][2] != results[1][1][c['id']][2]:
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
    print(f'v0.104: {ran - fails} of {ran} pass on ' + ' and '.join(on) + f' ({len(fx["cases"])} cases in all)')
    sys.exit(1 if fails or not ran else 0)


main()
