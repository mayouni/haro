"""U1 of doc/RUST.md: every file of the corpus read and laid out by haro v0.103 (Zig) and by the Rust program, the same bytes.

  python -I spike/rust/u1/reading.py --gather      the corpus, copied once into runtime/rust/u1/corpus (fixtures.json says what is in it)
  python -I spike/rust/u1/reading.py --zig         what the Zig program answers, kept once as one hash a file (a few minutes)
  python -I spike/rust/u1/reading.py               the Rust program on both builds against those answers (about a minute)
        --only tree,fmt,dump,lift    these questions alone
        --plant                      one text of each question is given to Rust with a word more: each question must fail
        --with <name>                a build with plants, and the protection of the parser it switches off (plants.py asks this)

What the four questions are: fixtures.json, `asked`. A file whose answers differ is asked again of both programs, and the first line that
differs is shown; the two answers stay in runtime/rust/u1/diff.
"""
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WORK = os.path.join(ROOT, 'runtime', 'rust', 'u1')
CORPUS = os.path.join(WORK, 'corpus')
ZIG = os.environ.get('HARO_ZIG', os.path.join(ROOT, 'runtime', 'v103', 'inst-fast', 'bin', 'haro.exe'))
OUT = os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm')
RUST = [('the build', os.environ.get('HARO_RUST', os.path.join(OUT, 'release', 'examples', 'u1.exe'))),
        ('the checked build', os.environ.get('HARO_RUST_SAFE', os.path.join(OUT, 'checked', 'examples', 'u1.exe')))]
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
QUESTIONS = ['tree', 'fmt', 'dump', 'lift']
LANES = 4
ENV = dict(os.environ, HARO_NOIMAGE='1', HARO_HOME=os.path.join(ROOT, 'spike'))
for k in ('HARO_PARSER', 'HARO_P1_PLANT', 'HARO_LIFT_TRACE', 'HARO_PLANT'):
    ENV.pop(k, None)


def sha(b):
    return hashlib.sha256(b).hexdigest()


# ---- the corpus

def git(repo, *a, **k):
    return subprocess.run(['git', '-C', repo, *a], capture_output=True, **k).stdout


def of_main(repo, exts):
    """(path, bytes) of the files of a repository's origin/main, read from git and never checked out"""
    rows = [r.split(b'\t', 1) for r in git(repo, 'ls-tree', '-r', 'origin/main', 'libraries').split(b'\n') if r]
    rows = [(m.split()[2], p.decode('utf-8', 'replace').strip('"')) for m, p in rows if os.path.splitext(p.strip(b'"'))[1].decode() in exts]
    out = git(repo, 'cat-file', '--batch', input=b'\n'.join(h for h, _ in rows) + b'\n')
    at = 0
    for h, p in rows:
        end = out.index(b'\n', at)
        n = int(out[at:end].split()[2])
        yield p, out[end + 1:end + 1 + n]
        at = end + 2 + n


def tracked(repo):
    for f in git(repo, 'ls-files', '-z', '*.haro').decode('utf-8', 'replace').split('\0'):
        p = os.path.join(repo, f)
        if f and os.path.isfile(p):
            yield f, open(p, 'rb').read()


TOKEN = re.compile(rb'[A-Za-z_0-9$@]+|"[^"\n]*"|[^\sA-Za-z_0-9$@]')
PUT = [b')', b']', b'}', b'(', b'[', b'{', b'"', b"'", b'end', b',', b'.', b':', b'=', b'to', b'else', b'maybe', b'func', b'def F()', b'record R',
       b'choice C', b'StartingAt: ', b'/*', b'if', b'catch e', b'within $a = 1', b'not', b'==', b'1.', b'++', b'print', b'case', b'again', b'of X']


def hurt(text, r):
    toks = [m.span() for m in TOKEN.finditer(text)]
    if len(toks) < 4:
        return text + b' )'
    i = r.randrange(len(toks) - 1)
    (a, b), (c, d) = toks[i], toks[i + 1]
    way = r.randrange(6)
    if way == 0:
        return text[:a] + text[b:]
    if way == 1:
        return text[:b] + b' ' + text[a:]
    if way == 2:
        return text[:a] + text[c:d] + text[b:c] + text[a:b] + text[d:]
    if way == 3:
        s = text.rfind(b'\n', 0, a) + 1
        e = text.find(b'\n', a) + 1 or len(text)
        return text[:s] + text[e:]
    if way == 4:
        return text[:b]
    return text[:a] + r.choice(PUT) + b' ' + text[a:]


def gather():
    home = os.path.dirname(ROOT)
    texts = {k: {} for k in ('haro', 'ring', 'hurt', 'case')}   # kind -> sha -> (from, bytes)
    lib = os.path.join(home, 'stzlib')
    for p, b in of_main(lib, ('.haro', '.ring')):
        texts['haro' if p.endswith('.haro') else 'ring'].setdefault(sha(b), ('stzlib:' + p, b))
    for name in sorted(os.listdir(home)):
        repo = os.path.join(home, name)
        if name == 'stzlib' or name.startswith('_') or not os.path.exists(os.path.join(repo, '.git')):
            continue
        for p, b in tracked(repo):
            texts['haro'].setdefault(sha(b), (name + ':' + p, b))
    small = sorted(h for h, (_, b) in texts['haro'].items() if 200 < len(b) < 12000)
    random.Random('u1').shuffle(small)
    for h in small[:800]:
        where, b = texts['haro'][h]
        for k in range(3):
            x = hurt(b, random.Random('%s:%d' % (h, k)))
            texts['hurt'].setdefault(sha(x), ('%s, damaged %d' % (where, k), x))
    p2 = json.load(open(os.path.join(ROOT, 'spike', 'p2', 'fixtures.json'), encoding='utf-8'))
    for c in p2['refusals'] + p2['keeps']:
        text = c.get('text')
        if 'deep' in c:
            text = 'print "BEFORE"\nprint ' + '(' * c['deep'] + '1' + ')' * c['deep'] + '\n'
        if 'chain' in c:
            text = 'print "BEFORE"\nprint ' + ' + '.join(['1'] * c['chain']) + '\n'
        texts['case'].setdefault(sha(text.encode()), ('p2:' + c['id'] + '.haro', text.encode()))
    for d in (os.path.join(ROOT, 'spike', 'p1', 'fixtures'), os.path.join(HERE, 'cases')):
        for n in sorted(os.listdir(d)):
            if n.endswith(('.haro', '.ring')):
                b = open(os.path.join(d, n), 'rb').read()
                texts['case'].setdefault(sha(b), (n, b))
    if os.path.isdir(CORPUS):
        shutil.rmtree(CORPUS)
    os.makedirs(CORPUS)
    rows = []
    for kind, of in texts.items():
        for i, (h, (where, b)) in enumerate(sorted(of.items(), key=lambda x: x[1][0])):
            name = '%s%05d%s' % (kind, i, '.ring' if where.endswith('.ring') else '.haro')
            open(os.path.join(CORPUS, name), 'wb').write(b)
            rows.append([name, where, h, len(b)])
    json.dump({'stzlib': git(lib, 'rev-parse', '--short', 'origin/main').decode().strip(), 'files': rows}, open(os.path.join(WORK, 'corpus.json'), 'w'), indent=0)


def corpus():
    c = json.load(open(os.path.join(WORK, 'corpus.json')))
    names = [r[0] for r in c['files']]
    count = {k: sum(n.startswith(k) for n in names) for k in FIX['at_least']}
    for k, least in FIX['at_least'].items():
        if count[k] < least:
            sys.exit('the corpus holds %d texts of `%s`, and %d are asked for' % (count[k], k, least))
    c['id'] = sha(json.dumps(c['files']).encode())[:12]
    print('corpus %s: %s; %.1f MB; stzlib %s' % (c['id'], ', '.join('%d %s' % (n, k) for k, n in count.items()), sum(r[3] for r in c['files']) / 1e6, c['stzlib']))
    return c


def asked(q, names):
    if q == 'tree':
        return [n for n in names if n.endswith('.haro')]
    if q == 'dump':
        return [n for n in names if not n.startswith('hurt')]
    if q == 'lift':
        return [n for n in names if n.endswith('.ring')]
    return names


# ---- what the Zig program answers

def lanes(work, parts):
    with ThreadPoolExecutor(LANES) as ex:
        out = {}
        for r in ex.map(work, parts):
            out.update(r)
        return out


def cut(names, n):
    return [names[i:i + n] for i in range(0, len(names), n)]


def zig(args, cwd=CORPUS, **env):
    return subprocess.run([ZIG] + args, capture_output=True, cwd=cwd, env=dict(ENV, **env), stdin=subprocess.DEVNULL, timeout=900)


def zig_tree(part):
    lst = os.path.join(WORK, 'zig', 'tree-' + part[0] + '.list')
    open(lst, 'w', newline='\n').write('\n'.join(part) + '\n')
    r = zig(['twin', '--own', '--list', lst])
    trees = re.split(rb'(?m)^(?=source_file |ERROR )', r.stdout)[1:]
    if len(trees) != len(part):
        if len(part) == 1:
            return {part[0]: 'died %d' % r.returncode}
        m = len(part) // 2
        return {**zig_tree(part[:m]), **zig_tree(part[m:])}
    return {n: sha(t) for n, t in zip(part, trees)}


def zig_fmt(part):
    d = os.path.join(WORK, 'zig', 'fmt-' + part[0])
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for n in part:
        shutil.copyfile(os.path.join(CORPUS, n), os.path.join(d, n))
    r = zig(['fmt', '--write'] + part, cwd=d)
    if r.returncode not in (0, 1):
        shutil.rmtree(d)
        if len(part) == 1:
            return {part[0]: 'died %d' % r.returncode}
        m = len(part) // 2
        return {**zig_fmt(part[:m]), **zig_fmt(part[m:])}
    said = {}
    for ln in re.split(rb'(?m)^(?=haro fmt: )', r.stderr):
        m = re.match(rb'haro fmt: (\S+?): (.*)', ln, re.S)
        if m:
            said[m.group(1).decode()] = m.group(2).strip().decode('utf-8', 'replace')
    out = {n: 'refused: ' + said[n] if n in said else sha(open(os.path.join(d, n), 'rb').read()) for n in part}
    shutil.rmtree(d)
    return out


def zig_dump(part):
    out = {}
    for n in part:
        r = zig(['dump', '--json', n])
        out[n] = sha(r.stdout) if r.returncode == 0 else 'died %d' % r.returncode
    return out


def zig_lift(part):
    root = 'root-' + part[0]
    d = os.path.join(WORK, 'zig', 'lift-' + part[0])
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for n in part:
        # alone: what a file loads is not here
        shutil.copyfile(os.path.join(CORPUS, n), os.path.join(d, n))
    open(os.path.join(d, root), 'w', newline='\n').write(''.join('load "%s"\n' % n for n in part))
    r = zig(['census', root], cwd=d, HARO_LIFT_TRACE='1')
    m = re.search(rb'(?m)^lift: (\d+ `not` site\(s\) in \d+ file\(s\), \d+ `catch e` bound, \d+ `within`/`using` block\(s\))', r.stdout)
    if not m:
        sys.exit('the census of %s gave no count of the lift: %r' % (part[0], r.stderr[-300:]))
    shutil.rmtree(d)
    lines = sorted(re.findall(rb'(?m)^lift: .*[\\/]([a-z]+\d+\.ring:\d+: .*?)\r?$', r.stderr))
    return {part[0]: [len(part), m.group(1).decode(), len(lines), sha(b'\n'.join(lines))]}


def zig_answers(c, fresh):
    f = os.path.join(WORK, 'zig-%s-%s.json' % (sha(open(ZIG, 'rb').read())[:12], c['id']))
    got = json.load(open(f)) if os.path.exists(f) else {}
    if not fresh:
        if set(got) != set(QUESTIONS):
            sys.exit('no answers of the Zig program for this corpus: run with --zig first')
        return got
    os.makedirs(os.path.join(WORK, 'zig'), exist_ok=True)
    names = [r[0] for r in c['files']]
    for q, work, size in (('tree', zig_tree, 150), ('lift', zig_lift, 400), ('fmt', zig_fmt, 200), ('dump', zig_dump, 60)):
        if q in got:
            continue
        t = time.time()
        got[q] = lanes(work, cut(asked(q, names), size))
        json.dump(got, open(f, 'w'), indent=0)
        dead = [n for n, a in got[q].items() if isinstance(a, str) and a.startswith('died')]
        print('zig %s: %d answers in %.0f s%s' % (q, len(got[q]), time.time() - t, '; the program died on %d: %s' % (len(dead), dead[:5]) if dead else ''), flush=True)
    return got


# ---- the comparison

def rust(exe, args, cwd=CORPUS):
    return subprocess.run([exe] + args, capture_output=True, cwd=cwd, env=ENV, stdin=subprocess.DEVNULL, timeout=900)


def rust_answers(exe, q, names, tag):
    d = os.path.join(WORK, 'lists')
    os.makedirs(d, exist_ok=True)

    def work(part):
        lst = os.path.join(d, '%s-%s-%s.list' % (tag, q, part[0]))
        open(lst, 'w', newline='\n').write('\n'.join(part) + '\n')
        r = rust(exe, [q, '--list', lst])
        if q == 'lift':
            m = re.search(rb'(?m)^count (.*)$', r.stdout)
            lines = sorted(re.findall(rb'(?m)^lift: (.*)$', r.stdout))
            return {part[0]: [len(part), m.group(1).decode() if m else 'nothing', len(lines), sha(b'\n'.join(lines))]}
        out = dict(ln.split('\t', 1) for ln in r.stdout.decode('utf-8', 'replace').split('\n') if '\t' in ln)
        if len(out) < len(part) and r.returncode:
            next_ = next(n for n in part if n not in out)
            out[next_] = 'died %d: %s' % (r.returncode, r.stderr.decode('utf-8', 'replace').strip()[-300:])
            rest = part[part.index(next_) + 1:]
            if rest:
                out.update(work(rest))
        return out
    return lanes(work, cut(names, 400 if q == 'lift' else 120))


def show(q, n, exe, where):
    """the first line where the two programs part, on one file"""
    d = os.path.join(WORK, 'diff')
    os.makedirs(d, exist_ok=True)
    args = {'tree': ['twin', '--own', n], 'fmt': ['fmt', n], 'dump': ['dump', '--json', n]}[q]
    a, b = zig(args), rust(exe, [q, n])
    x, y = a.stdout + a.stderr, b.stdout + b.stderr
    if q == 'dump':
        x, y = x.replace(b'},{', b'},\n{'), y.replace(b'},{', b'},\n{')
    for t, ext in ((x, 'zig'), (y, 'rust')):
        open(os.path.join(d, '%s.%s.%s.txt' % (n, q, ext)), 'wb').write(t)
    xl, yl = x.replace(b'\r\n', b'\n').split(b'\n'), y.split(b'\n')
    at = next((i for i in range(min(len(xl), len(yl))) if xl[i] != yl[i]), min(len(xl), len(yl)))
    line = lambda l: (l[at][:230] if at < len(l) else b'(nothing)').decode('utf-8', 'replace')
    print('    %s (%s), line %d\n      zig   %s\n      rust  %s' % (n, where[n], at + 1, line(xl), line(yl)))


def sugar(exe):
    """a program that loads a declaration, read in its own folder: `lang.Judge(...)`, lang'text' and `of lang`"""
    d = os.path.join(ROOT, 'spike', 'p1', 'sugar', 'cases')
    a, b = zig(['twin', '--own', 's01_sugar.haro'], cwd=d), rust(exe, ['tree', 's01_sugar.haro'], cwd=d)
    return a.stdout == b.stdout and len(a.stdout) > 500


def main():
    args = sys.argv[1:]
    os.makedirs(WORK, exist_ok=True)
    if '--gather' in args:
        gather()
    c = corpus()
    if '--gather' in args:
        return 0
    want = zig_answers(c, '--zig' in args)
    if '--zig' in args:
        return 0
    only = args[args.index('--only') + 1].split(',') if '--only' in args else QUESTIONS
    names = [r[0] for r in c['files']]
    where = {r[0]: r[1] for r in c['files']}
    plant = '--plant' in args
    exes = RUST
    if '--with' in args:
        ENV['HARO_PLANT'] = args[args.index('--with') + 1]
        exes = [('the build with plants', os.path.join(OUT, 'release', 'examples', 'u1p.exe'))]
    bad = 0
    for tag, exe in exes:
        for q in only:
            t = time.time()
            ask = asked(q, names)
            if plant:
                # the text of one file, given to Rust with a word more, and put back after
                victim = next(n for n in ask if n.startswith('ring' if q in ('lift', 'dump') else 'haro') and os.path.getsize(os.path.join(CORPUS, n)) > 800)
                p = os.path.join(CORPUS, victim)
                kept = open(p, 'rb').read()
                open(p, 'wb').write((b'if not a = 1 b = 2 ok\n' if q == 'lift' else b'aWord  = 1\n') + kept)
            try:
                got = rust_answers(exe, q, ask, tag.replace(' ', '-'))
            finally:
                if plant:
                    open(p, 'wb').write(kept)
            off = [n for n, a in want[q].items() if got.get(n) != a]
            print('%-20s %-5s %5d of %5d the same (%.0f s)' % (tag, q, len(want[q]) - len(off), len(want[q]), time.time() - t), flush=True)
            bad += len(off)
            if '--with' in args:
                continue
            for n in off[:6]:
                if q == 'lift':
                    print('    from %s: zig %s\n    %s rust %s' % (n, want[q][n], ' ' * len('from ' + n), got.get(n)))
                elif str(got.get(n)).startswith('died'):
                    print('    %s (%s): the Rust program %s' % (n, where[n], got[n]))
                else:
                    show(q, n, exe, where)
            if len(off) > 6:
                kinds = {}
                for n in off:
                    kinds[re.match('[a-z]+', n).group()] = kinds.get(re.match('[a-z]+', n).group(), 0) + 1
                print('    and %d more; by kind: %s' % (len(off) - 6, kinds))
        if 'tree' in only and not plant:
            ok = sugar(exe)
            print('%-20s a program that loads a declaration: %s' % (tag, 'the same tree' if ok else 'NOT the same tree'))
            bad += not ok
    print('the same' if not bad else 'NOT the same: %d answers' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
