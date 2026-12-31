"""U5 of doc/RUST.md: the checker, asked of haro v0.103 (Zig) and of the Rust program: `haro check` in each of its forms, the hook an assistant
runs, the facts of a unit, and `haro census`: the same words, the same end.

  python -I spike/rust/u5/checking.py --zig        what the Zig program answers, asked twice, kept once for its build
  python -I spike/rust/u5/checking.py              the Rust program on both builds against those answers
        --kind rules,unit,...       these kinds alone (KINDS below)
        --name <words>              the programs whose name matches, with the first place where the two part
        --build fast | checked      one build alone
        --plant                     one answer of each kind is changed: each kind must fail
        --with <name>               a build with plants, and the protection it switches off (plants.py asks this)
        --seen                      the rules and the closing words of a report, and how many answers of the Zig program name each

It is u4/commanding.py with other sequences: a sequence is runs of haro in one folder made for it, and its answer what each run wrote.
What `haro census` says of the compiler's own memory, times and tables is each program's own, and is not compared (OWN below); and the natives it finds
called as often as each other are compared in the order of their letters.
"""
import collections
import glob
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def beside(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# haro v0.103 as repaired: the words of haro/bare-name in memory that outlives them (HF-222), the memory library's repair (HF-221), and one error, not
# three, for a file that could not be read past a `()` (HF-226)
AS_REPAIRED = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), 'runtime', 'v103x')
os.environ.setdefault('HARO_ZIG', os.path.join(AS_REPAIRED, 'inst-fast', 'bin', 'haro.exe'))
os.environ.setdefault('HARO_ZIG_CHECKED', os.path.join(AS_REPAIRED, 'inst-safe', 'bin', 'haro.exe'))
u4 = beside('commanding', os.path.join(os.path.dirname(HERE), 'u4', 'commanding.py'))
written = beside('written', os.path.join(HERE, 'written.py'))
u3, S, Sequence, ROOT, bytes_of = u4.u3, u4.S, u4.Sequence, u4.ROOT, u4.bytes_of
u4.FIX = FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
u4.WORK = u3.WORK = os.path.join(ROOT, 'runtime', 'rust', 'u5')
u4.AT = AT = os.path.join(u4.WORK, 'at')
ZIG_SOURCE = os.path.join(ROOT, 'vm', 'src')

# the flags a report takes; Serve and IsSafe are the names the rungs' own cases give
FULL = ['--all', '--advise', '--listeners=Serve,Listen,rpp_http_listen', '--validators=IsSafe,Validated']


def asks(f, cwd='', env=None, census=False):
    """one program, checked in each form"""
    env = env or {}
    runs = [S.run('check', f, cwd=cwd, env=env), S.run('check', f, *FULL, cwd=cwd, env=env), S.run('check', f, '--closed', '--advise', cwd=cwd, env=env),
            S.run('check', f, '--facts', cwd=cwd, env=env)]
    return runs + ([S.run('census', f, '--natives', '--all', cwd=cwd, env=env)] if census else [])


# ---- the programs

def of_zig_tests():
    """the programs written in the checker's own tests, each for one rule: as a .ring file, whose rules most are, and as a .haro one"""
    out = []
    for src in ('check.zig', 'types.zig', 'universe.zig', 'facts.zig'):
        text = bytes_of(os.path.join(ZIG_SOURCE, src)).decode('utf-8')
        for m in re.finditer(r'(?ms)^test "([^"\n]*)" \{\n(.*?)^\}', text):
            pieces = re.findall(r'(?m)(?:^[ \t]*\\\\.*\n)+', m[2])
            for i, p in enumerate(pieces):
                prog = ''.join(re.sub(r'^[ \t]*\\\\', '', line) + '\n' for line in p.splitlines())
                for ext in ('.ring', '.haro'):
                    out.append(Sequence('rules', '%s/%s%s%s' % (src[:-4], re.sub(r'[^\w]+', '-', m[1])[:70], '-%d' % (i + 1) if i else '', ext),
                                        {'p' + ext: prog.encode()}, asks('p' + ext, census=True), 30))
    return out


def by_hand():
    out = of_zig_tests()
    for n, (files, steps) in written.all_of_them(S, asks).items():
        out.append(Sequence('rules', n, {f: t if isinstance(t, bytes) else t.encode('utf-8') for f, t in files.items()}, steps, 30))
    return out


def units():
    """every program of the rungs, of the port, of the site and of U3, with all it loads"""
    return [Sequence('unit', p.name, p.files, asks(p.args[0], p.cwd, census=True), 60) for p in u4.of_programs(False) if p.kind != 'grid']


def declared():
    """the programs that load a declaration: the check has their courts forged, as a run has"""
    return [Sequence('declared', p.name, p.files, [S.run('check', p.args[0], cwd=p.cwd), S.run('check', p.args[0], '--facts', cwd=p.cwd)], 60) for p in u4.of_programs(True)]


def of_cases():
    """every code file written in the fixtures of a rung, asked by its case or not, and the files of a case each checked alone"""
    out, had = [], set()
    for f in sorted(glob.glob(os.path.join(ROOT, 'spike', 'v*', 'fixtures.json')), key=lambda f: int(re.search(r'v(\d+)', os.path.basename(os.path.dirname(f)))[1])):
        d = json.load(open(f, encoding='utf-8'))
        for c in d.get('cases', []) if isinstance(d, dict) else []:
            if not isinstance(c, dict) or 'id' not in c:
                continue
            files = {n: t.encode('utf-8') for n, t in c.get('files', {}).items() if isinstance(t, str)} if isinstance(c.get('files'), dict) else {}
            if isinstance(c.get('program'), str):
                files.setdefault('main.haro', c['program'].encode('utf-8'))
            for n in sorted(files):
                what = repr((n, sorted(files.items())))
                if n.lower().endswith(u3.CODE) and what not in had and '..' not in n and ':' not in n:
                    had.add(what)
                    out.append(Sequence('case', '%s/%s-%s' % (os.path.basename(os.path.dirname(f)), c['id'], n.replace('/', '-')), files, asks(n), 30))
    return out


# a load that names a full path reads a file of this machine, which changes under the comparison
FULL_PATH = re.compile(rb'(?im)^[ \t]*load[ \t]+["\'][ \t]*(?:[a-z]:|[\\/])')
# and one that climbs three folders is looked for from haro's own folder too, where runtime/engine stands beside one build and not the other
CLIMBS = re.compile(rb'(?im)^[ \t]*load[ \t]+["\'][ \t]*\.\./\.\./\.\./engine/')


def alone():
    """one in three of U1's corpus, each file with nothing it loads beside it"""
    out, full, climbs, declarations = [], [], [], 0
    at = os.path.join(ROOT, 'runtime', 'rust', 'u1', 'corpus')
    for i, f in enumerate(sorted(f for ext in u3.CODE for f in glob.glob(os.path.join(at, '**', '*' + ext), recursive=True))):
        if i % 3 == 0:
            name = os.path.relpath(f, at).replace('\\', '/')
            # a declaration is no program: the Zig program reads one named to it through the grammar and the lift, which go (D116)
            if f.endswith('.haro') and u3.is_declaration(bytes_of(f)):
                declarations += 1
                continue
            if FULL_PATH.search(bytes_of(f)):
                full.append(name)
                continue
            if CLIMBS.search(bytes_of(f)):
                climbs.append(name)
                continue
            out.append(Sequence('alone', name, {'p' + f[-5:]: f}, [S.run('check', 'p' + f[-5:], *FULL)], 60))
    print('  left out of alone: %d declarations, which are no programs; %d files that load one by a full path of this machine: %s and the rest; '
          '%d that load ../../../engine: %s and the rest' % (declarations, len(full), ', '.join(full[:3]), len(climbs), ', '.join(climbs[:3])))
    return out


def on_top():
    """a program checked on its library kept, and after that library was changed"""
    out = []
    for s in u4.on_top():
        lib, f, cwd = s.steps[0][1][1], s.steps[1][1][0], s.steps[1][2]
        env = {'HARO_PATH': '1'}
        out.append(Sequence('onto', s.name, s.files, [S.run('prefix', lib, cwd=cwd), S.run('check', f, cwd=cwd, env=env), S.run('check', f, '--advise', '--closed', cwd=cwd, env=env),
                                                      S.run('check', f, '--all', cwd=cwd, env=env)], 60))
    return out


def hooks():
    """the cases of v0.101, each in the folder it is run in: `<case>` in what a case gives is that folder"""
    out = []
    for c in json.load(open(os.path.join(ROOT, 'spike', 'v101', 'fixtures.json'), encoding='utf-8'))['cases']:
        if c.get('args', [])[:2] != ['check', '--hook'] or not isinstance(c.get('files'), dict):
            continue
        d, slashes = os.path.join(AT, 'hook', c['id']), c.get('path_form') == 'slashes'

        def placed(x):
            if isinstance(x, str) and x.startswith('<case>'):
                x = os.path.join(d, *[y for y in x[6:].split('/') if y])
                return x.replace('\\', '/') if slashes else x
            return {k: placed(y) for k, y in x.items()} if isinstance(x, dict) else [placed(y) for y in x] if isinstance(x, list) else x
        given = json.dumps(placed(c['input']), ensure_ascii=bool(c.get('ascii'))) if 'input' in c else c['stdin_text'].replace('<case>', d) if 'stdin_text' in c else ' ' * c.get('stdin_spaces', 0)
        out.append(Sequence('hook', c['id'], {n: t.encode(how) for w, how in (('files', 'utf-8'), ('files_latin1', 'latin-1')) for n, t in c.get(w, {}).items()}, [S.run(*c['args'], stdin=given.encode('utf-8'))], 60))
    for n, (files, words) in written.HOOKS.items():
        d = os.path.join(AT, 'hook', n).replace('\\', '\\\\')
        out.append(Sequence('hook', n, {f: t.encode('utf-8') for f, t in files.items()}, [S.run('check', '--hook', stdin=words.replace('<case>', d).encode('utf-8'))], 60))
    return out


def library():
    """Softanza's base checked whole, its facts and its census; then tests of it, checked on the library kept"""
    ps = u3.of_library(lambda *a: None)
    if not ps:
        return []
    tests = ps[0].files['../']
    base = os.path.dirname(tests)
    env = {'HARO_PATH': '1'}
    names = sorted(os.path.relpath(f, tests).replace('\\', '/') for f in glob.glob(os.path.join(tests, 'string', '*narrated.ring')))[:12]
    return [Sequence('library', 'whole', {'../': tests}, [S.run('check', 'stzBase.ring', *FULL, cwd=base), S.run('check', 'stzBase.ring', '--facts', cwd=base),
                                                         S.run('census', 'stzBase.ring', '--natives', '--all', cwd=base)], 900),
            Sequence('library', 'tests', {'../': tests}, [S.run('prefix', '../stzBase.ring', cwd=tests)] + [S.run('check', n, '--advise', cwd=tests, env=env) for n in names], 900)]


KINDS = {'rules': by_hand, 'hook': hooks, 'case': of_cases, 'declared': declared, 'onto': on_top, 'unit': units, 'alone': alone, 'library': library}
u4.KINDS = KINDS

# what a census says of the compiler that made it
OWN = re.compile(rb'(?m)^(?:arena: |phases: |lift: |scans: |arena by phase |built: |commonest small requests: |asked by size: |asked for: |census phases: |collect: ).*\n')
COMMIT = re.compile(rb'("checker": \{"name": "haro", "commit": ")[^"]*')
before = u4.same


# natives called as often as each other: the Zig program lists them as its table of names holds them, which is no order
NATIVES = re.compile(rb'(?m)(?:^native: +(\d+) .*\n)(?:^native: +\1 .*\n)+')


def same(b, exe):
    b = COMMIT.sub(rb'\1C', OWN.sub(b'', before(b, exe)))
    return NATIVES.sub(lambda m: b''.join(sorted(m[0].splitlines(True))), b)


u4.same = same


def seen(ss):
    """each rule the checker can name and each closing line of a report, with how many answers of the Zig program hold it"""
    source = {f: bytes_of(os.path.join(ZIG_SOURCE, f)).decode('utf-8') for f in ('check.zig', 'types.zig', 'universe.zig', 'haro.zig')}
    live = {f: re.split(r'(?m)^test "', t)[0] for f, t in source.items()}
    rules = sorted({m for t in live.values() for m in re.findall(r'"(haro/[a-z-]+)"', t)})
    n = collections.Counter()
    kept = u3.Kept()
    for kind in dict.fromkeys(s.kind for s in ss):
        for name, (_, a, how) in kept.of(kind).items():
            text = b'\n'.join(r[0] + r[1] for r in a[0])
            n.update(r for r in rules + FIX['said'] if r.encode('utf-8') in text)
    for r in rules + FIX['said']:
        print('%6d  %s' % (n[r], r))
    silent = [r for r in rules + FIX['said'] if not n[r] and r not in FIX['not_reached']]
    print('every rule and every closing line is in an answer' if not silent else 'IN NO ANSWER: ' + '; '.join(silent))
    return 1 if silent else 0


def main():
    if '--seen' in sys.argv:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        return seen(u4.asked(None))
    os.makedirs(AT, exist_ok=True)
    return u4.main()


if __name__ == '__main__':
    sys.exit(main())
