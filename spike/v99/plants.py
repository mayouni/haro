"""Every protection of v0.99 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap, into runtime/v99/plant-build) and the court is run on it once per plant.
With HARO_PLANT unset the same build must pass whole: that run is first. Every file is restored byte for byte, verified by its digest,
and restored even when the build fails or the script is stopped.

  python -I spike/v99/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v99', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
P = '@import("sig.zig").plant'

# what each plant switches off, and the fixtures that must then fail
PLANTS = [
    (1, ['K01', 'K02', 'K06', 'K07', 'K09', 'K11'], 'the checker does not name a function that takes a built-in\'s place'),
    (2, ['K03'], 'a method is named as a function is'),
    (3, ['K05'], 'a name of the old list that haro.exe does not answer is named'),
    (4, ['K02'], 'only the built-in\'s own spelling is caught'),
    (5, ['K08'], 'a .ring file is read by the rule'),
    (6, ['K01', 'K02'], 'the finding is an error, so the check ends with 1'),
]
# the substitutions, each standing once in its file
SUBS = [
    ('types.zig', '            if (n.childCount() == 0 or !std.mem.eql(u8, n.child(0).text(), "func")) return;',
     f'            if (n.childCount() == 0 or (!std.mem.eql(u8, n.child(0).text(), "func") and !{P}(2))) return;'),
    ('types.zig', '            if (!answeredByHaro(low)) return;',
     f'            if ({P}(1)) return;\n            if (!answeredByHaro(low) and !({P}(3) and builtins.isBuiltin(low))) return;\n'
     f'            if ({P}(4) and !std.mem.eql(u8, nm.text(), builtins.pascalOf(low) orelse "")) return;'),
    ('types.zig', '        if (lift.isHaro(self.file)) try self.checkHaroTypes(n, kind);',
     f'        if (lift.isHaro(self.file) or {P}(5)) try self.checkHaroTypes(n, kind);'),
    ('types.zig', 'nm, .warn, "haro/builtin-replaced"', f'nm, if ({P}(6)) .err else .warn, "haro/builtin-replaced"'),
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
    print('built ' + OUT, flush=True)


def court(n=0):
    env = dict(os.environ, HARO_PLANT=str(n))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'court.py'), '--vm', os.path.join(OUT, 'bin', 'haro.exe')], stdin=subprocess.DEVNULL,
                       capture_output=True, env=env, cwd=ROOT)
    out = r.stdout.decode('utf-8', 'replace')
    if 'v0.99:' not in out:
        sys.exit('the court did not run to its end: ' + (out + r.stderr.decode('utf-8', 'replace'))[-400:])
    return set(re.findall(r'^(\w\d\d) FAIL', out, re.M))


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
    print(f'v0.99 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
