"""v0.116 asked a second time. Random functions, each with what it asks for, what it gives back and what its loop keeps, called with random values.
What a call then says is worked out here by running the same function in Python: which clause is the first that does not hold, when it is asked, and the
values its error shows. haro must print the same lines.

  python -I spike/v116/twin.py [--n 400] [--seed 1] [--vm X.exe] [--plant]       --plant: one answer of this file is changed, so the two must part
"""
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def given(name, other):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other


N, SEED, PLANT = int(given('--n', 400)), int(given('--seed', 1)), '--plant' in sys.argv
VM = given('--vm', None) or os.environ.get('HARO_VM') or os.path.join(ROOT, 'vm', 'zig-out', 'bin', 'haro.exe')
# a folder for each seed: two runs side by side write no program over the other's
WORK = os.path.join(ROOT, 'runtime', 'v116', 'twin', str(SEED))
CALLS = 12


class Broken(Exception):
    """a clause that does not hold: the whole message"""


# ---- a condition: how it is written, what it is worth, and what it reads
class Num:
    def __init__(self, text, value, names=()):
        self.text, self.value, self.names = text, value, names

    def read(self, sure, out):
        note(self.names, sure, out)


def note(names, sure, out):
    """each name once, in order; of a record that the clause may not have come to, the record itself, unless a part of it stands there already"""
    for n in names:
        if '.' in n and not sure:
            n = n.split('.')[0]
            if any(o.startswith(n + '.') for o in out):
                continue
        if n not in out:
            out.append(n)


def number(r, scope, deep=2):
    """an integer: a name, a literal, the length of a list or a text, a sum"""
    what = r.random()
    ints = [n for n in scope if n[0] == 'i' or n[:2] == 'pi' or n == 'result']
    if what < .5 and ints:
        n = r.choice(ints)
        return Num(n, lambda e: e[n], (n,))
    if what < .65:
        k = r.randint(0, 6)
        return Num(str(k), lambda e: k)
    if what < .7:
        return Num('prOne.iAge', lambda e: e['prOne.iAge'], ('prOne.iAge',))
    if what < .83:
        n = r.choice([n for n in scope if n in ('pvAll', 'ptName')])
        return Num(f'Len({n})', lambda e: len(e[n]), (n,))
    if not deep:
        return Num('1', lambda e: 1)
    a, b, op = number(r, scope, deep - 1), number(r, scope, deep - 1), r.choice('+-*')
    f = {'+': lambda x, y: x + y, '-': lambda x, y: x - y, '*': lambda x, y: x * y}[op]
    return Num(f'({a.text} {op} {b.text})', lambda e: f(a.value(e), b.value(e)), tuple(dict.fromkeys(a.names + b.names)))


class Ask(Num):
    """a condition of one word or sign"""


class Two:
    def __init__(self, op, a, b):
        self.op, self.a, self.b = op, a, b
        self.text = f'{a.bracketed(op)} {op} {b.bracketed(op, True)}'

    def value(self, e):
        left = self.a.value(e)
        return self.b.value(e) if left == (self.op == 'and') else left

    def read(self, sure, out):
        self.a.read(sure, out)
        self.b.read(False, out)

    def must(self):
        return self.a.must() + self.b.must() if self.op == 'and' else []


class Not:
    def __init__(self, a):
        self.a, self.text = a, 'not ' + a.bracketed('not')

    def value(self, e):
        return not self.a.value(e)

    def read(self, sure, out):
        self.a.read(sure, out)

    def must(self):
        return []


class Each:
    """`all` or `some`, over a list or a range; the item that an `all` stopped at is kept for the error"""

    def __init__(self, word, name, over, items, names, when):
        self.word, self.name, self.items, self.names, self.when = word, name, items, names, when
        self.text = f'{word} {name} in {over} where {when.text}'

    def value(self, e):
        e['!', self.name] = None
        for x in self.items(e):
            inner = {**e, self.name: x}
            yes = self.when.value(inner)
            for k in inner:
                if isinstance(k, tuple):
                    e[k] = inner[k]
            if yes != (self.word == 'all'):
                e['!', self.name] = x
                return yes
        return self.word == 'all'

    def read(self, sure, out):
        note(self.names, sure, out)
        inner = []
        self.when.read(False, inner)
        for n in inner:
            # a part of a record that the inner condition names stands for the record, which may be shown by a part already
            if n != self.name and n not in out and not any(o.startswith(n + '.') for o in out):
                out.append(n)

    def must(self):
        return [self.name] + self.when.must() if self.word == 'all' else []


for k in (Num, Ask):
    k.must = lambda self: []


def bracketed(self, op, right=False):
    """`and` holds tighter than `or`; `not` and a quantifier take all that follows, so they stand alone or in parentheses"""
    loose = isinstance(self, (Each, Not)) or isinstance(self, Two) and (self.op != op or right)
    return f'({self.text})' if loose else self.text


for k in (Ask, Two, Not, Each):
    k.bracketed = bracketed


def condition(r, scope, used, deep=2):
    what = r.random()
    if what < .42 or not deep:
        kind = r.random()
        if kind < .7:
            a, b, op = number(r, scope), number(r, scope, 1), r.choice(['=', '!=', '<', '<=', '>', '>=', '>=', '<='])
            f = {'=': lambda x, y: x == y, '!=': lambda x, y: x != y, '<': lambda x, y: x < y, '<=': lambda x, y: x <= y, '>': lambda x, y: x > y, '>=': lambda x, y: x >= y}[op]
            return Ask(f'{a.text} {op} {b.text}', lambda e: f(a.value(e), b.value(e)), tuple(dict.fromkeys(a.names + b.names)))
        if kind < .8:
            n = r.choice(['pvAll', 'ptName'])
            full = r.random() < .5
            return Ask(f'{n} {"nonempty" if full else "empty"}', lambda e: (len(e[n]) > 0) == full, (n,))
        if kind < .9:
            a = number(r, scope, 1)
            return Ask(f'pvAll contains {a.text}', lambda e: a.value(e) in e['pvAll'], tuple(dict.fromkeys(('pvAll', *a.names))))
        t = r.choice(['a', 'da', '@'])
        return Ask(f'ptName contains "{t}"', lambda e: t in e['ptName'], ('ptName',))
    if what < .62:
        return Two(r.choice(['and', 'or']), condition(r, scope, used, deep - 1), condition(r, scope, used, deep - 1))
    if what < .7:
        return Not(condition(r, scope, used, deep - 1))
    word = r.choice(['all', 'all', 'some'])
    name = 'i' + 'KLMNOPQR'[len(used)]
    used.append(name)
    if r.random() < .6:
        over, items, names = 'pvAll', lambda e: list(e['pvAll']), ('pvAll',)
        when = condition(r, [*scope, name], used, deep - 1)
    else:
        a, b = number(r, scope, 1), number(r, scope, 1)
        over, items, names = f'{a.text} to {b.text}', lambda e: range(a.value(e), min(b.value(e), a.value(e) + 400) + 1), tuple(dict.fromkeys(a.names + b.names))
        when = condition(r, [*scope, name], used, deep - 1)
    return Each(word, name, over, items, names, when)


def shown(v):
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, tuple):
        return 'a record'
    return f'a vector of {len(v)}' if isinstance(v, list) else str(v)


class Clause:
    def __init__(self, r, word, scope):
        names = []
        while not names:
            # a clause that reads nothing is refused
            self.word, self.c, self.line = word, condition(r, scope, []), 0
            self.c.read(True, names)

    def ask(self, name, e):
        e = dict(e)
        if self.c.value(e):
            return
        names = []
        self.c.read(True, names)
        said = [(n, e[n]) for n in names][:6]
        # an item whose `all` never stopped holds nothing
        said += [(n, e['!', n]) for n in self.c.must() if e.get(('!', n)) is not None][:6 - len(said)]
        code, of = {'requires': ('REQUIRES', f'`{name}` requires'), 'ensures': ('ENSURES', f'`{name}` ensures'), 'invariant': ('INVARIANT', f'a loop of `{name}` keeps')}[self.word]
        tail = ', and ' + ', '.join(f'{n} is {shown(v)}' for n, v in said) if said else ''
        raise Broken(f'Error (CONTRACT_{code}) : {of} `{self.c.text}` (line {self.line} of main.haro){tail}')


PARAMS = ['piA', 'piB', 'pvAll', 'ptName', 'prOne']


class Function:
    """`func F(piA, piB, pvAll, ptName, prOne)`: clauses, then a loop that sums, then an answer"""

    def __init__(self, r, name):
        self.name = name
        self.asks = [Clause(r, 'requires', PARAMS) for _ in range(r.randint(0, 2))]
        self.gives = [Clause(r, 'ensures', [*PARAMS, 'result']) for _ in range(r.randint(0, 2))]
        self.loop = r.choice(['while', 'for', 'in', 'do'])
        self.by, self.leaves, self.early = r.randint(1, 3), r.choice([None, None, 2, 4]), r.random() < .3
        scope = [*PARAMS, 'iSum', 'iTurn'] + (['iOne'] if self.loop in ('for', 'in') else [])
        self.keeps = [Clause(r, 'invariant', scope) for _ in range(r.randint(0, 2))]

    def lines(self):
        out = [f'func {self.name}({", ".join(PARAMS)})']
        heads = self.asks + self.gives
        for c in heads:
            out.append((c, f'\t{c.word} {c.c.text}'))
        out += ['\tiSum = piA', '\tiTurn = 0']
        out.append({'while': '\twhile iTurn < piB', 'for': f'\tfor iOne = 1 to piB step {self.by}', 'in': '\tfor iOne in pvAll', 'do': '\tdo'}[self.loop])
        for c in self.keeps:
            out.append((c, f'\t\tinvariant {c.c.text}'))
        out += ['\t\tiTurn = iTurn + 1', '\t\tiSum = iSum + ' + ('iOne' if self.loop in ('for', 'in') else str(self.by))]
        if self.leaves:
            out += [f'\t\tif iTurn = {self.leaves}', '\t\t\treturn iSum' if self.early else '\t\t\texit', '\t\tend']
        out.append('\tagain iTurn < piB' if self.loop == 'do' else '\tend')
        return [*out, '\treturn iSum', 'end']

    def run(self, args):
        e = dict(zip(PARAMS, args))
        e['prOne.iAge'] = e['prOne'][1]
        for c in self.asks:
            c.ask(self.name, e)
        answer = self.turns(e)
        for c in self.gives:
            c.ask(self.name, {**e, 'result': answer})
        return answer

    def keep(self, e, past=False):
        for c in self.keeps:
            # after the last turn the count and the item are gone: a clause that reads them is not asked
            words = c.c.text.replace('(', ' ').replace(')', ' ').split()
            if not (past and 'iOne' in words):
                c.ask(self.name, e)

    def turns(self, e):
        e['iSum'], e['iTurn'] = e['piA'], 0
        items = {'for': range(1, e['piB'] + 1, self.by), 'in': e['pvAll']}.get(self.loop)
        over = iter(items) if items is not None else None
        while True:
            if self.loop == 'while':
                self.keep(e)
                if not e['iTurn'] < e['piB']:
                    return e['iSum']
            elif over is not None:
                x = next(over, None)
                if x is None:
                    self.keep(e, True)
                    return e['iSum']
                e['iOne'] = x
                self.keep(e)
            else:
                self.keep(e)
            e['iTurn'] += 1
            e['iSum'] += e['iOne'] if over is not None else self.by
            if self.leaves == e['iTurn']:
                return e['iSum']
            if self.loop == 'do' and not e['iTurn'] < e['piB']:
                self.keep(e, True)
                return e['iSum']


def written(v):
    if isinstance(v, tuple):
        return f'User("{v[0]}", {v[1]})'
    return f'"{v}"' if isinstance(v, str) else str(v)


def one(seed):
    """a program and what it must print, with how many of its calls broke a clause of each kind"""
    r = random.Random(f'{SEED}/{seed}')
    f = Function(r, 'F')
    lines, want, told = ['record User', '\ttName', '\tiAge', 'end'], [], []
    calls = []
    for _ in range(CALLS):
        calls.append([r.randint(-2, 6), r.randint(0, 6), [r.randint(-1, 5) for _ in range(r.randint(0, 4))], r.choice(['', 'ada', 'bob', 'a@b']), ('ada', r.randint(0, 6))])
    for a in calls:
        lines += ['try', f'\tprint F({", ".join(written(x) for x in a)})', 'catch e', '\tprint e.Message()', 'end']
    for l in f.lines():
        if isinstance(l, tuple):
            l[0].line = len(lines) + 1
            l = l[1]
        lines.append(l)
    for a in calls:
        try:
            want.append(str(f.run(a)))
        except Broken as b:
            want.append(str(b))
            told.append(want[-1][16:19])
    return '\n'.join(lines) + '\n', want, told


def ask(seed):
    text, want, told = one(seed)
    if PLANT and seed == N // 2:
        want[0] += '0'
    path = os.path.join(WORK, f'{seed}')
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, 'main.haro'), 'w', encoding='utf-8', newline='\n') as out:
        out.write(text)
    env = {**os.environ, 'HARO_NOCACHE': '1'}
    r = subprocess.run([VM, 'main.haro'], cwd=path, capture_output=True, env=env, timeout=60, stdin=subprocess.DEVNULL)
    said = r.stdout.decode('utf-8', 'replace').replace('\r', '').rstrip('\n').split('\n')
    return seed, r.returncode, said, want, told


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    os.makedirs(WORK, exist_ok=True)
    bad, count, calls = 0, {}, 0
    with ThreadPoolExecutor(6) as pool:
        for seed, code, said, want, told in pool.map(ask, range(N)):
            calls += len(want)
            for t in told:
                count[t] = count.get(t, 0) + 1
            if code or said != want:
                bad += 1
                if bad <= 5:
                    part = next((i for i, (a, b) in enumerate(zip(said, want)) if a != b), min(len(said), len(want)))
                    print(f'PARTED {seed} (ended with {code}), line {part + 1}\n  haro:   {said[part] if part < len(said) else "nothing"}\n  python: {want[part] if part < len(want) else "nothing"}')
    held = calls - sum(count.values())
    print(f'{N} functions, {calls} calls: {held} answered, {count.get("REQ", 0)} stopped by a `requires`, {count.get("ENS", 0)} by an `ensures`, {count.get("INV", 0)} by an `invariant`; {bad} parted')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
