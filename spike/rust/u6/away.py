"""U6 of doc/RUST.md: what haro answers away from Windows, the Zig program's build against the Rust program's, on every program and sequence of U3 to U5b.

  python -I spike/rust/u6/away.py linux        the x86-64 builds, in WSL
  python -I spike/rust/u6/away.py arm          the 64-bit ARM builds, on emulated Raspberry Pi 4 boards (boards.py): the kinds of ON_BOARD
  python -I spike/rust/u6/away.py web          the browser builds, in Node under the shim a page uses (pages.py, web.mjs); after the comparisons of U4 and
                                               U5b on Windows, whose answers of the Zig program it reads where that program's page falls short
        --kind u3:hand,u4:kept,...             these kinds alone (KINDS below)
        --name <words>                         the programs whose name matches, with the first place where the two part
        --plant                                one answer of each kind is changed: each kind must fail
        --packed                               the programs gathered last time, as they were

Windows gathers the programs, as the comparisons before this one do, and writes them whole into one file. Linux reads that file and runs them with the
same modules' own `run`, so a program is run, and its answer read, exactly as on Windows. It runs as a user without rights, in memory, with the disks of
Windows open to read alone. The Zig program is asked twice: what it answers differently each time is left out, by name.
"""
import collections
import concurrent.futures
import importlib.util
import json
import os
import pickle
import re
import shutil
import subprocess
import sys
import time
import types
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WORK = os.path.join(ROOT, 'runtime', 'rust', 'u6')
PACK = os.path.join(WORK, 'pack')
SHM = '/dev/shm/haro-u6'
TARGET = os.path.join(ROOT, 'runtime', 'rust', 'target')
KINDS = {'u3': 'hand case raise rung grid site served forge meta court', 'u4': 'kept command judged again onto graph call', 'u5': 'rules hook case',
         'u5b': 'admitted replaced released inside app background harder steps'}
ARM = 'runtime/rust/target/aarch64-unknown-linux-musl/'
# what an emulated board is asked: the kinds that are many small programs
ON_BOARD = 'u3:hand u3:case u3:raise u3:rung u3:grid u4:kept u4:command u4:again u4:onto u5:rules u5:hook u5:case u5b:admitted u5b:replaced u5b:released u5b:inside u5b:app u5b:background u5b:harder'
WEB = 'runtime/rust/target/wasm32-wasip1/'
BUILDS = {'web': {'zig': 'runtime/v103x/inst-wasm/bin/haro.wasm', 'fast': WEB + 'page/haro.wasm', 'checked': WEB + 'checked/haro.wasm'},
          'arm': {'zig': 'runtime/v103x/inst-arm/bin/haro', 'fast': ARM + 'release/haro', 'checked': ARM + 'checked/haro'},
          'linux': {'zig': 'runtime/v103x/inst-linux/bin/haro', 'fast': 'runtime/rust/target/x86_64-unknown-linux-gnu/release/haro',
                    'checked': 'runtime/rust/target/x86_64-unknown-linux-gnu/checked/haro'}}
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))


def beside(name, unit, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(os.path.dirname(HERE), unit, file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


boards, pages = beside('boards', 'u6', 'boards.py'), beside('pages', 'u6', 'pages.py')


def unmoved(out):
    """what a program printed, without the place in memory of the file it opened: each build has its own"""
    return re.sub(rb'[0-9A-F]{16}(?=\nfile\n)', b'a place in memory', out)


def units():
    """each unit's comparison: the module that runs what it asks"""
    sys.modules.setdefault('msvcrt', types.ModuleType('msvcrt')) if os.name != 'nt' else None
    five, resident = beside('checking', 'u5', 'checking.py'), beside('residing', 'u5b', 'residing.py')
    four = beside('commanding', 'u4', 'commanding.py')
    return {'u3': four.u3, 'u4': four, 'u5': five.u4, 'u5b': resident.u4}


# ---- on Windows

def gather(only, name):
    out, blobs = {}, {}
    for unit, m in units().items():
        kinds = [k for k in KINDS[unit].split() if not only or unit + ':' + k in only]
        if not kinds:
            continue
        if unit == 'u3':
            m.ELSEWHERE = True
            its = [(p.kind, p.name, p.files, tuple(p[3:])) for p in m.programs(kinds, None)]
        else:
            its = [(s.kind, s.name, s.files, (s.steps, s.limit)) for s in m.asked(kinds)]
        out[unit] = []
        for kind, called, files, rest in its:
            if name and not re.search(name, called):
                continue
            held = {}
            for n, f in files.items():
                b = f if isinstance(f, bytes) else m.bytes_of(f)
                held[n] = i = hash(b)
                assert blobs.setdefault(i, b) == b
            out[unit].append((kind, called, held, rest))
    os.makedirs(WORK, exist_ok=True)
    with open(PACK, 'wb') as f:
        f.write(zlib.compress(pickle.dumps((out, blobs)), 1))
    return sum(map(len, out.values()))


def in_linux(path):
    path = os.path.abspath(path).replace('\\', '/')
    return '/mnt/' + path[0].lower() + path[2:]


GUARDED = ('for d in /mnt/*; do mount --bind $d $d 2>/dev/null && mount -o remount,ro,bind $d; done; rm -rf %s; mkdir -m 777 %s; '
           'touch /mnt/d/GitHub/haro/runtime/rust/u6/written 2>/dev/null && { echo "the disk can be written"; exit 9; }; '
           'cd %s && exec setpriv --reuid=65534 --regid=65534 --clear-groups env HOME=%s python3 -B "$@"') % ((SHM,) * 4)


# ---- on Linux

def item(unit, m, kind, name, held, rest, blobs):
    files = {n: blobs[i] for n, i in held.items()}
    return m.Program(kind, name, files, *rest) if unit == 'u3' else m.Sequence(kind, name, files, *rest)


def direct(ms, exe, ps):
    """each program run here, six at once; a program that serves a page has its port to itself"""
    one = lambda x: ms[x[0]].run(exe, x[1])
    with concurrent.futures.ThreadPoolExecutor(1 if any(p.kind == 'served' for _, p in ps) else 6) as lanes:
        return list(lanes.map(one, ps))


def here(answer):
    """an answer written by hand names a kept file as Windows does"""
    return [(out.replace(b'\\.kept\\images\\', b'/.kept/images/'), err, code) for out, err, code in answer[0]], answer[1]


def in_a_page(unit, m, p, a, b):
    """Whether the two pages answer alike, but for what fixtures.json, `in_a_page`, says: programs whose answer in a page is written there, and those where the
    Zig program's page falls short, a kept library among them. There the answers must be the ones of the Zig program for this machine."""
    if p.name == 'hand/files.haro' and p.kind in ('hand', 'again'):
        def goes_on(x, y):
            at = x[0].find(b'\nLine 45 Error (R35)')
            return at > 0 and y[0] == x[0][:at] + FIX['in_a_page'][p.name][1].encode() and y[2] == 0
        return goes_on(a, b) if unit == 'u3' else len(a[0]) == len(b[0]) and all(map(goes_on, a[0], b[0]))
    if unit == 'u3':
        return a == b
    called = '%s:%s/%s' % (unit, p.kind, p.name)
    if called in FIX['in_a_page']:
        return b[0] == [(out.encode(), err.encode(), code) for out, err, code in FIX['in_a_page'][called][1]]
    short = p.kind in ('kept', 'onto') or p.name.startswith('kept/') or called in FIX['in_a_page']['as on this machine'][1]
    return m.agrees(p, a, b) or short and stands_on_it(a, b, on_this_machine(m, p))


def stands_on_it(a, b, here):
    """each run answers as on this machine; or as the Zig program's page does, and says of its kept library what this machine says"""
    if here is None or len(here) != len(b[0]):
        return False
    b = [(out.replace(b'\r\n', b'\n'), err, code) for out, err, code in b[0]]
    return all(y == h or (y[0], y[2]) == (x[0].replace(b'\r\n', b'\n'), x[2]) and y[1] == h[1] for x, y, h in zip(a[0], b, here))


def on_this_machine(m, p):
    """what the Zig program for this machine answers, asked by the unit's own comparison"""
    have = m.u3.Kept().of(p.kind).get(p.name, (None,))
    if have[0] != m.key(p):
        print('  %s: the Zig program of this machine was not asked it as it is now: %s --zig' % (p.name, os.path.relpath(m.__file__, ROOT)))
        return None
    return in_one_folder(have[1])[0]


def in_one_folder(answer):
    """an answer of this machine as a page gives it: it has one folder and names nothing above it, and a file that a program loads is named from the top"""
    def named(t):
        t = re.sub(rb'[A-Z]:\\\S*?\\at\\(?:kept|onto)\\[^\\/]+[\\/]', b'//', t).replace(b'.kept\\images\\', b'.kept/images/')
        return re.sub(rb'\S*(?=\.kept/images/)', b'', t)
    return [(named(out), named(err), code) for out, err, code in here(answer)[0]], answer[1]


def its_own(unit, tag, a):
    """an answer without the folder of the program that gave it, which each has to itself"""
    own = lambda t: t.replace(('%s/%s/' % (SHM, tag)).encode(), b'<its own folder>/')
    return (own(a[0]), own(a[1]), a[2]) if unit == 'u3' else ([(own(out), own(err), code) for out, err, code in a[0]], a[1])


def dies(unit, m, a):
    return a[2] == 'no end' or m.died(a) if unit == 'u3' else not m.alive(a)


def inside(where, plant, close, only):
    """`only`: of what was gathered, the kinds that are asked"""
    with open(PACK, 'rb') as f:
        out, blobs = pickle.loads(zlib.decompress(f.read()))
    exes = {}
    for tag, path in BUILDS[where].items():
        if os.path.exists(os.path.join(ROOT, path)) and where == 'web':
            exes[tag] = os.path.join(ROOT, path)
        elif os.path.exists(os.path.join(ROOT, path)):
            exes[tag] = os.path.join(SHM, tag, 'haro')
            os.makedirs(os.path.dirname(exes[tag]))
            shutil.copy(os.path.join(ROOT, path), exes[tag])
    home = {}
    for n in os.listdir(os.path.join(ROOT, 'spike')):
        if os.path.isfile(os.path.join(ROOT, 'spike', n)):
            with open(os.path.join(ROOT, 'spike', n), 'rb') as f:
                home[n] = f.read()
    ms, wrong, asked = units(), 0, 0
    # what a unit's own comparison leaves out, by name and for its reason, is left out here
    out = {u: [x for x in its if u == 'u3' or x[1] not in ms[u].FIX.get('left_out', {}).get(x[0], {})] for u, its in out.items()}
    its = []
    for unit, x in out.items():
        its += [(unit, item(unit, ms[unit], kind, name, held, rest, blobs)) for kind, name, held, rest in x if not only or unit + ':' + kind in only]
    if where == 'linux':
        at = os.path.join(SHM, 'home')
        os.makedirs(at)
        for n, b in home.items():
            with open(os.path.join(at, n), 'wb') as f:
                f.write(b)
        for unit, m in ms.items():
            (m if unit == 'u3' else m.u3).ENV.update(HARO_HOME=at, STZ_ENGINE_DIR=os.path.join(SHM, 'no-engine'), LANG='C.UTF-8')
            m.AT = os.path.join(SHM, 'at', unit)
            os.makedirs(m.AT)
        every = {tag: (lambda ps, tag=tag, exe=exe: [its_own(u, tag, a) for (u, _), a in zip(ps, direct(ms, exe, ps))]) for tag, exe in exes.items()}
    elif where == 'web':
        page = pages.Pages(os.path.join(WORK, 'web'), ms, boards.sequence)
        its = [(u, p) for u, p in its if pages.fits(u, p) and '%s:%s/%s' % (u, p.kind, p.name) not in FIX['not_in_a_page']]
        every = {tag: (lambda ps, exe=exe: page.ask(exe, ps)) for tag, exe in exes.items()}
        for m in ms.values():
            m.AT = ''
    else:
        for unit, m in ms.items():
            m.AT = '/at/' + unit
        board = boards.Board(os.path.join(SHM, 'board'), ROOT, home, ms)
        slow = [re.compile(r) for r in FIX['not_on_board']]
        off = [p.name for _, p in its if any(r.search(p.name) for r in slow) and not close]
        print('  not asked of a board, for the reasons in fixtures.json: %d, %s' % (len(off), ', '.join(sorted(set(off))[:40])))
        its = [(u, p) for u, p in its if not isinstance(getattr(p, 'stdin', b''), tuple) and p.name not in off]
        every = {tag: (lambda ps, exe=exe: board.ask(exe, ps)) for tag, exe in exes.items()}
    every = {tag: (lambda ps, ask=ask: [(unmoved(a[0]),) + a[1:] if u == 'u3' else a for (u, _), a in zip(ps, ask(ps))]) for tag, ask in every.items()}
    by = collections.defaultdict(list)
    for unit, p in its:
        by[unit, p.kind].append(p)
    # a board is started for everything at once; the others take one kind after another
    for these in ([list(by)] if where == 'arm' else [[k] for k in by]):
        t = time.time()
        ps = [(unit, p) for unit, kind in these for p in by[unit, kind]]
        one, two = every['zig'](ps), every['zig'](ps)
        zig, gone = {}, set()
        for unit, kind in these:
            m, names = ms[unit], [p.name for p in by[unit, kind]]
            mine = [(p.name, a, b) for (u, p), a, b in zip(ps, one, two) if (u, p.kind) == (unit, kind)]
            by_hand = m.FIX.get('differs', {}).get(kind, {}) if unit != 'u3' else {}
            hand = {n: (in_one_folder if where == 'web' else here)(m.by_hand_answer(kind, n)) for n in by_hand}
            if where == 'web':
                # a page reads no `.ring` file, and says so: there the Zig program's answer stands
                runs = {p.name: [s[1] for s in p.steps if s[0] == 'run'] for p in by[unit, kind]} if hand else {}
                hand = {n: ([z if any(w.endswith('.ring') for w in args) else h for args, h, z in zip(runs[n], hand[n][0], a[0])], hand[n][1])
                        for n, a, _ in mine if n in hand}
            zig.update({(unit, kind, n): hand.get(n, a) for n, a, _ in mine})
            moves = [n for n, a, b in mine if (a != b or n in FIX['by_the_clock']) and n not in hand]
            dead = [n for n, a, b in mine if dies(unit, m, a) and n not in hand and n not in moves]
            gone |= {(unit, kind, n) for n in moves + dead}
            for what, names in (('answers another thing each time', moves), ('dies or does not end', dead)):
                if names:
                    print('  %s:%s left out, since the Zig program %s: %d, %s' % (unit, kind, what, len(names), ', '.join(names[:None if close else 14])))
        print('%-13s zig      asked twice, %.0f s' % (':'.join(these[0]) if len(these) == 1 else 'the board', time.time() - t), flush=True)
        ps = [(u, p) for u, p in ps if (u, p.kind, p.name) not in gone]
        left = collections.Counter((u, p.kind) for u, p in ps)
        if plant:
            for unit, kind in these:
                k = [(u, p.kind, p.name) for u, p in ps if (u, p.kind) == (unit, kind)]
                if k:
                    a = zig[k[len(k) // 2]]
                    zig[k[len(k) // 2]] = ((a[0] + b'planted',) + a[1:]) if unit == 'u3' else ([(b'planted', b'', 0)] + a[0][1:], a[1])
        for tag in ('fast', 'checked'):
            if tag not in exes:
                print('  no %s build' % tag)
                wrong += 1
                continue
            t = time.time()
            got = every[tag](ps)
            for unit, kind in these:
                m = ms[unit]
                mine = [(p, zig[unit, kind, p.name], b) for (u, p), b in zip(ps, got) if (u, p.kind) == (unit, kind)]
                bad = [(p, a, b) for p, a, b in mine if not (in_a_page(unit, m, p, a, b) if where == 'web' else a == b if unit == 'u3' else m.agrees(p, a, b))]
                if plant:
                    wrong += not bad and bool(mine)
                    print('%-4s %-10s %-8s %s' % (unit, kind, tag, 'noticed' if bad else 'NOT NOTICED'), flush=True)
                    continue
                print('%-4s %-10s %-8s %5d of %5d the same%s' % (unit, kind, tag, len(mine) - len(bad), len(mine), ', %.0f s' % (time.time() - t) if len(these) == 1 else ''), flush=True)
                for p, a, b in bad[:20 if close else 3]:
                    print('  %s: %s' % (p.name, m.part(a, b) if unit == 'u3' else m.part(p, a, b)))
                if len(bad) > 3 and not close:
                    print('  and %d more: %s' % (len(bad) - 3, ', '.join(x[0].name for x in bad[3:43])))
                wrong += len(bad)
            if len(these) > 1:
                print('the board     %-8s %.0f s' % (tag, time.time() - t), flush=True)
        for unit, kind in these:
            asked += left[unit, kind]
            owed = FIX['at_least'].get(where, {}).get(unit + ':' + kind, 1)
            if left[unit, kind] < owed and not close:
                print('  %s:%s asks %d, under the %d of fixtures.json' % (unit, kind, left[unit, kind], owed))
                wrong += 1
    print('%s: %d asked, %d %s' % (where, asked, wrong, 'NOT NOTICED' if plant else 'differences'))
    return 1 if wrong else 0


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = sys.argv[1:]

    def value(flag):
        if flag in args:
            i = args.index(flag)
            v = args[i + 1]
            del args[i:i + 2]
            return v
    kinds, name = value('--kind'), value('--name')
    where = next(a for a in args if not a.startswith('--'))
    kinds = kinds.split(',') if kinds else None
    if '--inside' in args:
        return inside(where, '--plant' in args, bool(name), kinds)
    t = time.time()
    if '--packed' not in args:
        gathered = gather(kinds or (ON_BOARD.split() if where == 'arm' else None), name)
        print('%d programs and sequences, gathered in %.0f s' % (gathered, time.time() - t), flush=True)
    if where == 'web':
        return inside(where, '--plant' in args, bool(name), kinds)
    more = ['--name', name] if name else []
    more += ['--plant'] if '--plant' in args else []
    more += ['--kind', ','.join(kinds)] if kinds else []
    r = subprocess.Popen(['wsl', '-e', 'unshare', '-m', 'sh', '-c', GUARDED, 'sh', in_linux(__file__), where, '--inside'] + more, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    for line in r.stdout:  # two programs that write one file each at its own place would write over each other
        print(line.decode('utf-8', 'replace').rstrip(), flush=True)
    r.wait()
    print('%.0f s' % (time.time() - t))
    return r.returncode


if __name__ == '__main__':
    sys.exit(main())
