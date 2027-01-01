"""Haro v0.108 (HARO-RULES-01, D99, D154): every case of v108/fixtures.json on haro and on its checked build, the same bytes on both; then the refusals
that Haro's court and the logic engine's share, read where the engine's desk keeps them (`shared` names the commit), each carried into a declaration.

A `meta` case is a declaration given to the meta-court: admitted, or refused by the code and at the line the fixture names. A `run` case is a program:
it passes when every `has` is in what it says, no `lacks` is, and it ends as the fixture says. The cases that ask the logic engine are NOT RUN, by name,
where STZ_ENGINE_DIR names none, and the shared ones where no stzlib is at $STZLIB.

  python spike/v108/court.py                  haro and the checked build as paths.py finds them (HARO_VM, HARO_TWIN)
  python spike/v108/court.py --vm X.exe       one build only;   --only ID,ID  those cases
  python spike/v108/court.py --plant          the guard's own plant: one fixture doctored, so the court must fail
"""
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
    env.update(HARO_NOIMAGE='1', HARO_HOME=SPIKE)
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
        write(d, {**{n + '.txt': t for n, _, t in some}, 'all.txt': '\n'.join(n + '.txt' for n, _, _ in some)})
        said = start(exe, [os.path.join(HERE, 'engine_cases.haro'), 'all.txt', LIBRARY], d)[1]
        got = dict(re.findall(r'^(\S+)\.txt\|(\S+)$', said, re.M))
        for n, verdict, _ in some:
            if got.get(n) != verdict:
                out[n] = (False, f'the engine: {got.get(n)}, not {verdict}' + ('' if got else ' -- ' + said[:200]), out[n][2])
    return out


def main():
    cases = [c for c in FX['cases'] if not ONLY or c['id'] in ONLY]
    if PLANT:
        next(c for c in cases if c['id'] == 'P01')['has'] = ['- paris']
    skipped = []
    if not HAS_ENGINE:
        skipped = [c['id'] for c in cases if c['kind'] == 'run' and c['id'] not in ('P16', 'P17', 'P20', 'P26', 'P27')]
        cases = [c for c in cases if c['id'] not in skipped]
    both, none = (None, 'left out by --only') if ONLY else shared_cases()
    asked = [c for c in both or [] if c[1] in NAMES]
    builds = [('haro', VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins()))
    told = {}
    for tag, exe in builds:
        base = os.path.join(WORK, tag)
        shutil.rmtree(base, ignore_errors=True)
        os.makedirs(base)
        with ThreadPoolExecutor(4) as pool:
            told[tag] = {i: (not why, why, said.replace(base.replace('\\', '/'), '<here>').replace(base, '<here>')) for i, why, said in pool.map(lambda c: run_case(exe, base, c), cases)}
        told[tag].update({'shared:' + n: (ok, why, said) for n, (ok, why, said) in shared(exe, base, asked).items()} if asked else {})
    failed = 0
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
    n = len(told['haro'])
    print(f'v0.108: {n - failed} of {n} pass on {" and ".join(t for t, _ in builds)} ({len(cases)} cases, {len(asked)} shared with the engine'
          + (f'; {len(left)} of the shared file say nothing of rules or are the engine\'s own text form: {", ".join(left)}' if left else '') + ')')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
