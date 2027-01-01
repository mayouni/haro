"""Haro v0.108 (HARO-RULES-01, D99, D154): every case of v108/fixtures.json on haro and on its checked build, the same bytes on both; then the refusals
that Haro's court and the logic engine's share, read where the engine's desk keeps them (`shared` names the commit), each carried into a declaration.

A `meta` case is a declaration given to the meta-court: admitted, or refused by the code and at the line the fixture names. A `run` case is a program:
it passes when every `has` is in what it says, no `lacks` is, and it ends as the fixture says. The cases that ask the logic engine are NOT RUN, by name,
where STZ_ENGINE_DIR names none, and the shared ones where no stzlib is at $STZLIB.

  python spike/v108/court.py                  haro and the checked build as paths.py finds them (HARO_VM, HARO_TWIN)
  python spike/v108/court.py --vm X.exe       one build only;   --only ID,ID  those cases
  python spike/v108/court.py --plant          the guard's own plant: one fixture doctored, so the court must fail
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
ONLY = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

SPIKE = os.environ.get('HARO_HOME') or os.path.dirname(HERE)
WORK = os.environ.get('HARO_V108_WORK') or os.path.join(ROOT, 'runtime', 'v108', 'court')
FX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
KEPT = os.path.join(WORK, 'kept', 'images')     # courts are kept apart from those of this machine: a plant's would be taken for the real one
ENGINE = os.environ.get('STZ_ENGINE_DIR', '')
LIBRARY = '/zig-out/bin/stz_logic.dll' if os.name == 'nt' else '/zig-out/lib/libstz_logic.so'
HAS_ENGINE = bool(ENGINE) and os.path.exists(ENGINE + LIBRARY)

# the engine's names, and Haro's for the same refusal (D99 (c), (d))
NAMES = {'LOGIC-UNSAFE-HEAD': 'UNBOUND_HEAD_VARIABLE', 'LOGIC-UNSAFE-NEGATION': 'UNBOUND_NEGATED_VARIABLE', 'LOGIC-UNSAFE-COMPARISON': 'UNBOUND_COMPARED_VARIABLE',
         'LOGIC-NEGATION-CYCLE': 'NEGATION_CYCLE', 'LOGIC-ARITY': 'ARITY_TWICE', 'LOGIC-ARITY-LIMIT': 'ARITY_OVER_LIMIT', 'LOGIC-BUDGET-UNREADABLE': 'BUDGET_UNREADABLE',
         'ADMITTED': 'ADMITTED'}


def write(d, files):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='\n').write(text)


def start(exe, args, cwd, more=None, seconds=240):
    env = dict(os.environ)
    for k in ('HARO_PATH', 'HARO_IMAGE', 'HARO_WHOLE_LOG'):
        env.pop(k, None)
    env.update(HARO_NOIMAGE='1', HARO_HOME=SPIKE, HARO_CACHE=KEPT)
    env.update(more or {})
    p = subprocess.run([exe, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=seconds)
    said = p.stdout + (b'\n' if p.stdout and not p.stdout.endswith(b'\n') else b'') + p.stderr
    return p.returncode, said.decode('utf-8', 'replace').replace('\r\n', '\n')


def meta_said(exe, d, text, every=False):
    write(d, {'x.haro': text, 'cases.txt': 'x\n'})
    return start(exe, [os.path.join(SPIKE, 'haro.haro'), os.path.join(d, 'x.haro').replace('\\', '/')] + (['all'] if every else []), SPIKE)[1]


def meta_why(c, said):
    refused = re.match(r'haro \(line (\d+)\): (?:([A-Z]+(?:_[A-Z]+)+): )?', said)
    if c.get('code'):
        if not refused:
            return 'admitted, and ' + c['code'] + ' was expected'
        if refused.group(2) != c['code']:
            return f'{refused.group(2)}, not {c["code"]}'
    if c.get('line') and (not refused or int(refused.group(1)) != c['line']):
        return 'not at line ' + str(c['line'])
    for h in c.get('has', []):
        if h not in said:
            return 'lacks ' + repr(h)
    return ''


def run_case(exe, base, c):
    d = os.path.join(base, c['id'])
    os.makedirs(d)
    if c['kind'] == 'meta':
        said = meta_said(exe, d, c['text'], c.get('every'))
        return c['id'], meta_why(c, said), said
    write(d, c['files'])
    code, said = start(exe, (['check'] if c.get('check') else []) + ['main.haro'], d, c.get('env'))
    why = '' if code == c['exit'] else f'ended with {code}, not {c["exit"]}'
    for h in c['has']:
        if h not in said:
            why = why or 'lacks ' + repr(h)
    for h in c['lacks']:
        if h in said:
            why = why or 'holds ' + repr(h)
    return c['id'], why, said


def every(pool, run, cases):
    """what `run` answers of each case. On a haro before v0.104 two programs that prepare one language at the same moment may read half of its court
    (HF-235): one case of each language is run first, and the others after"""
    first, rest, met = [], [], set()
    for c in cases:
        languages = tuple(sorted((n, t) for n, t in c.get('files', {}).items() if n.endswith('.haro') and n != 'main.haro'))
        (rest if languages in met else first).append(c)
        met.add(languages)
    return [answer for wave in (first, rest) for answer in pool.map(run, wave)]


# ---- the shared refusals ------------------------------------------------------------------------------------------------------------

TOKEN = re.compile(r'''\s*(?:%[^\n]*|//[^\n]*)?\s*(:-|<=|>=|!=|[(),.<>=]|"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|[A-Za-z_]\w*)''')


def shared_cases():
    """[(id, tier 1's verdict, the program)] of the shared file, or why there are none"""
    lib = os.environ.get('STZLIB') or paths.STZLIB
    s = FX['shared']
    p = subprocess.run(['git', '-C', lib, 'show', s['commit'] + ':' + s['path']], capture_output=True)
    if p.returncode:
        return None, 'no stzlib at ' + str(lib) + ' holds ' + s['commit']
    if hashlib.sha256(p.stdout).hexdigest() != s['sha256']:
        return None, 'the shared file is not the one the fixtures name'
    out, here = [], None
    for line in p.stdout.decode('utf-8').splitlines():
        m = re.match(r'== (\S+) \| t1: (\S+) \| t2: (\S+)$', line)
        if m:
            here = [m.group(1), m.group(2), '']
            out.append(here)
        elif here and not line.startswith('# '):
            here[2] += line + '\n'
    return [tuple(c) for c in out], ''


def carried(text):
    """the engine's text form as a declaration of Haro: each predicate a RELATION, each fact in the WORLD, each rule a RULE"""
    budget = re.search(r'^#budget (\S+)\.$', text, re.M)
    body = re.sub(r'^(#\w+ .*|---)$', '', text, flags=re.M)
    toks, at = [], 0
    while body[at:].strip():
        m = TOKEN.match(body, at)
        toks.append(m.group(1))
        at = m.end()
    clauses, one = [], []
    for t in toks:
        if t == '.':
            clauses.append(one)
            one = []
        else:
            one.append(t)
    relations = {}

    def said(ts):
        for k, t in enumerate(ts):                 # the first use of a predicate says how many values it takes
            if re.match(r'[a-z]\w*$', t) and t != 'not' and (k == 0 or ts[k - 1] in (',', 'not') and depth(ts, k) == 0) and not (k + 1 < len(ts) and ts[k + 1] in ('<', '>', '<=', '>=', '=', '!=')):
                n = 0
                if k + 1 < len(ts) and ts[k + 1] == '(':
                    n = ts[k + 1:ts.index(')', k)].count(',') + 1
                relations.setdefault(t, n)
        out = ''
        for k, t in enumerate(ts):
            if t == ',':
                out += ' and ' if depth(ts, k) == 0 else ', '
            elif t == 'not':
                out += 'not '
            elif t in ('<', '>', '<=', '>=', '=', '!='):
                out += f' {t} '
            else:
                out += "'" + t[1:-1] + "'" if t[0] == '"' else t
        return out

    def depth(ts, k):
        return ts[:k].count('(') - ts[:k].count(')')

    facts, rules = [], []
    for c in clauses:
        if ':-' in c:
            k = c.index(':-')
            then = said(c[:k])
            rules.append((said(c[k + 1:]), then))
        else:
            facts.append(said(c))
    out = ('DEFINE LANGUAGE shared AS (VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".shared") RATIONALE "x"\n'
           'DEFINE DECLARATION thing AS (VERB "THING", SEATS [of: name?]) RATIONALE "x"\n')
    for name, n in relations.items():
        out += f'DEFINE RELATION {name} AS (OF [{", ".join("v" + str(i + 1) for i in range(n))}]) RATIONALE "x"\n'
    for i, (when, then) in enumerate(rules):
        out += f'DEFINE RULE rule_{i + 1} AS (WHEN "{when}", THEN "{then}") RATIONALE "x"\n'
    world = ['FACTS [' + ', '.join(f'"{f}"' for f in facts) + ']'] if facts else []
    world += ['BUDGET ' + budget.group(1)] if budget else []
    return out + (f'DEFINE WORLD shared AS ({", ".join(world)}) RATIONALE "x"\n' if world else '')


# the shared refusals, asked of the logic engine itself: one line for each case, its id and what the engine names
ASKS = '''LoadLib("%s")
for tCase in [%s]
	iProgram = StzEngineLogicNew()
	iCode = 0
	tPart = ""
	vLines = Str2List(Read(tCase + ".txt"))
	vLines + "---"
	for tLine in vLines
		if tLine != "---"
			tPart = tPart + tLine + Char(10)
			loop
		end
		if iCode = 0 iCode = Integer(StzEngineLogicLoad(iProgram, tPart)) end
		tPart = ""
	end
	tCode = "ADMITTED"
	if iCode != 0 tCode = StzEngineLogicCodeName(iCode) end
	print tCase + "|" + tCode
	StzEngineLogicFree(iProgram)
end
'''


def shared(exe, base, some):
    """-> {id: (passed, why, what was said)}: Haro's court on each case carried over, and the engine's own on the same case"""
    def one(c):
        name, verdict, text = c
        d = os.path.join(base, 'shared', name)
        os.makedirs(d)
        said = meta_said(exe, d, carried(text))
        want = NAMES[verdict]
        why = meta_why({'code': want} if want != 'ADMITTED' else {'has': ['ok\n']}, said)
        return name, ('Haro: ' + why) if why else '', said
    with ThreadPoolExecutor(4) as pool:
        out = {n: (not why, why, said) for n, why, said in pool.map(one, some)}
    if HAS_ENGINE:
        d = os.path.join(base, 'engine')
        names = ',\n\t'.join(f'"{n}"' for n, _, _ in some)
        write(d, {**{n + '.txt': t for n, _, t in some}, 'asks.haro': ASKS % ((ENGINE + LIBRARY).replace('\\', '/'), names)})
        said = start(exe, ['asks.haro'], d)[1]
        got = dict(re.findall(r'^(\S+)\|(\S+)$', said, re.M))
        for n, verdict, _ in some:
            if got.get(n) != verdict:
                out[n] = (False, f'the engine: {got.get(n)}, not {verdict}' + ('' if got else ' -- ' + said[:200]), out[n][2])
    return out


def loads(name, seen):
    """a library of the forge's folder and all it loads"""
    if name not in seen:
        seen.append(name)
        for f in re.findall(r'^load "([^"]+)"', open(os.path.join(SPIKE, name), encoding='utf-8').read(), re.M):
            loads(f, seen)
    return seen


def forged_again(exe, base):
    """a court that is kept is forged again when a library it was made by changes: -> why not, '' when it is, None where haro is older than v0.108"""
    said = start(exe, ['version'], base)[1]
    v = re.search(r'(\d+)\.(\d+)', said)
    if not v or (int(v[1]), int(v[2])) < (0, 108):
        return None
    home, d = os.path.join(base, 'forge'), os.path.join(base, 'again')
    os.makedirs(home)
    for f in glob.glob(os.path.join(SPIKE, '*.haro')):
        shutil.copy2(f, home)
    c = next(c for c in FX['cases'] if c['id'] == 'P20')
    write(d, c['files'])
    env = {'HARO_HOME': home, 'HARO_CACHE': os.path.join(base, 'kept-again', 'images')}
    forged = os.path.join(base, 'kept-again', 'forged')
    start(exe, ['main.haro'], d, env)
    n = len(os.listdir(forged))
    start(exe, ['main.haro'], d, env)
    if len(os.listdir(forged)) != n:
        return 'the court was forged again with nothing changed'
    for f in loads('forge.haro', []) + ['court_lib.haro']:
        with open(os.path.join(home, f), 'a', encoding='utf-8', newline='\n') as out:
            out.write('# changed\n')
        start(exe, ['main.haro'], d, env)
        n += 1
        if len(os.listdir(forged)) != n:
            return f + ' changed, and the court kept from before was taken'
    return ''


def main():
    cases = [c for c in FX['cases'] if not ONLY or c['id'] in ONLY]
    if PLANT:
        next(c for c in cases if c['id'] == 'P01')['has'] = ['- paris']
    skipped = []
    if not HAS_ENGINE:
        skipped = [c['id'] for c in cases if c['kind'] == 'run' and c['id'] not in ('P16', 'P17', 'P20', 'P26', 'P27')]
        cases = [c for c in cases if c['id'] not in skipped]
    both, none = shared_cases() if not ONLY or any(i.startswith('shared:') for i in ONLY) else (None, 'left out by --only')
    asked = [c for c in both or [] if c[1] in NAMES and (not ONLY or 'shared:' + c[0] in ONLY)]
    builds = [('haro', VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins()))
    shutil.rmtree(os.path.join(WORK, 'kept'), ignore_errors=True)
    told = {}
    for tag, exe in builds:
        base = os.path.join(WORK, tag)
        shutil.rmtree(base, ignore_errors=True)
        os.makedirs(base)
        with ThreadPoolExecutor(4) as pool:
            told[tag] = {i: (not why, why, said.replace(base.replace('\\', '/'), '<here>').replace(base, '<here>')) for i, why, said in every(pool, lambda c: run_case(exe, base, c), cases)}
        told[tag].update({'shared:' + n: (ok, why, said) for n, (ok, why, said) in shared(exe, base, asked).items()} if asked else {})
    failed = again = 0
    for tag, exe in builds if not ONLY or 'forged-again' in ONLY else []:
        why = forged_again(exe, os.path.join(WORK, tag))
        if why is None:
            print('  NOT RUN on ' + tag + ', which is older than v0.108: a court is forged again when a library it was made by changes')
            continue
        again = 1
        if why:
            failed += 1
            print(f'  forged-again FAIL  -- {tag} ({why})')
    what = {c['id']: c['what'] for c in cases}
    for i in told['haro']:
        bad = [f'{t} FAIL ({told[t][i][1]} -- said {told[t][i][2][:600]!r})' for t, _ in builds if not told[t][i][0]]
        if not bad and len(builds) == 2 and told['haro'][i][2] != told['checked'][i][2]:
            bad = [f'FAIL (the two builds differ: {told["haro"][i][2][:200]!r} / {told["checked"][i][2][:200]!r})']
        if bad:
            failed += 1
            print(f'  {i} FAIL  {what.get(i, "")}  -- ' + '; '.join(bad))
    if skipped:
        print('  NOT RUN, no logic engine at STZ_ENGINE_DIR: ' + ', '.join(skipped))
    if none and not ONLY:
        print('  NOT RUN, the shared refusals: ' + none)
    left = [c[0] for c in both or [] if c[1] not in NAMES]
    n = len(told['haro']) + again
    print(f'v0.108: {n - failed} of {n} pass on {" and ".join(t for t, _ in builds)} ({len(cases)} cases, {len(asked)} shared with the engine'
          + (f'; {len(left)} of the shared file say nothing of rules or are the engine\'s own text form: {", ".join(left)}' if left else '') + ')')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
