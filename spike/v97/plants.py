"""Every protection of v0.97 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap, into runtime/v97/plant-build) and the court is run on it once per plant.
With HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by
themselves. Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v97/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v97', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("sig.zig").plant'

# what each plant switches off, and the fixtures that must then fail
PLANTS = [
    (1, ['L01', 'L02', 'L03', 'L04', 'L05', 'L06', 'L07', 'L08'], "a decimal bound is left a decimal and the loop does not read its bound's type"),
    (2, ['L15', 'L16'], "the loop does not read its bound's type"),
    (3, ['L09', 'L10', 'L11', 'L12', 'L13'], 'a decimal counter is made a float where the loop starts'),
    (4, ['L09'], 'a loop by ones steps a decimal counter through floats'),
    (5, ['L10', 'L11', 'L12', 'L13'], 'a loop by a step steps a decimal counter through floats'),
    (6, ['L05'], 'a decimal bound is floored going down too'),
    (7, ['R25'], 'a .ring file is reported'),
    (8, ['R21', 'R27', 'R28'], 'a whole decimal is reported as a fraction'),
    (9, ['R26'], 'a call site is written each time it runs'),
    (10, ['R29'], 'the report replaces its file where it should add to it'),
    (11, ['R01', 'R02', 'R03', 'R04', 'R05', 'R06', 'R07', 'R08', 'R09', 'R10', 'R13', 'R14', 'R15', 'R16', 'R17', 'R18', 'R19', 'R20'],
     'the built-ins are not reported'),
    (12, ['R11', 'R12'], 'Insert and Del are not reported'),
]
# the substitutions, each standing once in its file
SUBS = [
    ('main.zig', '                    } else if (bv.tag == .dec) {\n                        // v0.97 (HARO-FORBOUND-DECIMAL-01): a decimal bound becomes',
     f'                    }} else if (bv.tag == .dec and !{ON}(1)) {{\n                        // v0.97 (HARO-FORBOUND-DECIMAL-01): a decimal bound becomes'),
    ('main.zig', '                if (av.tag == .int and bv.tag == .int) {',
     f'                if (av.tag == .int and (bv.tag == .int or {ON}(1) or {ON}(2))) {{'),
    ('main.zig', '                if (!(av.tag == .int and sv.tag == .int and bv.tag == .int)) {',
     f'                if (!(av.tag == .int and sv.tag == .int and (bv.tag == .int or {ON}(1) or {ON}(2)))) {{'),
    ('main.zig', '                } else if (av.tag != .num and bv.tag != .num and sv.tag != .num) {',
     f'                }} else if (av.tag != .num and bv.tag != .num and sv.tag != .num and !{ON}(3)) {{'),
    ('main.zig', '                if (av.tag != .num and bv.tag != .num) {',
     f'                if (av.tag != .num and bv.tag != .num and !{ON}(4)) {{'),
    ('main.zig', '                    if (av.tag != .num and bv.tag != .num and sv.tag != .num) {',
     f'                    if (av.tag != .num and bv.tag != .num and sv.tag != .num and !{ON}(5)) {{'),
    ('main.zig', '        return @intCast(if (going_up) @divFloor(c, p) else -@divFloor(-c, p));',
     f'        return @intCast(if (going_up or {ON}(6)) @divFloor(c, p) else -@divFloor(-c, p));'),
    ('main.zig', '        if (!self.strictAt(pc)) return;\n        const path = g_whole_log orelse return;',
     f'        if (!self.strictAt(pc) and !{ON}(7)) return;\n        const path = g_whole_log orelse return;'),
    ('main.zig', '            if (hasFraction(v)) @as([]const u8, "fraction") else "whole",',
     f'            if (hasFraction(v) or {ON}(8)) @as([]const u8, "fraction") else "whole",'),
    ('main.zig', '        if (gop.found_existing) return;', f'        if (gop.found_existing and !{ON}(9)) return;'),
    ('main.zig', '        const f = fopen(path, "ab") orelse return;',
     f'        const f = fopen(path, if ({ON}(10)) "wb" else "ab") orelse return;'),
    ('main.zig', '                if (g_whole_log != null) switch (which) {', f'                if (g_whole_log != null and !{ON}(11)) switch (which) {{'),
    ('main.zig', '                if (g_whole_log != null) self.wholeReport(pc, fsp, "Insert", "index", 1, regs[base + in.b]);',
     f'                if (g_whole_log != null and !{ON}(12)) self.wholeReport(pc, fsp, "Insert", "index", 1, regs[base + in.b]);'),
    ('main.zig', '                if (g_whole_log != null) self.wholeReport(pc, fsp, "Del", "index", 1, regs[base + in.b]);',
     f'                if (g_whole_log != null and !{ON}(12)) self.wholeReport(pc, fsp, "Del", "index", 1, regs[base + in.b]);'),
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
    # a text that holds another's: the longer first
    for f, a, b in sorted(SUBS, key=lambda x: -len(x[1])):
        if text[f].count(a) != 1:
            sys.exit(f'after the longer substitutions its text stands {text[f].count(a)} times in {f}: {a!r}')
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
    print('built ' + OUT, flush=True)


def court(n=0):
    env = dict(os.environ, HARO_PLANT=str(n))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'court.py'), '--vm', os.path.join(OUT, 'bin', 'haro.exe')], stdin=subprocess.DEVNULL,
                       capture_output=True, env=env, cwd=ROOT)
    return set(re.findall(r'^(\w\d\d) FAIL', r.stdout.decode('utf-8', 'replace'), re.M))


def main():
    if '--built' not in sys.argv:
        build()
    clean = court()
    if clean:
        sys.exit(f'the plant build with no plant on fails {sorted(clean)}: nothing is proved')
    missed = 0
    for n, want, what in PLANTS:
        got = court(n)
        ok = set(want) <= got
        missed += not ok
        print(f'P{n} {"caught" if ok else "MISSED"}  {what} -- fails {" ".join(sorted(got)) or "nothing"}' + ('' if ok else f', wanted {" ".join(want)}'), flush=True)
    print(f'v0.97 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
