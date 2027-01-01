"""HARO-UNJUDGED-01, counted: what the rule asks of every repository of this machine.

  python -I spike/v104/estate.py check <haro> [repository ...]   what `haro check` names, haro/unjudged, in each tracked .haro file: what a file shows alone
  python -I spike/v104/estate.py run <the planted haro> [words]  Softanza's own .haro tests, run with the rule off and its log on: what a run shows, and the
                                                                 functions that a text from outside reaches (HARO-UNJUDGED-02)
  python -I spike/v104/estate.py say                             what both found, without asking again

Files are read where they stand, and nothing is written in any repository: Softanza's tests run in the trees of spike/rust/u7/sweeping.py.
"""
import collections
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
GITHUB = os.path.dirname(ROOT)
WORK = os.path.join(ROOT, 'runtime', 'v104', 'estate')
# the libraries that the program counted with stands on: the ones of this version, which are not this checkout's before they are committed
HOME = os.environ.get('HARO_HOME') or os.path.join(ROOT, 'spike')
FIND = re.compile(r'^\s+(\d+):(\d+)\s+error\s+haro/unjudged\n\s+(.*)', re.M)
sys.path.insert(0, ROOT)
import paths  # noqa: E402


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True).stdout.decode('utf-8', 'replace')


def one(exe, cwd, name):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('HARO_')}
    env.update(HARO_HOME=HOME, HARO_NOIMAGE='1', STZ_ENGINE_DIR=os.environ.get('STZ_ENGINE_DIR', 'C:\\haro-engine'))
    try:
        r = subprocess.run([exe, 'check', name], cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None
    # a report is one part for each file, its name on a line of its own
    mine = [x for x in re.split(r'^(?=\S.*\.(?:haro|ring)\s*$)', r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n'), flags=re.M)
            if os.path.basename(x.split('\n', 1)[0].strip()).lower() == name.lower()]
    return sorted({(int(a), words) for x in mine for a, _, words in FIND.findall(x)})


def check(exe, names):
    listed = open(os.path.join(ROOT, 'runtime', 'u7', 'repositories.txt')).read().split() + ['stzlib']
    for repo in names or listed:
        at, sha = os.path.join(GITHUB, repo), None
        if repo == 'stzlib':
            at, sha = paths.stzlib_main()
            files = [f for f in git(os.path.join(GITHUB, repo), 'ls-tree', '-r', '--name-only', sha).split('\n') if f.endswith('.haro') and os.path.exists(os.path.join(at, f))]
        else:
            files = [f for f in git(at, 'ls-files', '-z', '--', '*.haro').split('\0') if f and os.path.exists(os.path.join(at, f))]
        t = time.time()
        with cf.ThreadPoolExecutor(3) as pool:
            said = dict(zip(files, pool.map(lambda f: one(exe, os.path.dirname(os.path.join(at, f)), os.path.basename(f)), files)))
        late = [f for f, x in said.items() if x is None]
        found = {f: x for f, x in said.items() if x}
        with open(os.path.join(WORK, 'check-%s.json' % repo), 'w', encoding='utf-8') as f:
            json.dump({'commit': sha or git(at, 'rev-parse', '--short', 'HEAD').strip(), 'files': len(files), 'late': late, 'found': found}, f, indent=1)
        print('%-16s %5d files  %4d lines in %3d files  %3d not answered  %4.0f s' % (repo, len(files), sum(map(len, found.values())), len(found), len(late), time.time() - t), flush=True)


def run(exe, words):
    sys.argv[1:] = []
    sys.path.insert(0, os.path.join(ROOT, 'spike', 'rust', 'u7'))
    import sweeping as sw
    sw.WHO['rust'] = (exe, 'b')
    really = subprocess.Popen

    def popen(args, env=None, **k):
        if env and 'HARO_CACHE' in env:
            env = {**env, 'HARO_HOME': HOME, 'HARO_CACHE': os.path.join(WORK, 'kept'), 'HARO_PLANT': 'unjudged', 'HARO_OUTSIDE_LOG': os.path.join(WORK, 'log-%d.txt' % sw.lane())}
        return really(args, env=env, **k)
    sw.subprocess.Popen = popen
    for f in os.listdir(WORK):
        if f.startswith('log-'):
            os.remove(os.path.join(WORK, f))
    t = time.time()
    r = sw.run('rust', ['prefix', '../stzBase.ring'], sw.tests_of('b'), 400)
    print('the library is kept: %s, %.0f s' % ((r[0] + r[1]).decode('utf-8', 'replace').strip().split('\n')[-1][:140], time.time() - t), flush=True)
    tests = [n for n in sw.listed()[0] if n.endswith('.haro') and re.search(words or '', n)]
    ends, lock = collections.Counter(), threading.Lock()

    def ask(n):
        x = sw.run('rust', [os.path.basename(n)], os.path.join(sw.tests_of('b'), *n.split('/')[:-1]), 60)
        with lock:
            ends['ended' if x[2] == 0 else 'no end in a minute' if x[2] == 'no end' else 'ended with an error'] += 1
    with cf.ThreadPoolExecutor(4) as pool:
        list(pool.map(ask, tests))
    lines = set()
    for f in os.listdir(WORK):
        if f.startswith('log-'):
            lines |= set(open(os.path.join(WORK, f), encoding='utf-8', errors='replace').read().replace(sw.tree('b'), '').replace(sw.tree('b').replace('\\', '/'), '').split('\n')) - {''}
    with open(os.path.join(WORK, 'run.json'), 'w', encoding='utf-8') as f:
        json.dump({'commit': open(os.path.join(sw.WORK, 'commit.txt')).read().strip(), 'tests': len(tests), 'ends': ends, 'lines': sorted(lines)}, f, indent=1)
    print('%d tests in %.0f s: %s' % (len(tests), time.time() - t, dict(ends)))


def say():
    total = collections.Counter()
    for f in sorted(os.listdir(WORK)):
        if f.startswith('check-'):
            d = json.load(open(os.path.join(WORK, f), encoding='utf-8'))
            n = sum(map(len, d['found'].values()))
            total.update(files=d['files'], lines=n, of=len(d['found']), late=len(d['late']))
            print('%-16s %-10s %5d files  %4d lines in %3d files%s' % (f[6:-5], d['commit'][:9], d['files'], n, len(d['found']), '  not answered: %d' % len(d['late']) if d['late'] else ''))
            kinds = collections.Counter(re.split(r"'s | is | to ", w)[0] for x in d['found'].values() for _, w in x)
            if n:
                print('                 ' + ', '.join('%s %d' % k for k in kinds.most_common()))
    print('all              %d files, %d lines in %d files, %d not answered' % (total['files'], total['lines'], total['of'], total['late']))
    if os.path.exists(os.path.join(WORK, 'run.json')):
        d = json.load(open(os.path.join(WORK, 'run.json'), encoding='utf-8'))
        rows = [x.split('\t') for x in d['lines']]
        print('\nrun: %d .haro tests of stzlib %s, %s' % (d['tests'], d['commit'], d['ends']))
        for kind in ('door', 'run', 'argument'):
            mine = [r for r in rows if r[0] == kind]
            lib = [r for r in mine if '/test/' not in r[4].replace('\\', '/')]
            print('%-9s %4d places (%d in the library, %d in tests), from %s' % (kind, len(mine), len(lib), len(mine) - len(lib), dict(collections.Counter(r[3] for r in mine).most_common())))
            if kind != 'argument':
                print('          ' + ', '.join('%s %d' % k for k in collections.Counter(r[1] for r in mine).most_common(14)))
            else:
                print('          %d functions in %d files' % (len({(r[1], r[4]) for r in mine}), len({r[4] for r in mine})))


if __name__ == '__main__':
    os.makedirs(WORK, exist_ok=True)
    what = sys.argv[1] if len(sys.argv) > 1 else 'say'
    if what == 'check':
        check(os.path.abspath(sys.argv[2]), sys.argv[3:])
    elif what == 'run':
        run(os.path.abspath(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else '')
    else:
        say()
