"""Every protection of v0.95 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v95/plant-build and the court is run on it once per plant. With
HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by themselves.
Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v95/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v95', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("sig.zig").plant'

# what each plant switches off, and the fixtures that must then fail
PLANTS = [
    (1, ['F02', 'F03', 'F04', 'F05', 'F06', 'F11', 'F12'], 'an offset is cut to 32 bits on its way to the file'),
    (2, ['F01', 'F02', 'F03', 'F04', 'F07', 'F13'], 'FTell answers through 32 bits'),
    (3, ['F02', 'F03', 'F04', 'F05', 'F06', 'F10', 'F11', 'F12'], 'the bound on an offset is the old one, 2 GB'),
    (4, ['F10'], 'the bound on an offset is past the last whole number a float holds exactly'),
]
# the substitutions, each standing once in its file; plants 3 and 4 change one comparison, so they are one substitution
SUBS = [
    ('main.zig', '    return if (is_win) _fseeki64(f, off, whence) else fseeko(f, off, whence);',
     f'    const o: i64 = if ({ON}(1)) @as(i32, @truncate(off)) else off;\n    return if (is_win) _fseeki64(f, o, whence) else fseeko(f, o, whence);'),
    ('main.zig', '    return if (is_win) _ftelli64(f) else ftello(f);',
     f'    const p: i64 = if (is_win) _ftelli64(f) else ftello(f);\n    return if ({ON}(2)) @as(i32, @truncate(p)) else p;'),
    ('main.zig', '@abs(off) > max_file_pos or',
     f'@abs(off) > (if ({ON}(3)) 2147483647.0 else if ({ON}(4)) 9.2e18 else max_file_pos) or'),
]
PLANT_FN = '''
var plant_n: ?u32 = null;
pub fn plant(n: u32) bool {
    if (plant_n == null) {
        const t = std.process.getEnvVarOwned(std.heap.page_allocator, "HARO_PLANT") catch "0";
        plant_n = std.fmt.parseInt(u32, t, 10) catch 0;
    }
    return plant_n.? == n;
}
'''


def digest(b):
    return hashlib.sha256(b).hexdigest()


def build():
    names = sorted({f for f, _, _ in SUBS} | {'sig.zig'})
    kept = {n: open(os.path.join(SRC, n), 'rb').read() for n in names}
    text = {n: b.decode('utf-8') for n, b in kept.items()}
    crlf = {n: '\r\n' in t for n, t in text.items()}
    text = {n: t.replace('\r\n', '\n') for n, t in text.items()}
    for f, a, b in SUBS:
        if text[f].count(a) != 1:
            sys.exit(f'its text stands {text[f].count(a)} times in {f}, not once: {a!r}')
        text[f] = text[f].replace(a, b)
    text['sig.zig'] += PLANT_FN
    try:
        for n, t in text.items():
            open(os.path.join(SRC, n), 'wb').write((t.replace('\n', '\r\n') if crlf[n] else t).encode('utf-8'))
        r = subprocess.run([sys.executable, '-I', JOBCAP, '--mb', '6000', '--', 'D:/Zig/zig.exe', 'build', '-Doptimize=ReleaseFast', '-j2', '-p', OUT],
                           cwd=os.path.join(ROOT, 'vm'), capture_output=True)
    finally:
        for n, b in kept.items():
            open(os.path.join(SRC, n), 'wb').write(b)
        for n, b in kept.items():
            assert digest(open(os.path.join(SRC, n), 'rb').read()) == digest(b), n
    if r.returncode != 0:
        sys.exit('the plant build failed:\n' + '\n'.join(l for l in r.stderr.decode('utf-8', 'replace').splitlines() if 'error' in l)[:1500])


def court(n):
    env = dict(os.environ, HARO_PLANT=str(n))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'court.py'), '--vm', os.path.join(OUT, 'bin', 'haro.exe')], capture_output=True, env=env, cwd=ROOT)
    return set(re.findall(r'^(\w\d\d) FAIL', r.stdout.decode('utf-8', 'replace'), re.M))


def main():
    if '--built' not in sys.argv:
        build()
    clean = court(0)
    if clean:
        sys.exit(f'the plant build with no plant on fails {sorted(clean)}: nothing is proved')
    missed = 0
    for n, want, what in PLANTS:
        got = court(n)
        ok = set(want) <= got
        missed += not ok
        print(f'P{n} {"caught" if ok else "MISSED"}  {what} -- fails {" ".join(sorted(got)) or "nothing"}' + ('' if ok else f', wanted {" ".join(want)}'), flush=True)
    print(f'v0.95 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
