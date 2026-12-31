"""U0 of doc/RUST.md: the loop that runs a program, in Zig and in Rust, on six programs that do nothing but run,
and on one that calls an engine library three million times (U7 found such a call twenty times slower: the six call none).

What is timed is a whole process, less the time of one that has nothing to run, the best of the runs, the programs taken in turn. Since U3 the
Rust program reads and compiles the file itself. (Before, it was given the instructions that `haro dis` prints, and three things that a limit
of steps can count were timed; doc/RUST.md, section 8, keeps those times, and the machine counts a step only when HARO_WATCHDOG or --steps asks.)

  python -I spike/rust/u0/loop.py                    the answers, on both builds, then the times
  python -I spike/rust/u0/loop.py --answers          the answers alone
  python -I spike/rust/u0/loop.py --runs 9           more runs of each (7)
  python -I spike/rust/u0/loop.py --only sum,fib     some of the programs
  python -I spike/rust/u0/loop.py --plant            one answer changed: it must fail
"""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WORK = os.path.join(ROOT, 'runtime', 'rust', 'u0')
ZIG = os.environ.get('HARO_ZIG', os.path.join(ROOT, 'runtime', 'v103x', 'inst-fast', 'bin', 'haro.exe'))
OUT = os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm')
RUST = os.environ.get('HARO_RUST', os.path.join(OUT, 'release', 'haro.exe'))
SAFE = os.environ.get('HARO_RUST_SAFE', os.path.join(OUT, 'checked', 'haro.exe'))
PROGRAMS = ('sum', 'fib', 'sieve', 'orbit', 'money', 'walk', 'engine')
# each run compiles its program: one run from what an earlier one kept would leave that out
ENV = dict({k: v for k, v in os.environ.items() if not k.upper().startswith('HARO_')}, HARO_NOIMAGE='1')
ENV.setdefault('STZ_ENGINE_DIR', 'C:\\haro-engine')


def arg(name, other):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other


def run(cmd):
    t = time.perf_counter()
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, env=ENV)
    return time.perf_counter() - t, r.returncode, r.stdout + r.stderr


def main():
    os.makedirs(WORK, exist_ok=True)
    progs = [p for p in PROGRAMS if p in arg('--only', ','.join(PROGRAMS)).split(',')]
    file = {p: os.path.join(HERE, 'loop', p + '.haro') for p in progs}
    # the answers are asked four at a time; the times, below, one at a time
    with ThreadPoolExecutor(4) as pool:
        asked = {(p, name): pool.submit(run, [exe, file[p]]) for p in progs for exe, name in ((ZIG, 'Zig'), (RUST, 'the build'), (SAFE, 'the checked build'))}
    said = {k: f.result()[1:] for k, f in asked.items()}
    if '--plant' in sys.argv:
        said[progs[0], 'Zig'] = (said[progs[0], 'Zig'][0], b'7' + said[progs[0], 'Zig'][1])
    bad = [(p, name) for p, name in said if said[p, name] != said[p, 'Zig']]
    for p, name in bad:
        print(f'  {p}, {name}: Zig {said[p, "Zig"]!r}, Rust {said[p, name]!r}'[:300])
    print(f'{len(progs)} programs, 2 builds: ' + ('the same answers' if not bad else f'{len(bad)} answered another way'))
    if bad or '--answers' in sys.argv or '--plant' in sys.argv:
        return 1 if bad else 0

    none = os.path.join(WORK, 'none.haro')
    open(none, 'w').close()
    todo = {(name, p): [exe, file.get(p, none)] for name, exe in (('zig', ZIG), ('rust', RUST)) for p in [None] + progs}
    best = {}
    for _ in range(int(arg('--runs', 7))):
        for k, cmd in todo.items():
            t = run(cmd)[0]
            best[k] = min(best.get(k, t), t)
    net = {k: best[k] - best[k[0], None] for k in best if k[1]}
    print('seconds, the best of the runs, less an empty program (zig %.3f, rust %.3f)' % (best['zig', None], best['rust', None]))
    print('%-8s' % '' + ''.join('%9s' % p for p in progs))
    for c in ('zig', 'rust'):
        print('%-8s' % c + ''.join('%9.3f' % net[c, p] for p in progs))
    print('%-8s' % 'ratio' + ''.join('%9.2f' % (net['rust', p] / net['zig', p]) for p in progs) + '   (1.00 is the same time, more is slower)')
    with open(os.path.join(WORK, 'loop.json'), 'w') as h:
        json.dump({c: {p: round(net[c, p], 4) for p in progs} for c in ('zig', 'rust')}, h, indent=1)
    return 0


sys.exit(main())
