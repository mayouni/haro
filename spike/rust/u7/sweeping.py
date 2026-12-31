"""U7 of doc/RUST.md: Softanza's own tests, one by one, on the haro.exe every desk runs and on the Rust program. The same words, the same end.

  python -I spike/rust/u7/sweeping.py --gather     two trees of the library at one commit, an engine that opens nothing, and the library kept by each program
  python -I spike/rust/u7/sweeping.py              every test on both; what was asked is kept, and a sweep started again goes on from there
        <folder> ...                               the tests of these folders alone (string, list, ...)
        --lanes N                                  how many folders at once (3)
        --again                                    the tests that differed are asked again, one at a time, of both and of the Zig program of main
        --say                                      what is known, without asking anything
        --plant <folder>                           one word more in each answer of the Rust program: every test of the folder must part, asked once and again
        --name <words>                             the tests whose path matches, with the first place where the two part

A test runs in its own folder, as a desk runs it, in a tree that belongs to the program: `a` for the shared haro.exe, `b` for the Rust one, two
paths of one length. The library is kept once by each program (`haro prefix`), as the desks do. A test and all it starts end together, within
a limit of memory and of time.

No test may touch the person's screen, speakers or camera: the engine folder of the sweep holds every library of the shared engine but the three that
do, whose absence the library takes as a machine without them; and in both trees the two functions that hand a file to its viewer say its name
instead. The tests left out are in fixtures.json, each with its reason.

A test whose answers differ is asked again. When the shared program answers another thing the second time, the two are compared with their numbers
hidden. When the Zig program of main answers what the Rust one does, the difference is between two versions of Haro, v0.97.6 and v0.103, and
belongs to no language it is written in. What is left is a fault of the move.
"""
import collections
import concurrent.futures as cf
import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
import paths  # noqa: E402

FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
WORK = os.path.join(ROOT, 'runtime', 'u7')
SHARED = os.environ.get('HARO_SHARED', os.path.join(ROOT, 'vm', 'zig-out', 'bin', 'haro.exe'))
MAIN = os.environ.get('HARO_ZIG', os.path.join(ROOT, 'runtime', 'v103x', 'inst-fast', 'bin', 'haro.exe'))
RUST = os.environ.get('HARO_RUST', os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm', 'release', 'haro.exe'))
# the engine's files are linked and not copied, so the folder stands on the disk of the shared one, which is that of the temporary files
SHARED_ENGINE = os.environ.get('STZ_ENGINE_DIR', 'C:\\haro-engine')
ENGINE = os.environ.get('U7_ENGINE', os.path.join(tempfile.gettempdir(), 'haro-u7-engine'))
WHO = {'shared': (SHARED, 'a'), 'rust': (RUST, 'b'), 'main': (MAIN, 'a')}
MB, LIMIT, LONG = 3500, 60, 240
PLANT = '--plant' in sys.argv
SAID = os.path.join(WORK, 'said.jsonl' if not PLANT else 'said-planted.jsonl')
LOG = os.path.join(WORK, 'whole.txt')


def tree(t):
    return os.path.join(WORK, 'tree', t, 'libraries', 'stzlib')


def tests_of(t):
    return os.path.join(tree(t), 'base', 'test')


def as_committed():
    """the tests as stzlib's commit has them: no test runs there, so none has written there"""
    with open(os.path.join(WORK, 'commit.txt')) as f:
        return os.path.join(ROOT, 'runtime', 'stzlib-main', f.read().strip(), 'libraries', 'stzlib', 'base', 'test')


def text(p):
    with open(p, 'rb') as f:
        return f.read()


# ---- what is made once

def gather():
    commit = open(os.path.join(WORK, 'commit.txt')).read().strip() if os.path.exists(os.path.join(WORK, 'commit.txt')) else ''
    whole, sha = paths.stzlib_main()
    if whole is None:
        raise SystemExit(sha)
    if commit != sha:
        for t in 'ab':
            to = os.path.join(WORK, 'tree', t, 'libraries')
            subprocess.run(['robocopy', os.path.join(whole, 'libraries'), to, '/MIR', '/MT:16', '/NFL', '/NDL', '/NJH', '/NJS', '/NP'], stdout=subprocess.DEVNULL)
            for name, before, after in FIX['says_instead']:
                p = os.path.join(tree(t), *name.split('/'))
                b = text(p).decode('utf-8')
                assert b.count(before) == 1, 'the line that opens a viewer is not there once: ' + name
                with open(p, 'w', encoding='utf-8', newline='') as f:
                    f.write(b.replace(before, after))
        with open(os.path.join(WORK, 'commit.txt'), 'w') as f:
            f.write(sha + '\n')
    # the engine without what reaches a person
    shutil.rmtree(ENGINE, ignore_errors=True)
    for part in ('bin', 'lib'):
        at, to = os.path.join(SHARED_ENGINE, 'zig-out', part), os.path.join(ENGINE, 'zig-out', part)
        os.makedirs(to)
        for n in os.listdir(at):
            if n.endswith(('.dll', '.wasm')) and n[:-4] not in FIX['engine_without']:
                os.link(os.path.join(at, n), os.path.join(to, n))
    if os.path.isdir(os.path.join(SHARED_ENGINE, 'data')):
        shutil.copytree(os.path.join(SHARED_ENGINE, 'data'), os.path.join(ENGINE, 'data'))
    for who in WHO:
        shutil.rmtree(os.path.join(WORK, 'kept', who), ignore_errors=True)
        t = time.time()
        r = run(who, ['prefix', '../stzBase.ring'], tests_of(WHO[who][1]), 400)
        print('%-6s keeps the library in %.0f s: %s' % (who, time.time() - t, (r[0] + r[1]).decode('utf-8', 'replace').strip().splitlines()[-1][:160]), flush=True)
    print('stzlib %s, %d tests, %d engine libraries' % (sha, len(listed()[0]), len(os.listdir(os.path.join(ENGINE, 'zig-out', 'bin')))))


def listed():
    """(the tests to run, {a test left out: why}), read once for a commit and what fixtures.json leaves out"""
    of = hashlib.sha256((as_committed() + json.dumps(FIX['left_out'], sort_keys=True)).encode()).hexdigest()[:16]
    kept = os.path.join(WORK, 'listed-%s.json' % of)
    if os.path.exists(kept):
        return json.load(open(kept, encoding='utf-8'))
    here, out, without, texts = as_committed(), [], {}, {}
    for d, _, names in os.walk(here):
        for n in names:
            if n.endswith(('.ring', '.haro')):
                texts[os.path.relpath(os.path.join(d, n), here).replace('\\', '/')] = None
    why = [(w, re.compile(r, re.I)) for w, r in FIX['left_out']['holds']]
    for n in sorted(texts):
        if n.rsplit('/', 1)[-1].startswith('_') or any(p.startswith('_') and p != '_smoke' for p in n.split('/')[:-1]):
            without[n] = 'no test by itself: a name that starts with _ is what a test loads, or its scratch'
            continue
        t = '\n'.join(x for x in text(os.path.join(here, n)).decode('utf-8', 'replace').splitlines() if not x.lstrip().startswith(('#', '//')))
        for w, r in why:
            if r.search(t):
                without[n] = w
                break
        else:
            for w, names in FIX['left_out']['named'].items():
                if n in names:
                    without[n] = w
                    break
            else:
                out.append(n)
    with open(kept, 'w', encoding='utf-8') as f:
        json.dump([out, without], f)
    return out, without


# ---- one test run

class Basic(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_longlong), ('PerJobUserTimeLimit', ctypes.c_longlong), ('LimitFlags', wt.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wt.DWORD), ('Affinity', ctypes.c_size_t), ('PriorityClass', wt.DWORD), ('SchedulingClass', wt.DWORD)]


class Extended(ctypes.Structure):
    _fields_ = [('Basic', Basic), ('Io', ctypes.c_ulonglong * 6), ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
                ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]


K = ctypes.WinDLL('kernel32', use_last_error=True)
K.CreateJobObjectW.restype = wt.HANDLE
K.CloseHandle.argtypes = [wt.HANDLE]
N = threading.local()
COUNT = collections.Counter()
LOCK = threading.Lock()


def lane():
    if not hasattr(N, 'n'):
        with LOCK:
            COUNT['lane'] += 1
            N.n = COUNT['lane']
    return N.n


def run(who, args, cwd, limit):
    """(the standard output, the standard error, the end, seconds, MB at its peak)"""
    exe, t = WHO[who]
    temp = os.path.join(WORK, 'temp', '%s%d' % (t, lane()))
    os.makedirs(temp, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('HARO_')}
    env.update(HARO_HOME=os.path.join(ROOT, 'spike'), STZ_ENGINE_DIR=ENGINE, HARO_NOIMAGE='1', HARO_CACHE=os.path.join(WORK, 'kept', who), TEMP=temp, TMP=temp)
    log = os.path.join(WORK, 'whole-%d.txt' % lane())
    if who == 'shared':
        env['HARO_WHOLE_LOG'] = log
    job = K.CreateJobObjectW(None, None)
    lim = Extended()
    lim.Basic.LimitFlags = 0x200 | 0x2000  # the memory of all it starts, and all of it ends with the job
    lim.JobMemoryLimit = MB * 1024 * 1024
    assert K.SetInformationJobObject(wt.HANDLE(job), 9, ctypes.byref(lim), ctypes.sizeof(lim))
    at = time.time()
    outs = [os.path.join(temp, n) for n in ('said-out', 'said-err')]
    with open(outs[0], 'wb') as o, open(outs[1], 'wb') as e:
        p = subprocess.Popen([exe] + args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=o, stderr=e, creationflags=0x08000000)  # no window of its own
        K.AssignProcessToJobObject(wt.HANDLE(job), wt.HANDLE(int(p._handle)))
        try:
            end = p.wait(limit)
        except subprocess.TimeoutExpired:
            end = 'no end'
    took = time.time() - at
    peak = Extended()
    K.QueryInformationJobObject(wt.HANDLE(job), 9, ctypes.byref(peak), ctypes.sizeof(peak), None)
    K.CloseHandle(job)
    p.wait()
    said = [same(text(x), exe, t, temp) for x in outs]
    if PLANT and who == 'rust' and args[0] != 'prefix':
        said[0] += b'planted\n'
    if who == 'shared' and os.path.exists(log):
        with LOCK, open(LOG, 'ab') as f:
            f.write(text(log).replace(WORK.encode(), b''))
        os.remove(log)
    return said[0], said[1], end, took, peak.PeakJobMemoryUsed >> 20


# what three thousand tests print at their end is how long they took: no answer
TIMES = re.compile(rb'(Executed in)(?: almost)? [\d.]+ second\(s\)')


def same(b, exe, t, temp):
    for a, to in ((exe, b'EXE'), (temp, b'TEMP'), (os.path.join(WORK, 'tree', t), b'TREE')):
        for way in {a, a.replace('\\', '/'), a.replace('\\', '\\\\')}:
            b = re.sub(re.escape(way.encode()), to, b, flags=re.I)
    return TIMES.sub(rb'\1 N second(s)', b)


HIDDEN = [(re.compile(rb'0x[0-9a-fA-F]+|\b[0-9a-f]{8,}\b'), b'H'), (re.compile(rb'(?:almost )?-?\d[\d.,:_]*(?:e[-+]?\d+)?'), b'N'),
          (re.compile(rb'\bN ?(?:second|millisecond|microsecond|minute|ms|us|ns|s)\w*\(?s?\)?'), b'N TIME')]


def hidden(b):
    for r, to in HIDDEN:
        b = r.sub(to, b)
    return b


# ---- what is known

def known():
    out = {}
    if os.path.exists(SAID):
        with open(SAID, encoding='utf-8') as f:
            for line in f:
                r = json.loads(line)
                out[r['test']] = r
    return out


def put(r):
    with LOCK, open(SAID, 'a', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')


def pack(r):
    return [zlib.compress(r[0]).hex(), zlib.compress(r[1]).hex()]


def unpack(x):
    return [zlib.decompress(bytes.fromhex(y)) for y in x]


COUNTED = re.compile(rb'TOTAL: (\d+) assertions?, (\d+) pass')


def ask(n):
    """a test on both programs; a differing answer is kept whole"""
    limit = LONG if any(re.search(x, n) for x in FIX['long']) else LIMIT
    at = [os.path.join(tests_of(t), *n.split('/')[:-1]) for t in 'ab']
    a = run('shared', [n.rsplit('/', 1)[-1]], at[0], limit)
    b = run('rust', [n.rsplit('/', 1)[-1]], at[1], limit)
    m = COUNTED.findall(b[0])
    r = {'test': n, 'ends': [a[2], b[2]], 'took': [round(a[3], 2), round(b[3], 2)], 'mb': [a[4], b[4]], 'sha': hashlib.sha256(b[0] + b'|' + b[1]).hexdigest()[:16],
         'asserts': [int(m[-1][0]), int(m[-1][1])] if m else None, 'bytes': len(b[0])}
    if a[2] == b[2] == 'no end':
        r['how'] = 'neither ends in time'
    elif a[:3] == b[:3]:
        r['how'] = 'the same'
    else:
        r['how'], r['said'] = 'differs', {'shared': pack(a), 'rust': pack(b)}
    put(r)
    return r


def again(n, before):
    """alone, with more time: the shared program and the Rust one a second time, and the Zig program of main"""
    name, at = n.rsplit('/', 1)[-1], [os.path.join(tests_of(t), *n.split('/')[:-1]) for t in 'ab']
    a, b, c = run('shared', [name], at[0], LONG), run('rust', [name], at[1], LONG), run('main', [name], at[0], LONG)
    first = unpack(before['said']['shared']) + [before['ends'][0]] if 'said' in before else None
    r = dict(before, ends=[a[2], b[2]], took=[round(a[3], 2), round(b[3], 2)], mb=[a[4], b[4]], said={'shared': pack(a), 'rust': pack(b), 'main': pack(c)}, main=c[2])
    h = lambda x: (hidden(x[0]), hidden(x[1]), x[2])
    if a[2] == b[2] == 'no end':
        r['how'] = 'neither ends in time'
    elif a[:3] == b[:3]:
        r['how'] = 'the same, asked alone'
    elif h(a) == h(b):
        r['how'] = 'the same but for numbers, which change each time' if first and tuple(first) != a[:3] else 'the same but for numbers'
    elif b[:3] == c[:3] or h(b) == h(c):
        r['how'] = 'v0.103 says it so, in Zig too'
    elif first and h(first) != h(a):
        r['how'] = 'another each time'
    else:
        r['how'] = 'differs'
    if r['how'].startswith('the same, '):
        del r['said']
    put(r)
    return r


def parts(a, b):
    x, y = a.splitlines(), b.splitlines()
    for i, (p, q) in enumerate(zip(x + [b'<end>'], y + [b'<end>'])):
        if p != q:
            return 'line %d\n      %.200r\n      %.200r' % (i + 1, p.decode('utf-8', 'replace'), q.decode('utf-8', 'replace'))
    return '%d lines and %d' % (len(x), len(y))


def say(which, names=None):
    out, without = listed()
    k = known()
    of = collections.Counter(k[n]['how'] if n in k else 'not asked' for n in out)
    print('%d tests; %d left out: %s' % (len(out) + len(without), len(without), '; '.join('%d %s' % (c, w) for w, c in collections.Counter(without.values()).most_common())))
    print('; '.join('%s: %d' % x for x in of.most_common()))
    asked = [k[n] for n in out if n in k]
    judged = [r for r in asked if r['asserts']]
    print('%d tests count what they check: %d checks, %d right; the time of all: shared %.0f s, rust %.0f s; the largest: %d MB and %d MB' % (
        len(judged), sum(r['asserts'][0] for r in judged), sum(r['asserts'][1] for r in judged), sum(r['took'][0] for r in asked), sum(r['took'][1] for r in asked),
        max([r['mb'][0] for r in asked] or [0]), max([r['mb'][1] for r in asked] or [0])))
    shown = [r for r in asked if (names and re.search(names, r['test'])) or (not names and r['how'] == 'differs')]
    for r in shown[:which]:
        print('  %s: %s, ends %s' % (r['test'], r['how'], r['ends']))
        if 'said' in r:
            s = {w: unpack(x) for w, x in r['said'].items()}
            for i, what in enumerate(('output', 'errors')):
                if s['shared'][i] != s['rust'][i]:
                    print('    %s, %s' % (what, parts(s['shared'][i], s['rust'][i])))
    return of


def main():
    a = sys.argv[1:]
    take = lambda f, d=None: a[a.index(f) + 1] if f in a else d
    if '--gather' in a:
        return gather()
    if PLANT:
        its = [n for n in listed()[0] if n.split('/')[0] == take('--plant')]
        missed = [n for n in its if ask(n)['how'] != 'differs' or again(n, known()[n])['how'] != 'differs']
        os.remove(SAID)
        raise SystemExit('%d of %d answers with a word more were not seen: %s' % (len(missed), len(its), missed[:9]) if missed or not its else print('%d answers with a word more, all seen' % len(its)))
    if '--say' in a or '--name' in a:
        return say(int(take('--say', '40') if (take('--say') or '').isdigit() else 40), take('--name'))
    folders = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] not in ('--lanes',))]
    lanes = int(take('--lanes', '3'))
    out, _ = listed()
    k = known()
    if '--again' in a:
        for r in [k[n] for n in out if n in k and k[n]['how'] == 'differs' and (not folders or n.split('/')[0] in folders)]:
            r = again(r['test'], r)
            print('%-46s %s' % (r['how'], r['test']), flush=True)
        say(30)
        return
    new = [n for n in out if n not in k and (not folders or n.split('/')[0] in folders)]
    # a folder's tests go one after the other, since they share its files; the long folders, whose tests write none, go in parts
    rows = collections.defaultdict(list)
    for n in new:
        f = n.rsplit('/', 1)[0]
        rows[(f, len([1 for x in rows if x[0] == f and len(rows[x]) >= 60]) if f in FIX['in_parts'] else 0)].append(n)
    work = sorted(rows.values(), key=len, reverse=True)
    t, done = time.time(), [0]

    def each(row):
        for n in row:
            r = ask(n)
            with LOCK:
                done[0] += 1
                if r['how'] != 'the same' or done[0] % 200 == 0:
                    print('%5d of %d, %4.0f s  %-22s %s' % (done[0], len(new), time.time() - t, r['how'], n), flush=True)
    with cf.ThreadPoolExecutor(lanes) as pool:
        list(pool.map(each, work))
    say(0)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    main()
