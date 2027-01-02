"""Small languages made at random, and questions about them answered twice: by haro, and here by writing sentence after sentence and giving each to the real
court. What a question or a rule says of a sentence is told by a court too, that of a language which has that rule alone, so nothing of example_lib.haro is
in this judge (HARO-ASKDECL-01, D160). A problem is named by its number, and is the same each time.

What is held:
  an example is admitted by the court, and the question holds of it;
  where haro says that no sentence holds what is asked, no sentence written here does;
  a rule said to refuse nothing refuses nothing here, one said to be covered refuses nothing that another admits, one said to speak always always speaks,
  and a kind said to be refused is in no sentence;
  a language whose rules read one declaration and what it refers to is always decided, and all that can be told of its rules is told.

  python spike/v114/twin.py [--count 60] [--first 1] [--vm X.exe] [--show N]
"""
import importlib.util
import os
import random
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import product

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('court_of_v108', os.path.join(os.path.dirname(HERE), 'v108', 'court.py'))
c8 = importlib.util.module_from_spec(spec)
kept, sys.argv = sys.argv, sys.argv[:1] + (['--vm', sys.argv[sys.argv.index('--vm') + 1]] if '--vm' in sys.argv else [])
spec.loader.exec_module(c8)
sys.argv = kept
WORK = os.path.join(os.environ.get('HARO_V114_WORK') or os.path.join(c8.ROOT, 'runtime', 'v114', 'court'), 'twin')
MOST = 420                    # how many sentences are written for one language: all there are, or that many of them by lot

COLOURS, TAGS, WORDS = ['red', 'blue'], ['a', 'b', 'c'], ['x', 'y']
OPS = ['=', '!=', '>', '<']


class Seat:
    def __init__(self, name, is_, optional, of=None):
        self.loose = self.third = False
        self.name, self.is_, self.optional, self.of = name, is_, optional, of

    def declared(self):
        return f'{self.name}: {"[" + self.of + "]" if self.is_ == "list" else self.of}{"?" if self.optional else ""}'

    def values(self, rng, pointed, under):
        """the texts that stand for all there are: what the conditions write, a value in each gap, two that nothing writes, and another spelling of a number"""
        if self.is_ == 'number':
            out = ['0', '1', '2', '3', '00', '01', '02', '03', '001'] + (['0.5', '0.25', '1.5', '1.25', '1.75', '2.5', '1.0', '1.50'] if pointed else [])
            out += (['-1', '-2', '-0', '-02'] + (['-0.5', '-1.5', '-1.0'] if pointed else [])) if under else []
        elif self.is_ == 'menu':
            out = list(COLOURS)
        elif self.is_ == 'text':
            out = ['"x"', '"y"', '"z"', '"zz"', '""']
        elif self.is_ == 'list':
            out = ['[]', '[a]', '[b]', '[a, b]', '[b, a]', '[a, a]', '[a, c]', '[c]', '[a, b, c]', '[b, b]', '[c, c]', '[b, c]', '[a, b, b]', '[a, c, c]', '[b, c, c]', '[a, b, c, c]']
        else:
            out = list(self.names) + ['o9'] * self.third + (['nobody', 't0'] if self.loose else [])
        return out + ([None] if self.optional or self.is_ == 'list' else [])


class Problem:
    def __init__(self, number):
        self.number = number
        r = self.r = random.Random(f'v114/{number}')
        self.pointed = r.random() < 0.35
        self.more = random.Random(f'v115/{number}')                                  # numbers under nothing, which a rule reads since v0.115
        self.under = self.more.random() < 0.4
        self.other = [Seat('rank', 'number', r.random() < 0.4, 'span')]
        if r.random() < 0.5:
            self.other.append(Seat('colour', 'menu', r.random() < 0.6, 'colour'))
        pool = [Seat('n', 'number', r.random() < 0.4, 'span'), Seat('m', 'number', r.random() < 0.6, 'span'), Seat('tone', 'menu', r.random() < 0.6, 'colour'),
                Seat('note', 'text', r.random() < 0.7, 'text'), Seat('tags', 'list', r.random() < 0.5, 'tag'), Seat('to', 'ref', r.random() < 0.4, 'other'),
                Seat('via', 'ref', r.random() < 0.6, 'other')]
        self.thing = r.sample(pool, r.choice([2, 2, 3, 3, 4]))
        self.open = r.random() < 0.3
        # the names that the conditions write, and the others that are tried: haro itself would give thing_1 and other_1
        self.names = r.choice([['one', 'two'], ['one', 'two'], ['one', 'thing_1'], ['one', 'other_1']])
        self.itself = r.random() < 0.3
        for s in self.thing:
            s.names = self.names
            s.loose = s.is_ == 'ref' and r.random() < 0.25                     # held as a warning: it may name nothing
        self.rules = []
        for i in range(r.choice([1, 2, 2, 3, 3, 4])):
            on = 'other' if r.random() < 0.2 else 'thing'
            self.rules.append((f'r{i + 1}', on, self.condition(on, 2), self.condition(on, 1) if r.random() < 0.2 else ''))
        self.on = 'other' if r.random() < 0.15 else 'thing'
        self.question = '' if r.random() < 0.1 else self.condition(self.on, 2)
        said = ' '.join([self.question] + [w + ' ' + t for _, _, w, t in self.rules])
        for s in self.thing:                                                    # where both names are written, a third is none of them
            s.third = all(re.search(rf'= {n}\b', said) for n in self.names)

    # ---- a condition
    def atom(self, on):
        r = self.r
        if self.open and r.random() < 0.3:
            some = [f'earlier {on} where {self.near("other" if on == "other" else "thing")}', 'exists other', 'not exists thing', f'some thing where {self.near("thing")}']
            some += [f'not {s.name} unique' for s in (self.other if on == 'other' else self.thing) if s.is_ in ('number', 'text')]
            return r.choice(some)
        return self.near(on)

    def near(self, on):
        r = self.r
        seats = self.other if on == 'other' else self.thing
        if self.itself and r.random() < 0.2:
            return f'self {r.choice(OPS[:2])} {r.choice(self.names)}'
        s = r.choice(seats)
        path = s.name
        if s.is_ == 'ref' and r.random() < 0.7:
            s = r.choice(self.other)
            path += '.' + s.name
        if s.optional and r.random() < 0.3 or s.is_ == 'list' and r.random() < 0.1:
            return f'{path} {r.choice(["absent", "present"])}'
        if s.is_ == 'number':
            more = [x.name for x in seats if x.is_ == s.is_ and x.name != path]
            more += [f'{x.name}.rank' for x in seats if x.is_ == 'ref' and f'{x.name}.rank' != path]
            if more and r.random() < 0.3:
                return f'{path} {r.choice(OPS[:2])} self.{r.choice(more)}'
            if self.pointed and r.random() < 0.3:                               # a condition writes a number with a point as a text, and tells it from others only
                return f'{path} {r.choice(OPS[:2])} {r.choice(["'1.5'", "'0.5'"])}'
            if self.under and self.more.random() < 0.3:
                return self.more.choice([f'{path} < 0', f"{path} = '-1'", f"{path} != '-1'", f'{path} > 0'])
            return f'{path} {r.choice(OPS)} {r.choice(["0", "1", "2", "3"])}'
        if s.is_ == 'menu':
            more = [f'self.{x.name}.colour' for x in seats if x.is_ == 'ref' and f'{x.name}.colour' != path and len(self.other) > 1]
            if more and r.random() < 0.3:
                return f'{path} {r.choice(OPS[:2])} {r.choice(more)}'
            return f'{path} {r.choice(OPS[:2])} {r.choice(COLOURS)}'
        if s.is_ == 'text':
            return f"{path} {r.choice(OPS[:2])} '{r.choice(WORDS)}'"
        if s.is_ == 'list':
            return r.choice([f'{path} contains {r.choice(TAGS)}', f'{path} empty', f'{path} distinct'])
        others = [f'self.{x.name}' for x in seats if x.is_ == 'ref' and x.name != path]
        return f'{path} {r.choice(OPS[:2])} {r.choice(others + self.names)}'

    def condition(self, on, depth):
        r = self.r
        if depth == 0 or r.random() < 0.35:
            return self.atom(on)
        what = r.choice(['and', 'and', 'or', 'not'])
        if what == 'not':
            return f'not ({self.condition(on, depth - 1)})'
        return f'({self.condition(on, depth - 1)}) {what} ({self.condition(on, depth - 1)})'

    # ---- a language that has these rules
    def language(self, name, rules):
        seats = lambda of: ', '.join(s.declared() for s in of)
        loose = [f'{s.name}: warning' for s in self.thing if s.loose]
        out = [f'DEFINE LANGUAGE {name} AS (VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".{name}") RATIONALE "x"',
               'DEFINE MENU colour AS (WORDS [red, blue], MESSAGE "no colour", CODE "NO_COLOUR") RATIONALE "x"',
               'DEFINE MENU tag AS (WORDS [a, b, c], MESSAGE "no tag", CODE "NO_TAG") RATIONALE "x"',
               f'DEFINE RANGE span AS (MIN {"-2" if self.under else "0"}, MAX {"2.5" if self.pointed else "3"}, MESSAGE "out of it", CODE "OUT") RATIONALE "x"',
               f'DEFINE DECLARATION other AS (VERB "OTHER", SEATS [{seats(self.other)}]) RATIONALE "x"',
               f'DEFINE DECLARATION thing AS (VERB "THING", SEATS [{seats(self.thing)}]' + (f', SEVERITIES [{", ".join(loose)}]' if loose else '') + ') RATIONALE "x"']
        for n, on, when, then in rules:
            out.append(f'DEFINE CONSTRAINT {n} AS (ON {on}, WHEN "{when}"' + (f', THEN "{then}"' if then else '') + f', MESSAGE "{n}", CODE "{n.upper()}") RATIONALE "x"')
        return '\n'.join(out) + '\n'

    # ---- sentences
    def sentences(self):
        r = random.Random(f'v114/{self.number}/sentences')
        others = [o for o in product(*[s.values(r, self.pointed, self.under) for s in self.other])]
        things = [t for t in product(*[s.values(r, self.pointed, self.under) for s in self.thing])]
        refs = [i for i, s in enumerate(self.thing) if s.is_ == 'ref']

        def line(verb, name, seats, values):
            return f'DEFINE {verb} {name} AS (' + ', '.join(f'{s.name.upper()} {v}' for s, v in zip(seats, values) if v is not None) + ') RATIONALE "x"'

        def made(ts, called, of):
            """`of`: the others that are declared, [name, values]"""
            return ' '.join([line('OTHER', n, self.other, o) for n, o in of] + [line('THING', called if i == 0 else f't{i}', self.thing, t) for i, t in enumerate(ts)])

        whole = []
        for t in things:                                                        # one thing, and what it refers to
            named = {t[i] for i in refs} - {None, 'nobody', 't0'}
            free = {t[i] for i in refs if self.thing[i].loose} - {t[i] for i in refs if not self.thing[i].loose}
            for called in ['t0'] + ([n for n in self.names if n not in named] if self.itself else []):
                for of in product(*[[(n, o) for o in others] + ([None] if n in free else []) for n in sorted(named)]):
                    whole.append(((t,), called, [x for x in of if x]))
                    if len(whole) > 60000:
                        break
        whole += [((), 't0', [(called, o)]) for o in others for called in ['o9'] + self.names]
        self.whole = len(whole) <= MOST and not self.open
        if len(whole) > MOST:
            whole = r.sample(whole, MOST - (140 if self.open else 0))
        if self.open:                                                           # and two things, two others
            for _ in range(140):
                ts = tuple(r.choice(things) for _ in range(r.choice([1, 2, 2, 3])))
                whole.append((ts, 't0', [(n, r.choice(others)) for n in ['one', 'two', 'thing_1', 'other_1', 'o9'] if n in self.names or any(n in t for t in ts)]))
        return [made(*w) for w in whole]


PROGRAM = '''%s
func Main
	vLangs = [%s]
	for tLine in Str2List(Read("sentences.txt"))
		if tLine = "" loop end
		print "S " + Bits(vLangs, tLine)
	end
	try
		xIt = HaroLang("small").Example("%s") else ""
		if IsString(xIt)
			print "E none"
		else
			print "E " + Bits(vLangs, xIt.Text()) + " " + SubStr(xIt.Text(), nl, " ")
		end
	catch e
		print "E " + e.Code()
	end
	for rOne in HaroLang("small").Findings()
		print "F " + rOne.tCode + " " + rOne.tName
	end
	print "end"
end

func Bits(pvLangs, ptLine)
	tBits = ""
	for tLang in pvLangs
		try
			HaroLang(tLang).Judge(ptLine)
			tBits += "1"
		catch
			tBits += "0"
		end
	end
	return tBits
end
'''


def one(number, show=False):
    p = Problem(number)
    at = os.path.join(WORK, str(number))
    shutil.rmtree(at, ignore_errors=True)
    os.makedirs(at)
    langs = ['small', 'bare', 'asked'] + [n for n, *_ in p.rules]
    asked = [('asked', p.on, p.question or f'{p.on} present', '')] if p.question else []
    texts = {'small': p.rules, 'bare': [], 'asked': asked, **{x[0]: [x] for x in p.rules}}
    for n, rules in texts.items():
        open(os.path.join(at, n + '.haro'), 'w', encoding='utf-8', newline='\n').write(p.language(n, rules))
    open(os.path.join(at, 'cases.txt'), 'w').write('')
    lines = p.sentences()
    open(os.path.join(at, 'sentences.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    question = p.on + (f' where {p.question}' if p.question else '')
    main = os.path.join(at, 'main.haro')
    open(main, 'w', encoding='utf-8', newline='\n').write(PROGRAM % ('\n'.join(f'load "{n}.haro"' for n in langs), ', '.join(f'"{n}"' for n in langs), question))
    told = subprocess.run([c8.VM or c8.paths.need_bins()[0], 'main.haro'], cwd=at, capture_output=True, stdin=subprocess.DEVNULL, timeout=110)
    out = told.stdout.decode('utf-8', 'replace').replace('\r', '').split('\n')
    say = [f'{r[0]}: ON {r[1]} WHEN {r[2]}' + (f' THEN {r[3]}' if r[3] else '') for r in p.rules] + ['asked: ' + question]
    if show:
        print(p.language('small', p.rules), *say, *out[-12:], sep='\n')
    if 'end' not in out:
        return number, 'FAIL', ['the program stopped: ' + (' '.join(out[-8:]) + told.stderr.decode('utf-8', 'replace'))[-600:]] + say, None
    bits = [l[2:] for l in out if l.startswith('S ')]
    if len(bits) != len(lines):
        return number, 'FAIL', [f'{len(bits)} sentences judged of {len(lines)}'] + say, None
    faults = []
    col = {n: i for i, n in enumerate(langs)}
    good = [(l, b) for l, b in zip(lines, bits) if b[col['bare']] == '1']          # what the types admit
    for l, b in good:
        alone = all(b[col[n]] == '1' for n, *_ in p.rules)
        if (b[0] == '1') != alone:
            faults.append(f'the rules together and one by one do not agree on {l}')
            break
    holds = lambda verb, l: f'DEFINE {verb.upper()} ' in l
    # a question with no condition holds of every declaration of the kind
    says = lambda l, b: holds(p.on, l) and (not p.question or b[col['asked']] == '0')
    mine = [l for l, b in good if b[0] == '1' and says(l, b)]
    answer = next(l[2:] for l in out if l.startswith('E '))
    if answer == 'none':
        kind = 'none'
        if mine:
            faults.append('haro says that there is none, and here is one: ' + mine[0])
    elif answer[0] in '01':
        kind = 'example'
        b, text = answer.split(' ', 1)
        if b[0] != '1' or not says(text, b):
            faults.append(f'not an example: {answer}')
        if p.whole and not mine:
            faults.append(f'an example that was not written here: {answer}')
    else:
        kind = answer
        if answer != 'NOT_DECIDED' or not p.open:
            faults.append(f'not decided: {answer}' + (', and here is one: ' + mine[0] if mine else ''))
    # ---- the findings
    found = {(l.split(' ')[1], l.split(' ')[2]) for l in out if l.startswith('F ')}
    refused = {k for k in ('thing', 'other') if not any(b[0] == '1' and holds(k, l) for l, b in good)}
    dead = {n for n, *_ in p.rules if not any(b[col[n]] == '0' for l, b in good)}
    always = {n for n, on, *_ in p.rules if not any(b[col[n]] == '1' and holds(on, l) for l, b in good)}
    covered = {n for n, *_ in p.rules
               if not any(b[col[n]] == '0' and all(b[col[m]] == '1' for m, *_ in p.rules if m != n) for l, b in good)}
    here = {'KIND_REFUSED': refused, 'RULE_NEVER_SPEAKS': dead, 'RULE_ALWAYS_SPEAKS': always, 'RULE_COVERED': covered}
    for code, name in sorted(found):
        if name not in here[code]:
            faults.append(f'{code} {name} is said and is not so')
    if p.whole:
        for n in sorted(refused):
            if ('KIND_REFUSED', n) not in found:
                faults.append(f'KIND_REFUSED {n} is so and is not said')
        for n, on, *_ in p.rules:
            if n in dead and ('RULE_NEVER_SPEAKS', n) not in found:
                faults.append(f'RULE_NEVER_SPEAKS {n} is so and is not said')
            elif n not in dead and n in always and ('RULE_ALWAYS_SPEAKS', n) not in found:
                faults.append(f'RULE_ALWAYS_SPEAKS {n} is so and is not said')
            elif n not in dead and n not in always and n in covered and on not in refused and ('RULE_COVERED', n) not in found:
                faults.append(f'RULE_COVERED {n} is so and is not said')
    return number, 'FAIL' if faults else 'ok', faults + say if faults else [], (kind, p.whole, p.open, len(found), len(lines))


def main():
    arg = lambda n, d: int(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d
    if '--show' in sys.argv:
        print(*one(arg('--show', 1), True), sep='\n')
        return
    first, count = arg('--first', 1), arg('--count', 60)
    began = time.time()
    with ThreadPoolExecutor(4) as pool:
        told = list(pool.map(one, range(first, first + count)))
    bad = [t for t in told if t[1] != 'ok']
    for n, _, why, _ in bad[:8]:
        print(f'  {n} FAIL  ' + '\n      '.join(w[:420] for w in why))
    seen = [t[3] for t in told if t[3]]
    kinds = {}
    for s in seen:
        kinds[s[0]] = kinds.get(s[0], 0) + 1
    print(f'  answers {dict(sorted(kinds.items()))}; {sum(s[1] for s in seen)} languages whose sentences were all written, {sum(s[2] for s in seen)} whose rules look at'
          f' other declarations; {sum(s[3] for s in seen)} findings; {sum(s[4] for s in seen)} sentences; {time.time() - began:.0f} s')
    print(f'v0.114 twin: {count - len(bad)} of {count} languages answered the same by enumeration')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
