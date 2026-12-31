"""Emulated Raspberry Pi 4 boards, for away.py: QEMU's raspi4b in WSL, with the kernel and the board's tree of Harobanda's checkout, which is read alone.

The board's first program is vm/rust/examples/board.rs. It is given the tasks in the memory disk it starts from, and writes the answers on the card.
Two boards share the tasks of one build, four at a time each."""
import concurrent.futures
import os
import re
import struct
import subprocess

FIRST = 'runtime/rust/target/aarch64-unknown-linux-musl/release/examples/board'
MACHINE = '../harobanda/zig-out/image/makeen_box/'
KERNEL, TREE = 'Image', 'bcm2711-rpi-4-b.qemu.dtb'
SHARES = 2
CARD = 256 << 20


def n(i):
    return struct.pack('<I', i)


def b(x):
    x = x.encode('utf-8') if isinstance(x, str) else x
    return n(len(x)) + x


def many(xs, one=b):
    xs = list(xs)
    return n(len(xs)) + b''.join(one(x) for x in xs)


def pairs(d):
    return many(d.items(), lambda x: b(x[0]) + b(x[1]))


def cpio(entries):
    """a memory disk (cpio newc): (name, mode, bytes, device) each"""
    out = []
    for ino, (name, mode, data, dev) in enumerate(entries + [('TRAILER!!!', 0, b'', (0, 0))], 1):
        fields = [ino, mode, 0, 0, 1, 0, len(data), 0, 0, dev[0], dev[1], len(name) + 1, 0]
        head = b'070701' + ''.join('%08X' % f for f in fields).encode() + name.encode() + b'\0'
        out += [head, b'\0' * (-len(head) % 4), data, b'\0' * (-len(data) % 4)]
    return b''.join(out)


def bytes_of(f):
    with open(f, 'rb') as h:
        return h.read()


class Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def n(self, how='<I', size=4):
        self.at += size
        return struct.unpack(how, self.data[self.at - size:self.at])[0]

    def b(self):
        size = self.n()
        self.at += size
        return self.data[self.at - size:self.at]


def step(s):
    if s[0] == 'run':
        _, args, cwd, env, stdin = s
        return b('run') + many(args) + b(cwd) + pairs(env) + b(stdin)
    if s[0] == 'write':
        return b('write') + b(s[1].replace('\\', '/')) + b(s[2])
    if s[0] == 'damage':
        how = s[2]
        return b('damage') + b(s[1]) + (b('text') + n(0) + b(how) if isinstance(how, bytes) else b(how) + n(0) + b('') if isinstance(how, str) else b('at') + n(how) + b(''))
    if s[0] == 'put':
        return b('put') + b(s[1]) + n(s[2]) + n(int(s[3]))
    return b(s[0]) + (b(s[1]) if s[0] == 'gone' else b'')


def sequence(m, said, files, exe):
    """what u4's `run` makes of a sequence's answers and files"""
    same = lambda x: m.same(x, exe)
    out, called = [], {}
    for o, e, c in said:
        if e == b'courts':
            out.append((b'%d' % len(o.split()), b'', 0))
        elif e == b'count':
            there = [x for x in o.decode().split('\n') if x]
            out.append((repr((sorted(m.collections.Counter(os.path.splitext(f)[1] for f in there).items()), sorted(f for f in there if not re.match(r'(lib)?[0-9a-f]{16}\.', f)))).encode(), b'', 0))
        else:
            out.append((same(o), same(e), c))
    for name in sorted(files):
        if name.startswith((m.KEPT + '/images/', m.KEPT + '/haro.exe')):
            continue
        f, to = re.match(r'(.*[\\/]forged[\\/])([0-9a-f]{16})([\\/].*)', name), name
        lang = f and files.get(f[1] + f[2] + '/LANGUAGE')
        if lang:
            lang = lang.decode()
            to = '%sH-%s-%s%s' % (f[1], lang, m.sha(files[f[1] + f[2] + '/' + lang + '_court.haro'])[:8], f[3])
        to = same(to.encode()).decode()
        holds = same(files[name]) if isinstance(files[name], bytes) else files[name]
        called[to] = b'\n'.join(sorted([called[to], holds])) if isinstance(called.get(to), bytes) and isinstance(holds, bytes) else holds
    return out, called


class Board:
    def __init__(self, at, root, home, ms):
        self.at, self.root, self.home, self.ms, self.started = at, root, home, ms, 0
        os.makedirs(at)

    def task(self, unit, p, blob):
        m = self.ms[unit]
        name = '%s/%s/%s' % (unit, p.kind, re.sub(r'[^\w.@-]', '-', p.name))
        env = {'HARO_HOME': '/home', 'STZ_ENGINE_DIR': '/no-engine', 'LANG': 'C.UTF-8', 'PATH': '/bin', 'HOME': '/home', 'TMPDIR': '/tmp'}
        if unit == 'u3':
            env['HARO_NOIMAGE'] = '1'
            steps = [('run', p.args, p.cwd, p.env, p.stdin)]
        else:
            env['HARO_CACHE'] = '/at/' + name + '/.kept/images'
            steps = p.steps
        files = many(p.files.items(), lambda x: b(x[0]) + n(blob(m.bytes_of(x[1]))))
        # an emulated processor is about twenty times slower than this machine's
        return b(b(name) + n(int(p.limit * 6000)) + files + pairs(env) + many(steps, step))

    def answer(self, unit, p, data):
        r, m = Reader(data), self.ms[unit]
        said = [(r.b(), r.b(), r.n('<i')) for _ in range(r.n())]
        files = {}
        while r.at < len(data):
            name, how, held = r.b().decode('utf-8', 'surrogateescape'), r.n('<B', 1), r.b()
            files[name] = None if how == 0 else held if how == 1 else int(held)
        said = [(o, e, 'no end' if c == 999 else c) for o, e, c in said]
        if unit == 'u3':
            return said[0] + (files,)
        return sequence(m, said, files, '/haro')

    def ask(self, exe, ps):
        """the answer of the haro at `exe` to each program, in their order"""
        shares = [ps[i::SHARES] for i in range(SHARES)]
        with concurrent.futures.ThreadPoolExecutor(SHARES) as ex:
            got = list(ex.map(lambda s: self.start(exe, s), shares))
        out = [None] * len(ps)
        for i, g in enumerate(got):
            out[i::SHARES] = g
        return out

    def start(self, exe, ps):
        if not ps:
            return []
        blobs, index = [], {}

        def blob(x):
            if x not in index:
                index[x] = len(blobs)
                blobs.append(x)
            return index[x]
        tasks = many([self.task(unit, p, blob) for unit, p in ps], lambda x: x)
        self.started += 1
        at = os.path.join(self.at, str(self.started))
        os.makedirs(at)
        disk = [('dev', 0o40755, b'', (0, 0)), ('dev/console', 0o20600, b'', (5, 1)), ('tmp', 0o41777, b'', (0, 0)), ('proc', 0o40755, b'', (0, 0)), ('sys', 0o40755, b'', (0, 0)),
                ('at', 0o40755, b'', (0, 0)), ('home', 0o40755, b'', (0, 0)), ('first', 0o100755, bytes_of(os.path.join(self.root, FIRST)), (0, 0)),
                ('haro', 0o100755, bytes_of(exe), (0, 0)), ('tasks', 0o100644, many(blobs) + tasks, (0, 0))]
        disk += [('home/' + f, 0o100644, x, (0, 0)) for f, x in self.home.items()]
        disk_at, card = os.path.join(at, 'disk.cpio'), os.path.join(at, 'card')
        with open(disk_at, 'wb') as f:
            f.write(cpio(disk))
        with open(card, 'wb') as f:
            f.truncate(CARD)
        machine = os.path.join(self.root, MACHINE)
        r = subprocess.run(['timeout', '1500', 'qemu-system-aarch64', '-M', 'raspi4b', '-dtb', machine + TREE, '-nographic', '-no-reboot', '-kernel', machine + KERNEL,
                            '-initrd', disk_at, '-drive', 'file=%s,if=sd,format=raw' % card, '-append', 'console=ttyAMA0 quiet loglevel=1 panic=-1 rdinit=/first'],
                           capture_output=True, stdin=subprocess.DEVNULL)
        console = r.stdout.decode('utf-8', 'replace').replace('\r', '')
        with open(card, 'rb') as f:
            size = struct.unpack('<Q', f.read(8))[0]
            data = f.read(size)
        os.remove(card)
        os.remove(disk_at)
        if 'BOARD: every task is answered' not in console or len(data) != size:
            raise SystemExit('the board did not answer (qemu ended with %d): %s' % (r.returncode, (console + r.stderr.decode('utf-8', 'replace'))[-1500:]))
        for line in re.findall(r'BOARD: .*', console):
            print('  board %d %s, %s' % (self.started, os.path.basename(os.path.dirname(exe)), line[7:]), flush=True)
        r, out = Reader(data), []
        for unit, p in ps:
            out.append(self.answer(unit, p, r.b()))
        return out
