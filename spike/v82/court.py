"""Haro v0.82, a kept image stamps every file it was compiled from by its absolute path (HARO-IMAGE-DOTDOT-01,
HARO-IMAGE-DUPLOAD-01): every case of v82/fixtures.json on haro and on its checked build. Each case's tree is written into
runtime/v82/court/<build>/<id>/, its cache is that folder's _cache (HARO_CACHE), and its steps run with HARO_IMAGE=1.

  image   one of the step's `image:` lines holds this text
  prints  the program's output: every line not starting `image:` or `path:`
  haroi   `absolute`: the case's .haroi names every file by its absolute path, and no stamp holds a `..` part
  D41     the two builds print the same bytes, case by case, once each build's folder and the cache's file names are read as one name

  python spike/v82/court.py                haro and the checked build, as paths.py finds them
  python spike/v82/court.py --vm X.exe      one build only (the plants)
  python spike/v82/court.py --plant         the guard's own plant: one fixture's output doctored, so the court must fail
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

WORK = os.path.join(ROOT, 'runtime', 'v82', 'court')


def run(exe, args, cwd, cache):
    env = dict(os.environ)
    for k in ('HARO_NOCACHE', 'HARO_NOIMAGE', 'HARO_PATH'):
        env.pop(k, None)
    env['HARO_IMAGE'] = '1'
    env['HARO_CACHE'] = cache
    try:
        r = subprocess.run([exe] + args, capture_output=True, env=env, timeout=120, cwd=cwd)
    except subprocess.TimeoutExpired:
        return 'TIMEOUT'
    return (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')


def write_tree(d, tree):
    for rel, text in tree.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)


def stamps_absolute(d, cache):
    """(ok, why): the one .haroi of the case names every file by the case folder's absolute path, and holds no `..` part"""
    hs = [f for f in os.listdir(cache) if f.endswith('.haroi')]
    if len(hs) != 1:
        return False, f'{len(hs)} .haroi files'
    raw = open(os.path.join(cache, hs[0]), 'rb').read()
    if re.search(rb'[\\/]\.\.[\\/]', raw):
        return False, 'a stamp holds a .. part'
    forms = {d.encode(), d.replace('\\', '/').encode()}
    if not any(f in raw for f in forms):
        return False, 'no stamp names the case folder by its absolute path'
    return True, ''


def judge(exe, tag, fx):
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    for c in fx['cases']:
        d = os.path.join(base, c['id'])
        cache = os.path.join(d, '_cache')
        os.makedirs(cache)
        write_tree(d, fx['tree'])
        said = []
        ok, why = True, ''
        if 'prefix' in c:
            said.append(run(exe, ['prefix', c['prefix']], d, cache))
        for k, s in enumerate(c['steps']):
            if 'edit' in s:
                write_tree(d, s['edit'])
            got = run(exe, s['args'], os.path.join(d, s['cwd']), cache)
            said.append(got)
            lines = got.split('\n')
            images = [l for l in lines if l.startswith('image:')]
            prints = '\n'.join(l for l in lines if not l.startswith(('image:', 'path:')))
            if ok and 'image' in s and not any(s['image'] in l for l in images):
                ok, why = False, f'step {k + 1}: no image line holds "{s["image"]}" ({"; ".join(images)[:160]})'
            if ok and prints != s['prints']:
                ok, why = False, f'step {k + 1}: printed {prints!r}'
        if ok and c.get('haroi') == 'absolute':
            ok, why = stamps_absolute(d, cache)
            if not ok:
                why = 'haroi: ' + why
        text = '\n'.join(said)
        text = text.replace(d, '<case>').replace(d.replace('\\', '/'), '<case>')
        text = re.sub(r'[0-9a-f]{16}\.haro[ip]', '<image>', text)
        text = re.sub(r'\d+ bytes', '<n> bytes', text)  # a kept file's size carries its build's own stamp
        out[c['id']] = (ok, why, text)
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        fx['cases'][0]['steps'][1]['prints'] = 'lib pack, doctored\n'
    if VM:
        builds = [('vm', VM)]
    else:
        a, b = paths.need_bins()
        builds = [('haro', a), ('checked', b)]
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
    print(f'v0.82: {n - fails} of {n} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
