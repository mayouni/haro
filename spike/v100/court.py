"""Haro v0.100, a web page holds a whole Haro program (D128): every case of v100/fixtures.json.

A case runs in each place it names, and every place must give the same bytes and the same exit code:

  desk    haro and its checked build, as programs of this machine. A page's form is asked for and sent over HTTP, as a browser
          does; what is typed is the standard input
  page    haro.wasm held by vm/wasm/haro-web.js, the host a web page uses, run from Node by vm/wasm/page.mjs: the visitor's
          answers are given when the program waits for them
  plain   haro.wasm under vm/wasm/run.mjs, a host that shows no page and starts nothing
  module  the module's file itself

  python -I spike/v100/court.py            HARO_VM and HARO_TWIN (paths.py); HARO_WASM, the browser build (else
                                           vm/zig-out-wasm/bin/haro.wasm); HARO_WASM_ENGINE, the browser build with Softanza's
                                           engine (else vm/zig-out-wasm-engine/bin/haro.wasm); STZ_ENGINE_DIR, the engine's
                                           libraries for the desk
  python -I spike/v100/court.py --only=P01,P02
  python -I spike/v100/court.py --page     the page's places alone (a plant's build is a browser build)

A case that needs what this machine lacks is SKIPPED, by name: the engine's libraries (STZ_ENGINE_DIR), a Softanza checkout.
"""
import concurrent.futures
import gzip
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
ARGS = sys.argv[1:]
sys.argv = [sys.argv[0]]
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'engine'))
import paths
import build_web

ONLY = [a.split('=', 1)[1].split(',') for a in ARGS if a.startswith('--only=')]
ONLY = ONLY[0] if ONLY else None
PAGE_ONLY = '--page' in ARGS
WORK = os.path.join(ROOT, 'runtime', 'v100', 'court')
WASM = os.environ.get('HARO_WASM_ENGINE') or os.path.join(ROOT, 'vm', 'zig-out-wasm-engine', 'bin', 'haro.wasm')
LEAN = os.environ.get('HARO_WASM') or os.path.join(ROOT, 'vm', 'zig-out-wasm', 'bin', 'haro.wasm')
PAGE_MJS = os.path.join(ROOT, 'vm', 'wasm', 'page.mjs')
RUN_MJS = os.path.join(ROOT, 'vm', 'wasm', 'run.mjs')
SITE_EX = os.path.join(ROOT, 'site', 'examples')
ENGINE = os.environ.get('STZ_ENGINE_DIR') or ''
FORGE = os.path.join(WORK, '_forge')
LIBRARY = {}
# a plant's number, given to the module as it is given to a program of this machine (v100/plants.py)
PLANT_ENV = ['HARO_PLANT=' + os.environ['HARO_PLANT']] if os.environ.get('HARO_PLANT') else []


def forge_folder():
    """The forge's files as a page is given them: site/tools/build.py's list, read from spike/."""
    shutil.rmtree(FORGE, ignore_errors=True)
    os.makedirs(FORGE)
    for name in build_web.forge_files(SPIKE):
        os.makedirs(os.path.dirname(os.path.join(FORGE, *name.split('/'))), exist_ok=True)
        shutil.copy(os.path.join(SPIKE, *name.split('/')), os.path.join(FORGE, *name.split('/')))


def make(c, d, port):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for name in c.get('site', []):
        shutil.copy(os.path.join(SITE_EX, name), d)
    for folder, names in c.get('site_into', {}).items():
        os.makedirs(os.path.join(d, folder))
        for name in names:
            shutil.copy(os.path.join(SITE_EX, name), os.path.join(d, folder))
    for rel, text in c.get('files', {}).items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text.replace('{PORT}', str(port)))
    if c.get('core'):
        for rel, text in LIBRARY['page' if d.endswith('page') else 'desk'].items():
            p = os.path.join(d, *rel.split('/'))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'w', encoding='utf-8', newline='\n').write(text)


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def http(port, body=None):
    """One request as a browser makes it: the page asked for, or a form sent. -> the page's text, or None."""
    for _ in range(100):
        try:
            req = urllib.request.Request('http://127.0.0.1:%d/' % port, data=body.encode('utf-8') if body is not None else None,
                                         headers={'Content-Type': 'application/x-www-form-urlencoded'} if body is not None else {})
            opener = urllib.request.build_opener(NoRedirect)
            with opener.open(req, timeout=20) as r:
                return r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            return '' if e.code == 303 else None
        except (ConnectionError, urllib.error.URLError, socket.timeout, OSError):
            time.sleep(0.05)
    return None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def desk(exe, c, d, port):
    env = dict(os.environ)
    for k in ('HARO_IMAGE', 'HARO_PATH'):
        env.pop(k, None)
    env['HARO_NOIMAGE'] = '1'
    env['HARO_HOME'] = SPIKE
    env['HARO_CACHE'] = os.path.join(d, '.cache')
    if not c.get('engine'):
        env.pop('STZ_ENGINE_DIR', None)
    argv = [exe] + c.get('args', [c.get('run', 'main.haro')])
    answers = [a for a in c.get('answers', []) for _ in range(a.get('times', 1))]
    typed = c.get('stdin', '') + ''.join(a['line'] + '\n' for a in answers if 'line' in a)
    forms = [a['form'] for a in answers if 'form' in a]
    pages = []
    p = subprocess.Popen(argv, cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    try:
        p.stdin.write(typed.encode('utf-8'))
        p.stdin.close()
    except OSError:
        pass
    for body in forms:
        page = http(port)
        if page is None:
            break
        pages.append(page)
        http(port, body)
    while len(pages) < len(c.get('pages', [])):
        page = http(port)
        if page is None:
            break
        pages.append(page)
    try:
        out = p.stdout.read()
        code = p.wait(timeout=120)
    except subprocess.TimeoutExpired:
        p.kill()
        return {'out': 'TIMEOUT', 'code': -1, 'pages': pages}
    # a loaded file is named with its folder: this machine's on a desk, the page's one folder in a page
    return {'out': out.decode('utf-8', 'replace').replace('\r\n', '\n').replace(d + os.sep, ''), 'code': code, 'pages': pages}


def page(wasm, c, d):
    job = {'args': c.get('args', [c.get('run', 'main.haro')]), 'answers': c.get('answers', []), 'forge': FORGE,
           'env': c.get('env', []) + PLANT_ENV, 'runs': c.get('runs', 1)}
    jp = d + '.json'
    json.dump(job, open(jp, 'w'))
    r = subprocess.run(['node', '--no-warnings', PAGE_MJS, wasm, d, jp], capture_output=True, timeout=300)
    try:
        res = json.loads(r.stdout.decode('utf-8'))
    except ValueError:
        return {'out': 'NO ANSWER: ' + (r.stdout + r.stderr).decode('utf-8', 'replace')[:400], 'code': -1, 'pages': []}
    first = res['runs'][0]
    for r in res['runs']:
        r['out'] = r['out'].replace('in file //', 'in file ')
    got = {'out': first['out'], 'code': first['code'], 'pages': first['pages'], 'seen': first['seen'], 'waits': first['waits'],
           'error': first['error'], 'children': res['children'], 'runs': res['runs']}
    return got


def plain(wasm, c, d):
    r = subprocess.run(['node', '--no-warnings', RUN_MJS, wasm, d] + c.get('args', [c.get('run', 'main.haro')]),
                       input=c.get('stdin', '').encode('utf-8'), capture_output=True, timeout=300)
    return {'out': (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n'), 'code': r.returncode, 'pages': []}


def module(c):
    if 'imports' in c:
        for w in (WASM, LEAN):
            r = subprocess.run(['node', '-e', "const m=new WebAssembly.Module(require('fs').readFileSync(process.argv[1]));"
                                "for(const i of WebAssembly.Module.imports(m))console.log(i.module+' '+i.name)", w],
                               capture_output=True, text=True)
            others = [ln for ln in r.stdout.splitlines() if ln and not ln.startswith(c['imports'] + ' ')]
            if r.returncode != 0 or others or not r.stdout.strip():
                return os.path.basename(os.path.dirname(os.path.dirname(w))) + ' imports outside WASI: ' + ', '.join(others) + r.stderr[:200]
        return ''
    sizes = [len(gzip.compress(open(w, 'rb').read(), 9)) for w in (LEAN, WASM)]
    over = [f'{n} bytes under gzip -9, over {m}' for n, m in zip(sizes, c['gzip']) if n > m]
    return '; '.join(over)


def judge(c, haro, twin):
    cid = c['id']
    if c['on'] == ['module']:
        return cid, module(c), None
    if c.get('engine') and 'desk' in c['on'] and not ENGINE and not PAGE_ONLY:
        return cid, None, 'no STZ_ENGINE_DIR: the engine\'s libraries for the desk'
    if c.get('core') and not LIBRARY:
        return cid, None, 'no Softanza checkout holding ' + build_web.REF
    got = {}
    port = free_port()
    for place in c['on']:
        if place == 'desk':
            if PAGE_ONLY:
                continue
            for tag, exe in (('haro', haro), ('checked', twin)):
                d = os.path.join(WORK, cid, tag)
                make(c, d, port)
                got[tag] = desk(exe, c, d, port)
                port = free_port()
        elif place == 'page':
            d = os.path.join(WORK, cid, 'page')
            make(c, d, port)
            got['page'] = page(LEAN if c.get('lean') else WASM, c, d)
        elif place == 'plain':
            d = os.path.join(WORK, cid, 'plain')
            make(c, d, port)
            got['plain'] = plain(WASM, c, d)
    waits = c.get('core') and 'haro' in got and paths.waits_for_its_desk(got['haro']['out'], 'softanza/')
    if waits:
        return cid, None, 'Softanza ' + build_web.REF + ' gives ' + waits
    why = []
    first = next(iter(got.values()))
    for tag, g in got.items():
        if (g['out'], g['code']) != (first['out'], first['code']):
            why.append('the places differ: ' + '; '.join(f"{t}: exit {x['code']}, {x['out'][:140]!r}" for t, x in got.items()))
            break
    for tag, g in got.items():
        if g.get('error'):
            why.append(f"{tag}: {g['error'][:300]}")
        if 'prints' in c and g['out'] != c['prints']:
            why.append(f"{tag} printed {g['out'][:200]!r}")
        if 'exit' in c and g['code'] != c['exit']:
            why.append(f"{tag} ended with {g['code']}: {g['out'][-200:]!r}")
        for t in c.get('has', []):
            if t not in g['out']:
                why.append(f"{tag} lacks {t!r} in {g['out'][:240]!r}")
        for t in c.get('lacks', []):
            if t in g['out']:
                why.append(f"{tag} holds {t!r}")
        if 'pages' in c and g['pages'] != c['pages']:
            why.append(f"{tag} showed {g['pages']!r}")
    p = got.get('page')
    if p is not None:
        if 'page_count' in c and len(p['pages']) != c['page_count']:
            why.append(f"page showed {len(p['pages'])} pages")
        if 'seen' in c and p['seen'] != c['seen']:
            why.append(f"page had printed {p['seen']!r} at its waits")
        if 'children' in c and p['children'] != c['children']:
            why.append(f"the host started {p['children']} program(s) for haro")
        if 'runs' in c:
            for n, r in enumerate(p['runs']):
                if r['error'] or ('exit' in c and r['code'] != c['exit']):
                    why.append(f"run {n + 1}: exit {r['code']}, {r['error'] or r['out'][-200:]!r}")
            for t in c.get('second_has', []):
                if t not in p['runs'][-1]['out']:
                    why.append(f"the second run lacks {t!r} in {p['runs'][-1]['out'][:240]!r}")
            if 'second' in c and p['runs'][-1]['out'] != c['second']:
                why.append(f"the second run printed {p['runs'][-1]['out'][:200]!r}")
            elif 'second' not in c and 'second_has' not in c and len({r['out'] for r in p['runs']}) != 1:
                why.append('the runs differ')
        for f in c.get('written', []):
            if f not in p['runs'][-1]['files']:
                why.append(f"the folder lacks {f}")
        if c.get('modules'):
            d = os.path.join(WORK, cid, 'names')
            make({'id': cid}, d, 0)
            names = page(WASM, {'args': ['engine']}, d)['out'].split()
            if names != [m[0] for m in build_web.MODULES]:
                why.append(f"`haro engine` names {len(names)} modules, and build_web.py lists {len(build_web.MODULES)}")
    return cid, '; '.join(why[:3]), None


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    cases = [c for c in fx['cases'] if not ONLY or c['id'] in ONLY]
    for w in (WASM, LEAN):
        if not os.path.exists(w):
            print(f'v0.100: no haro.wasm at {w}')
            sys.exit(1)
    haro, twin = (None, None) if PAGE_ONLY else paths.need_bins()
    os.makedirs(WORK, exist_ok=True)
    forge_folder()
    try:
        files, _ = build_web.library(build_web.REF)
        LIBRARY['page'] = files
        LIBRARY['desk'] = dict(files)
        LIBRARY['desk'].update(build_web.library_loaders(build_web.REF))
    except SystemExit:
        pass
    what = {c['id']: c['what'] for c in cases}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda c: judge(c, haro, twin), cases))
    fails = skipped = 0
    for cid, why, skip in results:
        if skip:
            skipped += 1
            print(f'{cid} SKIPPED  {what[cid]}  -- {skip}')
            continue
        fails += 1 if why else 0
        print(f"{cid} {'FAIL' if why else 'pass'}  {what[cid]}" + ('  -- ' + why if why else ''))
    n = len(cases)
    where = 'in the page' if PAGE_ONLY else 'on haro, the checked build and in the page'
    print(f'v0.100: {n - fails - skipped} of {n} pass {where}' + (f'; {skipped} skipped, named above' if skipped else ''))
    sys.exit(1 if fails else 0)


main()
