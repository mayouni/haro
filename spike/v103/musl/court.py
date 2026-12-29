"""HARO-MUSLMATH-01: Sin, Exp, Log, Pow and the ten others on a haro of any platform, against fixtures.json, whose answers come from no C
library (make_fixtures.py). A build passes when each answer is within the fixture's number of floats of the nearest one, when
refused.haro prints refused.txt, and when both programs end with 0.

  python spike/v103/musl/court.py here:<haro.exe> wsl:<a Linux haro> arm:<a static ARM haro> ...

  here   a Windows build, started as it is
  wsl    an x86_64 Linux build, started in WSL
  arm    a static aarch64 build, started as the first program of an emulated Raspberry Pi 4 (QEMU's raspi4b, in WSL): the kernel and
         the board's tree are Harobanda's, read from its checkout (--harobanda <folder>) and copied; nothing is written there

  --rung spike/v103/fixtures.json      the cases of that rung too, on every build given

Two builds of the same C library need not agree to the last digit, so after the verdicts the court says how many answers differ
between the builds it was given; that is a count and no verdict.
"""
import concurrent.futures
import json
import os
import re
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WORK = os.path.join(ROOT, 'runtime', 'musl', 'court')
args = sys.argv[1:]
BANDA = os.path.join(os.path.dirname(ROOT), 'harobanda')
if '--harobanda' in args:
    i = args.index('--harobanda')
    BANDA = args[i + 1]
    del args[i:i + 2]
RUNG = None
if '--rung' in args:
    i = args.index('--rung')
    RUNG = os.path.abspath(args[i + 1])
    del args[i:i + 2]
POOL = concurrent.futures.ThreadPoolExecutor(4)  # an emulated board takes under 300 MB and three seconds
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ENV = dict(os.environ, HARO_NOIMAGE='1', MSYS_NO_PATHCONV='1')


def in_wsl(path):
    path = os.path.abspath(path).replace('\\', '/')
    return '/mnt/' + path[0].lower() + path[2:]


def cpio(entries):
    """an initramfs (cpio newc): (name, mode, bytes, device) each"""
    out = b''
    for ino, (name, mode, data, dev) in enumerate(entries + [('TRAILER!!!', 0, b'', (0, 0))], 1):
        fields = [ino, mode, 0, 0, 1, 0, len(data), 0, 0, dev[0], dev[1], len(name) + 1, 0]
        out += b'070701' + ''.join('%08X' % f for f in fields).encode() + name.encode() + b'\0'
        out += b'\0' * (-len(out) % 4) + data
        out += b'\0' * (-len(out) % 4)
    return out


def run(how, exe, files, words, key):
    """(what `haro <words>` wrote in a folder holding `files`, how it ended)"""
    d = os.path.join(WORK, key)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    if how == 'arm':
        with open(exe, 'rb') as f:
            haro = f.read()
        with open(os.path.join(d, 'initramfs.cpio'), 'wb') as f:
            f.write(cpio([('dev', 0o40755, b'', (0, 0)), ('dev/console', 0o20600, b'', (5, 1)), ('tmp', 0o41777, b'', (0, 0)), ('haro', 0o100755, haro, (0, 0))]
                         + [(name, 0o100644, text.encode('utf-8'), (0, 0)) for name, text in files.items()]))
        r = subprocess.run(['wsl', '--cd', in_wsl(d), '-e', 'timeout', '120', 'qemu-system-aarch64', '-M', 'raspi4b', '-dtb', in_wsl(os.path.join(WORK, 'bcm2711-rpi-4-b.qemu.dtb')),
                            '-nographic', '-no-reboot', '-kernel', in_wsl(os.path.join(WORK, 'Image')), '-initrd', 'initramfs.cpio', '-append',
                            'console=ttyAMA0 quiet loglevel=1 panic=-1 HARO_NOIMAGE=1 rdinit=/haro -- ' + ' '.join(words)],
                           capture_output=True, stdin=subprocess.DEVNULL, env=ENV, timeout=200)
        said = r.stdout.decode('utf-8', 'replace').replace('\r', '')
        os.remove(os.path.join(d, 'initramfs.cpio'))
        with open(os.path.join(d, 'console.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(said + r.stderr.decode('utf-8', 'replace').replace('\r', ''))
        # the kernel stops when its first program ends, and says how that program ended
        m = re.search(r'(\[ *[0-9.]+\] )?Kernel panic - not syncing: Attempted to kill init! exitcode=0x([0-9a-f]+)', said)
        if not m:
            return said, f'no end of the program on the console (qemu ended with {r.returncode})'
        status = int(m.group(2), 16)
        return said[:m.start()], status >> 8 if status & 127 == 0 else f'signal {status & 127}'
    for name, text in files.items():
        with open(os.path.join(d, name), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    start = [exe] if how == 'here' else ['wsl', '--cd', in_wsl(d), '-e', 'env', 'HARO_NOIMAGE=1', in_wsl(exe)]
    r = subprocess.run(start + words, capture_output=True, stdin=subprocess.DEVNULL, env=ENV, timeout=120, cwd=d)
    return (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n'), r.returncode


def place(x):
    """the number of a float in the order of floats"""
    n = struct.unpack('<q', struct.pack('<d', x))[0]
    return n if n >= 0 else -(n & 0x7FFFFFFFFFFFFFFF)


def judge(how, exe, key):
    (said, end), (no, no_end) = POOL.map(lambda p: run(how, exe, {p: read(p)}, [p], f'{key}/{p[:-5]}'), ('maths.haro', 'refused.haro'))
    lines, bad, away = said.split('\n')[:-1], [], {}
    if end != 0:
        bad.append(f'maths.haro ended with {end}: {said[-200:]!r}')
    if len(lines) != len(cases):
        bad.append(f'maths.haro wrote {len(lines)} lines of {len(cases)}')
    for c, line in zip(cases, lines):
        try:
            n = abs(place(float(line)) - place(float(c['nearest'])))
        except ValueError:
            bad.append(f'{c["call"]}: {line!r} is no number')
            continue
        away[n] = away.get(n, 0) + 1
        if n > c['within']:
            bad.append(f'{c["call"]}: {line}, {n} floats from {c["nearest"]}')
    if no_end != 0 or no != read('refused.txt'):
        bad.append(f'refused.haro ended with {no_end} and wrote {no[-300:]!r}')
    return lines, bad, away


def rung(how, exe, key, path):
    """the cases of a rung's own fixtures, as its court runs them"""
    def one(c):
        said, end = run(how, exe, dict(c.get('files', {}), **{'main.haro': c['program']}), c.get('args', ['main.haro']), f'{key}/{c["id"]}')
        ok = end == c['exit'] and ('prints' not in c or said == c['prints']) and all(h in said for h in c.get('has', []))
        return None if ok else f'{c["id"]} ended with {end} and wrote {said[:200]!r}'
    with open(path, encoding='utf-8') as f:
        its = json.load(f)['cases']
    bad = [b for b in POOL.map(one, its) if b]
    print(f'     {len(its) - len(bad)} of {len(its)} cases of {os.path.relpath(path, ROOT)}')
    return bad


def read(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as f:
        return f.read()


cases = json.loads(read('fixtures.json'))['cases']
if not args:
    sys.exit(__doc__)
os.makedirs(WORK, exist_ok=True)
if any(a.startswith('arm:') for a in args):
    for name in ('Image', 'bcm2711-rpi-4-b.qemu.dtb'):
        shutil.copyfile(os.path.join(BANDA, 'zig-out', 'image', 'makeen_box', name), os.path.join(WORK, name))
failed, answers = 0, []
for i, a in enumerate(args):
    how, exe = a.split(':', 1)
    if how not in ('here', 'wsl', 'arm') or not os.path.isfile(exe):
        sys.exit(f'no build to run at {a}')
    lines, bad, away = judge(how, exe, str(i))
    print(a)
    print('     ' + (', '.join(f'{n} answers {k} floats away' if k else f'{n} the nearest float' for k, n in sorted(away.items())) or 'no answer read'))
    if RUNG:
        bad += rung(how, exe, str(i), RUNG)
    failed += bool(bad)
    answers.append((a, lines))
    print('     ' + ('FAIL' if bad else 'ok'))
    for b in bad[:8]:
        print('       ' + b)
for i, (a, x) in enumerate(answers):
    for b, y in answers[i + 1:]:
        if len(x) == len(y) == len(cases):
            print(f'     {sum(p != q for p, q in zip(x, y))} of {len(cases)} answers differ between {a} and {b}')
print(f'HARO-MUSLMATH-01: {len(args) - failed} of {len(args)} builds pass, {len(cases)} answers each')
sys.exit(1 if failed else 0)
