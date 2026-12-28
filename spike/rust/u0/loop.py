"""U0 of doc/RUST.md: the loop that runs a program, in Zig and in Rust, on the same instructions.

`haro dis` prints the instructions of each program of loop/; the Rust loop runs them as they are, so the two do the same work. What is
timed is a whole process, less the time of one that has nothing to run, the best of the runs, the programs taken in turn.

  python -I spike/rust/u0/loop.py                    the answers, on both builds, then the times of each way of writing the loop
  python -I spike/rust/u0/loop.py --answers          the answers alone
  python -I spike/rust/u0/loop.py --runs 9           more runs of each (7)
  python -I spike/rust/u0/loop.py --only sum,fib     some of the programs; --ways match and --limits none,back the same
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
ZIG = os.environ.get('HARO_ZIG', os.path.join(ROOT, 'runtime', 'v103', 'inst-fast', 'bin', 'haro.exe'))
OUT = os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm')
RUST = os.environ.get('HARO_RUST', os.path.join(OUT, 'release', 'examples', 'u0.exe'))
SAFE = os.environ.get('HARO_RUST_SAFE', os.path.join(OUT, 'checked', 'examples', 'u0.exe'))
# the constants of each program, by their index: `dis` prints the index alone. A name a check carries is read only when it refuses
CONST = {
    'sum': {3: ('str', '')},
    'fib': {2: ('str', '')},
    'sieve': {3: ('str', '')},
    'orbit': {2: ('num', '1'), 3: ('num', '0'), 4: ('num', '0.0001'), 11: ('str', ''), 12: ('num', '0.001')},
    'money': {2: ('dec', '1000.00'), 3: ('dec', '0.00'), 4: ('dec', '0.25'), 6: ('dec', '2000.00'), 8: ('str', '')},
    'walk': {6: ('str', '')},
}


def arg(name, other):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other


WAYS = arg('--ways', 'match,calls').split(',')
LIMITS = arg('--limits', 'none,every,back').split(',')


def written(p):
    """the program's instructions, constants and masks, in the form examples/u0.rs reads"""
    r = subprocess.run([ZIG, 'dis', os.path.join(HERE, 'loop', p + '.haro')], capture_output=True, text=True)
    masks, code, on = [], [], False
    for line in r.stdout.split('\n'):
        w = line.split()
        if line.startswith('---- code'):
            on = True
        elif on and len(w) == 6:
            code.append('code %s %s' % (w[1], ' '.join(x.split('=')[1] for x in w[2:])))
        elif not on and ' mask=' in line:
            masks.append('mask %s' % int([x for x in w if x.startswith('mask=')][0][5:], 16))
    top = max([int(x.split()[-1]) for x in code if x.split()[1] in ('loadk', 'lchk')] + [0])
    known = CONST[p]
    lines = masks + ['const %s %s' % known.get(i, ('str', 'a-name')) for i in range(top + 1)] + code
    f = os.path.join(WORK, p + '.txt')
    with open(f, 'w', encoding='utf-8', newline='\n') as h:
        h.write('\n'.join(lines) + '\n')
    return f


def run(cmd):
    t = time.perf_counter()
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True)
    return time.perf_counter() - t, r.returncode, r.stdout.replace(b'\r\n', b'\n').decode('utf-8', 'replace') + r.stderr.decode('utf-8', 'replace')


def main():
    os.makedirs(WORK, exist_ok=True)
    progs = [p for p in CONST if p in arg('--only', ','.join(CONST)).split(',')]
    files = {p: written(p) for p in progs}
    zig = {p: [ZIG, os.path.join(HERE, 'loop', p + '.haro')] for p in progs}
    # the answers are asked four at a time; the times, below, one at a time
    with ThreadPoolExecutor(4) as pool:
        want = {p: pool.submit(run, zig[p]) for p in progs}
        got = {(p, name, way, lim): pool.submit(run, [exe, 'run', way, lim, files[p]])
               for p in progs for exe, name in ((RUST, 'the build'), (SAFE, 'the checked build')) for way in WAYS for lim in LIMITS}
    want = {p: f.result()[1:] for p, f in want.items()}
    if '--plant' in sys.argv:
        want[progs[0]] = (want[progs[0]][0], '7' + want[progs[0]][1])
    bad = 0
    for (p, name, way, lim), f in got.items():
        if f.result()[1:] != want[p]:
            bad += 1
            print(f'  {p}, {name}, {way}, limit {lim}: Zig {want[p]!r}, Rust {f.result()[1:]!r}'[:300])
    print(f'{len(progs)} programs, 2 builds, {len(WAYS)} ways, {len(LIMITS)} limits: ' + ('the same answers' if not bad else f'{bad} answered another way'))
    if bad or '--answers' in sys.argv or '--plant' in sys.argv:
        sys.exit(1 if bad else 0)

    none = os.path.join(WORK, 'none.haro')
    open(none, 'w').close()
    nothing = os.path.join(WORK, 'none.txt')
    with open(nothing, 'w') as h:
        h.write('mask 0\nconst str \ncode halt 0 0 0 0\ncode halt 0 0 0 0\n')
    todo = {('zig', p): zig[p] for p in progs}
    todo.update({('zig', None): [ZIG, none]})
    for way in WAYS:
        for lim in LIMITS:
            todo[(way + ' ' + lim, None)] = [RUST, 'run', way, lim, nothing]
            for p in progs:
                todo[(way + ' ' + lim, p)] = [RUST, 'run', way, lim, files[p]]
    best = {}
    for i in range(int(arg('--runs', 7))):
        for k, cmd in todo.items():
            t = run(cmd)[0]
            best[k] = min(best.get(k, t), t)
    net = {k: best[k] - best[(k[0], None)] for k in best if k[1]}
    print('seconds, the best of the runs, less an empty program')
    print('%-14s' % '' + ''.join('%9s' % p for p in progs))
    cols = ['zig'] + [w + ' ' + l for w in WAYS for l in LIMITS]
    for c in cols:
        print('%-14s' % c + ''.join('%9.3f' % net[(c, p)] for p in progs))
    print('against Zig (1.00 is the same time, more is slower)')
    for c in cols[1:]:
        print('%-14s' % c + ''.join('%9.2f' % (net[(c, p)] / net[('zig', p)]) for p in progs))
    with open(os.path.join(WORK, 'loop.json'), 'w') as h:
        json.dump({c: {p: round(net[(c, p)], 4) for p in progs} for c in cols}, h, indent=1)


main()
