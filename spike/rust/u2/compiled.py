"""U2 of doc/RUST.md: every program of the corpus compiled by haro v0.103 (Zig) and by the Rust program, the same instructions.

  python -I spike/rust/u2/compiled.py --gather     the corpus with its loads blanked, and Softanza's library, into runtime/rust/u2
  python -I spike/rust/u2/compiled.py --zig        what the Zig program answers, kept once as one hash a program (a few minutes)
  python -I spike/rust/u2/compiled.py              the Rust program on both builds against those answers
        --only dis,state             these questions alone
        --plant                      one text of each question is given to Rust with a line more: each question must fail
        --with <name>                a build with plants, and the protection of the compiler it switches off (plants.py asks this)
        --file <name>                one program of the corpus, or the path of any other, asked of both now, with where they part
        --kind ring,haro,hurt,case   the texts of these kinds alone, and `whole` for the programs with what they load

What the two questions are: fixtures.json, `asked`. The corpus is U1's (spike/rust/u1/reading.py --gather). A program whose answers differ
is asked again of both, and the first place they part is shown; the two answers stay in runtime/rust/u2/diff.
"""
import collections
import importlib.util
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
# haro v0.103 with the repair of a kept library (HF-219)
os.environ.setdefault('HARO_ZIG', os.path.join(HERE, *3 * ['..'], 'runtime', 'v103s', 'inst-fast', 'bin', 'haro.exe'))
spec = importlib.util.spec_from_file_location('reading', os.path.join(os.path.dirname(HERE), 'u1', 'reading.py'))
u1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u1)
ROOT, ZIG, OUT, ENV, sha, lanes, cut = u1.ROOT, u1.ZIG, u1.OUT, u1.ENV, u1.sha, u1.lanes, u1.cut
WORK = os.path.join(ROOT, 'runtime', 'rust', 'u2')
ALONE, BLANK = os.path.join(WORK, 'alone'), os.path.join(WORK, 'blank')
RUST = [('the build', os.environ.get('HARO_RUST', os.path.join(OUT, 'release', 'examples', 'u2.exe'))),
        ('the checked build', os.environ.get('HARO_RUST_SAFE', os.path.join(OUT, 'checked', 'examples', 'u2.exe')))]
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
QUESTIONS = ['dis', 'state']
ENV['HARO_CACHE'] = os.path.join(WORK, 'kept')
LOAD = re.compile(rb'''(?im)^([ \t]*)(load[ \t]*("[^"\n]+"|'[^'\n]+'|`[^`\n]+`))''')


# ---- the programs

def corpus():
    c = u1.corpus()
    c['lib'] = os.path.join(WORK, 'lib-' + c['stzlib'])
    return c


def gather(c):
    """the corpus twice: with a `?` where each load's path begins, so that no file of this machine answers it, and with every load blanked;
    every other byte where it was. A path that climbs a folder is `?` whole: Windows reads `?/../x` as `x`. And the library at the corpus's
    commit, without its tests"""
    def absent(m):
        q = m.group(3)
        return m.group(1) + m.group(2)[:m.start(3) - m.start(2)] + (q[:1] + b'?' * (len(q) - 2) + q[-1:] if b'..' in q else q[:1] + b'?' + q[2:])
    blank = lambda m: m.group(1) + b' ' * len(m.group(2))
    for folder, become in ((ALONE, absent), (BLANK, blank)):
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        for name, *_ in c['files']:
            text = open(os.path.join(u1.CORPUS, name), 'rb').read()
            open(os.path.join(folder, name), 'wb').write(LOAD.sub(become, text))
    if not os.path.isdir(c['lib']):
        lib = os.path.join(os.path.dirname(ROOT), 'stzlib')
        tar = u1.git(lib, 'archive', '--format=tar', c['stzlib'], '--', ':(glob)libraries/**/*.ring', ':(glob)libraries/**/*.haro',
                     ':(exclude)libraries/stzlib/base/test')
        with tarfile.open(fileobj=io.BytesIO(tar)) as t:
            t.extractall(c['lib'], filter='data')


def declares(t):
    """a declaration is no program: the forge reads it, and the forge is U4's"""
    said = next((l for l in map(bytes.strip, t.split(b'\n')) if l and not l.startswith((b'--', b'#'))), b'')
    return re.match(rb'DEFINE[ \t]', said) is not None


def whole(c):
    """name -> the root file of a program asked with all it loads"""
    out = {w: os.path.join(c['lib'], w) for w in FIX['whole']}
    spike = os.path.join(ROOT, 'spike')
    texts = {n: open(os.path.join(spike, n), 'rb').read() for n in sorted(os.listdir(spike)) if n.endswith('.haro')}
    loads = {n: [m.group(3)[1:-1].decode() for m in LOAD.finditer(t)] for n, t in texts.items()}
    for n in texts:
        # all it loads, and all they load: n_court.haro loads n_lib.haro, which loads the declaration doors.haro
        met = [n]
        for m in met:
            met += [l for l in loads.get(m, ()) if l not in met]
        if len(met) > 1 and all(m in texts and not declares(texts[m]) for m in met):
            out['spike/' + n] = os.path.join(spike, n)
    d = os.path.join(HERE, 'cases')
    out.update(('case/' + n, os.path.join(d, n)) for n in sorted(os.listdir(d)))
    return out


def kind_of(c, n):
    return re.match('[a-z]+', n).group() if n.startswith('case/') or n not in whole_of(c) else 'whole'


# ---- the two answers, as bytes

Kept = collections.namedtuple('Kept', 'counts sections')
SECTIONS = ['code:instr', 'rows:u32', 'files:u16', 'fixups:fix', 'names:str', 'globals:str', 'natives:u16', 'constants:konst', 'indexed:u8',
            'functions:func', 'function names:str', 'parameters:str', 'hints:u8', 'locals of each:u32', 'local names:str', 'local registers:u8',
            'local boxed:u8', 'classes:class', 'class names:str', 'parents:str', 'attributes:str', 'slots:u32', 'methods:u32',
            'classes of globals:str', 'their numbers:i32', 'wants:str']
SIZE = {'instr': 8, 'u32': 4, 'i32': 4, 'u16': 2, 'u8': 1, 'fix': 12, 'func': 48, 'class': 24}


class Reader:
    def __init__(self, b, at=0):
        self.b, self.at = b, at

    def u64(self):
        self.at += 8
        return struct.unpack_from('<Q', self.b, self.at - 8)[0]

    def take(self, n):
        self.at += n
        return self.b[self.at - n:self.at]

    def pad(self):
        self.at = (self.at + 15) // 16 * 16

    def section(self, kind):
        n = self.u64()
        if kind == 'str':
            lens = [self.u64() for _ in range(n)]
            self.u64()
            out = [self.take(k) for k in lens]
        elif kind == 'konst':
            raw = [struct.unpack('<IIQ', self.take(16)) for _ in range(n)]
            self.u64()
            out = [(t, k, p, self.take(k) if t == TAG_STR else b'') for t, k, p in raw]
        else:
            out = [self.take(SIZE[kind]) for _ in range(n)]
        self.pad()
        return out


TAG_STR = 3  # nil, int, num, str (vm/src/main.zig, `Tag`)


def kept_of_zig(b):
    """the file `haro prefix` writes (vm/src/prefix.zig), without what names this haro and these paths"""
    nstamps, main_fn, has_main, ok, bad, native = struct.unpack_from('<6I', b, 32)
    direct, dyn = struct.unpack_from('<2Q', b, 56)
    r = Reader(b, 72)
    r.pad()
    for _ in range(nstamps):
        r.u64(), r.u64()
        for _ in range(2):
            r.take(r.u64())
            r.pad()
    out = {}
    for s in SECTIONS:
        name, kind = s.split(':')
        out[name] = r.section(kind)
        if name == 'indexed':
            r.take(8 * r.u64())  # the masks of the program before it, which no compiled program holds
            r.pad()
    return in_order(Kept((main_fn, has_main, ok, bad, native, direct, dyn), out))


def kept_of_rust(b):
    r = Reader(b, 56)
    return in_order(Kept(struct.unpack_from('<7Q', b), {s.split(':')[0]: r.section(s.split(':')[1]) for s in SECTIONS}))


def in_order(k):
    # the classes of globals and what a library wants come out of tables with no order
    pairs = sorted(zip(k.sections['classes of globals'], k.sections['their numbers']))
    k.sections['classes of globals'], k.sections['their numbers'] = [a for a, _ in pairs], [b for _, b in pairs]
    # a letter, then a name; the Zig program notes no name longer than 255 bytes, and the Rust one does (they are whole expressions, no names)
    k.sections['wants'] = sorted(w for w in k.sections['wants'] if len(w) <= 256)
    return k


def lines(k, ops):
    """a kept program as lines of text, for the place where two part"""
    yield 'main %d %d, ok %d, bad %d, native %d, poisoned %d and %d' % k.counts
    s = k.sections
    t = lambda b: b.decode('utf-8', 'replace').replace('\n', '\\n')[:400]
    for name in ('names', 'globals', 'function names', 'parameters', 'local names', 'class names', 'parents', 'attributes', 'classes of globals', 'wants'):
        for i, x in enumerate(s[name]):
            yield '%s %d: %s' % (name, i, t(x))
    for i, (tag, n, p, b) in enumerate(s['constants']):
        yield 'constant %d: tag %d, %s, %x %s' % (i, tag, n, p, t(b))
    for name, form in (('natives', '<H'), ('indexed', '<B'), ('functions', '<IIQIIIIIHHBBBBI'), ('hints', '<B'), ('locals of each', '<I'), ('local registers', '<B'),
                       ('local boxed', '<B'), ('classes', '<IIIIHHBBBB'), ('slots', '<I'), ('methods', '<I'), ('their numbers', '<i'), ('fixups', '<III')):
        for i, x in enumerate(s[name]):
            yield '%s %d: %s' % (name, i, ' '.join(map(str, struct.unpack(form, x))))
    for i, (c, r, f) in enumerate(zip(s['code'], s['rows'], s['files'])):
        op, a, b, cc, d = struct.unpack('<BBBBi', c)
        yield 'code %d: %s %d %d %d %d, line %d of %d' % (i, ops[op] if op < len(ops) else op, a, b, cc, d, *struct.unpack('<I', r), *struct.unpack('<H', f))


def table_of_names():
    t = open(os.path.join(ROOT, 'vm', 'rust', 'src', 'op.rs'), encoding='utf-8').read()
    return [w.replace('r#', '') for w in t[t.index('\nops! {') + 7:].split('}')[0].split()]


def digest(k):
    return sha(repr(k).encode())


def zig(args, cwd):
    try:
        return subprocess.run([ZIG] + args, capture_output=True, cwd=cwd, env=ENV, stdin=subprocess.DEVNULL, timeout=900)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 99, b'', b'')


def zig_dis(path):
    r = zig(['dis', os.path.basename(path)], os.path.dirname(path))
    if r.returncode == 0 or r.stderr.startswith(b'compile failed'):
        return r.stdout
    return 'died %d' % r.returncode


def zig_state(path):
    r = zig(['prefix', os.path.basename(path)], os.path.dirname(path))
    m = re.search(rb'(?m)^   (.*\.harop)\r?$', r.stdout)
    if m:
        f = m.group(1).decode()
        b = open(f, 'rb').read()
        os.remove(f)
        return b
    return 'not kept' if b'NOT written' in r.stderr or b'compile failed' in r.stderr else 'died %d' % r.returncode


def zig_one(q, path):
    if q == 'dis':
        a = zig_dis(path)
        return a if isinstance(a, str) else sha(a)
    a = zig_state(path)
    return a if isinstance(a, str) else digest(kept_of_zig(a))


def path_of(c, q, name):
    if name in whole_of(c):
        return whole_of(c)[name]
    return os.path.join(ALONE if q == 'dis' else BLANK, name)


def whole_of(c, memo={}):
    if not memo:
        memo.update(whole(c))
    return memo


def zig_answers(c, fresh):
    f = os.path.join(WORK, 'zig-%s-%s.json' % (sha(open(ZIG, 'rb').read())[:12], c['id']))
    got = json.load(open(f)) if os.path.exists(f) else {}
    if not fresh:
        if set(QUESTIONS) - set(got):
            sys.exit('no answers of the Zig program for this corpus: run with --zig first')
        return got
    for q in QUESTIONS:
        t = time.time()
        had = got.setdefault(q, {})
        # a program of this repository may have changed since: those with what they load are asked every time, Softanza's library once
        left = [r[0] for r in c['files'] if r[0] not in had]
        for part in cut(left, 800):
            had.update(lanes(lambda ns: {n: zig_one(q, path_of(c, q, n)) for n in ns}, cut(part, 20)))
            json.dump(got, open(f, 'w'), indent=0)
        again = [n for n in whole_of(c) if n not in had or n not in FIX['whole']]
        for n in again:  # one at a time: Softanza's library takes 2 GB
            had[n] = zig_one(q, path_of(c, q, n))
        for n in set(had) - set(r[0] for r in c['files']) - set(whole_of(c)):
            del had[n]
        json.dump(got, open(f, 'w'), indent=0)
        left += again
        dead = [n for n, a in had.items() if a.startswith('died')]
        print('zig %s: %d answers, %d of them asked now, in %.0f s; %d are a program%s' % (q, len(had), len(left), time.time() - t,
              sum(len(a) == 64 for a in had.values()), '; the program died on %d: %s' % (len(dead), dead[:8]) if dead else ''), flush=True)
    return got


# ---- the Rust program

def rust(exe, args, cwd):
    try:
        return subprocess.run([exe] + args, capture_output=True, cwd=cwd, env=ENV, stdin=subprocess.DEVNULL, timeout=120 if 'HARO_PLANT' in ENV else 1800)
    except subprocess.TimeoutExpired as e:
        return subprocess.CompletedProcess(e.cmd, 1, e.stdout or b'', b'it did not end')


def rust_answers(c, exe, q, names, tag):
    """`dis` answers a hash a file; `state` writes each program's bytes one after the other, with its name and its length"""
    d = os.path.join(WORK, 'lists')
    os.makedirs(d, exist_ok=True)

    def work(part):
        lst = os.path.join(d, '%s-%s-%s-%d.list' % (tag, q, re.sub(r'\W', '-', part[0]), os.getpid()))  # several of these run at once
        open(lst, 'w', newline='\n', encoding='utf-8').write(''.join('%s\t%s\n' % (n, path_of(c, q, n)) for n in part))
        r = rust(exe, [q, '--list', lst], ALONE if q == 'dis' else BLANK)
        os.remove(lst)
        out, at = {}, 0
        while at < len(r.stdout):
            e = r.stdout.find(b'\n', at)
            f = r.stdout[at:e].split(b'\t') if e >= 0 else []
            if len(f) != 2:
                break
            at = e + 1
            if q == 'dis' or not f[1].isdigit():
                out[f[0].decode()] = f[1].decode()
            else:
                n = int(f[1])
                if at + n > len(r.stdout):
                    break
                out[f[0].decode()] = digest(kept_of_rust(r.stdout[at:at + n]))
                at += n
        if len(out) < len(part):
            next_ = next(n for n in part if n not in out)
            out[next_] = 'died %d: %s' % (r.returncode, r.stderr.decode('utf-8', 'replace').strip()[-400:])
            rest = part[part.index(next_) + 1:]
            if rest and 'HARO_PLANT' not in ENV:
                out.update(work(rest))
        return out
    alone = [n for n in names if n not in whole_of(c)]
    out = lanes(work, cut(alone, 100))
    for n in names:
        if n in whole_of(c):
            out.update(work([n]))
    return out


def show(c, q, name, exe, path=None):
    """the first place where the two programs part, on one program"""
    d = os.path.join(WORK, 'diff')
    os.makedirs(d, exist_ok=True)
    path = path or path_of(c, q, name)
    a, r = (zig_dis if q == 'dis' else zig_state)(path), rust(exe, [q, path], os.path.dirname(path))
    b = r.stdout
    if q == 'state':
        ops = table_of_names()
        a = a if isinstance(a, str) else '\n'.join(lines(kept_of_zig(a), ops))
        b = '\n'.join(lines(kept_of_rust(b), ops)) if len(b) > 100 else b.decode('utf-8', 'replace') + r.stderr.decode('utf-8', 'replace')
    else:
        a = a if isinstance(a, str) else a.decode('utf-8', 'replace')
        b = b.decode('utf-8', 'replace') + r.stderr.decode('utf-8', 'replace')
    a, b = a.replace('\r\n', '\n'), b.replace('\r\n', '\n')
    base = os.path.join(d, '%s.%s' % (re.sub(r'\W', '-', name)[-60:], q))
    for t, ext in ((a, 'zig'), (b, 'rust')):
        open(base + '.%s.txt' % ext, 'w', encoding='utf-8', newline='\n').write(t)
    if a == b:
        print('    %s: the same %s' % (name, q))
        return
    x, y = a.split('\n'), b.split('\n')
    at = next((i for i in range(min(len(x), len(y))) if x[i] != y[i]), min(len(x), len(y)))
    # in a listing of instructions, the first instruction that differs says more than the first function whose entry moved
    if q == 'dis' and '---- code ----' in x and '---- code ----' in y:
        i, j = x.index('---- code ----'), y.index('---- code ----')
        k = next((k for k in range(min(len(x) - i, len(y) - j)) if x[i + k] != y[j + k]), None)
        if k is not None:
            print('    %s\n      line %d   zig   %s\n               rust  %s' % (name, at + 1, x[at][:200], (y[at] if at < len(y) else '')[:200]))
            print('      before   %s\n      zig      %s\n      rust     %s' % (x[i + k - 1], x[i + k], y[j + k]))
            return
    line = lambda l: l[at][:260] if at < len(l) else '(nothing)'
    print('    %s, line %d\n      zig   %s\n      rust  %s' % (name, at + 1, line(x), line(y)))


def main():
    args = sys.argv[1:]
    opt = lambda k: args[args.index(k) + 1] if k in args else None
    os.makedirs(ENV['HARO_CACHE'], exist_ok=True)
    c = corpus()
    if '--gather' in args:
        gather(c)
        return 0
    only = (opt('--only') or ','.join(QUESTIONS)).split(',')
    if opt('--file'):
        f = opt('--file')
        known = f in whole_of(c) or os.path.exists(os.path.join(ALONE, f))
        for q in only:
            show(c, q, f, RUST[0][1], None if known else os.path.abspath(f))
        return 0
    want = zig_answers(c, '--zig' in args)
    if '--zig' in args:
        for q in QUESTIONS:
            if len(want[q]) < FIX['at_least'][q]:
                sys.exit('%d programs are asked %s, and at least %d are named' % (len(want[q]), q, FIX['at_least'][q]))
        kept = sum(len(a) == 64 for a in want['state'].values())
        if kept < FIX['at_least']['kept'] or len(whole_of(c)) < FIX['at_least']['whole']:
            sys.exit('%d programs kept and %d whole, and at least %d and %d are named' % (kept, len(whole_of(c)), FIX['at_least']['kept'], FIX['at_least']['whole']))
        return 0
    u1.cap(3000)
    exes = [r for r in RUST if r[1]]
    if '--fast' in args:
        exes = exes[:1]
    if opt('--with'):
        ENV['HARO_PLANT'] = opt('--with')
        exes = [('the build with plants', os.path.join(OUT, 'release', 'examples', 'u2p.exe'))]
    kinds = (opt('--kind') or 'haro,ring,hurt,case,whole').split(',')
    bad = 0
    for tag, exe in exes:
        for q in only:
            t = time.time()
            ask = [n for n in want[q] if kind_of(c, n) in kinds]
            dead = {n for n in ask if want[q][n].startswith('died')}
            forged = {n for n in ask if n.endswith('.haro') and n not in whole_of(c) and declares(open(path_of(c, q, n), 'rb').read())}
            ask = [n for n in ask if n not in dead | forged]
            victim, kept = None, None
            if '--plant' in args:
                victim = path_of(c, q, next(n for n in ask if n.startswith('haro') and len(want[q][n]) == 64))
                kept = open(victim, 'rb').read()
                open(victim, 'wb').write(kept + b'\nprint 1\n')
            try:
                got = rust_answers(c, exe, q, ask, re.sub(r'\W', '-', tag))
            finally:
                if victim:
                    open(victim, 'wb').write(kept)
            off = [n for n in ask if got.get(n) != want[q][n]]
            print('%-22s %-6s %5d of %5d the same (%.0f s)%s%s' % (tag, q, len(ask) - len(off), len(ask), time.time() - t,
                  "; %d declarations are the forge's" % len(forged) if forged else '',
                  '; not compared, the Zig program dies on them: %s' % ', '.join(sorted(dead)) if dead else ''), flush=True)
            bad += len(off)
            if opt('--with'):
                continue
            words = collections.Counter(re.sub(r'\d+', 'N', got.get(n, 'nothing'))[:150] for n in off if str(got.get(n)).startswith('died'))
            for w, k in words.most_common(8):
                print('    %d: %s (%s)' % (k, w, next(n for n in off if re.sub(r'\d+', 'N', got.get(n, 'nothing'))[:150] == w)))
            for n in sorted((n for n in off if not str(got.get(n)).startswith('died')), key=lambda n: os.path.getsize(path_of(c, q, n)))[:int(opt('--show') or 6)]:
                show(c, q, n, exe)
            if len(off) > 6:
                print('    and %d more; by kind: %s' % (len(off) - 6, dict(collections.Counter(re.match('[a-z]+', n).group() for n in off))))
    print('the same' if not bad else 'NOT the same: %d answers' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
