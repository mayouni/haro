"""Haro v0.95 (HARO-FSEEK-2GB-01, D121): every case of v95/fixtures.json on haro and on its checked build, the same bytes on both.

The court first makes the file the fixtures describe under `big`: 5 GB and one byte, a letter at four positions and nothing between them.
On Windows the file is marked sparse before it is written, so it takes a few kilobytes of the disk; the court measures what it takes and
stops when that is over 16 MB, so no run can fill the disk. A case's folder is runtime/v95/court/<build>/<id>/, the big file is beside the
folders, and a case passes when its run's exit code is the fixture's, every `has` is in its output (standard output and standard error
together) and no `lacks` is.

  python spike/v95/court.py                haro and the checked build, as paths.py finds them
  python spike/v95/court.py --vm X.exe      one build only (the plants)
  python spike/v95/court.py --plant         the guard's own plant: one fixture's exit doctored, so the court must fail
  HARO_V95_WORK=/tmp/v95 python3 spike/v95/court.py --vm <a Linux haro>     the same cases on a Linux build
"""
import ctypes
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
sys.argv = [sys.argv[0]]
import paths

# HARO_V95_WORK names another folder for the cases: on Linux, one of a file system that keeps a file's empty stretches empty
WORK = os.environ.get('HARO_V95_WORK') or os.path.join(ROOT, 'runtime', 'v95', 'court')
MOST_ON_DISK = 16 << 20


def on_disk(p):
    """the bytes a file takes on the disk, which for a sparse file is far under its length"""
    if os.name == 'nt':
        hi = ctypes.c_ulong(0)
        fn = ctypes.windll.kernel32.GetCompressedFileSizeW
        fn.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p]
        fn.restype = ctypes.c_ulong
        lo = fn(p, ctypes.byref(hi))
        return (hi.value << 32) + lo
    return os.stat(p).st_blocks * 512


def make_big(base, spec):
    p = os.path.join(base, spec['name'])
    open(p, 'wb').close()
    if os.name == 'nt':
        r = subprocess.run(['fsutil', 'sparse', 'setflag', p], capture_output=True)
        if r.returncode != 0:
            sys.exit('the court could not mark its big file sparse, and writes no 5 GB to the disk: ' + r.stdout.decode('utf-8', 'replace').strip())
    with open(p, 'r+b') as f:
        for off, letter in sorted((int(k), v) for k, v in spec['marks'].items()):
            f.seek(off)
            f.write(letter.encode('ascii'))
        f.truncate(spec['length'])
    took = on_disk(p)
    if os.path.getsize(p) != spec['length'] or took > MOST_ON_DISK:
        os.remove(p)
        sys.exit(f'the big file is {os.path.getsize(p) if os.path.exists(p) else "?"} bytes long and took {took} on the disk; the court stops')


def write(d, files):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)


def judge(exe, tag, fx):
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    make_big(base, fx['big'])
    env = dict(os.environ)
    env['HARO_NOIMAGE'] = '1'
    env.pop('HARO_PATH', None)
    for c in fx['cases']:
        d = os.path.join(base, c['id'])
        os.makedirs(d)
        write(d, c['files'])
        try:
            for args in c['runs']:
                r = subprocess.run([exe] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=d, timeout=300)
            said = (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')
            rc = r.returncode
        except subprocess.TimeoutExpired:
            said, rc = 'TIMEOUT', None
        missing = [h for h in c['has'] if h not in said]
        bad = []
        if rc != c['exit']:
            bad.append(f'ended with {rc}, not {c["exit"]}')
        if missing:
            bad.append('lacks ' + ', '.join(repr(m) for m in missing))
        if any(x in said for x in c.get('lacks', [])):
            bad.append('holds what it must not')
        shown = said.replace(d, '<case>').replace(d.replace('\\', '/'), '<case>')
        out[c['id']] = (not bad, '; '.join(bad) + ('' if not bad else f' -- said {said[-300:]!r}'), f'{rc}|{shown}')
    os.remove(os.path.join(base, fx['big']['name']))
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'F01':
                c['exit'] = 1
    builds = [('vm', VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins()))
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
    print(f'v0.95: {n - fails} of {n} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
