"""A library that holds pointers of its own, opened by haro on Linux and on a Raspberry Pi (AICHA-BOXDATA-01). A haro for Linux with glibc calls it. The
one for the board is a single file that holds its C library, and that C library opens no other: haro must say so by name, and the program goes on.
The Zig program's opened it without placing its pointers, and crashed at the first call: it is asked too, to show that the library tells the two apart.

  python -I spike/rust/u6/library.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WORK = 'runtime/rust/u6/library'
SOURCE = """
typedef struct { unsigned long long bits; unsigned tag, len; } Value;
typedef int (*Native)(const Value *, unsigned, Value *);
typedef struct { void (*give)(const char *, Native); } Host;
const char *rivers[] = {"Nile", "Niger", "Haro"};
static int river(const Value *v, unsigned n, Value *out) {
    const char *t = rivers[v[0].bits - 1];
    unsigned len = 0;
    while (t[len]) len++;
    out->bits = (unsigned long long)t; out->tag = 3; out->len = len;
    return 0;
}
unsigned rpp_abi_version(void) { return 3; }
int rpp_init(const Host *h) { h->give("theriver", river); return 0; }
"""
PROGRAM = b"""try
	LoadLib("./librivers.so")
	print theriver(3)
catch eAny
	print "refused: " + eAny.Message()
end
print "the program goes on"
"""
OPENED = b'Haro\nthe program goes on\n'
REFUSED = b'\nLibrary File : ./librivers.sorefused: Error (R38) : Runtime Error in loading the dynamic library\nthe program goes on\n'
RUST = 'runtime/rust/target/%s/%s/haro'


def inside():
    sys.path.insert(0, HERE)
    sys.argv = sys.argv[:1]
    import away
    os.chdir(ROOT)
    off = 0

    def judge(what, said, wanted):
        nonlocal off
        right = (said[0], said[2]) == (wanted, 0) if wanted else (said[0], said[2]) != (OPENED, 0)
        off += not right
        print('%-34s %s  %r, ended with %s' % (what, 'as it must' if right else 'WRONG', said[0][-120:], said[2]), flush=True)

    at = '/dev/shm/haro-library'
    subprocess.run(['rm', '-rf', at], check=True)
    os.makedirs(at)
    with open(WORK + '/x86_64/librivers.so', 'rb') as a, open(at + '/librivers.so', 'wb') as f, open(at + '/main.haro', 'wb') as g:
        f.write(a.read())
        g.write(PROGRAM)
    for tag, exe in [('zig', 'runtime/v103x/inst-linux/bin/haro')] + [(p, RUST % ('x86_64-unknown-linux-gnu', p)) for p in ('release', 'checked')]:
        r = subprocess.run([os.path.join(ROOT, exe), './main.haro'], cwd=at, capture_output=True, env={'HARO_NOIMAGE': '1', 'LD_LIBRARY_PATH': at}, stdin=subprocess.DEVNULL)
        judge('Linux, ' + tag, (r.stdout, r.stderr, r.returncode), OPENED)
    ms = away.units()
    board = away.boards.Board(at + '/board', ROOT, {}, ms)
    away.boards.SHARES = 1
    with open(WORK + '/aarch64/librivers.so', 'rb') as f:
        ask = [('u3', ms['u3'].program('library', 'rivers', {'main.haro': PROGRAM, 'librivers.so': f.read()}, ['main.haro'], limit=4))]
    for tag, exe in [('zig', 'runtime/v103x/inst-arm/bin/haro')] + [(p, RUST % ('aarch64-unknown-linux-musl', p)) for p in ('release', 'checked')]:
        judge('Raspberry Pi, ' + tag, board.ask(os.path.join(ROOT, exe), ask)[0], None if tag == 'zig' else REFUSED)
    subprocess.run(['rm', '-rf', at], check=True)
    return 1 if off else 0


def main():
    if '--inside' in sys.argv:
        return inside()
    for cpu, target in (('x86_64', 'x86_64-linux-gnu.2.28'), ('aarch64', 'aarch64-linux-musl')):
        to = os.path.join(ROOT, WORK, cpu)
        os.makedirs(to, exist_ok=True)
        with open(os.path.join(to, 'rivers.c'), 'w', encoding='utf-8') as f:
            f.write(SOURCE)
        subprocess.run(['zig', 'cc', '-target', target, '-shared', '-fPIC', '-nostdlib', '-O1', '-o', 'librivers.so', 'rivers.c'], cwd=to, check=True)
    here = '/mnt/' + ROOT[0].lower() + ROOT[2:].replace('\\', '/')
    return subprocess.run(['wsl', '-e', 'python3', '-B', here + '/spike/rust/u6/library.py', '--inside'], stdin=subprocess.DEVNULL).returncode


if __name__ == '__main__':
    sys.exit(main())
