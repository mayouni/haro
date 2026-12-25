"""Every protection of v0.96 switched off in turn: the court must fail, for the fixtures that protection exists for.

TWO BUILDS HOLD THEM ALL. The native plants are substitutions in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n,
so one build (ReleaseFast, under jobcap.py's memory cap, into runtime/v96/plant-build) serves them, and the court is run on it once per
plant. With HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by
themselves. The browser plant is a constant of the browser build, so it has a build of its own (runtime/v96/plant-wasm), on which the
browser cases are run. Every file is restored byte for byte, verified by its digest, and restored even when a build fails or the script is
stopped.

  python -I spike/v96/plants.py [--built]        --built: the builds are there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v96', 'plant-build')
OUT_WASM = os.path.join(ROOT, 'runtime', 'v96', 'plant-wasm')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("sig.zig").plant'

# what each plant switches off, and the fixtures that must then fail
PLANTS = [
    (1, ['C01', 'C02', 'C03', 'C05'], 'the clock is cut to 32 bits on its way to the program, as the C clock is on Windows'),
    (3, ['W01', 'W02', 'W03', 'W04', 'W09'], 'an offset with a fraction is cut to its whole part again'),
    (4, ['W05'], 'an origin with a fraction is cut again'),
    (5, ['W07'], 'a .ring file is refused as a .haro file is'),
    (6, ['W06', 'W08'], 'a whole decimal is refused as one with a fraction is'),
    (7, ['C03', 'C08'], 'the clock runs ten times as fast as the watch'),
]
WASM_PLANT = (2, ['B01', 'B02'], 'in the browser build ClocksPerSecond answers 1,000,000 again')
# the substitutions, each standing once in its file
SUBS = [
    ('main.zig', '    return t +| clock_age;',
     f'    return if ({ON}(1)) @as(i32, @truncate(t +| clock_age)) else t +| clock_age;'),
    ('main.zig', '                            if (hasFraction(regs[A + 1])) {',
     f'                            if (!{ON}(3) and hasFraction(regs[A + 1])) {{'),
    ('main.zig', '                            if (hasFraction(regs[A + 2])) {',
     f'                            if (!{ON}(4) and hasFraction(regs[A + 2])) {{'),
    ('main.zig', '                        if (self.strictAt(pc)) {\n                            if (hasFraction(regs[A + 1])) {',
     f'                        if (self.strictAt(pc) or {ON}(5)) {{\n                            if (hasFraction(regs[A + 1])) {{'),
    ('main.zig', '            .dec => decimal.whole(decOf(v)) == null,',
     f'            .dec => {ON}(6) or decimal.whole(decOf(v)) == null,'),
    ('main.zig', 'now.since(s) / std.time.ns_per_ms,',
     f'now.since(s) / @as(u64, if ({ON}(7)) std.time.ns_per_ms / 10 else std.time.ns_per_ms),'),
]
SUBS_WASM = [
    ('main.zig', 'else if (plat.wasi) 1_000_000_000 else 1_000_000;', 'else if (plat.wasi and false) 1_000_000_000 else 1_000_000;'),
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


def build(subs, add_fn, zig_args, out):
    names = sorted({f for f, _, _ in subs} | ({'sig.zig'} if add_fn else set()))
    kept = {n: open(os.path.join(SRC, n), 'rb').read() for n in names}
    text = {n: b.decode('utf-8') for n, b in kept.items()}
    crlf = {n: '\r\n' in t for n, t in text.items()}
    text = {n: t.replace('\r\n', '\n') for n, t in text.items()}
    # the fifth substitution holds the text of the third's line: apply the longer first
    for f, a, b in sorted(subs, key=lambda x: -len(x[1])):
        if text[f].count(a) != 1:
            sys.exit(f'its text stands {text[f].count(a)} times in {f}, not once: {a!r}')
        text[f] = text[f].replace(a, b)
    if add_fn:
        text['sig.zig'] += PLANT_FN
    try:
        for n, t in text.items():
            open(os.path.join(SRC, n), 'wb').write((t.replace('\n', '\r\n') if crlf[n] else t).encode('utf-8'))
        r = subprocess.run([sys.executable, '-I', JOBCAP, '--mb', '6000', '--', 'D:/Zig/zig.exe', 'build'] + zig_args + ['-j2', '-p', out],
                           cwd=os.path.join(ROOT, 'vm'), capture_output=True)
    finally:
        for n, b in kept.items():
            open(os.path.join(SRC, n), 'wb').write(b)
        for n, b in kept.items():
            assert digest(open(os.path.join(SRC, n), 'rb').read()) == digest(b), n
    if r.returncode != 0:
        sys.exit('the plant build failed:\n' + '\n'.join(l for l in r.stderr.decode('utf-8', 'replace').splitlines() if 'error' in l)[:1500])
    print('built ' + out, flush=True)


def court(args, n=0):
    env = dict(os.environ, HARO_PLANT=str(n))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'court.py')] + args, stdin=subprocess.DEVNULL, capture_output=True, env=env, cwd=ROOT)
    return set(re.findall(r'^(\w\d\d) FAIL', r.stdout.decode('utf-8', 'replace'), re.M))


def main():
    if '--built' not in sys.argv:
        build(SUBS, True, ['-Doptimize=ReleaseFast'], OUT)
        build(SUBS_WASM, False, ['-Dtarget=wasm32-wasi', '-Doptimize=ReleaseSmall'], OUT_WASM)
    native = ['--vm', os.path.join(OUT, 'bin', 'haro.exe')]
    clean = court(native)
    if clean:
        sys.exit(f'the plant build with no plant on fails {sorted(clean)}: nothing is proved')
    missed = 0
    for n, want, what in PLANTS:
        got = court(native, n)
        ok = set(want) <= got
        missed += not ok
        print(f'P{n} {"caught" if ok else "MISSED"}  {what} -- fails {" ".join(sorted(got)) or "nothing"}' + ('' if ok else f', wanted {" ".join(want)}'), flush=True)
    n, want, what = WASM_PLANT
    got = court(['--no-native', '--wasm', os.path.join(OUT_WASM, 'bin', 'haro.wasm')])
    ok = set(want) <= got
    missed += not ok
    print(f'P{n} {"caught" if ok else "MISSED"}  {what} -- fails {" ".join(sorted(got)) or "nothing"}' + ('' if ok else f', wanted {" ".join(want)}'), flush=True)
    total = len(PLANTS) + 1
    print(f'v0.96 plants: {total - missed} of {total} caught')
    sys.exit(1 if missed else 0)


main()
