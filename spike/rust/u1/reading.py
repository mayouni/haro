"""U1 of doc/RUST.md: every file of the corpus read and laid out by haro v0.103 (Zig) and by the Rust program, the same bytes.

  python -I spike/rust/u1/reading.py --gather      the corpus, copied once into runtime/rust/u1/corpus (fixtures.json says what is in it)
  python -I spike/rust/u1/reading.py --zig         what the Zig program answers, kept once as one hash a file (a few minutes)
  python -I spike/rust/u1/reading.py               the Rust program on both builds against those answers (about a minute)
        --only tree,fmt,dump,lift    these questions alone
        --plant                      one text of each question is given to Rust with a word more: each question must fail
        --slow                       and the one text the grammar takes minutes over, in both programs (SLOW)
        --with <name>                a build with plants, and the protection of the parser it switches off (plants.py asks this)

What the four questions are: fixtures.json, `asked`. A file whose answers differ is asked again of both programs, and the first line that
differs is shown; the two answers stay in runtime/rust/u1/diff.
"""
import glob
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
SLOW = 40000  # bytes: a .haro text of the fixtures over this is one chain, and the grammar's parser (dump) takes minutes over it
ENV = dict(os.environ, HARO_NOIMAGE='1', HARO_HOME=os.path.join(ROOT, 'spike'))
for k in ('HARO_PARSER', 'HARO_P1_PLANT', 'HARO_LIFT_TRACE', 'HARO_PLANT'):
    ENV.pop(k, None)


def cap(mb):
    """No program this one starts may commit more than `mb` megabytes: a reading that never ends is a failure of its own, never the machine's."""
    import ctypes
    from ctypes import wintypes as w

    class Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64), ('flags', w.DWORD), ('min_set', ctypes.c_size_t),
                    ('max_set', ctypes.c_size_t), ('processes', w.DWORD), ('affinity', ctypes.c_size_t), ('priority', w.DWORD),
                    ('scheduling', w.DWORD), ('io', ctypes.c_uint64 * 6), ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                    ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = w.HANDLE
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    job = k.CreateJobObjectW(None, None)
    lim = Limits(flags=0x100, process_memory=mb << 20)  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    if not (k.SetInformationJobObject(job, 9, ctypes.byref(lim), ctypes.sizeof(lim)) and k.AssignProcessToJobObject(job, k.GetCurrentProcess())):
        sys.exit('no cap of memory could be set (error %d); nothing ran' % ctypes.get_last_error())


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
    os.makedirs(d, exist_ok=True)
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
    os.makedirs(d, exist_ok=True)
    for n in part:
        # alone: what a file loads is not here
        shutil.copyfile(os.path.join(CORPUS, n), os.path.join(d, n))
    open(os.path.join(d, root), 'w', newline='\n').write(''.join('load "%s"\n' % n for n in part))
    r = zig(['census', root], cwd=d, HARO_LIFT_TRACE='1')
    m = re.search(rb'(?m)^lift: (\d+ `not` site\(s\) in \d+ file\(s\), \d+ `catch e` bound, \d+ `within`/`using` block\(s\))', r.stdout)
    shutil.rmtree(d)
    if not m:
        # the census compiles what it counts, and the compiler can die on a file: the files round it are asked without it
        if len(part) == 1:
            return {part[0]: [1, 'died %d' % r.returncode, 0, '']}
        k = len(part) // 2
        return {**zig_lift(part[:k]), **zig_lift(part[k:])}
    lines = sorted(re.findall(rb'(?m)^lift: .*[\\/]([a-z]+\d+\.ring:\d+: .*?)\r?$', r.stderr))
    return {part[0]: [len(part), m.group(1).decode(), len(lines), sha(b'\n'.join(lines))]}


def kept(texts, new):
    """what the same Zig program answered before on the same texts, whatever their names then"""
    for f in sorted(glob.glob(new.rsplit('-', 1)[0] + '-*.json'), key=os.path.getmtime, reverse=True):
        old = json.load(open(f))
        if 'texts' not in old:
            continue
        was, names, out = old['texts'], asked('lift', list(old['texts'])), {}
        now = asked('lift', list(texts))
        for q in ('tree', 'fmt', 'dump'):
            key = (lambda n, h: (n, h)) if q == 'dump' else (lambda n, h: (n[-5:], h))  # the export holds the file's name
            by = {key(n, was[n]): a for n, a in old[q].items()}
            out[q] = {n: by[key(n, h)] for n, h in texts.items() if key(n, h) in by and n in set_of(q, texts)}
        # a batch of the lift is counted as one: it is kept when it is the same texts under the same names
        out['lift'] = {n: a for n, a in old['lift'].items() if n in now and
                       [(x, texts.get(x)) for x in now[now.index(n):][:a[0]]] == [(x, was[x]) for x in names[names.index(n):][:a[0]]]}
        return out
    return {}


def set_of(q, texts, memo={}):
    return memo.setdefault((q, id(texts)), set(asked(q, list(texts))))


def zig_answers(c, fresh, only):
    f = os.path.join(WORK, 'zig-%s-%s.json' % (sha(open(ZIG, 'rb').read())[:12], c['id']))
    got = json.load(open(f)) if os.path.exists(f) else {}
    if not fresh:
        if set(only) - set(got):
            sys.exit('no answers of the Zig program for this corpus: run with --zig first')
        return got
    os.makedirs(os.path.join(WORK, 'zig'), exist_ok=True)
    names = [r[0] for r in c['files']]
    texts = {r[0]: r[2] for r in c['files']}
    if not got:
        got = kept(texts, f)
    got['texts'] = texts
    for q, work, size in (('tree', zig_tree, 150), ('lift', zig_lift, 400), ('fmt', zig_fmt, 200), ('dump', zig_dump, 60)):
        t = time.time()
        ask = asked(q, names)
        had = got.setdefault(q, {})
        done = {x for n, a in had.items() for x in ask[ask.index(n):][:a[0]]} if q == 'lift' else set(had)
        left = cut([n for n in ask if n not in done], size)
        had.update(lanes(work, left))
        # a machine with no memory left is no answer: those are asked again
        starved = [n for n, a in got[q].items() if 'OutOfMemory' in a]
        if starved:
            got[q].update(work(starved))
        json.dump(got, open(f, 'w'), indent=0)
        dead = died(got[q])
        print('zig %s: %d answers, %d of them asked now, in %.0f s%s%s' % (q, len(got[q]), sum(map(len, left)), time.time() - t, '; %d asked again, for want of memory' % len(starved) if starved else '',
              '; the program died on %d: %s' % (len(dead), dead[:5]) if dead else ''), flush=True)
    return got


def died(answers):
    return [n for n, a in answers.items() if (a if isinstance(a, str) else a[1]).startswith('died')]


# ---- the comparison

def rust(exe, args, cwd=CORPUS):
    try:
        return subprocess.run([exe] + args, capture_output=True, cwd=cwd, env=ENV, stdin=subprocess.DEVNULL, timeout=60 if 'HARO_PLANT' in ENV else 1800)
    except subprocess.TimeoutExpired as e:
        return subprocess.CompletedProcess(e.cmd, 1, e.stdout or b'', b'it did not end')


def rust_answers(exe, q, parts, tag):
    d = os.path.join(WORK, 'lists')
    os.makedirs(d, exist_ok=True)

    def work(part):
        lst = os.path.join(d, '%s-%s-%s.list' % (tag, q, part[0]))
        open(lst, 'w', newline='\n').write('\n'.join(part) + '\n')
        r = rust(exe, [q, '--list', lst])
        if q == 'lift':
            m = re.search(rb'(?m)^count (.*)$', r.stdout)
            lines = sorted(re.findall(rb'(?m)^lift: ([a-z]+\d+\.ring:\d+: .*?)\r?$', r.stdout))
            return {part[0]: [len(part), m.group(1).decode() if m else 'nothing', len(lines), sha(b'\n'.join(lines))]}
        out = dict(ln.split('\t', 1) for ln in r.stdout.decode('utf-8', 'replace').split('\n') if '\t' in ln)
        if len(out) < len(part) and r.returncode:
            next_ = next(n for n in part if n not in out)
            out[next_] = 'died %d: %s' % (r.returncode, r.stderr.decode('utf-8', 'replace').strip()[-300:])
            rest = part[part.index(next_) + 1:]
            if rest and 'HARO_PLANT' not in ENV:  # with a protection off, one text that kills the program is the answer
                out.update(work(rest))
        return out
    return lanes(work, parts)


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


# `of` after a definition's header, a parameter or an attribute: the frozen Zig program writes calls into the tree for it, or refuses a file read alone
OF = re.compile(rb"(?m)^[ \t]*((func|def)\b.*|\w+)\bof[ \t]+\w|^[ \t]*\w+[ \t]+of\b")


def sugar(exe):
    """a program that loads a declaration, read in its own folder: `lang.Judge(...)` and lang'text'; its definitions that say `of` are left out"""
    d = os.path.join(WORK, 'sugar')
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, 'spike', 'p1', 'sugar', 'cases'), d)
    f = os.path.join(d, 's01_sugar.haro')
    text = open(f, encoding='utf-8', newline='').read()
    less = re.sub(r'(?ms)^(func|def)\b[^\n]*\bof\b[^\n]*\n.*?^end\n', '', text)
    assert len(less) < len(text) and not re.search(r'(?m)^(func|def)\b.*\bof\b', less)
    open(f, 'w', encoding='utf-8', newline='').write(less)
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
    only = args[args.index('--only') + 1].split(',') if '--only' in args else QUESTIONS
    want = zig_answers(c, '--zig' in args, only)
    if '--zig' in args:
        return 0
    cap(1500)
    names = [r[0] for r in c['files']]
    where = {r[0]: r[1] for r in c['files']}
    plant = '--plant' in args
    exes = [r for r in RUST if r[1]]
    if '--with' in args:
        ENV['HARO_PLANT'] = args[args.index('--with') + 1]
        exes = [('the build with plants', os.path.join(OUT, 'release', 'examples', 'u1p.exe'))]
    bad = 0
    for tag, exe in exes:
        for q in only:
            t = time.time()
            ask = asked(q, names)
            dead = set(died(want[q]))
            slow = [n for n in ask if q == 'dump' and n.startswith('case') and os.path.getsize(os.path.join(CORPUS, n)) > SLOW and n not in dead]
            if slow and '--slow' not in args:
                print('%-20s %s left out: the grammar takes minutes over it in both programs (--slow asks it)' % (tag, ', '.join(slow)))
                dead |= set(slow)
            if plant:
                # the text of one file, given to Rust with a word more, and put back after
                victim = next(n for n in ask if n.startswith('ring' if q in ('lift', 'dump') else 'haro') and os.path.getsize(os.path.join(CORPUS, n)) > 800)
                p = os.path.join(CORPUS, victim)
                kept = open(p, 'rb').read()
                open(p, 'wb').write((b'if not a = 1 b = 2 ok\n' if q == 'lift' else b'aWord  = 1\n') + kept)
            try:
                # a batch of the lift is the one the Zig program counted; a text it died on has no answer to compare
                parts = [ask[ask.index(n):][:a[0]] for n, a in want[q].items() if n not in dead] if q == 'lift' else cut([n for n in ask if n not in dead], 120)
                got = rust_answers(exe, q, parts, tag.replace(' ', '-'))
            finally:
                if plant:
                    open(p, 'wb').write(kept)
            off = [n for n, a in want[q].items() if n not in dead and got.get(n) != a]
            print('%-20s %-5s %5d of %5d the same (%.0f s)%s' % (tag, q, len(want[q]) - len(dead) - len(off), len(want[q]) - len(dead), time.time() - t,
                  '; not compared, the Zig program dies on them: %s' % ', '.join(died(want[q])) if died(want[q]) else ''), flush=True)
            since = [n for n in off if OF.search(open(os.path.join(CORPUS, n), 'rb').read()) and not str(got.get(n)).startswith('died')] if q in ('tree', 'fmt') else []
            if since and not plant:
                off = [n for n in off if n not in since]
                print('%-20s       %d more say `of`, which v0.105 reads in another way (spike/v105/court.py asks it)' % ('', len(since)))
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
