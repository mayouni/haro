"""Every protection of v0.92 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v92/plant-build and the court is run on it once per plant. With
HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by themselves.
Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v92/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v92', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("sig.zig").plant'

PLANTS = [
    (1, ['F03'], 'a `for`\'s own `to` is taken for a range\'s', 'lift.zig', 'if (for_to != null and for_to.? == brackets.items.len) {\n                for_to = null;', f'if (for_to != null and for_to.? == brackets.items.len and !{ON}(1)) {{\n                for_to = null;'),
    (2, ['F03'], 'a `for ... in`\'s range is taken for the `for`\'s own `to`', 'lift.zig', 'if (eq(w, "in") and for_to != null', f'if (eq(w, "in") and !{ON}(2) and for_to != null'),
    (3, ['F01', 'F02'], 'the compiler\'s text keeps the shift the grammar was given', 'lift.zig', '    if (m.tos) {\n', f'    if (m.tos and !{ON}(3)) {{\n'),
    (4, ['F07'], 'a range of ranges', 'compile.zig', 'if (self.haroNode(n) and std.mem.eql(u8, x.kind(), "binary_expression")', f'if (!{ON}(4) and self.haroNode(n) and std.mem.eql(u8, x.kind(), "binary_expression")'),
    (5, ['F08'], 'the checker is silent on an old range', 'check.zig', 'if (!lift.isHaro(self.file) or n.namedChildCount() < 2) return;', f'if (!lift.isHaro(self.file) or n.namedChildCount() < 2 or {ON}(5)) return;'),
    (6, ['F14'], 'an old parent passes where no method stands', 'compile.zig', 'if (c.eval == null and c.file_fault == null and c.haroNode(p.node)) {\n            var pk', f'if (c.eval == null and !{ON}(6) and c.file_fault == null and c.haroNode(p.node)) {{\n            var pk'),
    (7, ['F10'], 'Haro\'s own parser reads the word as a name', 'parse.zig', 'for (pl.tos) |x| try p.acts.put(alloc, x, .range_to);', f'if (!{ON}(7)) for (pl.tos) |x| try p.acts.put(alloc, x, .range_to);'),
    (8, ['F12'], 'an Eval\'s text keeps the shift', 'compile.zig', 'lift.placeMarks("eval", &.{}, lf.inserts, lf.src, snippet);', f'lift.placeMarks("eval", &.{{}}, lf.inserts, lf.src, if ({ON}(8)) "" else snippet);'),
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
    print(f'v0.92 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
