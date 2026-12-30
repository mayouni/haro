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


def stamps(raw):
    """The path of each file a kept image was made from. The other tables of the file (the names an error message shows) are no stamps and
    are not read here. The two programs lay their files out apart, and a count past what the file holds is no count: None."""
    got = []
    if raw[:8] == b'HAROKEPT':
        # vm/rust/src/kept.rs: 24 bytes say which haro wrote it; the stamps' length and sum (u64 each); how many they are (u32);
        # then for each its path (a u32 count, the bytes), its file's length and its hash (u64 each)
        n, off, end = int.from_bytes(raw[40:44], 'little'), 44, 40 + int.from_bytes(raw[24:32], 'little')
        for _ in range(n):
            k = int.from_bytes(raw[off:off + 4], 'little')
            if off + 20 + k > min(end, len(raw)):
                return None
            got.append(raw[off + 4:off + 4 + k].decode('utf-8', 'replace'))
            off += 20 + k
        return got
    # vm/src/image.zig: a 64-byte header (how many stamps, a u32 at byte 48), then for each its file's length (u64), its hash (u64) and
    # its path (a u64 count, the bytes, zeros to the next 16)
    n, off = int.from_bytes(raw[48:52], 'little'), 64
    for _ in range(n):
        k = int.from_bytes(raw[off + 16:off + 24], 'little')
        if off + 24 + k > len(raw):
            return None
        got.append(raw[off + 24:off + 24 + k].decode('utf-8', 'replace'))
        off += 24 + k
        off += (16 - off % 16) % 16
    return got


def stamps_absolute(d, cache):
    """(ok, why): the one .haroi of the case names every file by the case folder's absolute path, and holds no `..` part"""
    hs = [f for f in os.listdir(cache) if f.endswith('.haroi')]
    if len(hs) != 1:
        return False, f'{len(hs)} .haroi files'
    raw = open(os.path.join(cache, hs[0]), 'rb').read()
    got = stamps(raw)
    if got is None:
        return False, 'its stamps cannot be read'
    folder = d.replace('\\', '/').lower()
    for p in got:
        if re.search(r'[\\/]\.\.([\\/]|$)', p):
            return False, f'the stamp {p} holds a .. part'
        if not p.replace('\\', '/').lower().startswith(folder + '/'):
            return False, f'the stamp {p} is not the case folder\'s absolute path'
    return (True, '') if got else (False, 'no stamp')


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
