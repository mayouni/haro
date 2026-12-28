"""Every protection of v0.103 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v103/plant-build and the court is run on it once per plant.
With HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by
themselves. Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v103/plants.py [--built]        --built: the build is there already, only the courts run
"""
import concurrent.futures
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v103', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("hook.zig").plant'

PLANTS = [
    (1, ['F01', 'F02', 'F06', 'F07', 'F08', 'F09', 'F10', 'F11', 'F12'], 'the units are rounded to a float before the division, as from v0.52 to v0.102', 'decimal.zig',
     '    if (mag <= 1 << 53) return',
     f'    if (mag <= 1 << 53 or {ON}(1)) return'),
    (2, ['F13'], 'what is left over the division is not looked at', 'decimal.zig',
     '    const q = n / p | @intFromBool(n % p != 0);',
     f'    const q = n / p | @intFromBool(n % p != 0 and !{ON}(2));'),
    (3, ['F02', 'F08'], 'the sign is lost past 2^53 units', 'decimal.zig',
     '    return if (x.c < 0) -f else f;',
     f'    return if (x.c < 0 and !{ON}(3)) -f else f;'),
    (4, ['G01', 'G02', 'G04', 'G05'], 'Floor and Ceil of an exact number go through a float', 'main.zig',
     '        return v.tag == .int or v.tag == .dec;\n    }\n\n    fn decOf',
     f'        return (v.tag == .int or v.tag == .dec) and !{ON}(4);\n    }}\n\n    fn decOf'),
    (5, ['G08'], 'Floor of a .ring file reads the decimal, not the number that file sees', 'main.zig',
     '                    .floor => out = if (exactOf(regs[A]) and self.strictAt(pc))',
     f'                    .floor => out = if (exactOf(regs[A]) and (self.strictAt(pc) or {ON}(5)))'),
    (6, ['G01', 'G02', 'G03'], 'Ceil of a decimal that is not whole is the integer below', 'decimal.zig',
     '    return @divFloor(x.c, p) + @intFromBool(@mod(x.c, p) != 0);',
     f'    return @divFloor(x.c, p) + @intFromBool(@mod(x.c, p) != 0 and !{ON}(6));'),
    (7, ['G09'], 'the whole number of a decimal goes through a float', 'main.zig',
     '        if (x.tag == .dec and self.strictAt(pc)) return @divTrunc(',
     f'        if (x.tag == .dec and self.strictAt(pc) and !{ON}(7)) return @divTrunc('),
    (9, ['G08'], 'a bit operator of a .ring file reads the decimal\'s own whole number', 'main.zig',
     '    inline fn bitArg(self: *VM, x: Value, pc: u32) i64 {\n',
     f'    inline fn bitArg(self: *VM, x: Value, pc: u32) i64 {{\n        if (x.tag == .dec and {ON}(9)) return @divTrunc(x.p.i, @as(i64, @intCast(decimal.pow10(x._r))));\n'),
    (8, ['V01'], 'the version is not this rung\'s', 'haro.zig',
     '@import("version.zig").number',
     f'if ({ON}(8)) "0.102" else @import("version.zig").number'),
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
    names = sorted({p[3] for p in PLANTS} | {'hook.zig'})
    kept = {n: open(os.path.join(SRC, n), 'rb').read() for n in names}
    text = {n: b.decode('utf-8') for n, b in kept.items()}
    crlf = {n: '\r\n' in t for n, t in text.items()}
    text = {n: t.replace('\r\n', '\n') for n, t in text.items()}
    for n, _, _, f, a, b in PLANTS:
        if b is None:
            continue
        if text[f].count(a) != 1:
            sys.exit(f'P{n}: its text stands {text[f].count(a)} times in {f}, not once: {a!r}')
        text[f] = text[f].replace(a, b)
    text['hook.zig'] += PLANT_FN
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
    r = subprocess.run([sys.executable, os.path.join(HERE, 'court.py'), '--vm', os.path.join(OUT, 'bin', 'haro.exe'), '--tag', f'plant{n}'],
                       capture_output=True, env=env, cwd=ROOT)
    said = r.stdout.decode('utf-8', 'replace')
    if 'v0.103:' not in said:
        return None
    return set(re.findall(r'^(\w\d\d) FAIL', said, re.M))


def main():
    if '--built' not in sys.argv:
        build()
    clean = court(0)
    if clean or clean is None:
        sys.exit(f'the plant build with no plant on fails {sorted(clean or [])}: nothing is proved')
    missed = 0
    # each court has its own folder, so they stand side by side, four at a time
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (n, want, what, *_), got in zip(PLANTS, pool.map(court, [p[0] for p in PLANTS])):
            ok = got is not None and set(want) <= got
            missed += not ok
            print(f'P{n} {"caught" if ok else "MISSED"}  {what} -- fails {" ".join(sorted(got or [])) or "nothing"}' + ('' if ok else f', wanted {" ".join(want)}'), flush=True)
    print(f'v0.103 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
