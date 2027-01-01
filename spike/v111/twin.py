"""The part of a sentence that a question names says what the whole says: random languages, sentences and questions, each question asked twice of one haro,
once of the whole sentence and once as if the whole had passed its BUDGET (Haro v0.111, HARO-LARGEMAP-01, D157).

  python spike/v111/twin.py [how many languages] [--vm X.exe] [--seed N] [--keep] [--plain]

A language has relations of one to three places, and rules that go from a relation to itself at one end, at the other, at both, through two of its own or
through another relation; with values, comparisons, what must not hold, _ and one unknown in two places. --plain leaves the special shapes out.
Ask must answer the same rows, Holds the same, and Why must be there in both or in neither. The reasons are compared too, and those that differ are counted:
where a fact holds in two ways either is a reason.
"""
import os
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import paths                                     # noqa: E402

ARG = sys.argv[1:]
MANY = int(ARG[0]) if ARG and ARG[0].isdigit() else 200
VM = ARG[ARG.index('--vm') + 1] if '--vm' in ARG else paths.need_bins()[0]
SEED = int(ARG[ARG.index('--seed') + 1]) if '--seed' in ARG else 1
WORK = os.path.join(os.environ.get('HARO_V111_WORK') or os.path.join(ROOT, 'runtime', 'v111', 'court'), 'twin')

HEAD = '''DEFINE LANGUAGE net AS (
  VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".net"
) RATIONALE "x"
DEFINE DECLARATION spot AS (
  VERB "SPOT", SEATS [size: number?]
) RATIONALE "x"
DEFINE DECLARATION link AS (
  VERB "LINK", SEATS [from: spot, to: spot, cost: number?]
) RATIONALE "x"
'''
MAIN = '''load "net.haro"
vQuestions = Questions()
for iText = 1 to 3
	sNet = net.Judge(Read("s" + String(iText) + ".net"))
	vWhole = []
	for i = 1 to Len(vQuestions)
		vWhole + Said(sNet, vQuestions[i])
	end
	for i = 1 to Len($vHaroLogic[1].vRuns)
		if $vHaroLogic[1].vRuns[i][3] != 0 and $vHaroLogic[1].vRuns[i][3] != -1 StzEngineLogicFree($vHaroLogic[1].vRuns[i][3]) end
		$vHaroLogic[1].vRuns[i][3] = -1
	end
	for i = 1 to Len(vQuestions)
		vPart = Said(sNet, vQuestions[i])
		tHow = "same"
		if vPart[1] != vWhole[i][1] tHow = "DIFFERS" end
		if tHow = "same" and vPart[2] != vWhole[i][2] tHow = "same, otherwise told" end
		print tHow + " " + vQuestions[i][1]
		if tHow = "DIFFERS" print String(iText) + " " + vQuestions[i][1] + " " + vQuestions[i][2] + Char(10) + "whole: " + vWhole[i][1] + Char(10) + "part: " + vPart[1] end
		if tHow = "same, otherwise told" and SysGet("TWIN_TOLD") != "" print vQuestions[i][2] + Char(10) + vWhole[i][2] + Char(10) + "--" + Char(10) + vPart[2] end
	end
end

func Said(psNet, pvQuestion)
	try
		if pvQuestion[1] = "holds"
			if psNet.Holds(pvQuestion[2]) return ["holds", ""] end
			return ["does not", ""]
		end
		if pvQuestion[1] = "why"
			tWhy = psNet.Why(pvQuestion[2]) else ""
			if tWhy = "" return ["no reason", ""] end
			return ["a reason", tWhy]
		end
		vRows = psNet.Ask(pvQuestion[2])
		vLines = []
		tOrder = ""
		for i = 1 to Len(vRows)
			tLine = ""
			for j = 1 to Len(vRows[i])
				tLine = tLine + String(vRows[i][j]) + "|"
			end
			vLines + tLine
			tOrder = tOrder + tLine + " "
		end
		vLines = Sort(vLines)
		tAll = String(Len(vLines)) + ": "
		for i = 1 to Len(vLines)
			tAll = tAll + vLines[i] + " "
		end
		return [tAll, tOrder]
	catch e
		return ["refused " + e.Message(), ""]
	end
end
'''


def language(r, plain):
    """rules as text, and [name, how many places] of each relation, in levels: what must not hold is of a level before"""
    rel = [(f'p{i}', r.choice([1, 2, 2, 2, 3])) for i in range(1, r.randint(2, 5))]
    out, n = [], [0]

    def value():
        return r.choice(['a', 'b', 'c', 'd', '3', '7']) if r.random() < 0.12 else r.choice('ABCD')

    def declared():
        k = r.random()
        if k < 0.6:
            s = [f'from: {value()}', f'to: {value()}']
            if r.random() < 0.2:
                s.append(f'cost: {value()}')
            r.shuffle(s)
            return 'link(' + ', '.join(s) + ')'
        return f'spot(name: {value()}, size: {value()})' if k < 0.8 else f'spot(name: {value()})'

    def said(name, places, any_=0.08):
        return f'{name}(' + ', '.join('_' if r.random() < any_ else value() for _ in range(places)) + ')'

    def rule(when, then):
        n[0] += 1
        out.append(f'DEFINE RULE r{n[0]} AS (WHEN "{when}", THEN "{then}") RATIONALE "x"\n')

    def unknowns(text):
        return sorted({c for c in 'ABCDEFG' if any(t == c for t in text.replace('(', ' ').replace(')', ' ').replace(',', ' ').replace(':', ' ').split())})

    def then(name, places, body):
        u = unknowns(body)
        return f'{name}(' + ', '.join(r.choice(u) if u and r.random() > 0.06 else r.choice('abcd') for _ in range(places)) + ')'

    for i, (name, places) in enumerate(rel):
        here = [x for x in rel if x[0] == name] + ([rel[i + 1]] if i + 1 < len(rel) and i % 2 == 0 else [])   # two relations of one level may rest on each other
        before = rel[:i - (i % 2)]
        for _ in range(r.randint(1, 2)):                                                                # what begins it
            body = [declared() for _ in range(r.randint(1, 2))]
            rule(' and '.join(body), then(name, places, ' '.join(body)))
        if places == 2 and not plain and r.random() < 0.75:                                            # the shapes that a question is taken through by steps
            for shape in r.sample(['left', 'right', 'both', 'noted', 'crossed', 'lower'], r.choice([1, 1, 1, 2, 2])):
                e = r.choice(['link(from: {}, to: {})', 'link(from: {}, to: {})', 'link(to: {}, from: {})'])
                if shape == 'left':
                    rule(f'{name}(A, B) and ' + e.format('B', 'C') + r.choice(['', '', ' and B != C', ' and spot(name: C, size: D) and D > 2']), f'{name}(A, C)')
                elif shape == 'right':
                    rule(e.format('A', 'B') + f' and {name}(B, C)' + r.choice(['', '', ' and A != b', ' and not spot(name: B, size: 3)']), f'{name}(A, C)')
                elif shape == 'both':
                    rule(*r.choice([(f'{name}(A, B) and {name}(B, C)', f'{name}(A, C)'), (f'{name}(B, C) and {name}(A, B)', f'{name}(A, C)'), (f'{name}(A, B) and {name}(C, B)', f'{name}(A, C)'),
                                    (f'{name}(B, A) and {name}(B, C)', f'{name}(A, C)')]))
                elif shape == 'noted':
                    rule(f'{name}(A, B) and ' + e.format('B', 'C') + ' and ' + r.choice(['A != C', 'spot(name: A, size: D)', 'link(from: C, to: A)']), f'{name}(A, C)')
                elif shape == 'crossed':
                    rule(f'{name}(B, A) and ' + e.format('B', 'C'), f'{name}(A, C)')
                elif before:
                    b = r.choice(before)
                    rule(f'{name}(A, B) and {b[0]}(' + ', '.join(['B', 'C', '_'][:b[1]] if b[1] > 1 else ['B']) + ')' + ('' if b[1] > 1 else ' and link(from: B, to: C)'), f'{name}(A, C)')
        else:
            for _ in range(r.randint(0, 2)):
                body = [said(*r.choice(here))] + [r.choice([declared, lambda: said(*r.choice(here + before))])() for _ in range(r.randint(0, 2))]
                u = unknowns(' '.join(body))
                if u and r.random() < 0.3:
                    body.append(f'{r.choice(u)} {r.choice(["!=", "<", ">=", "="])} {r.choice(u + ["b", "4"])}')
                if u and before and r.random() < 0.4:
                    b = r.choice(before)
                    body.append(f'not {b[0]}(' + ', '.join(r.choice(u + ['_', 'c']) for _ in range(b[1])) + ')')
                elif u and r.random() < 0.15:
                    body.append(f'not link(from: {r.choice(u)}, to: {r.choice(u + ["_"])})')
                r.shuffle(body)
                rule(' and '.join(body), then(name, places, ' '.join(x for x in body if not x.startswith('not ') and '(' in x)))
    facts = [f'{n_}(' + ', '.join(r.choice('abcde37') for _ in range(k)) + ')' for n_, k in rel if r.random() < 0.3 for _ in range(r.randint(1, 2))]
    text = ''.join(f'DEFINE RELATION {n_} AS (OF [{", ".join(f"s{j}" for j in range(k))}]) RATIONALE "x"\n' for n_, k in rel) + ''.join(out)
    if facts:
        text += 'DEFINE WORLD net AS (FACTS [' + ', '.join(f'"{f}"' for f in facts) + ']) RATIONALE "x"\n'
    return text, rel


def sentence(r):
    spots = 'abcdefgh'[:r.randint(4, 8)]
    return (''.join(f'DEFINE SPOT {s} AS (' + (f'SIZE {r.choice([1, 3, 3, 7, 7.50])}' if r.random() < 0.8 else '') + ') RATIONALE "x"\n' for s in spots)
            + ''.join(f'DEFINE LINK l{i} AS (FROM {r.choice(spots)}, TO {r.choice(spots)}' + (f', COST {r.choice([3, 7, 9])}' if r.random() < 0.6 else '') + ') RATIONALE "x"\n' for i in range(r.randint(3, 12))))


def questions(r, rel):
    out = []
    for _ in range(24):
        name, places = r.choice(rel)
        given = [r.choice('abcde37') if r.random() < 0.5 else r.choice(['W', 'V', 'U', 'W', '_']) for _ in range(places)]
        one = f'{name}(' + ', '.join(given) + ')'
        k = r.random()
        if k < 0.35:
            out.append(('ask' if any(g in 'WVU' for g in given) else 'holds', one))
        elif k < 0.6:
            full = f'{name}(' + ', '.join(r.choice('abcde37_') for _ in range(places)) + ')'
            out.append((r.choice(['holds', 'why', 'why']), full))
        else:
            other = r.choice(rel)
            parts = [one, r.choice(['link(from: W, to: V)', 'spot(name: W)', 'spot(name: W, size: U) and U > 2', f'{other[0]}(' + ', '.join(r.choice('WVUab_') for _ in range(other[1])) + ')'])]
            bound = [c for c in 'WVU' if any(c in p for p in parts)]
            if bound and r.random() < 0.5:
                o = r.choice(rel)
                parts.append(f'not {o[0]}(' + ', '.join(r.choice(bound + ['a', '_']) for _ in range(o[1])) + ')')
            r.shuffle(parts)
            q = ' and '.join(parts)
            out.append((r.choice(['ask', 'ask', 'why']) if bound else 'holds', q))
    return out


def one(i):
    r = random.Random(SEED * 1000003 + i)
    text, rel = language(r, '--plain' in ARG)
    at = os.path.join(WORK, str(i))
    os.makedirs(at)
    asked = questions(r, rel)
    files = {'net.haro': HEAD + text, 'cases.txt': 'x\n', 'main.haro': MAIN + 'func Questions\n\tvAsked = []\n' + ''.join(f'\tvAsked + ["{h}", "{q}"]\n' for h, q in asked) + '\treturn vAsked\nend\n'}
    for k in (1, 2, 3):
        files[f's{k}.net'] = sentence(r)
    for name, body in files.items():
        with open(os.path.join(at, name), 'w', encoding='utf-8', newline='\n') as f:
            f.write(body)
    env = {**os.environ, 'HARO_KEEP': os.path.join(WORK, 'kept')}
    try:
        p = subprocess.run([VM, 'main.haro'], cwd=at, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=100)
        said = (p.stdout + p.stderr).decode('utf-8', 'replace')
        ended = p.returncode
    except subprocess.TimeoutExpired:
        said, ended = 'no answer in 100 seconds', 1
    return i, ended, said, at


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    same = told = differs = refused = 0
    bad = []
    with ThreadPoolExecutor(6) as pool:
        for i, ended, said, at in pool.map(one, range(MANY)):
            lines = said.splitlines()
            same += sum(1 for x in lines if x.startswith('same'))
            told += sum(1 for x in lines if x.startswith('same, otherwise told why'))
            d = sum(1 for x in lines if x.startswith('DIFFERS '))
            differs += d
            if 'the meta-court refuses' in said:
                refused += 1
            elif ended != 0 or d:
                bad.append((i, said))
            elif '--keep' not in ARG:
                shutil.rmtree(at, ignore_errors=True)
    for i, said in bad[:3]:
        at = said.find('DIFFERS')
        print(f'--- {i}: ' + (said[at:at + 900] if at >= 0 else said[-900:]))
    print(f'twin: {MANY} languages, {refused} of them refused by the meta-court; {same} questions answered the same, {told} of them for another reason; {differs} differ, {len(bad)} programs fail')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
