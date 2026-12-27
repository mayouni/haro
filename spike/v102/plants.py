"""Every protection of v0.102 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v102/plant-build and the court is run on it once per plant.
With HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by
themselves. Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v102/plants.py [--built]        --built: the build is there already, only the courts run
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
OUT = os.path.join(ROOT, 'runtime', 'v102', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("hook.zig").plant'

PLANTS = [
    (1, ['M01', 'M02', 'M03', 'M04', 'M05', 'M06', 'M07', 'M08', 'M09', 'M10', 'M18'], 'a compound subtraction carries the mark of an append, as from v0.52 to v0.101', 'compile.zig',
     '        return if (o == .add) mark else 0;',
     f'        return if (o == .add or {ON}(1)) mark else 0;'),
    (2, ['K01', 'K09'], 'a map finds its key by reading its pairs one after another', 'main.zig',
     '        if (v.len < HINDEX_MIN) {\n            var i: u32 = 0;',
     f'        if (v.len < HINDEX_MIN or {ON}(2)) {{\n            var i: u32 = 0;'),
    (3, ['K04', 'K05'], 'a key taken out leaves the index as it was, and nothing counts its pairs', 'main.zig',
     '            if (old.count != v.len) self.hindexDrop(v);',
     f'            if (old.count != v.len and !{ON}(3)) self.hindexDrop(v);'),
    (4, [], 'the second half of plant 3', 'main.zig',
     '        self.hindexDrop(v); // the pairs after it move',
     f'        if (!{ON}(3)) self.hindexDrop(v); // the pairs after it move'),
    (5, ['K01'], 'a pair added drops the index, which is made again at each read', 'main.zig',
     '            if (ix.count + 1 == v.len and @as(usize, v.len) * 2 <= ix.slots.len) mapIndexInsert',
     f'            if (!{ON}(5) and ix.count + 1 == v.len and @as(usize, v.len) * 2 <= ix.slots.len) mapIndexInsert'),
    (6, ['K03'], 'an integer key is found by the text of its digits', 'main.zig',
     '    fn mapKeyEq(a: Value, b: Value) bool {\n        if (a.tag == .int and b.tag == .int) return a.p.i == b.p.i;\n',
     f'    fn mapKeyEq(a: Value, b: Value) bool {{\n        if (a.tag == .int and b.tag == .int) return a.p.i == b.p.i or ({ON}(6) and a.p.i > 0 and b.p.i > 0);\n'),
    (7, ['L01', 'L02', 'L03', 'L04', 'L05'], 'a name alone on its line is not looked at', 'types.zig',
     '            if (n.namedChildCount() != 1) return;\n            const id = n.namedChild(0);',
     f'            if (n.namedChildCount() != 1 or {ON}(7)) return;\n            const id = n.namedChild(0);'),
    (8, ['L08'], 'an attribute and a field, each alone on its line in its class, are named', 'types.zig',
     'or std.mem.eql(u8, n.parent().kind(), "class_definition")) return;\n            const nm',
     f'or (!{ON}(8) and std.mem.eql(u8, n.parent().kind(), "class_definition"))) return;\n            const nm'),
    (9, ['L05'], 'a name that holds a value is an error too', 'types.zig',
     "            if (nm.len < 2 or nm[0] == '$' or Comp.letterOf(nm) != null or holdsFromStart(nm)) {",
     f"            if (!{ON}(9) and (nm.len < 2 or nm[0] == '$' or Comp.letterOf(nm) != null or holdsFromStart(nm))) {{"),
    (10, ['V01'], 'the version is not this rung\'s', 'haro.zig',
     '@import("version.zig").number',
     f'if ({ON}(10)) "0.101" else @import("version.zig").number'),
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
    if 'v0.102:' not in said:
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
    print(f'v0.102 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
