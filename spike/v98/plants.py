"""Every protection of v0.98 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. A plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, or
`plantName(built-in, argument)`, true only when HARO_PLANT_NAME names that pair ("Left.count"). So the build is made once (ReleaseFast,
under jobcap.py's memory cap, into runtime/v98/plant-build) and the court is run on it once per plant. With neither variable set the
same build must pass whole: that run is first, and it is what says the substitutions change nothing by themselves. Every file is
restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

LEDGER 559 asks for "one guard per native, each showing the refusal by name and by argument". So the first twenty-eight plants switch
off one built-in's one argument each, and the case written for that pair must fail.

  python -I spike/v98/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v98', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
P = '@import("sig.zig").plant'
PN = '@import("sig.zig").plantName'

# what each numbered plant switches off, and the fixtures that must then fail
PLANTS = [
    (2, ['T08'], 'a .ring file is refused as a .haro file is'),
    (3, ['T01', 'T02', 'T06', 'T11'], 'a decimal or a float that is whole is taken: the value is read, as in v0.96'),
    (4, ['T12'], 'a call that is refused is not written by the report'),
    (5, ['C01', 'C02', 'C04'], '`haro check` does not name the built-ins'),
    (6, ['C01', 'C04'], '`haro check` takes a quotient for an integer'),
]
# the substitutions, each standing once in its file
SUBS = [
    ('main.zig', '        if (!self.strictAt(pc)) return null;\n        if (g_whole_log != null) self.wholeReport(pc, fsp, builtin_name, arg, slot, v);',
     f'        if (!self.strictAt(pc) and !{P}(2)) return null;\n        if ({PN}(builtin_name, arg)) return null;\n'
     f'        if ({P}(3) and !hasFraction(v)) return null;\n'
     f'        if (g_whole_log != null and !{P}(4)) self.wholeReport(pc, fsp, builtin_name, arg, slot, v);'),
    ('types.zig', '                const t = numberShown(arg) orelse continue;',
     f'                if ({P}(5)) continue;\n                const t = numberShown(arg) orelse continue;'),
    ('types.zig', 'std.mem.eql(u8, Comp.opText(n), "/")) {\n            const ta = sideType(n.namedChild(0)) orelse 0;',
     f'std.mem.eql(u8, Comp.opText(n), "/") and !{P}(6)) {{\n            const ta = sideType(n.namedChild(0)) orelse 0;'),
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
var plant_name: ?[]const u8 = null;
pub fn plantName(a: []const u8, b: []const u8) bool {
    if (plant_name == null) plant_name = std.process.getEnvVarOwned(std.heap.page_allocator, "HARO_PLANT_NAME") catch "";
    const s = plant_name.?;
    return s.len == a.len + 1 + b.len and std.mem.startsWith(u8, s, a) and s[a.len] == '.' and std.mem.endsWith(u8, s, b);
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


def court(n=0, name=''):
    env = dict(os.environ, HARO_PLANT=str(n), HARO_PLANT_NAME=name)
    r = subprocess.run([sys.executable, os.path.join(HERE, 'court.py'), '--vm', os.path.join(OUT, 'bin', 'haro.exe')], stdin=subprocess.DEVNULL,
                       capture_output=True, env=env, cwd=ROOT)
    return set(re.findall(r'^(\w\d\d) FAIL', r.stdout.decode('utf-8', 'replace'), re.M))


def main():
    if '--built' not in sys.argv:
        build()
    clean = court()
    if clean:
        sys.exit(f'the plant build with no plant on fails {sorted(clean)}: nothing is proved')
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    pairs = []
    for c in fx['cases']:
        m = re.match(r"(\w+)'s (\w+) takes an integer", c['what'])
        if c['id'].startswith('N') and m:
            pairs.append((c['id'], m.group(1), m.group(2)))
    missed = 0
    for cid, native, arg in pairs:
        got = court(name=f'{native}.{arg}')
        ok = cid in got
        missed += not ok
        print(f'{native}.{arg} {"caught" if ok else "MISSED"}  its refusal switched off -- fails {" ".join(sorted(got)) or "nothing"}' + ('' if ok else f', wanted {cid}'), flush=True)
    for n, want, what in PLANTS:
        got = court(n)
        ok = set(want) <= got
        missed += not ok
        print(f'P{n} {"caught" if ok else "MISSED"}  {what} -- fails {" ".join(sorted(got)) or "nothing"}' + ('' if ok else f', wanted {" ".join(want)}'), flush=True)
    total = len(pairs) + len(PLANTS)
    print(f'v0.98 plants: {total - missed} of {total} caught ({len(pairs)} built-ins by name and argument, {len(PLANTS)} others)')
    sys.exit(1 if missed else 0)


main()
