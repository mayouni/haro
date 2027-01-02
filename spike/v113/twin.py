"""v0.113 asked a second time. Random programs of three files (the first in the proof profile; a library in it or not; a .ring file), whose functions,
methods, first values and statements call each other and open doors. What the profile refuses is worked out here by other means than the compiler's
(sets over the whole program, where the compiler reads its own code), and the two must name the same functions and files, with the same code. Then each
program is run: what is refused at the top runs nothing, and a door that a run opens is one that its first file needs.

  python -I spike/v113/twin.py [--n 600] [--seed 1] [--vm X.exe] [--plant]       --plant: one answer of this file is changed, so the two must part
"""
import os
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def given(name, other):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other


N, SEED, PLANT = int(given('--n', 600)), int(given('--seed', 1)), '--plant' in sys.argv
VM = os.path.abspath(given('--vm', None) or os.environ.get('HARO_VM') or os.path.join(ROOT, 'vm', 'zig-out', 'bin', 'haro.exe'))
WORK = os.path.join(ROOT, 'runtime', 'v113', 'twin')
SOME = ['clock', 'environment', 'filesystem']
# each says at the run which door it opened; a file of the profile writes no path, so the third is for the others
OPENS = {'print "@clock " + String(Len(Date()))': 'clock', 'print "@environment " + String(Len(ExeFolder()))': 'environment'}
DISK = 'print "@filesystem " + String(FExists("none"))'
NAMES = ['Ma', 'Mb', 'Mc', 'Md']
MAIN, LIB, OLD = 'main.haro', 'lib.haro', 'old.ring'


class Held:
    """a function or a method: the file it stands in, what it says, and what stands in it"""

    def __init__(self, r, title, file, owner=None):
        self.title, self.file, self.owner = title, file, owner
        self.uses = set(r.sample(SOME, r.randint(0, 2))) if r.random() < .5 and file != OLD else None
        self.calls, self.doors, self.open, self.lines = [], set(), False, []


class Program:
    def __init__(self, r):
        self.needs = {MAIN: r.choice([None, *(set(r.sample(SOME, k)) for k in (1, 1, 2, 2, 3))])}
        if r.random() < .5:
            self.needs[LIB] = r.choice([None, set(r.sample(SOME, 1)), set(r.sample(SOME, 2))])
        self.loose = r.random() < .5
        self.old = self.loose and r.random() < .7
        files = [MAIN, MAIN, LIB, LIB, *([OLD] if self.old else [])]
        self.classes = {'Ka': None, 'Kb': r.choice([None, 'Ka']), 'Kc': r.choice([None, 'Ka', 'Kb'])}
        self.stands = {k: r.choice([MAIN, LIB]) for k in self.classes}
        self.first = {k: r.random() < .12 for k in self.classes}
        self.functions = [Held(r, f'F{i}', r.choice(files)) for i in range(r.randint(3, 7))]
        self.methods = {(k, n): Held(r, f'{k}.{n}', self.stands[k], k) for k in self.classes for n in r.sample(NAMES, r.randint(1, 3))}
        self.all = [*self.functions, *self.methods.values()]
        there = sorted({n for _, n in self.methods})
        for f in self.all:
            for _ in range(r.randint(0, 3)):
                self.line(r, f, there)
        # the statements: each calls a function, in a file of its own
        self.tops = [(MAIN, r.choice(self.functions)) for _ in range(r.randint(1, 2))]
        self.tops += [(LIB, r.choice(self.functions))] if r.random() < .3 else []

    def up(self, k):
        while k:
            yield k
            k = self.classes[k]

    def answers(self, k, name):
        return next((self.methods[u, name] for u in self.up(k) if (u, name) in self.methods), None)

    def line(self, r, f, there):
        what = r.random()
        if f.file == OLD:
            f.lines.append(r.choice(['x = 1', 'see "@clock " + len(date()) + nl']))
            f.doors |= {'clock'} if 'date' in f.lines[-1] else set()
            return
        if what < .2:
            line = r.choice(['print "a"', *OPENS, *([DISK] if f.file not in self.needs else [])])
            f.doors |= {OPENS.get(line, 'filesystem' if line == DISK else None)} - {None}
        elif what < .25 and self.loose:
            line, f.open = 'Eval("xE = 1")', True
        elif what < .5:
            g = r.choice(self.functions)
            line = f'{g.title}(poX)'
            f.calls.append([g])
        elif what < .65:
            name = r.choice(there)
            line = f'poX.{name}(poX)'
            f.calls.append([m for (_, n), m in self.methods.items() if n == name])
        elif what < .8 and f.owner:
            name = r.choice([n for n in there if self.answers(f.owner, n)])
            line = f'this.{name}(poX)'
            # the method of its class, or what a class below it puts in its place
            below = [m for (k, n), m in self.methods.items() if n == name and k != f.owner and f.owner in self.up(k)]
            f.calls.append([self.answers(f.owner, name), *below])
        else:
            k = r.choice(list(self.classes))
            line = f'oMade = new {k}'
            if any(self.first[u] for u in self.up(k)):
                f.doors.add('clock')
            name = r.choice(there)
            how = r.random()
            if how < .2:
                # the second turn asks another object, and so may the line after them
                line += r.choice([f'\n\tfor j = 1 to 2\n\t\toMade.{name}(poX)\n\t\toMade = poX\n\tend', f'\n\tif poX != ""\n\t\toMade = poX\n\tend\n\toMade.{name}(poX)',
                                  f'\n\toMade = poX\n\toMade.{name}(poX)', f'\n\ttry\n\t\toMade = poX\n\t\tRaise("x")\n\tcatch e\n\t\toMade.{name}(poX)\n\tend'])
                f.calls.append([m for (_, n), m in self.methods.items() if n == name])
            elif self.answers(k, name) and how < .8:
                line += f'\n\toMade.{name}(poX)'
                f.calls.append([self.answers(k, name)])
        if r.random() < .15:
            line = 'for i = 1 to 2\n\t\t' + line.replace('\n', '\n\t') + '\n\tend'
        f.lines.append(line)

    def text(self, file):
        def one(f, word, name):
            says = ' uses [' + ', '.join(sorted(f.uses)) + ']' if f.uses is not None else ''
            return f'{word} {name}(poX){says}\n' + ''.join('\t' + line + '\n' for line in f.lines) + 'end\n'
        if file == OLD:
            return ''.join(f'func {f.title} poX\n' + ''.join('\t' + line + '\n' for line in f.lines) for f in self.functions if f.file == OLD)
        out = ''
        if file in self.needs:
            needs = self.needs[file]
            out = 'profile proof' + (f' needs [{", ".join(sorted(needs))}]' if needs is not None else '') + '\n'
        if file == MAIN:
            out += f'load "{LIB}"\n' + (f'load "{OLD}"\n' if self.old else '')
        out += ''.join(f'try\n\t{f.title}(new Kc)\n\tprint "-- {f.title} ends"\ncatch e\n\tprint "-- {f.title}: " + e.Code()\nend\n' for at, f in self.tops if at == file)
        out += ''.join(one(f, 'func', f.title) for f in self.functions if f.file == file)
        for k in (k for k in self.classes if self.stands[k] == file):
            out += f'class {k}' + (f' from {self.classes[k]}' if self.classes[k] else '') + '\n\tiSize = 1\n' + ('\ttMade = Date()\n' if self.first[k] else '')
            out += ''.join('\t' + one(m, 'def', n).replace('\n', '\n\t').rstrip('\t') for (c, n), m in self.methods.items() if c == k) + 'end\n'
        return out

    def mended(self, r):
        """what a refusal says is missing is written, most of the time: of random programs alone, hardly one runs"""
        for _ in range(12):
            bad = self.expected()
            for f in self.all:
                if (f.title, 'DOOR_NOT_DECLARED') in bad:
                    f.uses = (f.uses or set()) | {r.choice(SOME)}
                if (f.title, 'DOOR_NOT_NEEDED') in bad:
                    self.needs[f.file] = (self.needs[f.file] or set()) | f.uses
            for file in self.needs:
                if (file, 'DOOR_NOT_NEEDED') in bad:
                    self.needs[file] = (self.needs[file] or set()) | {r.choice(SOME)}
        return self

    def expected(self):
        """{(title or file, code)} of what is refused"""
        held = {f: f.uses or set() for f in self.all if f.file in self.needs}
        past = {f for f in held if held[f] - (self.needs[f.file] or set())}

        def settled(meet, of):
            opens = {f: set(f.doors) for f in self.all}
            while True:
                new = {f: f.doors.union(*(meet(*(of(g, opens) for g in to)) for to in f.calls)) for f in self.all}
                if new == opens:
                    return opens
                opens = new
        # what an ordinary promise asks: what is opened for certain
        sure = settled(set.intersection, lambda g, opens: held[g] if g in held else g.uses if g.uses is not None else opens[g])
        bad = {(f.title, 'DOOR_NOT_DECLARED') for f in self.all if f not in held and f.uses is not None and sure[f] - f.uses}
        # what the profile asks: what may be
        gives = lambda g, opens: set() if g in past else held[g] if g in held else g.uses if g.uses is not None else opens[g]
        may = settled(set.union, gives)
        loose = {f for f in self.all if f.open or any(g.file == OLD for to in f.calls for g in to)}
        while True:
            new = loose | {f for f in self.all if any(g in loose and g not in held for to in f.calls for g in to)}
            if new == loose:
                break
            loose = new
        bad |= {(f.title, 'DOOR_NOT_NEEDED') for f in past}
        bad |= {(f.title, 'DOOR_NOT_DECLARED') for f in held if may[f] - held[f]}
        bad |= {(f.title, 'NOT_CLOSED') for f in held if f in loose}
        made = {'clock'} if any(self.first[u] for u in self.up('Kc')) else set()
        for at, g in self.tops:
            # a statement is asked what its own file needs, then what the first file does
            for file in dict.fromkeys([at, MAIN]):
                if file in self.needs:
                    more = (made | gives(g, may)) - (self.needs[file] or set())
                    if made - (self.needs[file] or set()):
                        bad.add((file, 'DOOR_NOT_NEEDED'))
                        # the call beside the object is asked alone
                        more = gives(g, may) - (self.needs[file] or set())
                    code = 'DOOR_NOT_NEEDED' if more else 'NOT_CLOSED' if g.file == OLD or g in loose and g not in held else None
                    if code:
                        bad.add((file, code))
                        break
        return bad


def ask(d, args):
    env = {**os.environ, 'HARO_NOIMAGE': '1'}
    r = subprocess.run([VM, *args], capture_output=True, cwd=d, env=env, timeout=60)
    return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')


def one(k):
    r = random.Random(SEED * 100003 + k)
    p = Program(r)
    if r.random() < .6:
        p.mended(r)
    want = p.expected()
    if PLANT and k == 0:
        want ^= {(p.functions[0].title, 'NOT_CLOSED')}
    d = os.path.join(WORK, str(k))
    os.makedirs(d, exist_ok=True)
    for name in (MAIN, LIB, OLD):
        with open(os.path.join(d, name), 'w', encoding='utf-8', newline='\n') as h:
            h.write(p.text(name))
    _, said = ask(d, ['check', MAIN])
    got = {(t.strip('`'), c) for c, t in re.findall(r'(DOOR_NOT_NEEDED|DOOR_NOT_DECLARED|NOT_CLOSED) -- (`[\w.]+`|\w+\.haro)', said)}
    other = re.findall(r'^ +\d+:\d+ +error .*\n +(?=\S)(?!DOOR_NOT|NOT_CLOSED)(.*)', said, re.M)
    _, ran = ask(d, ['--steps', '60000', MAIN])
    opened = set(re.findall(r'^@(\w+)', ran, re.M))
    top = any(t.endswith('.haro') for t, _ in want)
    wrong = []
    if other:
        wrong.append('another refusal: ' + other[0][:160])
    if opened - (p.needs[MAIN] or set()):
        wrong.append(f'the run opened {sorted(opened)}')
    if top and re.search('^(@|a$|-- )', ran, re.M):
        wrong.append('a statement ran in a program refused at its top')
    if not top and '-- F' not in ran and 'STEP_LIMIT' not in ran:
        wrong.append('nothing ran: ' + ran[-200:])
    return k, want, got, wrong, len(opened), not want


def main():
    os.makedirs(WORK, exist_ok=True)
    parted = refused = doors = whole = 0
    with ThreadPoolExecutor(6) as pool:
        for k, want, got, wrong, opened, clean in pool.map(one, range(N)):
            refused += len(want)
            doors += opened
            whole += clean
            if want != got or wrong:
                parted += 1
                if parted < 6:
                    print(f'program {k}: here alone {sorted(want - got)}, haro alone {sorted(got - want)}; {"; ".join(wrong)}')
    print(f'twin: {N} programs, {whole} of them with nothing refused, {refused} refusals, {doors} doors opened by the runs; {parted} programs part')
    return 1 if parted else 0


if __name__ == '__main__':
    sys.exit(main())
