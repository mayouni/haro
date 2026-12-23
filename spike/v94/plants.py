"""Every protection of v0.94 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v94/plant-build and the court is run on it once per plant. With
HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by themselves.
Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v94/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v94', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("sig.zig").plant'

PLANTS = [
    (1, ['F01', 'F11'], 'an Eval runs by a .ring file\'s rules', 'main.zig', 'if (pc >= self.files.len) return self.evalHaro(pc);', f'if (pc >= self.files.len) return !{ON}(1) and self.evalHaro(pc);'),
    (2, ['F07'], 'an Eval is read by the rules of the program\'s first file', 'haro.zig', '        .haro = by_haro,\n', f'        .haro = if ({ON}(2)) lift.haro_root else by_haro,\n'),
    (3, ['F15'], 'a kept Eval is used whoever asks', 'haro.zig', 'key[6] = @intFromBool(by_haro);', f'key[6] = @intFromBool(by_haro and !{ON}(3));'),
    (4, ['F16'], 'a text Haro\'s parser does not read goes to the older reader', 'compile.zig', '            own = false;\n            try evalRefusal(c, fault, tree.root());\n            c.fail_kind = "eval-syntax";\n            return Error.Unsupported;\n', f'            own = false;\n            if (!{ON}(4)) {{\n                try evalRefusal(c, fault, tree.root());\n                c.fail_kind = "eval-syntax";\n                return Error.Unsupported;\n            }}\n'),
    (5, ['F14'], 'the marks of code that is gone stay', 'main.zig', 'while (self.eval_spans.items.len > 0 and', f'while (!{ON}(5) and self.eval_spans.items.len > 0 and'),
    (7, ['F08'], 'a .haro library\'s Eval reads a .ring program\'s text by a .haro file\'s rules', 'haro.zig', 'const by_haro = lift.haro_root and m.evalCaller();', f'const by_haro = (lift.haro_root or {ON}(7)) and m.evalCaller();'),
    (6, ['V01', 'V02'], 'the version is not this rung\'s', 'haro.zig', '@import("version.zig").number', f'if ({ON}(6)) "0.93" else @import("version.zig").number'),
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
    print(f'v0.94 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
