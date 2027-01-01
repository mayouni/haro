"""Haro v0.83, haro for the browser (AICHA-LIVE-WASM-01): every case of v83/fixtures.json. haro.wasm runs under the WASI shim a
browser page uses (vm/vendor/browser_wasi_shim, by vm/wasm/run.mjs in Node), haro.exe and its checked build as they are. Each
case's folder is made in runtime/v83/court/<id>/ (one copy per build, so no build reads what another wrote).

  both    haro, the checked build and haro.wasm print the same bytes and end with the same code; the output is `prints` if given
  wasm    haro.wasm's output holds `holds`
  module  haro.wasm imports WASI alone (imports), or is at most `max` bytes under gzip -9 (gzip)

  python spike/v83/court.py                  as paths.py finds haro and its checked build; haro.wasm at $HARO_WASM, else
                                             vm/zig-out-wasm/bin/haro.wasm
  python spike/v83/court.py --wasm X.wasm     that module
  python spike/v83/court.py --plant          the guard's own plant: one fixture's output doctored, so the court must fail
A case of aicha's is SKIPPED, by name, where this machine has no aicha checkout holding its commit.
"""
import gzip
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
ARG_WASM = os.path.abspath(sys.argv[sys.argv.index('--wasm') + 1]) if '--wasm' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

WORK = os.path.join(ROOT, 'runtime', 'v83', 'court')
RUN_MJS = os.path.join(ROOT, 'vm', 'wasm', 'run.mjs')
AICHA = os.environ.get('AICHA_DIR', r'D:\GitHub\aicha')
WASM = ARG_WASM or os.environ.get('HARO_WASM') or os.path.join(ROOT, 'vm', 'zig-out-wasm', 'bin', 'haro.wasm')


def run(argv, cwd, stdin):
    env = dict(os.environ)
    for k in ('HARO_IMAGE', 'HARO_PATH', 'STZ_ENGINE_DIR'):
        env.pop(k, None)
    env['HARO_NOIMAGE'] = '1'
    try:
        r = subprocess.run(argv, cwd=cwd, input=stdin.encode('utf-8'), capture_output=True, env=env, timeout=600)
    except subprocess.TimeoutExpired:
        return 'TIMEOUT', -1
    return (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n'), r.returncode


def aicha_tree(commit):
    d = os.path.join(ROOT, 'runtime', 'v83', 'aicha-' + commit)
    if os.path.isdir(d):
        return d
    if not os.path.isdir(AICHA):
        return None
    tmp = d + '.tar'
    with open(tmp, 'wb') as f:
        r = subprocess.run(['git', '-C', AICHA, 'archive', commit], stdout=f)
    if r.returncode != 0:
        os.remove(tmp)
        return None
    os.makedirs(d)
    subprocess.run(['tar', '-xf', tmp, '-C', d], check=True)
    os.remove(tmp)
    return d


def make(c, d):
    shutil.rmtree(d, ignore_errors=True)
    if 'aicha' in c:
        src = aicha_tree(c['aicha'])
        if src is None:
            return False
        shutil.copytree(src, d)
    elif 'from' in c:
        shutil.copytree(os.path.join(SPIKE, *c['from'].split('/')), d)
    else:
        os.makedirs(d)
    for rel in c.get('remove', []):
        shutil.rmtree(os.path.join(d, *rel.split('/')), ignore_errors=True)
    for rel, text in c.get('files', {}).items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
    return True


def module_check(c):
    data = open(WASM, 'rb').read()
    if c['check'] == 'gzip':
        n = len(gzip.compress(data, 9))
        return n <= c['max'], f'{n} bytes under gzip -9 ({len(data)} as built)'
    r = subprocess.run(['node', '-e', "const m=new WebAssembly.Module(require('fs').readFileSync(process.argv[1]));"
                        "for(const i of WebAssembly.Module.imports(m))console.log(i.module+' '+i.name)", WASM],
                       capture_output=True, text=True)
    others = [ln for ln in r.stdout.splitlines() if ln and not ln.startswith('wasi_snapshot_preview1 ')]
    return (r.returncode == 0 and not others), ('imports outside WASI: ' + ', '.join(others)) if others else r.stderr.strip()[:200]


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        fx['cases'][0]['prints'] = 'hello, doctored\n3\n'
    if not os.path.exists(WASM):
        print(f'v0.83: no haro.wasm at {WASM}')
        sys.exit(1)
    haro, checked = paths.need_bins()
    fails = skipped = 0
    for c in fx['cases']:
        ok, why = True, ''
        stdin = c.get('stdin', '')
        if c['kind'] == 'module':
            ok, why = module_check(c)
            if ok:
                why = ''
        else:
            builds = [('wasm', None)] if c['kind'] == 'wasm' else [('haro', haro), ('checked', checked), ('wasm', None)]
            got = {}
            for tag, exe in builds:
                d = os.path.join(WORK, c['id'], tag)
                if not make(c, d):
                    got = None
                    break
                argv = ['node', '--no-warnings', RUN_MJS, WASM, d] + c['args'] if exe is None else [exe] + c['args']
                got[tag] = run(argv, d, stdin)
                if c.get('minutes') == 'masked':
                    got[tag] = (re.sub(r'(\d{4}-\d\d-\d\d \d\d):\d\d', r'\1:<mm>', got[tag][0]), got[tag][1])
            if got is None:
                skipped += 1
                print(f"{c['id']} SKIPPED  {c['what']}  -- no aicha checkout holding {c['aicha']} at {AICHA}")
                continue
            waits = 'aicha' in c and paths.waits_for_its_desk(got['haro'][0], 'aicha.haro')
            if waits:
                skipped += 1
                print(f"{c['id']} NOT RUN  {c['what']}  -- aicha {c['aicha']} gives {waits}")
                continue
            if c['kind'] == 'wasm':
                ok = c['holds'] in got['wasm'][0]
                why = '' if ok else f"haro.wasm said {got['wasm'][0][:200]!r}"
            else:
                outs = {t: g for t, g in got.items()}
                if len({g for g in outs.values()}) != 1:
                    ok = False
                    why = '; '.join(f'{t}: exit {g[1]}, {g[0][:120]!r}' for t, g in outs.items())
                elif 'lines' in c and len(outs['wasm'][0].splitlines()) != c['lines']:
                    ok = False
                    why = f"{len(outs['wasm'][0].splitlines())} lines, not {c['lines']}"
                elif 'prints' in c and outs['wasm'][0] != c['prints']:
                    ok = False
                    why = f"printed {outs['wasm'][0][:160]!r}"
        fails += 0 if ok else 1
        print(f"{c['id']} {'pass' if ok else 'FAIL'}  {c['what']}" + ('' if ok else '  -- ' + why))
    n = len(fx['cases'])
    print(f'v0.83: {n - fails - skipped} of {n} pass on haro, the checked build and haro.wasm' + (f'; {skipped} skipped, named above' if skipped else ''))
    sys.exit(1 if fails else 0)


main()
