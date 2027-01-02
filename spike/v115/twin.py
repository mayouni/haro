"""A second judge of v0.115: numbers written at random, in other digits and with signs, given to a court that Haro forges, and the verdict worked out here with
Python's exact fractions. A rule is one comparison, or two joined; the seats are numbers, RANGEs and texts; some rules compare two seats, some ask `unique`.

  python spike/v115/twin.py [--count 30] [--first 1] [--vm X.exe]      --count languages, 60 sentences each
"""
import os
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))


def option(name, other):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other


COUNT, FIRST, VM = int(option('--count', 30)), int(option('--first', 1)), option('--vm', None)
import paths
VM = os.path.abspath(VM) if VM else paths.need_bins()[0]
WORK = os.path.join(os.environ.get('HARO_V115_WORK') or os.path.join(os.path.dirname(os.path.dirname(HERE)), 'runtime', 'v115', 'court'), 'twin')
MADE = 60


def written(r, whole=False):
    """a small number, in one of its writings"""
    sign = r.choice(['', '', '', '-'])
    body = str(r.choice([0, 1, 5, 7, 10, 50, 70]))
    if not whole and r.random() < 0.3:
        body += '.' + r.choice(['5', '05', '25'])
    if '.' not in body and not whole and r.random() < 0.25:
        body += '.0'
    if '.' in body and r.random() < 0.4:
        body += '0' * r.choice([1, 2])
    if r.random() < 0.3:
        body = '0' * r.choice([1, 2]) + body
    return sign + body


def worth(t):
    return Fraction(t) if re.fullmatch(r'-?[0-9]+(\.[0-9]+)?', t) else None


class Language:
    def __init__(self, number):
        r = self.r = random.Random(number)
        self.seats = {'size': 'number', 'most': 'whole', 'label': 'text', 'other': 'number'}
        self.rules = [self.rule() for _ in range(r.choice([1, 1, 2]))]

    def comparison(self):
        r = self.r
        seat = r.choice(['size', 'size', 'most', 'label', 'other'])
        op = r.choice(['=', '=', '!=', '<', '>', 'unique'])
        if op in '<>':
            return seat, op, str(r.choice([0, 1, 5, 7, 50]))
        if op == 'unique':
            return seat, op, ''
        if r.random() < 0.35:
            return seat, op, 'self.' + r.choice([s for s in self.seats if s != seat])
        return seat, op, "'" + r.choice([written(r), written(r), 'word']) + "'" if r.random() < 0.5 else str(r.choice(['5', '05', '7', '0', '50', '007']))

    def rule(self):
        r = self.r
        parts = [(r.random() < 0.3, *self.comparison()) for _ in range(r.choice([1, 1, 2]))]
        return r.choice(['and', 'or']), parts

    def text(self):
        out = ['DEFINE LANGUAGE acc AS (VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".acc") RATIONALE "x"', 'DEFINE RANGE whole AS (MIN -100, MAX 100, MESSAGE "m", CODE "WHOLE") RATIONALE "x"',
               'DEFINE DECLARATION item AS (VERB "ITEM", SEATS [' + ', '.join(f'{s}: {t}?' for s, t in self.seats.items()) + ']) RATIONALE "x"']
        for i, (word, parts) in enumerate(self.rules):
            say = f' {word} '.join(('not ' if no else '') + (f'{s} unique' if op == 'unique' else f'{s} {op} {right}') for no, s, op, right in parts)
            out.append(f'DEFINE CONSTRAINT r{i} AS (ON item, WHEN "{say}", MESSAGE "m", CODE "R{i}") RATIONALE "x"')
        return '\n'.join(out) + '\n'

    def sentence(self):
        r = self.r
        made = []
        for _ in range(r.choice([1, 1, 2, 3])):
            one = {s: (written(r, t == 'whole') if t != 'text' or r.random() < 0.8 else r.choice(['word', '', '5-', '- 5'])) for s, t in self.seats.items() if r.random() < 0.7}
            made.append(one)
        return made

    def holds(self, part, items, i):
        """what one comparison says of items[i]"""
        seat, op, right = part
        one = items[i]
        if op == 'unique':
            if not one.get(seat):
                return True
            for before in items[:i]:
                if before.get(seat) and self.same(before[seat], one[seat], self.seats[seat] != 'text'):
                    return False
            return True
        left = one.get(seat)
        if not left:
            return False
        number = self.seats[seat] != 'text'
        if right.startswith('self.'):
            number = number or self.seats[right[5:]] != 'text'
            right = one.get(right[5:])
            if not right:
                return False
        else:
            right = right.strip("'")
        if op in '<>':
            a = worth(left)
            return a is not None and (a < worth(right) if op == '<' else a > worth(right))
        return self.same(left, right, number) == (op == '=')

    @staticmethod
    def same(a, b, number):
        return a == b or (number and worth(a) is not None and worth(a) == worth(b))

    def refused(self, items):
        """the code of the first rule that speaks, item by item, or the empty text"""
        said = set()
        for i in range(len(items)):
            for n, (word, parts) in enumerate(self.rules):
                told = [self.holds(p[1:], items, i) != p[0] for p in parts]
                if all(told) if word == 'and' else any(told):
                    said.add(f'R{n}')
        return said


def one(number):
    lang = Language(number)
    at = os.path.join(WORK, str(number))
    os.makedirs(at, exist_ok=True)
    open(os.path.join(at, 'cases.txt'), 'w').write('x\n')
    open(os.path.join(at, 'acc.haro'), 'w', newline='\n').write(lang.text())
    made = [lang.sentence() for _ in range(MADE)]
    lines = []
    for items in made:
        says = ' '.join(f'DEFINE ITEM i{n} AS (' + ', '.join(f'{s.upper()} ' + (f'"{v}"' if lang.seats[s] == 'text' else v) for s, v in it.items()) + ') RATIONALE "x"' for n, it in enumerate(items))
        lines.append(f"Ask('{says}')\n")
    main = ('load "acc.haro"\n' + ''.join(lines) + 'func Ask(ptText)\n\ttry\n\t\tHaroLang("acc").Judge(ptText)\n\t\tprint "-"\n\tcatch e\n\t\tprint e.Code()\n\tend\nend\n')
    open(os.path.join(at, 'main.haro'), 'w', newline='\n').write(main)
    p = subprocess.run([VM, 'main.haro'], cwd=at, capture_output=True, stdin=subprocess.DEVNULL, timeout=110)
    got = p.stdout.decode('utf-8', 'replace').split()
    if p.returncode or len(got) != MADE:
        return number, [(lang.text(), 'the program stopped', (p.stdout + p.stderr).decode('utf-8', 'replace')[-500:])], 0
    bad, spoke = [], 0
    for items, line, code in zip(made, lines, got):
        want = lang.refused(items)
        spoke += bool(want)
        if (code == '-') != (not want) or (want and code not in want):
            bad.append((lang.text().split('\n', 3)[3], line.strip(), f'the court says {code}, and it is {sorted(want) or "admitted"}'))
    return number, bad, spoke


def main():
    with ThreadPoolExecutor(4) as pool:
        told = list(pool.map(one, range(FIRST, FIRST + COUNT)))
    wrong = [t for t in told if t[1]]
    for number, bad, _ in wrong[:4]:
        print(f'  {number} FAIL  ' + '\n      '.join(str(x) for x in bad[0]))
    print(f'  {COUNT * MADE} sentences, of which a rule speaks of {sum(t[2] for t in told)}')
    print(f'v0.115 twin: {COUNT - len(wrong)} of {COUNT} languages judged the same with exact fractions')
    sys.exit(1 if wrong else 0)


if __name__ == '__main__':
    main()
