"""Every protection of v0.90 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v90/plant-build and the court is run on it once per plant. With
HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by themselves.
Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v90/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v90', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("sig.zig").plant'

PLANTS = [
    (1, ['F13'], 'a definition without its end is laid out all the same', 'layout.zig', 'if (plan == null) {', f'if (plan == null and !{ON}(1)) {{'),
    (2, ['F18'], 'a block closed by an old word is laid out', 'layout.zig', 'if (lift.old_end) |o| {', f'if (if ({ON}(2)) null else lift.old_end) |o| {{'),
    (3, ['F15'], 'a declaration is read as code', 'layout.zig', 'if (declaration(src)) {', f'if (declaration(src) and !{ON}(3)) {{'),
    (4, ['F06'], 'a line inside a text is laid out like any other', 'layout.zig', 'const body = if (l.raw) text', f'const body = if (l.raw and !{ON}(4)) text'),
    (5, ['F06'], 'the blanks before a text\'s own line end go', 'layout.zig', 'const text = if (next_raw) whole', f'const text = if (next_raw and !{ON}(5)) whole'),
    (6, ['F10'], 'a bracket counts for itself, not for its line', 'layout.zig', 'if (i == 0 or l.rows[i - 1] != r) inside += 1;', f'if (i == 0 or l.rows[i - 1] != r or {ON}(6)) inside += 1;'),
    (7, ['F09'], '`iN++` goes on to the next line', 'layout.zig', 'src[l.last - 1] == b) return false;', f'src[l.last - 1] == b and !{ON}(7)) return false;'),
    (8, ['F07'], 'else and case stand a level in', 'layout.zig', 'if (depth > 0 and oneOf(w, &.{ "end", "again", "else",', f'if (depth > 0 and !({ON}(8) and !std.mem.eql(u8, w, "end")) and oneOf(w, &.{{ "end", "again", "else",'),
    (9, ['F12'], 'every line ends with LF', 'layout.zig', 'const crlf = !last and', f'const crlf = !{ON}(9) and !last and'),
    (10, ['F14'], 'a file the parser reads with an error is laid out', 'layout.zig', 'if (l.tree.root().hasError()) {', f'if (l.tree.root().hasError() and !{ON}(10)) {{'),
    (11, ['F01', 'F10'], 'a .haro file goes to the old printer', 'fmt.zig', 'if (haro) return layout.format', f'if (haro and !{ON}(11)) return layout.format'),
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
    names = sorted({p[3] for p in PLANTS} | {'sig.zig'})
    kept = {n: open(os.path.join(SRC, n), 'rb').read() for n in names}
    text = {n: b.decode('utf-8') for n, b in kept.items()}
    crlf = {n: '\r\n' in t for n, t in text.items()}
    text = {n: t.replace('\r\n', '\n') for n, t in text.items()}
    for n, _, _, f, a, b in PLANTS:
        if text[f].count(a) != 1:
            sys.exit(f'P{n}: its text stands {text[f].count(a)} times in {f}, not once: {a!r}')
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
    for n, want, what, *_ in PLANTS:
        got = court(n)
        ok = set(want) <= got
        missed += not ok
        print(f'P{n} {"caught" if ok else "MISSED"}  {what} -- fails {" ".join(sorted(got)) or "nothing"}' + ('' if ok else f', wanted {" ".join(want)}'), flush=True)
    print(f'v0.90 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
