"""U3 of doc/RUST.md: every program run by haro v0.103 (Zig) and by the Rust program, the same words, the same end, the same files.

  python -I spike/rust/u3/running.py --left       which generated calls stop the Zig program, into left.json (a few minutes; after a change of grid.py)
  python -I spike/rust/u3/running.py --zig        what the Zig program answers, asked twice, kept once for its build (two minutes)
  python -I spike/rust/u3/running.py              the Rust program on both builds against those answers
        --kind rung,case,grid,...  these programs alone (fixtures.json, `kinds`)
        --name <words>             the programs whose name matches, with the first place where the two part
        --build fast | checked     one build alone
        --plant                    one answer of each kind is changed: each kind must fail
        --with <name>              a build with plants, and the protection of the machine it switches off (plants.py asks this)

A program runs in a folder of its own, made for the run and removed after it, at the same path for every build. Its answer is what it wrote on
the standard output and on the standard error, the number it ended with, and every file it made, changed or removed. A program whose answer
differs from the kept one is asked of the Zig program again: what changes from one day to the next is no difference.
"""
import collections
import contextlib
import functools
import importlib.util
import json
import msvcrt
import os
import pickle
import re
import shutil
import subprocess
import sys
import tarfile
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))


def beside(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


u1 = beside('reading', os.path.join(os.path.dirname(HERE), 'u1', 'reading.py'))
grid = beside('grid', os.path.join(HERE, 'grid.py'))
serving = beside('serving', os.path.join(HERE, 'serving.py'))
ROOT, OUT, sha = u1.ROOT, u1.OUT, u1.sha
# v0.103 with the repair of 2026-12-29 (HF-217): U1 and U2 read v0.103 as it was, whose reading and compiling are the same
ZIG = os.environ.get('HARO_ZIG', os.path.join(ROOT, 'runtime', 'v103x', 'inst-fast', 'bin', 'haro.exe'))
ZIG_CHECKED = os.environ.get('HARO_ZIG_CHECKED', os.path.join(ROOT, 'runtime', 'v103x', 'inst-safe', 'bin', 'haro.exe'))
WORK = os.path.join(ROOT, 'runtime', 'rust', 'u3')
AT = os.path.join(WORK, 'at')
LEFT = os.path.join(HERE, 'left.json')
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
BUILDS = {'fast': os.path.join(OUT, 'release', 'haro.exe'), 'checked': os.path.join(OUT, 'checked', 'haro.exe')}
ENGINE = os.environ.get('STZ_ENGINE_DIR', 'C:\\haro-engine')
ENV = {k: v for k, v in os.environ.items() if not k.upper().startswith('HARO_')}
ENV.update(HARO_NOIMAGE='1', HARO_HOME=os.path.join(ROOT, 'spike'), STZ_ENGINE_DIR=ENGINE)
CODE = ('.haro', '.ring')
LOAD = re.compile(rb'''(?im)^[ \t]*load[ \t]*["'`]([^"'`\n]+)["'`]''')

Program = collections.namedtuple('Program', 'kind name files args cwd env stdin limit')


def program(kind, name, files, args, cwd='', env=None, stdin=b'', limit=30):
    """`files`: a name in the folder -> its bytes, or the path of the file to copy"""
    return Program(kind, name, files, args, cwd, env or {}, stdin, limit)


# ---- the programs

def is_declaration(b):
    for line in b.splitlines():
        s = line.strip()
        if s and not s.startswith(b'--'):
            return s.split()[0] == b'DEFINE'
    return False


def bytes_of(f):
    if isinstance(f, bytes):
        return f
    with open(f, 'rb') as h:
        return h.read()


def judges(files, name, seen=None):
    """whether a program loads a declaration, so that a run of it forges a court first: U4's"""
    seen = seen if seen is not None else set()
    if name in seen:
        return False
    seen.add(name)
    if name in files:
        b = bytes_of(files[name])
    else:
        home = os.path.join(ROOT, 'spike', os.path.basename(name))
        if not os.path.isfile(home):
            return False
        b = bytes_of(home)
    if is_declaration(b):
        return True
    return any(judges(files, os.path.normpath(os.path.join(os.path.dirname(name), m.decode('utf-8', 'replace'))).replace('\\', '/'), seen) for m in LOAD.findall(b))


@functools.lru_cache(None)
def tracked():
    """every tracked file, and this comparison's own programs before they are committed: asked of git once, since each start of it costs"""
    def ask(*how):
        return subprocess.run(['git', '-C', ROOT, 'ls-files', '-z', *how], capture_output=True, check=True).stdout.decode().split('\0')
    return sorted(set(ask() + ask('-o', '--exclude-standard', '--', 'spike/rust/u3')))


def folder(rel, exts=None):
    """the tracked files of a folder, name -> path"""
    names = [n for n in tracked() if n.startswith(rel + '/')]
    return {n[len(rel) + 1:]: os.path.join(ROOT, *n.split('/')) for n in names if n and (exts is None or n.endswith(exts))}


def of_rungs(tell):
    """every program file of the rungs, of the port and of the site, in a copy of its folder"""
    out, later = [], []
    tops = sorted({'/'.join(n.split('/')[:2]) for n in folder('spike', CODE) for n in ['spike/' + n] if re.match(r'spike/(v|p)\d+/', n)},
                  key=lambda t: (t[6], int(re.search(r'\d+', t)[0]))) + ['port/cases', 'site/examples', 'spike/rust/u0', 'spike/rust/u3/cases']
    for top in tops:
        files = folder(top)
        given = {}
        if top + '/fixtures.json' and os.path.exists(os.path.join(ROOT, top, 'fixtures.json')):
            for c in json.load(open(os.path.join(ROOT, top, 'fixtures.json'), encoding='utf-8')).get('cases', []):
                if isinstance(c, dict) and isinstance(c.get('file'), str):
                    said = c.get('input', '') if isinstance(c.get('input', ''), str) else ''
                    said += ''.join(s[1] for s in c.get('steps', []) if isinstance(s, list) and s[0] == 'send')
                    given[c['file']] = (said.encode(), [a for a in c.get('args', []) if isinstance(a, str)])
        if top == 'spike/rust/u3/cases' and 'about.json' in files:
            for n, a in json.loads(bytes_of(files['about.json'])).items():
                given[n] = (a.get('stdin', '').encode(), a.get('args', []), a.get('env', {}))
        kind = 'hand' if top.startswith('spike/rust') else 'site' if top.startswith('site') else 'rung'
        for n in sorted(files):
            if not n.endswith(CODE) or is_declaration(bytes_of(files[n])):
                continue
            if judges(files, n):
                later.append(top + '/' + n)
                continue
            said, args, env = (given.get(n, (b'', [])) + ({},))[:3]
            near = os.path.dirname(n)
            out.append(program(kind, '%s/%s' % (top.replace('spike/', '').replace('rust/u3/cases', 'hand').replace('rust/', ''), n), files, [os.path.basename(n)] + args, near, env, said))
    tell('programs that load a declaration, which are U4\'s', later)
    return out


ELSEWHERE = False  # the programs are gathered for another system too (u6/away.py)


def of_cases(tell):
    """every run of a program written in a rung's fixtures"""
    out, later, other = [], [], collections.Counter()
    for v in range(36, 104):
        f = os.path.join(ROOT, 'spike', 'v%d' % v, 'fixtures.json')
        if not os.path.exists(f) or v in (90, 100):  # the setting of a program's blanks; a page's program in the browser
            continue
        for c in json.load(open(f, encoding='utf-8')).get('cases', []):
            if 'files' not in c and 'program' not in c or not isinstance(c.get('files', {}), dict):
                continue
            files = {n: t.encode('utf-8') for n, t in c.get('files', {}).items() if isinstance(t, str)}
            if 'program' in c:
                files.setdefault('main.haro', c['program'].encode('utf-8'))
            runs = c.get('runs') or [c.get('args') or ['main.haro']]
            if c.get('on', 'windows') not in ('windows', None) and not (ELSEWHERE and c['on'] == 'linux'):
                other['on ' + str(c['on'])] += 1
                continue
            for i, r in enumerate(runs):
                r = [str(a) for a in (r if isinstance(r, list) else r.get('args', []) if isinstance(r, dict) else [r])]
                cwd = c.get('cwd') or ''
                name = (cwd + '/' + r[0]).lstrip('/') if r else ''
                label = 'v%d/%s%s' % (v, c['id'], '' if len(runs) == 1 else '-%d' % (i + 1))
                if not r or not r[0].endswith(CODE) or is_declaration(files.get(name, b'')):
                    other[r[0] if r and not r[0].endswith(CODE) else 'a declaration'] += 1
                elif judges(files, name):
                    later.append(label)
                else:
                    env = {k: str(x) for k, x in c.get('env', {}).items()}
                    if env.get('HARO_PARSER') == 'old':
                        other['the parser of before'] += 1
                        continue
                    out.append(program('case', label, files, r, cwd, env, (c.get('stdin') or c.get('stdin_text') or c.get('input') or '').encode() if not isinstance(c.get('input'), dict) else b''))
    tell('runs of a program that loads a declaration, which are U4\'s', later)
    tell('runs of another command than a program, which are U4\'s and U5\'s', ['%s x%d' % x for x in other.most_common()])
    return out


def of_grid(tell):
    left = json.load(open(LEFT, encoding='utf-8')) if os.path.exists(LEFT) else {}
    out = []
    for name, (haro, arity, body, shown) in grid.asked().items():
        no = left.get(name, {})
        skips = grid.broken(name, arity)
        skips += [tuple(s) for why in ('crash', 'undefined', 'no end', 'ends') for s in no.get(why, []) if tuple(s) not in skips]
        files = {name: grid.program(haro, arity, body, skips, shown).encode()}
        out.append(program('grid', name, files, [name]))
        for s in no.get('ends', []):
            files = {name: grid.program(haro, arity, body, (), shown, s).encode()}
            out.append(program('grid', '%s@%s' % (name, '-'.join(map(str, s))), files, [name]))
    tell('kinds of calls left out: those that stop the Zig program, those that stop its checked build alone, those with no end', [
        '%s x%d' % (why, sum(len(n.get(why, [])) for n in left.values())) for why in ('crash', 'undefined', 'no end')])
    for name, files in grid.uncaught().items():
        out.append(program('raise', name, {n: t.encode() for n, t in files.items()}, ['main' + name[-5:]]))
    return out


def of_serving(tell):
    out = []
    for i, (name, (ext, words, sends)) in enumerate(serving.SERVED.items()):
        port = 28431 + i
        p = program('served', name, {'main' + ext: words.replace('{PORT}', str(port)).encode()}, ['main' + ext])
        out.append(p._replace(stdin=(port, sends)))
    return out


def of_courts(tell):
    """the forge on each declaration, the meta-court on each declaration of the rungs' fixtures, and each forged court on its sentences"""
    home = {n: p for n, p in folder('spike').items() if '/' not in n}
    out = []
    code = {n: p for n, p in home.items() if n.endswith('.haro')}
    for n in sorted(code):
        if is_declaration(bytes_of(code[n])):
            also = {n.replace('\\', '/'): p for n, p in folder('spike').items() if n.endswith('.json') and n.count('/') == 1}
            out.append(program('forge', n, dict(code, **also, **{'out/keep.txt': b'kept\n'}), ['forge.haro', n, 'out']))
    for v in range(2, 41):
        for f in ('fixtures.json', 'meta_fixtures.json'):
            f = os.path.join(ROOT, 'spike', 'v%02d' % v, f)
            if os.path.exists(f):
                d = json.load(open(f, encoding='utf-8'))
                for c in (d.get('accepts') or []) + (d.get('rejects') or []):
                    if isinstance(c, dict) and 'source' in c:
                        more = {k: t.encode() for k, t in c.get('files', {}).items()}
                        out.append(program('meta', 'v%d/%s' % (v, c['id']), dict(code, **more, **{'judged.haro': c['source'].encode()}), ['haro.haro', 'judged.haro']))
    said = {'tontine.z': 'z'}
    exts = {'.machine': 'machine', '.a': 'a', '.f': 'f', '.bank': 'bank', '.clinic': 'clinic', '.door': 'door', '.grant': 'grants', '.ledger': 'ledger', '.z': 'z', '.n': 'n',
            '.panel': 'panel', '.notice': 'notice', '.medium': 'medium', '.fleet': 'fleet', '.v': 'stzv'}
    every, later = folder('spike'), []
    for n, p in sorted(every.items()):
        court = said.get(n) or exts.get(os.path.splitext(n)[1])
        if not court or n.startswith('rust') or court + '_court.haro' not in code:
            continue
        if judges(code, court + '_court.haro'):  # its library loads a declaration, as the letter N's loads doors.haro
            later.append(n)
            continue
        near = {m: q for m, q in every.items() if os.path.dirname(m) == os.path.dirname(n) and not m.endswith('.haro')}
        for verb in ('check', 'world', 'diagnose', 'narrate'):
            out.append(program('court', '%s-%s' % (n, verb), dict(code, **near), [court + '_court.haro', verb, n]))
    tell('sentences whose court loads a declaration itself (U4)', later)
    return out


def of_library(tell):
    """tests of Softanza's library that show no window and serve no page, some of each folder, at the commit U2's corpus names"""
    libs = [d for d in os.listdir(os.path.join(ROOT, 'runtime', 'rust', 'u2')) if re.fullmatch(r'lib-[0-9a-f]+', d)]
    if len(libs) != 1:
        tell('Softanza\'s library: no copy of it, run spike/rust/u2/compiled.py --gather', [])
        return []
    at = os.path.join(ROOT, 'runtime', 'rust', 'u2', libs[0])
    tests = os.path.join(at, 'libraries', 'stzlib', 'base', 'test')
    if not os.path.isdir(tests):
        tar = os.path.join(WORK, 'tests.tar')
        subprocess.run(['git', '-C', os.path.join(os.path.dirname(ROOT), 'stzlib'), 'archive', '--format=tar', '-o', tar, libs[0][4:], '--',
                        ':(glob)libraries/stzlib/base/test/**/*.ring', ':(glob)libraries/stzlib/base/test/**/*.haro'], check=True)
        with tarfile.open(tar) as t:
            t.extractall(at, filter='data')
        os.remove(tar)
    no = re.compile(rb'(?i)stzwindow|serve|listen|random|tui_|console|sleep|clock|now\(|today|camera|micro|speaker|sound|play|\bclass\b.*\n|_dir|write\(|filename')
    taken, bundles = collections.Counter(), [[] for _ in range(FIX['library']['programs'])]
    for d, _, names in sorted(os.walk(tests)):
        for n in sorted(names):
            b = bytes_of(os.path.join(d, n)) if n.endswith('narrated.ring') and not n.startswith('_') and os.path.basename(d) in FIX['library']['folders'] else b'class\n'
            rel = os.path.relpath(os.path.join(d, n), tests).replace('\\', '/')
            if taken[d] < FIX['library']['each'] and rel not in FIX['library']['without'] and not no.search(b) and len(re.findall(rb'(?im)^[ \t]*load\b', b)) == 2:
                taken[d] += 1
                bundles[sum(taken.values()) % len(bundles)].append((rel, b))
    return [program('library', 'tests-%d.ring' % (i + 1), {'../': tests, 'u3-tests-%d.ring' % (i + 1): bundle(b)}, ['u3-tests-%d.ring' % (i + 1)], tests, limit=400) for i, b in enumerate(bundles)]


def bundle(tests):
    """many tests as one program, since the library takes a minute to compile: what each says at its top stands in a try of its own, and
    its functions carry its number"""
    tops, funcs = [b'load "../stzBase.ring"', b'load "_narrated.ring"'], []
    for k, (name, b) in enumerate(tests):
        b = re.sub(rb'(?im)^[ \t]*(load\b.*|summary\(\).*|shutdown\(.*)$', b'', b.replace(b'\r\n', b'\n'))
        m = re.search(rb'(?im)^[ \t]*func[ \t]', b)
        top, rest = (b[:m.start()], b[m.start():]) if m else (b, b'')
        for f in {x.lower() for x in re.findall(rb'(?im)^[ \t]*func[ \t]+(\w+)', rest)}:
            top, rest = [re.sub(rb'(?i)(?<![\w.@$])' + f + rb'\b', lambda m: m.group(0) + b'_%d' % k, x) for x in (top, rest)]
        tops += [b'try', b'? "== %s"' % name.encode(), top.strip(b'\n'), b'catch', b'? "raised " + cCatchError', b'done']
        funcs.append(rest)
    return b'\n'.join(tops + [b'Summary()'] + funcs) + b'\n'


def programs(only=None, say=print):
    notes = []
    tell = lambda what, names: notes.append((what, names))
    of = [(of_rungs, 'rung site hand'), (of_cases, 'case'), (of_grid, 'grid raise'), (of_serving, 'served'), (of_courts, 'forge meta court'), (of_library, 'library')]
    all_ = [p for f, kinds in of if not only or set(only) & set(kinds.split()) for p in f(tell)]
    odd = {p.kind for p in all_} - set(' '.join(k for _, k in of).split())
    assert not odd, odd
    seen = collections.Counter(p.name for p in all_)
    assert max(seen.values()) == 1, [n for n, k in seen.items() if k > 1]
    if say:
        for what, names in notes:
            say('  not asked: %d %s%s' % (len(names), what, ': ' + ', '.join(names[:6]) + (', ...' if len(names) > 6 else '') if names else ''))
    return [p for p in all_ if not only or p.kind in only]


# ---- a run

def snapshot(d):
    out = {}
    for at, _, names in os.walk(d):
        for n in names:
            p = os.path.join(at, n)
            s = os.stat(p)
            out[os.path.relpath(p, d).replace('\\', '/')] = (s.st_size, s.st_mtime_ns)
    return out


def run(exe, p, limit=None, **more):
    """(the standard output, the standard error, the end, {a file: its bytes, or None when it went})"""
    env = dict(ENV, **p.env, **more)
    if '../' in p.files:  # the library's tests, in their place: thousands of files are not copied, and the program is asked for its words alone
        d, cwd, before = None, p.cwd, {}
        with open(os.path.join(cwd, p.args[0]), 'wb') as h:
            h.write(p.files[p.args[0]])
    else:
        d = os.path.join(AT, re.sub(r'[^\w.@-]', '-', p.name))
        shutil.rmtree(d, ignore_errors=True)
        for n, f in p.files.items():
            to = os.path.join(d, n)
            os.makedirs(os.path.dirname(to), exist_ok=True)
            if isinstance(f, bytes):
                with open(to, 'wb') as h:
                    h.write(f)
            else:
                shutil.copyfile(f, to)
        cwd = os.path.join(d, p.cwd)
        os.makedirs(cwd, exist_ok=True)
        before = snapshot(d)
    back = []
    try:
        if isinstance(p.stdin, tuple):
            *out, back = serving.serve(exe, p.args, cwd, env, *p.stdin)
            raise StopIteration
        r = subprocess.run([exe] + p.args, input=p.stdin, capture_output=True, cwd=cwd, env=env, timeout=limit or (LIMIT and exe != ZIG and min(LIMIT, p.limit)) or p.limit)
        out = (r.stdout, r.stderr, r.returncode)
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b'', e.stderr or b'', 'no end')
    except StopIteration:
        out = tuple(out)
    files = {'what was sent back, %d' % (i + 1): b for i, b in enumerate(back)}
    if d:
        after = snapshot(d)
        for n in sorted(set(before) | set(after)):
            if before.get(n) != after.get(n):
                files[n] = None if n not in after else bytes_of(os.path.join(d, n)) if after[n][0] < 1 << 20 else after[n][0]
        for _ in range(20):  # a file the program had open is let go a moment after its end
            shutil.rmtree(d, ignore_errors=True)
            if not os.path.exists(d):
                break
            time.sleep(0.05)
    return out + (files,)


@contextlib.contextmanager
def alone(kind):
    """a program runs at the same path every time, so two runs of one kind would share its folder: the second waits for the first"""
    with open(os.path.join(WORK, kind + '.turn'), 'a') as f:
        while True:
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(0.2)
        yield


def each(work, items, lanes=4):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(lanes) as ex:
        return list(ex.map(work, items))


# ---- what the Zig program answers

def died(a):
    return a[2] not in (0, 1) and b'Segmentation fault' in a[1] or b'panic:' in a[1] or b'thread ' in a[1] and a[2] == 3


def find_left():
    """the calls of the generated programs that the Zig program does not come back from, and those its checked build stops on, where the fast
    one answers what the machine had at hand; with --name, of the programs named alone"""
    asked = grid.asked()

    def one(name):
        haro, arity, body, shown = asked[name]
        no, skips = {}, grid.broken(name, arity)
        for exe, stops in ((ZIG, 'crash'), (ZIG_CHECKED, 'undefined')) if arity else ():
            while True:
                a = run(exe, program('grid', 'left-' + name, {name: grid.program(haro, arity, body, skips, shown).encode()}, [name]), limit=12)
                if a[2] == 0:
                    break
                at = re.findall(rb'(?m)^((?:\d+ ){%d})' % arity, a[0])
                if not at:
                    sys.exit('%s stopped before its first call: %r' % (name, (a[0] + a[1])[:300]))
                call = tuple(int(x) for x in at[-1].split())
                if call in skips:
                    sys.exit('%s stopped again on %s' % (name, call))
                skips.append(call)
                no.setdefault('no end' if a[2] == 'no end' else 'ends' if a[2] == 1 and not died(a) else stops, []).append(call)
                calls = sum(map(len, no.values()))
                if calls == (grid.N if arity == 1 else 4) and len(no.get('ends', [])) == calls and len(at) == 1:
                    return name, {}  # it never comes back, whatever it is given: one answer says so
                if calls > 250:
                    sys.exit('%s stops on more than 250 calls' % name)
        return name, no
    names = [n for n in asked if re.search(ONLY_NAME or '', n)]
    left = json.load(open(LEFT, encoding='utf-8')) if ONLY_NAME else {}
    for n, no in each(one, names):
        left.pop(n, None)
        if no:
            left[n] = no
    with open(LEFT, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{\n' + ',\n'.join(' %s: %s' % (json.dumps(n), json.dumps(left[n])) for n in sorted(left)) + '\n}\n')
    n = collections.Counter(why for no in left.values() for why, calls in no.items() for _ in calls)
    print('left.json: %d programs; %s' % (len(left), dict(n)))


class Kept:
    """the answers of one build of the Zig program, a file for each kind"""

    def __init__(self):
        self.d = os.path.join(WORK, 'zig-' + sha(bytes_of(ZIG))[:12])
        os.makedirs(self.d, exist_ok=True)

    def of(self, kind):
        f = os.path.join(self.d, kind + '.kept')
        return pickle.loads(zlib.decompress(bytes_of(f))) if os.path.exists(f) else {}

    def put(self, kind, answers):
        with open(os.path.join(self.d, kind + '.kept'), 'wb') as f:
            f.write(zlib.compress(pickle.dumps(answers), 1))


def key(p):
    """what a program is: a change of its files or of what it is given is another program"""
    files = [(n, sha(bytes_of(f))) for n, f in sorted(p.files.items()) if n != '../']
    return sha(repr((files, p.args, p.cwd, sorted(p.env.items()), p.stdin)).encode())


def ask_zig(ps):
    kept = Kept()
    by = collections.defaultdict(list)
    for p in ps:
        by[p.kind].append(p)
    for kind, its in by.items():
        with alone(kind):
            t = time.time()
            had = kept.of(kind)
            new = [p for p in its if had.get(p.name, (None,))[0] != key(p)]
            lanes = 2 if kind == 'library' else 4
            first = each(lambda p: run(ZIG, p), new, lanes)
            again = each(lambda p: run(ZIG, p), new, lanes)
            got = dict(had) if ONLY_NAME else {p.name: had[p.name] for p in its if p not in new} if len(new) < len(its) else {}
            for p, a, b in zip(new, first, again):
                got[p.name] = (key(p), a, 'the same' if a == b else 'another each time' if a[2] != 'no end' else 'no end')
            kept.put(kind, got)
            shy = [n for n, (_, a, how) in got.items() if how != 'the same']
            dead = [n for n, (_, a, how) in got.items() if how == 'the same' and died(a)]
            print('zig %-8s %5d programs, %d asked now, %.0f s; ended with %s%s%s' % (kind, len(got), len(new), time.time() - t,
                  dict(collections.Counter(str(a[2]) for _, a, _ in got.values()).most_common(5)),
                  '; %d answer another thing each time: %s' % (len(shy), ', '.join(shy[:12])) if shy else '', '; it dies on %d: %s' % (len(dead), ', '.join(dead[:12])) if dead else ''), flush=True)


# ---- the comparison

def text(b):
    return b.decode('utf-8', 'replace') if isinstance(b, bytes) else str(b)


def part(a, b):
    """the first place where two answers part, in words"""
    for what, x, y in (('the standard output', a[0], b[0]), ('the standard error', a[1], b[1])):
        if x != y:
            i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
            s = max(x.rfind(b'\n', 0, i) + 1, i - 200)
            before = x[max(0, s - 160):s]
            return '%s, byte %d\n   after %r\n     zig %r\n    rust %r%s' % (what, i, text(before)[-160:], text(x[s:i + 160]), text(y[s:i + 160]),
                                                                            '\n    ends: zig %s, rust %s' % (a[2], b[2]) if a[2] != b[2] else '')
    if a[2] != b[2]:
        return 'the end: zig %s, rust %s' % (a[2], b[2])
    for n in sorted(set(a[3]) | set(b[3])):
        if a[3].get(n, 0) != b[3].get(n, 0):
            return 'the file %s: zig %.200r, rust %.200r' % (n, a[3].get(n, 'untouched'), b[3].get(n, 'untouched'))


def compare(ps, builds, plant=False, show=3, **more):
    kept, bad = Kept(), collections.defaultdict(list)
    by = collections.defaultdict(list)
    for p in ps:
        by[p.kind].append(p)
    for kind, its in by.items():
        with alone(kind):
            have = kept.of(kind)
            lost = [p.name for p in its if have.get(p.name, (None,))[0] != key(p)]
            if lost:
                sys.exit('no answer of the Zig program for %d programs of %s (%s): run with --zig first' % (len(lost), kind, ', '.join(lost[:4])))
            out_ = [p.name for p in its if have[p.name][2] != 'the same' or died(have[p.name][1]) or have[p.name][1][2] == 'no end']
            if out_ and show is not None:
                print('  left out of %s, since the Zig program answers another thing each time, dies or does not end: %s' % (kind, ', '.join(out_[:12])))
            its = [p for p in its if p.name not in out_]
            if plant and its:
                n = its[len(its) // 2].name
                k, a, how = have[n]
                have[n] = (k, (a[0] + b'planted', a[1], a[2], a[3]), how)
            for tag, exe in builds:
                t = time.time()

                def one(p):
                    a, b = have[p.name][1], run(exe, p, **more)
                    if a != b and not plant:
                        a = run(ZIG, p)
                    return None if a == b else (p.name, a, b)
                out = [x for x in each(one, its, 2 if kind == 'library' else 4) if x]
                bad[kind] += [(tag,) + x for x in out]
                if show is not None:
                    print('%-8s %-8s %5d of %5d the same, %.0f s' % (kind, tag, len(its) - len(out), len(its), time.time() - t), flush=True)
                    for name, a, b in out[:show]:
                        print('  %s: %s' % (name, part(a, b)))
                    if len(out) > show:
                        print('  and %d more: %s' % (len(out) - show, ', '.join(x[0] for x in out[show:show + 40])))
            if len(its) < FIX['at_least'].get(kind, 1) and show is not None and not ONLY_NAME:
                bad[kind].append(('few', '%d programs, and %d are owed' % (len(its), FIX['at_least'].get(kind, 1)), None, None))
                print('  %s asks %d programs, under the %d of fixtures.json' % (kind, len(its), FIX['at_least'].get(kind, 1)))
    return bad


ONLY_NAME = None
LIMIT = None


def main():
    global ONLY_NAME, LIMIT
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = sys.argv[1:]

    def value(flag):
        if flag in args:
            i = args.index(flag)
            v = args[i + 1]
            del args[i:i + 2]
            return v
    kinds, ONLY_NAME, build, off, LIMIT = value('--kind'), value('--name'), value('--build'), value('--with'), float(value('--limit') or 0)
    u1.cap(3000)
    os.makedirs(AT, exist_ok=True)
    if '--left' in args:
        return find_left()
    ps = programs(kinds and kinds.split(','), None if ONLY_NAME else print)
    if ONLY_NAME:
        ps = [p for p in ps if re.search(ONLY_NAME, p.name)]
    if '--zig' in args:
        return ask_zig(ps)
    if off:
        bad = compare(ps, [('planted', os.path.join(OUT, 'release', 'examples', 'planted.exe'))], HARO_PLANT=off, **{k: v for k, v in os.environ.items() if k == 'HARO_SEEN'})
        return 1 if any(bad.values()) else 0
    builds = [(b, os.environ.get('HARO_RUST_' + b.upper(), BUILDS[b])) for b in ([build] if build else ['fast', 'checked'])]
    t = time.time()
    bad = compare(ps, builds, '--plant' in args, show=20 if ONLY_NAME else 3)
    n = sum(len(b) for b in bad.values())
    if '--plant' in args:
        silent = [k for k in {p.kind for p in ps} if not bad[k]]
        print('PLANT: ' + ('every kind noticed' if not silent else 'NOT NOTICED by ' + ', '.join(silent)))
        return 1 if silent else 0
    print('%d programs, %s, %d differences, %.0f s' % (len(ps), ' and '.join(b for b, _ in builds), n, time.time() - t))
    return 1 if n else 0


if __name__ == '__main__':
    sys.exit(main())
