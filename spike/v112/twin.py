"""v0.112 asked a second time. Random programs of functions, classes and methods that call each other, open doors and turn; which of them may not keep
their word is worked out here by other means than the compiler's (sets over the whole program, where the compiler reads its own code), and the two
must name the same functions, with the same code. Then every function that was admitted as `total` is called, and each must end: haro is given a number of
steps that none of them should need.

  python -I spike/v112/twin.py [--n 600] [--seed 1] [--vm X.exe] [--plant]       --plant: one answer of this file is changed, so the two must part
"""
import os
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)


def given(name, other):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other


N, SEED, PLANT = int(given('--n', 600)), int(given('--seed', 1)), '--plant' in sys.argv
VM = given('--vm', None) or os.environ.get('HARO_VM') or os.path.join(ROOT, 'vm', 'zig-out', 'bin', 'haro.exe')
WORK = os.path.join(ROOT, 'runtime', 'v112', 'twin')
NINE = ['filesystem', 'process', 'network', 'environment', 'dynamic_load', 'gpio', 'threads', 'clock', 'inference']
OPENS = {'print FExists("none")': 'filesystem', 'print Len(Date())': 'clock', 'print SysGet("NONE")': 'environment', 'print Len(ExeFolder())': 'environment', 'print "a"': None}
NAMES = ['Ma', 'Mb', 'Mc', 'Md']


class Held:
    """a function or a method: what it says, and what stands in it"""

    def __init__(self, r, title, owner=None):
        self.title, self.owner = title, owner
        kind = r.random()
        self.uses = set(r.sample(['filesystem', 'clock', 'environment'], r.randint(0, 3))) if kind < .55 else None
        self.total = r.random() < .5
        self.calls, self.doors, self.turns = [], set(), False
        self.lines = []


def program(r):
    classes = {'Ka': None, 'Kb': r.choice([None, 'Ka']), 'Kc': r.choice([None, 'Ka', 'Kb'])}
    functions = [Held(r, f'F{i}') for i in range(r.randint(3, 8))]
    methods = {}
    for k in classes:
        for name in r.sample(NAMES, r.randint(1, 3)):
            methods[k, name] = Held(r, f'{k}.{name}', k)
    there = sorted({n for _, n in methods})

    def up(k):
        while k:
            yield k
            k = classes[k]

    def answers(k, name):
        return next((methods[u, name] for u in up(k) if (u, name) in methods), None)

    for f in [*functions, *methods.values()]:
        for _ in range(r.randint(0, 3)):
            what = r.random()
            if what < .35:
                line = r.choice(list(OPENS))
                f.doors |= {OPENS[line]} - {None}
            elif what < .6:
                g = r.choice(functions)
                line = f'{g.title}(poX)'
                f.calls.append([g])
            elif what < .8:
                name = r.choice(there)
                line = f'poX.{name}(poX)'
                f.calls.append([m for (_, n), m in methods.items() if n == name])
            elif what < .9 and f.owner:
                own = [n for n in there if answers(f.owner, n)]
                name = r.choice(own)
                line = f'this.{name}(poX)'
                # the method of its class, or what a class below it puts in its place
                below = [m for (k, n), m in methods.items() if n == name and k != f.owner and f.owner in up(k)]
                f.calls.append([answers(f.owner, name), *below])
            elif what < .95:
                line, f.turns = 'while 1 > 2\n\t\tprint "b"\n\tend', True
            else:
                name = r.choice(list(classes))
                line = f'oMade = new {name}'
            if r.random() < .2 and not line.startswith('while'):
                line = f'for i = 1 to 2\n\t\t{line}\n\tend'
            f.lines.append(line)
    return classes, functions, methods


def text(classes, functions, methods, called):
    def one(f, word, name):
        says = (' uses [' + ', '.join(sorted(f.uses, key=lambda d: hash(d) % 7)) + ']' if f.uses is not None else '') + (' total' if f.total else '')
        return f'{word} {name}(poX){says}\n' + ''.join('\t' + line + '\n' for line in f.lines) + 'end\n'
    out = ''.join(f'try\n\t{f.title}(new Kc)\n\tprint "-- {f.title} ends"\ncatch e\n\tprint "-- {f.title}: " + e.Code()\nend\n' for f in called)
    out += ''.join(one(f, 'func', f.title) for f in functions)
    for k, parent in classes.items():
        out += f'class {k}' + (f' from {parent}' if parent else '') + '\n\tiSize = 1\n'
        out += ''.join('\t' + one(m, 'def', n).replace('\n', '\n\t').rstrip('\t') for (c, n), m in methods.items() if c == k) + 'end\n'
    return out


def expected(functions, methods):
    """{(title, code)} of what cannot keep its word"""
    all_ = [*functions, *methods.values()]
    opens = {f: set(f.doors) for f in all_}

    def of(f):
        return f.uses if f.uses is not None else opens[f]
    while True:
        new = {f: f.doors.union(*(set.intersection(*(of(g) for g in to)) for to in f.calls)) for f in all_}
        if new == opens:
            break
        opens = new
    bad = {(f.title, 'DOOR_NOT_DECLARED') for f in all_ if f.uses is not None and opens[f] - f.uses}
    # what may be entered from each function that says it ends, through others that say so
    ends = {f: {g for to in f.calls for g in to} for f in all_ if f.total}
    reach = {f: set(to) for f, to in ends.items()}
    for _ in ends:
        reach = {f: to.union(*(ends[g] for g in to if g in ends)) for f, to in reach.items()}
    bad |= {(f.title, 'MAY_NOT_END') for f in ends if f.turns or any(not g.total for g in ends[f]) or f in reach[f]}
    return bad


def ask(d, args):
    env = {**os.environ, 'HARO_NOIMAGE': '1'}
    r = subprocess.run([VM, *args], capture_output=True, cwd=d, env=env, timeout=60)
    return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')


def one(k):
    r = random.Random(SEED * 100003 + k)
    classes, functions, methods = program(r)
    want = expected(functions, methods)
    if PLANT and k == 0:
        want ^= {(functions[0].title, 'MAY_NOT_END')}
    d = os.path.join(WORK, str(k))
    os.makedirs(d, exist_ok=True)
    # what is called ends, and so does all it enters: a function that is refused is called by none of them
    called = [f for f in functions if f.total and (f.title, 'MAY_NOT_END') not in want]
    for name, some in (('all', functions[:1]), ('ends', called)):
        with open(os.path.join(d, name + '.haro'), 'w', encoding='utf-8', newline='\n') as h:
            h.write(text(classes, functions, methods, some))
    _, said = ask(d, ['check', 'all.haro'])
    got = {(t, c) for c, t in re.findall(r'(DOOR_NOT_DECLARED|MAY_NOT_END) -- `([\w.]+)`', said)}
    _, ran = ask(d, ['--steps', '3000000', 'ends.haro'])
    told = re.findall(r'^-- (F\d+)( ends|: ?.*)$', ran, re.M)
    # every function that was called answered, or ended by an error of its own
    return k, want, got, 'STEP_LIMIT' in ran or len(told) != len(called), sum(how == ' ends' for _, how in told), ran[-200:]


def main():
    os.makedirs(WORK, exist_ok=True)
    parted = refused = ended = 0
    with ThreadPoolExecutor(6) as pool:
        for k, want, got, steps, called, ran in pool.map(one, range(N)):
            refused += len(want)
            ended += called
            if want != got or steps:
                parted += 1
                if parted < 6:
                    print(f'program {k}: here alone {sorted(want - got)}, haro alone {sorted(got - want)}' + (f', and a function did not end: {ran}' if steps else ''))
    print(f'twin: {N} programs, {refused} refusals, {ended} functions called to their end; {parted} programs part')
    return 1 if parted else 0


if __name__ == '__main__':
    sys.exit(main())
