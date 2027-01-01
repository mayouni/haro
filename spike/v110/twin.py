"""Small problems made at random, solved twice: by haro, and here by trying every choice there is, with nothing of Haro or of Softanza's engine in it. The two
give the same solutions, all of them, and the same number of facts that follow from each (HARO-DECISIONS-01, D156). A problem is named by its number, and is
the same each time.

  python spike/v110/twin.py [--count 60] [--first 1] [--vm X.exe] [--show N]
"""
import importlib.util
import os
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from itertools import combinations, product

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('court_of_v108', os.path.join(os.path.dirname(HERE), 'v108', 'court.py'))
c8 = importlib.util.module_from_spec(spec)
kept, sys.argv = sys.argv, sys.argv[:1] + (['--vm', sys.argv[sys.argv.index('--vm') + 1]] if '--vm' in sys.argv else [])
spec.loader.exec_module(c8)
sys.argv = kept
WORK = os.path.join(os.environ.get('HARO_V110_WORK') or os.path.join(c8.ROOT, 'runtime', 'v110', 'court'), 'twin')

HEAD = '''DEFINE LANGUAGE things AS (VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".things") RATIONALE "x"
DEFINE DECLARATION item AS (VERB "ITEM", SEATS [size: number, tag: text?]) RATIONALE "x"
'''
ARITY = {'s': 2, 'p': 2, 'c': 2, 'q': 2, 'd': 1}
SIZES = ['-3', '2', '9', '9.5', '10', '10.25', '100']
TAGS = ['12', '9', 'Z', 'a', "l'eau", '~']
NAMES = ['one', 'two', 'three', 'four']


# ---- a value is ('n', Decimal) or ('t', text): numbers come before texts, as the engine puts them
def order(v):
    return (0, v[1]) if v[0] == 'n' else (1, v[1].encode('utf-8'))


def written(v):
    if v[0] == 'n':
        return format(v[1], 'f')
    return v[1] if v[1].isalpha() and v[1].islower() and v[1].isascii() else "'" + v[1] + "'"


def text(p):
    """a premise as a rule writes it"""
    show = lambda a: a if isinstance(a, str) else written(a)
    if p[0] == 'compare':
        return f'{show(p[2])} {p[1]} {show(p[3])}'
    name = p[2]
    if name.startswith('item'):
        seats = ['name'] + name.split('.')[1:]
        return ('not ' if p[1] else '') + 'item(' + ', '.join(f'{s}: {show(a)}' for s, a in zip(seats, p[3])) + ')'
    return ('not ' if p[1] else '') + name + '(' + ', '.join(show(a) for a in p[3]) + ')'


def matches(args, row, env):
    env = dict(env)
    for a, v in zip(args, row):
        if a == '_':
            continue
        if isinstance(a, str):
            if env.setdefault(a, v) != v:
                return None
        elif a != v:
            return None
    return env


def ways(premises, facts, env=None):
    """every way the premises hold together"""
    envs = [dict(env or {})]
    for p in premises:
        if p[0] == 'fact' and not p[1]:
            envs = [e for old in envs for row in facts.get(p[2], ()) if (e := matches(p[3], row, old)) is not None]
    out = []
    for e in envs:
        good = True
        for p in premises:
            if p[0] == 'compare':
                x, y = (e[a] if isinstance(a, str) else a for a in p[2:4])
                good &= {'=': x == y, '!=': x != y, '<': order(x) < order(y), '>': order(x) > order(y), '<=': order(x) <= order(y), '>=': order(x) >= order(y)}[p[1]]
            elif p[1]:
                good &= not any(matches(p[3], row, e) is not None for row in facts.get(p[2], ()))
        if good:
            out.append(e)
    return out


def row_of(args, env):
    return tuple(env[a] if isinstance(a, str) else a for a in args)


def follow(rules, facts):
    """the facts that the rules of one relation add, to a fixed point"""
    while True:
        new = {row_of(r[1][3], e) for r in rules for e in ways(r[0], facts)} - facts.setdefault(rules[0][1][2], set()) if rules else set()
        if not new:
            return
        facts[rules[0][1][2]] |= new


def choices(dec, facts):
    """every set of facts that a decision may give"""
    each, source, take, then = dec
    groups = {}
    for e in ways(each, facts) if each else [{}]:
        groups.setdefault(tuple(sorted(e.items())), set()).update(row_of(then[3], f) for f in ways(source, facts, e))
    groups = list(groups.values())
    if sum(len(g) for g in groups) > 200 or any(len(g) > 9 for g in groups):
        raise OverflowError
    picks = [list(combinations(sorted(g, key=repr), take)) for g in groups]
    size = 1
    for p in picks:
        size *= len(p)
    if size > 3000:
        raise OverflowError
    seen = set()
    for pick in product(*picks):
        rows = frozenset(r for part in pick for r in part)
        if rows not in seen and all(len(g & rows) == take for g in groups):
            seen.add(rows)
            yield rows


def problem(n):
    """a problem with several solutions most of the time; the others, and those with none, one time in eight of those met"""
    R = random.Random(n)
    while True:
        try:
            got = attempt(R)
        except OverflowError:                                     # too large to try every choice, or nothing to decide
            continue
        if len(got[2]) > 1 or R.random() < .12:
            return got


def attempt(R):
    items = {m: (('n', Decimal(R.choice(SIZES))), ('t', R.choice(TAGS)) if R.random() < .7 else None) for m in NAMES[:R.randint(2, 4)]}
    vals = [v for s, t in items.values() for v in (s, t) if v and "'" not in str(v[1])]          # a rule writes no text that holds a '

    def premise(known, pool, positive=True):
        name = R.choice(pool)
        k = {'item': 1, 'item.size': 2, 'item.tag': 2, 'item.size.tag': 3}.get(name) or ARITY[name]
        args = []
        for i in range(k):
            x = R.random()
            unknown = sorted(known) if not positive else sorted(known) + [u for u in 'ABC' if u not in known][:1]
            if x < .78 and unknown:
                args.append(R.choice(unknown))
            elif x < .9:
                args.append('_')
            else:
                args.append(('t', R.choice(list(items))) if i == 0 else R.choice(vals))
            if positive and args[-1] in ('A', 'B', 'C'):
                known.add(args[-1])
        return ('fact', not positive, name, tuple(args))

    def body(pool, known=None, most=3, must=None):
        known = set() if known is None else known
        out = [premise(known, [must] if must else pool)] + [premise(known, pool) for _ in range(R.randint(0, most - 1))]
        if R.random() < .35:
            out.insert(R.randint(0, len(out)), premise(known, pool, False))
        if known and R.random() < .5:
            a = R.choice(sorted(known))
            b = R.choice(sorted(known - {a}) or vals) if R.random() < .6 else R.choice(vals + [('n', Decimal('9.75'))])
            out.insert(R.randint(0, len(out)), ('compare', R.choice(['=', '!=', '!=', '<', '>', '<=', '>=']), a, b))
        return out, known

    def head(name, known):
        return ('fact', False, name, tuple(R.choice(sorted(known)) if known and R.random() < .9 else R.choice(vals) for _ in range(ARITY[name])))

    def decision(name, pool, must=None):
        for _ in range(200):
            known = set()
            each = body(pool, known, 1, must)[0] if must or R.random() < .8 else []
            before = set(known)
            source = body(pool, known, 2)[0]
            new = sorted(known - before)
            if not new:
                continue
            args = [R.choice(new), R.choice(sorted(before) or new)]
            R.shuffle(args)
            return each, source, R.choice([1, 1, 1, 1, 2]), ('fact', False, name, tuple(args))
        raise OverflowError

    base = ['item', 'item.size', 'item.tag', 'item.size.tag']
    b, k = body(base, most=2)
    settled = [(b, head('s', k))]
    first = decision('p', base + ['s'])
    concluded = []
    for _ in range(R.randint(1, 2)):
        b, k = body(base + ['s', 'p', 'p', 'c'], must='p')
        b = [x for x in b if not (x[0] == 'fact' and x[1] and x[2] == 'c')]
        concluded.append((b, head('c', k)))
    second = decision('q', base + ['s', 'p', 'c'], R.choice(['p', 'c', 'item'])) if R.random() < .5 else None
    later = ['p', 'c'] + (['q', 'q'] if second else [])
    b, k = body(base + later, must=R.choice(later))
    last = [(b, head('d', k))]
    never = [body(base + ['s', 'd'] + later, must=R.choice(later + ['d']))[0] for _ in range(R.choice([1, 1, 2]))]

    facts = {'item': {(('t', m),) for m in items}, 'item.size': {(('t', m), s) for m, (s, t) in items.items()},
             'item.tag': {(('t', m), t) for m, (s, t) in items.items() if t}, 'item.size.tag': {(('t', m), s, t) for m, (s, t) in items.items() if t}}
    follow(settled, facts)
    found = []
    for p in choices(first, facts):
        one = {**facts, 'p': set(p), 'c': set()}
        follow(concluded, one)
        for q in choices(second, one) if second else [frozenset()]:
            two = {**one, 'q': set(q), 'd': set()}
            follow(last, two)
            if not any(ways(x, two) for x in never):
                lines = sorted(f'{r}({", ".join(written(v) for v in row)})' for r in 'pq' for row in two[r])
                found.append(' '.join(lines) + f' | {len(two["d"])} {len(two["c"])}')
    if len(found) > 900:
        raise OverflowError

    out = HEAD + ''.join(f'DEFINE RELATION {r} AS (OF [{", ".join("xy"[:ARITY[r]])}]) RATIONALE "x"\n' for r in ARITY if r != 'q' or second)
    for name, dec in (('first', first), ('second', second)):
        if dec:
            each = f'FOR "{" and ".join(map(text, dec[0]))}", ' if dec[0] else ''
            out += f'DEFINE DECISION {name} AS ({each}TAKE {dec[2]}, FROM "{" and ".join(map(text, dec[1]))}", THEN "{text(dec[3])}") RATIONALE "x"\n'
    for i, (b, h) in enumerate(settled + concluded + last):
        out += f'DEFINE RULE r{i} AS (WHEN "{" and ".join(map(text, b))}", THEN "{text(h)}") RATIONALE "x"\n'
    for i, b in enumerate(never):
        out += f'DEFINE RULE n{i} AS (NEVER "{" and ".join(map(text, b))}") RATIONALE "x"\n'
    sentence = ''.join(f'DEFINE ITEM {m} AS (SIZE {format(s[1], "f")}{", TAG " + chr(34) + t[1] + chr(34) if t else ""}) RATIONALE "x"\n' for m, (s, t) in items.items())
    return out, sentence, sorted(found)


MAIN = '''load "things.haro"
sAll = things.Judge(Read("all.things"))
for oOne in sAll.Solutions(1000)
	print "= " + SubStr(oOne.Text(), Char(10), Char(9)) + Char(9) + "| " + String(Len(oOne.Ask("d(X)"))) + " " + String(Len(oOne.Ask("c(X, Y)")))
end
print "done"
'''


def one(n):
    language, sentence, found = problem(n)
    d = os.path.join(WORK, str(n))
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    c8.write(d, {'things.haro': language, 'all.things': sentence, 'cases.txt': 'x\n', 'main.haro': MAIN})
    said = c8.start(EXE, ['main.haro'], d)[1]
    got = []
    for line in said.splitlines():
        if line.startswith('= '):
            facts, _, more = line[2:].rpartition('| ')
            got.append(' '.join(sorted(f for f in facts.split('\t') if f.strip())) + ' | ' + more)
    good = sorted(got) == found and said.rstrip().endswith('done')
    if good:
        shutil.rmtree(d, ignore_errors=True)
    return n, good, len(found), '' if good else f'here {found[:3]} ({len(found)}), haro {sorted(got)[:3]} ({len(got)}): {said[-300:]!r}'


def main():
    global EXE
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    asked = lambda name, other: int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else other
    first, count = asked('--first', 1), asked('--count', 60)
    if '--show' in sys.argv:
        language, sentence, found = problem(asked('--show', 1))
        print(language + '\n' + sentence + '\n' + '\n'.join(found))
        return 0
    EXE = c8.VM or c8.paths.need_bins()[0]
    compared = failed = none = several = 0
    with ThreadPoolExecutor(4) as pool:
        for n, good, size, why in pool.map(one, range(first, first + count)):
            compared += 1
            none += size == 0
            several += size > 1
            if not good:
                failed += 1
                if failed <= 8:
                    print(f'  {n} FAIL  {why[:900]}')
    print(f'twin: {compared - failed} of {compared} problems have the same solutions in haro and here ({none} with none, {several} with several)')
    return 1 if failed or not compared else 0


if __name__ == '__main__':
    sys.exit(main())
