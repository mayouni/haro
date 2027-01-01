"""HARO-USES-01, counted: that v0.112 says of every .haro file of this machine's repositories what v0.108 said, and which doors their functions reach.

  python -I spike/v112/estate.py <haro 0.108> <haro 0.112> [repository ...]

Each tracked .haro file is checked by both, and the two reports must be the same: no program written before is refused, and nothing new is said of it.
Then `haro check --facts` of v0.112 counts the functions that are known to open no door, those that are known to open one, and those of which only the
run knows: what the proof profile's `pure by default` would ask of them. Files that load Softanza's whole library are compared and not counted. Files are read where they stand, and nothing is written in any repository.
"""
import collections
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import paths  # noqa: E402

GITHUB = os.path.dirname(ROOT)
HOME = os.path.join(ROOT, 'spike')
KEPT = os.path.join(ROOT, 'runtime', 'v112', 'estate')


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True).stdout.decode('utf-8', 'replace')


def ask(exe, cwd, *args, ask='check'):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('HARO_')}
    env.update(HARO_HOME=HOME, HARO_NOIMAGE='1', HARO_CACHE=os.path.join(KEPT, re.sub(r'\W+', '-', os.path.relpath(exe, ROOT))), STZ_ENGINE_DIR=os.environ.get('STZ_ENGINE_DIR', 'C:\\haro-engine'))
    try:
        r = subprocess.run([exe, ask, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode, r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


def library(path):
    """Softanza's whole library, where a file loads it first: each haro keeps it once and checks the file on top of it"""
    with open(path, encoding='utf-8', errors='replace') as h:
        first = next((x for x in h if re.match(r'\s*load\s', x, re.I)), '')
    at = re.search(r'"(.*?stzBase\.ring)"', first)
    return at and os.path.normpath(os.path.join(os.path.dirname(path), at[1]))


def one(old, new, path):
    """whether both say the same of a file, and what its functions reach"""
    d, name = os.path.split(path)
    was, now = ask(old, d, name), ask(new, d, name)
    # the facts are worked out on the whole program, ten seconds of it where Softanza's whole library is loaded: those files are compared alone
    facts = None if library(path) else ask(new, d, '--facts', name)
    reach = collections.Counter({'files whose functions are not counted': int(facts is None)})
    facts = json.loads(facts[1]) if facts and facts[1].startswith('{') else {'functions': ()}
    # a library that the file loads is counted where it stands
    for f in facts['functions']:
        if os.path.basename(facts['files'][f['file']]['path']).lower() != name.lower():
            continue
        if 'reaches_open' in f:
            reach['only the run knows'] += 1
            reach['why: ' + re.sub(r'`[^`]*`', '`..`', f['reaches_open']['why'])] += 1
        elif f.get('reaches'):
            reach['opens a door'] += 1
            reach.update('door: ' + x for x in f['reaches'])
        else:
            reach['opens none' if 'reaches' in f else 'not compiled'] += 1
    return None if was is None or now is None else was == now, (was, now), reach


def main():
    old, new = map(os.path.abspath, sys.argv[1:3])
    listed = open(os.path.join(ROOT, 'runtime', 'u7', 'repositories.txt')).read().split() + ['stzlib']
    total, parted, slow, count = collections.Counter(), [], [], 0
    for repo in sys.argv[3:] or listed:
        at, sha = os.path.join(GITHUB, repo), None
        if repo == 'stzlib':
            at, sha = paths.stzlib_main()
            files = git(os.path.join(GITHUB, repo), 'ls-tree', '-r', '-z', '--name-only', sha).split('\0')
        else:
            files = git(at, 'ls-files', '-z', '--', '*.haro').split('\0')
        files = [f for f in files if f.endswith('.haro') and os.path.exists(os.path.join(at, f))]
        t, here = time.time(), collections.Counter()
        for lib in sorted({library(os.path.join(at, f)) for f in files} - {None}):
            for exe in (old, new):
                print('kept:', ask(exe, os.path.dirname(lib), os.path.basename(lib), ask='prefix')[1].strip()[-100:], flush=True)
        with cf.ThreadPoolExecutor(3) as pool:
            for f, (same, said, reach) in zip(files, pool.map(lambda f: one(old, new, os.path.join(at, f)), files)):
                here.update(reach)
                (slow if same is None else parted if not same else []).append((repo + '/' + f, said))
        total.update(here)
        count += len(files)
        n = {k: here[k] for k in ('opens none', 'opens a door', 'only the run knows', 'not compiled')}
        print(f'{repo:16} {(sha or git(at, "rev-parse", "HEAD"))[:9]} {len(files):5} files, {time.time() - t:4.0f} s; functions: {n}', flush=True)
    for f, (was, now) in parted:
        a, b = was[1].split('\n'), now[1].split('\n')
        print('PARTED', f, was[0], now[0])
        for these, other, mark in ((b, a, '+'), (a, b, '-')):
            print(''.join(f'  {mark} {x.strip()[:170]}\n' for x in these if x not in other), end='')
    print(f'all: {count} files, {len(parted)} of which the two say another thing, {len(slow)} not answered in time')
    print('functions: ' + ', '.join(f'{k} {v}' for k, v in total.most_common()))
    return 1 if parted or slow else 0


if __name__ == '__main__':
    sys.exit(main())
