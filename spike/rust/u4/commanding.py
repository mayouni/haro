"""U4 of doc/RUST.md: haro's commands, its kept libraries and programs, and the programs that load a declaration, asked of haro v0.103 (Zig) and
of the Rust program: the same words, the same end, the same files.

  python -I spike/rust/u4/commanding.py --zig      what the Zig program answers, asked twice, kept once for its build (two minutes)
  python -I spike/rust/u4/commanding.py            the Rust program on both builds against those answers (a minute)
        --kind kept,command,...     these kinds alone (fixtures.json, `kinds`)
        --name <words>              the sequences whose name matches, with the first place where the two part
        --build fast | checked      one build alone
        --plant                     one answer of each kind is changed: each kind must fail
        --with <name>               a build with plants, and the protection it switches off (plants.py asks this)

A sequence is steps in one folder made for it, at the same path for every build: a run of haro, a file written, a file removed, a kept file
damaged. Its answer is what every run wrote and ended with, and every file made, changed or removed. What it keeps is in a folder of its own.
"""
import collections
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def beside(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# haro v0.103 with the repair of a kept library (HF-219): what u3 asks holds no kept library, and keeps its own answers
AS_REPAIRED = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), 'runtime', 'v103x')
os.environ.setdefault('HARO_ZIG', os.path.join(AS_REPAIRED, 'inst-fast', 'bin', 'haro.exe'))
os.environ.setdefault('HARO_ZIG_CHECKED', os.path.join(AS_REPAIRED, 'inst-safe', 'bin', 'haro.exe'))
u3 = beside('running', os.path.join(os.path.dirname(HERE), 'u3', 'running.py'))
sequences = beside('sequences', os.path.join(HERE, 'sequences.py'))
ROOT, OUT, ZIG, sha, bytes_of = u3.ROOT, u3.OUT, u3.ZIG, u3.sha, u3.bytes_of
WORK = os.path.join(ROOT, 'runtime', 'rust', 'u4')
AT = os.path.join(WORK, 'at')
KEPT = '.kept'
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
BUILDS = {'fast': os.path.join(OUT, 'release', 'haro.exe'), 'checked': os.path.join(OUT, 'checked', 'haro.exe')}
PLANTED = os.path.join(OUT, 'release', 'examples', 'planted.exe')
Sequence = collections.namedtuple('Sequence', 'kind name files steps limit')
S = sequences
u3.WORK = WORK  # the answers kept and the turns taken are this comparison's own


# ---- the sequences

def by_hand():
    out = []
    for n, (files, steps) in S.all_of_them().items():
        kind, name = n.split('/', 1)
        out.append(Sequence(kind, name, {f: t.encode('utf-8') for f, t in files.items()}, steps, 30))
    return out


def of_programs(judged):
    """the programs of U3, with those it left to this unit: the ones that load a declaration"""
    quiet, true = (lambda *a: None), u3.judges
    ps = u3.of_rungs(quiet) + u3.of_cases(quiet)
    if judged:
        had = {p.name for p in ps}
        u3.judges = lambda *a: False
        try:
            ps = [p for p in u3.of_rungs(quiet) + u3.of_cases(quiet) + u3.of_courts(quiet) if p.name not in had and p.kind not in ('forge', 'meta')]
        finally:
            u3.judges = true
        ps = [p for p in ps if p.kind != 'court' or true(dict(p.files), p.args[0])]
    return ps


def again():
    """each program of U3 run twice: the second time from what the first one kept"""
    return [Sequence('again', p.name, p.files, [S.run(*p.args, cwd=p.cwd, env=dict(p.env, HARO_PATH='1'), stdin=p.stdin)] * 2, p.limit) for p in of_programs(False)]


def judged():
    """each program that loads a declaration, forged by the program itself: from nothing, then with its court there"""
    return [Sequence('judged', p.name, p.files, [S.run(*p.args, cwd=p.cwd, env=p.env, stdin=p.stdin)] * 2, p.limit) for p in of_programs(True)]


FIRST = re.compile(rb'''(?i)^(?:\xef\xbb\xbf)?(?:[ \t]*(?:#[^\n]*)?\r?\n)*[ \t]*load[ \t]*["'`]([^"'`\n]+)["'`]''')


def on_top():
    """each program of U3 whose first statement is a load: its library kept, and the program compiled on it"""
    out = []
    for p in of_programs(False):
        at = os.path.normpath(os.path.join(p.cwd, p.args[0])).replace('\\', '/')
        m = FIRST.match(bytes_of(p.files[at])) if at in p.files else None
        if m:
            lib = m[1].decode('utf-8', 'replace')
            env = dict(p.env, HARO_PATH='1', HARO_NOIMAGE='1')
            out.append(Sequence('onto', p.name, p.files, [S.run('prefix', lib, cwd=p.cwd), S.run(*p.args, cwd=p.cwd, env=env, stdin=p.stdin)], p.limit))
    return out


def graphs():
    """the graph of every program of U3 with all it loads, and of a tenth of U1's corpus, each file alone"""
    out = [Sequence('graph', p.name, p.files, [S.run('graph', p.args[0], cwd=p.cwd)], 30) for p in of_programs(False)]
    alone = os.path.join(ROOT, 'runtime', 'rust', 'u1', 'corpus')
    for i, f in enumerate(sorted(f for ext in u3.CODE for f in glob.glob(os.path.join(alone, '**', '*' + ext), recursive=True))):
        if i % 10 == 0:
            name = os.path.relpath(f, alone).replace('\\', '/')
            out.append(Sequence('graph', 'corpus/' + name, {'p' + f[-5:]: f}, [S.run('graph', 'p' + f[-5:])], 30))
    return out


def calls():
    """three functions of every program file of the rungs and of the site, each called with two integers"""
    out = []
    for p in of_programs(False):
        at = os.path.normpath(os.path.join(p.cwd, p.args[0])).replace('\\', '/')
        if at not in p.files or p.kind not in ('rung', 'site', 'hand'):
            continue
        names = list(dict.fromkeys(m.decode() for m in re.findall(rb'(?im)^func[ \t]+([a-z_]\w*)', bytes_of(p.files[at]))))[:3]
        if names:
            out.append(Sequence('call', p.name, p.files, [S.run('call', p.args[0], n, '3', '4', cwd=p.cwd, env=p.env) for n in names], 10))
    return out


def library():
    """tests of Softanza's library on the library kept once, and each again from what it kept itself"""
    ps = u3.of_library(lambda *a: None)
    if not ps:
        return []
    tests, bundles = ps[0].files['../'], [(p.args[0], p.files[p.args[0]]) for p in ps]
    env = {'HARO_PATH': '1'}
    steps = [S.run('prefix', '../stzBase.ring', cwd=tests)]
    for n, b in bundles:
        steps += [('write', os.path.join(tests, n), b), S.run(n, cwd=tests, env=env), S.run(n, cwd=tests, env=env)]
    return [Sequence('library', 'stzBase', {'../': tests}, steps, 400)]


KINDS = {'kept': by_hand, 'command': by_hand, 'judged': judged, 'again': again, 'onto': on_top, 'graph': graphs, 'call': calls, 'library': library}


def asked(only):
    out = []
    for f in dict.fromkeys(KINDS[k] for k in only or KINDS):
        out += f()
    out = [s for s in out if not only or s.kind in only]
    for kind in KINDS:
        n = collections.Counter(s.name for s in out if s.kind == kind)
        assert not n or max(n.values()) == 1, [x for x, k in n.items() if k > 1]
    return out


# ---- a sequence run

SAME = [(re.compile(rb'(forged[\\/]+)[0-9a-f]{16}'), rb'\1H'), (re.compile(rb'literal-[0-9a-f]{16}'), b'literal-H'), (re.compile(rb'(?:lib)?[0-9a-f]{16}\.haro([ip])'), rb'K.haro\1'),
        (re.compile(rb'(class\(es\)), [\d.]+ MB'), rb'\1, N MB'), (re.compile(rb'\d+ bytes'), b'N bytes'), (re.compile(rb'built from \S+'), b'built from C'),
        (re.compile(rb'written by another build \([^)]*\)'), b'written by another build')]


def same(b, exe):
    """what names a build or a kept file's size is not compared"""
    for way in (exe, exe.replace('\\', '/')):
        b = b.replace(way.encode(), b'EXE')
    for r, to in SAME:
        b = r.sub(to, b)
    return b


def run(exe, s, **more):
    d = os.path.join(AT, s.kind, re.sub(r'[^\w.@-]', '-', s.name))
    far = '../' in s.files
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for n, f in s.files.items():
        if n == '../':
            continue
        to = os.path.join(d, n)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        if isinstance(f, bytes):
            with open(to, 'wb') as h:
                h.write(f)
        else:
            shutil.copyfile(f, to)
    before = u3.snapshot(d)
    images = os.path.join(d, KEPT, 'images')
    env = {k: v for k, v in u3.ENV.items() if k != 'HARO_NOIMAGE'}
    env.update(HARO_CACHE=images, **more)
    said = []
    for step in s.steps:
        if step[0] == 'run':
            cwd = step[2] if far else os.path.join(d, step[2])
            os.makedirs(cwd, exist_ok=True)
            try:
                r = subprocess.run([exe] + step[1], input=step[4], capture_output=True, cwd=cwd, env=dict(env, **step[3]), timeout=s.limit)
                said.append((same(r.stdout, exe), same(r.stderr, exe), r.returncode))
            except subprocess.TimeoutExpired as e:
                said.append((same(e.stdout or b'', exe), same(e.stderr or b'', exe), 'no end'))
                break
        elif step[0] == 'write':
            with open(os.path.join(d, step[1]), 'wb') as h:
                h.write(step[2])
        elif step[0] == 'gone':
            os.remove(os.path.join(d, step[1]))
        elif step[0] == 'damage':
            for f in glob.glob(os.path.join(images, '*' + step[1])):
                b = bytearray(bytes_of(f))
                # a place, or the first letter of a text the file holds
                at = b.index(step[2]) if isinstance(step[2], bytes) else step[2]
                b = b[:len(b) // 2] if step[2] == 'half' else b'' if step[2] == 'empty' else b[:at] + bytes([b[at] ^ 1]) + b[at + 1:]
                with open(f, 'wb') as h:
                    h.write(b)
        elif step[0] == 'put':
            os.makedirs(images, exist_ok=True)
            with open(os.path.join(images, step[1]), 'wb') as h:
                h.write(bytes(step[2]))
            when = time.time() - 3600 * step[3]
            os.utime(os.path.join(images, step[1]), (when, when))
        elif step[0] == 'courts':
            forged = os.path.join(d, KEPT, 'forged')
            said.append((b'%d' % len(os.listdir(forged) if os.path.isdir(forged) else []), b'', 0))
        elif step[0] == 'another':
            own = os.path.join(d, KEPT, 'haro.exe')
            with open(own, 'ab') as h:
                h.write((b'' if os.path.exists(own) and h.tell() else bytes_of(exe)) + b'.')
            os.chmod(own, 0o755)
            exe = own
        elif step[0] == 'count':
            there = os.listdir(images) if os.path.isdir(images) else []
            said.append((repr((sorted(collections.Counter(os.path.splitext(f)[1] for f in there).items()), sorted(f for f in there if not re.match(r'(lib)?[0-9a-f]{16}\.', f)))).encode(), b'', 0))
    files = {}
    if not far:
        after = u3.snapshot(d)
        for n in sorted(set(before) | set(after)):
            if before.get(n) != after.get(n) and not n.startswith((KEPT + '/images/', KEPT + '/haro.exe')):
                # the folder a court is forged into, by its language and its court: a sequence may hold several
                m = re.match(r'(.*[\\/]forged[\\/])([0-9a-f]{16})([\\/].*)', n)
                lang = m and os.path.join(d, m[1] + m[2], 'LANGUAGE')
                if m and os.path.exists(lang):
                    lang = bytes_of(lang).decode()
                    called = '%sH-%s-%s%s' % (m[1], lang, sha(bytes_of(os.path.join(d, m[1] + m[2], lang + '_court.haro')))[:8], m[3])
                else:
                    called = n
                called = same(called.encode(), exe).decode()
                holds = None if n not in after else same(bytes_of(os.path.join(d, n)), exe) if after[n][0] < 1 << 20 else after[n][0]
                # two files whose names are the same without their numbers stand as one, whichever is listed first
                files[called] = b'\n'.join(sorted([files[called], holds])) if isinstance(files.get(called), bytes) and isinstance(holds, bytes) else holds
    for _ in range(20):
        shutil.rmtree(d, ignore_errors=True)
        if not os.path.exists(d):
            break
        time.sleep(0.05)
    return said, files


def key(s):
    files = [(n, sha(bytes_of(f))) for n, f in sorted(s.files.items()) if n != '../']
    return sha(repr((files, s.steps)).encode())


def alive(a):
    return all(r[2] != 'no end' and not u3.died(r) for r in a[0])


def ask_zig(ss, only_name):
    kept = u3.Kept()
    for kind in dict.fromkeys(s.kind for s in ss):
        its = [s for s in ss if s.kind == kind]
        with u3.alone(kind):
            t, had = time.time(), kept.of(kind)
            new = [s for s in its if had.get(s.name, (None,))[0] != key(s)]
            lanes = 1 if kind == 'library' else 4
            first = u3.each(lambda s: run(ZIG, s), new, lanes)
            twice = u3.each(lambda s: run(ZIG, s), new, lanes)
            got = dict(had) if only_name else {s.name: had[s.name] for s in its if s not in new}
            for s, a, b in zip(new, first, twice):
                got[s.name] = (key(s), a, 'dies or does not end' if not alive(a) else 'the same' if a == b else 'another each time')
            kept.put(kind, got)
            odd = {n: how for n, (_, _, how) in got.items() if how != 'the same'}
            print('zig %-8s %5d sequences, %d asked now, %.0f s%s' % (kind, len(got), len(new), time.time() - t, '; ' + '; '.join('%s: %s' % x for x in list(odd.items())[:14]) if odd else ''), flush=True)


def part(s, a, b):
    runs = [x for x in s.steps if x[0] in ('run', 'count', 'courts')]
    for i, (x, y) in enumerate(zip(a[0], b[0])):
        if x != y:
            return 'run %d, %s: %s' % (i + 1, ' '.join(runs[i][1]) if runs[i][0] == 'run' else 'what is kept', u3.part(x + ({},), y + ({},)))
    if len(a[0]) != len(b[0]):
        return '%d runs and %d' % (len(a[0]), len(b[0]))
    for n in sorted(set(a[1]) | set(b[1])):
        if a[1].get(n, 0) != b[1].get(n, 0):
            return 'the file %s: zig %.200r, rust %.200r' % (n, a[1].get(n, 'untouched'), b[1].get(n, 'untouched'))


def by_hand_answer(kind, name):
    here = os.path.join(AT, kind, name)
    return [(out.replace('<folder>', here).encode(), err.encode(), code) for out, err, code in FIX['differs'][kind][name]['answers']], {}


OF_HARO = re.compile(rb'Error \((NO_COERCION|TYPE_MISMATCH|INTEGER_OVERFLOW|TEXT_IN_PLACE|NUMBER_MIX|TYPE_LETTER)\)')


# what a later version says of itself: its number, and since v0.106 the help's two lines on --standins and --steps (D152)
LATER = re.compile(rb'(?m)^ +haro --(?:standins|steps) <.*\n|(?<=^haro 0\.)\d+(?=, built from )')


def agrees(s, a, b):
    """The same answers. Of `haro call` the Zig program loses what the function prints and the place of an error, and it says <nil> for a decimal, a
    boolean and an object, runs no Eval and applies no rule of a .haro file's values (HF-220): there the answer it does say is compared, and the
    words of its error."""
    a, b = (([(LATER.sub(b'', out), LATER.sub(b'', err), code) for out, err, code in x[0]],) + tuple(x[1:]) for x in (a, b))
    if s.kind != 'call' or len(a[0]) != len(b[0]):
        return a == b
    for (out, err, code), (out_, err_, code_) in zip(*(x[0] for x in (a, b))):
        failed = re.match(rb'Error: (.*)\n$', out, re.S)
        if failed and failed[1].endswith(b'definition: eval') or OF_HARO.search(out + out_):
            continue
        if failed and failed[1].strip() not in out_ or not failed and not err.endswith(b' <nil>\n') and err != err_ or code != code_:
            return False
    return a[1] == b[1]


def compare(ss, builds, plant=False, show=3, count=True, **more):
    kept, bad = u3.Kept(), collections.defaultdict(list)
    for kind in dict.fromkeys(s.kind for s in ss):
        its = [s for s in ss if s.kind == kind]
        with u3.alone(kind):
            have = kept.of(kind)
            lost = [s.name for s in its if have.get(s.name, (None,))[0] != key(s)]
            if lost:
                sys.exit('no answer of the Zig program for %d sequences of %s (%s): run with --zig first' % (len(lost), kind, ', '.join(lost[:4])))
            # what the Zig program answers wrongly, and the answer written by hand
            for n in FIX['differs'].get(kind, {}):
                right = by_hand_answer(kind, n)
                assert have.get(n, (0, ([], {})))[1] != right, 'the Zig program answers this now: ' + n
                have[n] = (have[n][0] if n in have else None, right, 'the same')
            out_ = [s.name for s in its if have[s.name][2] != 'the same']
            its = [s for s in its if s.name not in out_ and s.name not in FIX['left_out'].get(kind, {})]
            if show is not None and out_:
                print('  left out of %s, since the Zig program answers another thing each time, dies or does not end: %s' % (kind, ', '.join(out_[:12])))
            if plant and its:
                n = its[len(its) // 2].name
                k, (runs, files), how = have[n]
                have[n] = (k, ([(b'Error: planted\n', b'', runs[0][2])] + runs[1:], files), how)
            for tag, exe in builds:
                t = time.time()

                def one(s):
                    a, b = have[s.name][1], run(exe, s, **more)
                    if not agrees(s, a, b) and not plant and s.name not in FIX['differs'].get(s.kind, {}):
                        a = run(ZIG, s)
                    return None if agrees(s, a, b) else (s, a, b)
                out = [x for x in u3.each(one, its, 1 if kind == 'library' else 4) if x]
                bad[kind] += [(tag, x[0].name) for x in out]
                if show is not None:
                    print('%-8s %-8s %5d of %5d the same, %.0f s' % (kind, tag, len(its) - len(out), len(its), time.time() - t), flush=True)
                    for s, a, b in out[:show]:
                        print('  %s: %s' % (s.name, part(s, a, b)))
                    if len(out) > show:
                        print('  and %d more: %s' % (len(out) - show, ', '.join(x[0].name for x in out[show:show + 40])))
            if count and len(its) < FIX['at_least'].get(kind, 1):
                bad[kind].append(('few', ''))
                print('  %s asks %d sequences, under the %d of fixtures.json' % (kind, len(its), FIX['at_least'].get(kind, 1)))
    return bad


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = sys.argv[1:]

    def value(flag):
        if flag in args:
            i = args.index(flag)
            v = args[i + 1]
            del args[i:i + 2]
            return v
    kinds, name, build, off = value('--kind'), value('--name'), value('--build'), value('--with')
    u3.u1.cap(4000)
    os.makedirs(AT, exist_ok=True)
    ss = asked(kinds and kinds.split(','))
    if name:
        ss = [s for s in ss if re.search(name, s.name)]
    if '--zig' in args:
        return ask_zig(ss, name)
    if off:
        bad = compare(ss, [('planted', PLANTED)], count=not name, HARO_PLANT=off)
        return 1 if any(bad.values()) else 0
    builds = [(b, os.environ.get('HARO_RUST_' + b.upper(), BUILDS[b])) for b in ([build] if build else ['fast', 'checked'])]
    t = time.time()
    bad = compare(ss, builds, '--plant' in args, show=20 if name else 3, count=not name)
    if '--plant' in args:
        silent = [k for k in {s.kind for s in ss} if not bad[k]]
        print('PLANT: ' + ('every kind noticed' if not silent else 'NOT NOTICED by ' + ', '.join(silent)))
        return 1 if silent else 0
    n = sum(map(len, bad.values()))
    print('%d sequences, %s, %d differences, %.0f s' % (len(ss), ' and '.join(b for b, _ in builds), n, time.time() - t))
    return 1 if n else 0


if __name__ == '__main__':
    sys.exit(main())
