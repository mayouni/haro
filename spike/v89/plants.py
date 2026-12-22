"""Every protection of v0.89 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v89/plant-build and the court is run on it once per plant. With
HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by themselves.
Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v89/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v89', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("sig.zig").plant'

PLANTS = [
    (1, ['F05', 'F06'], 'a name the function does not have is taken by its place', 'sig.zig', 'if (found == 0) return', f'if (found == 0 and !{ON}(1)) return'),
    (2, ['F07', 'F08'], 'a parameter given twice keeps the last', 'sig.zig', 'if (slots[p] >= 0) return', f'if (slots[p] >= 0 and !{ON}(2)) return'),
    (3, ['F09', 'F10'], 'a missing argument is the old count error', 'sig.zig', '.code = "ARGUMENT_MISSING"', f'.code = if ({ON}(3)) "R19" else "ARGUMENT_MISSING"'),
    (4, ['F22'], 'two parameters of one name: the last is taken', 'sig.zig', 'if (found > 1) return', f'if (found > 1 and !{ON}(4)) return'),
    (5, ['F01', 'F13', 'F15'], 'a known call puts its arguments in the order they are written', 'compile.zig', 'from + @as(u8, @intCast(slots[q]))',
     f'from + @as(u8, @intCast(if ({ON}(5)) @min(q, argc - 1) else @as(usize, @intCast(slots[q]))))'),
    (6, ['F02', 'F06', 'F12'], 'a late call drops its names', 'compile.zig', 'const t = (try self.labelText(args, argc)) orelse return 0;',
     f'const t = (try self.labelText(args, argc)) orelse return 0;\n        if ({ON}(6)) return 0;'),
    (7, ['F11'], 'a positional argument may follow a named one', 'compile.zig', '} else if (seen) return self.nopeKind(an, "POSITIONAL_AFTER_NAMED',
     f'}} else if (seen and !{ON}(7)) return self.nopeKind(an, "POSITIONAL_AFTER_NAMED'),
    (8, ['K01'], 'any word before a colon is a name, a range\'s left side too', 'lift.zig', 'word.len > 0 and std.ascii.isUpper(word[0]) and',
     f'word.len > 0 and (std.ascii.isUpper(word[0]) or {ON}(8)) and'),
    (9, ['F18'], 'a default may be any expression, read as 0', 'lift.zig', 'or !defaultLiteral(lit))', f'or (!defaultLiteral(lit) and !{ON}(9)))'),
    (10, ['F19'], 'a default of another type is let through to the entry check', 'compile.zig', 'and fault.* == null) {', f'and fault.* == null and !{ON}(10)) {{'),
    (11, ['F26'], 'the checker counts every parameter as required', 'types.zig', 'for (ps) |p| if (p.optional) return true;', f'for (ps) |p| if (p.optional and !{ON}(11)) return true;'),
    (12, ['F28'], 'Haro\'s own parser reads the names', 'parse.zig', 'try p.skips.put(alloc, at, x[1]);', f'if (!{ON}(12)) try p.skips.put(alloc, at, x[1]);'),
    (13, ['F29'], 'a re-read piece keeps the file compiled before it', 'compile.zig', 'c.cur_file = c.fileOf(st.src.ptr) orelse c.cur_file;',
     f'c.cur_file = if ({ON}(13)) c.cur_file else c.fileOf(st.src.ptr) orelse c.cur_file;'),
    (14, ['F30'], 'an Eval\'s text is read without the lift\'s pass', 'compile.zig', 'const first = (if (lift.haro_root)', f'const first = (if (lift.haro_root and !{ON}(14))'),
    (15, ['F21'], 'a built-in takes a named argument by its place', 'compile.zig', 'if (argc > 0 and self.hasNames(args, argc))\n            return self.nopeKind(n, std.fmt',
     f'if (argc > 0 and !{ON}(15) and self.hasNames(args, argc))\n            return self.nopeKind(n, std.fmt'),
    (16, ['F21'], 'a refusal shows the call with its names blank', 'lift.zig', 'const h = texts.get(@intFromPtr(src)) orelse return t;',
     f'if ({ON}(16)) return t;\n    const h = texts.get(@intFromPtr(src)) orelse return t;'),
    (17, ['F02', 'F04', 'F17'], 'a late call finds no signature', 'main.zig', 'const k = sigWord(self.code, entry) orelse {',
     f'const k = (if ({ON}(17)) null else sigWord(self.code, entry)) orelse {{'),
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
    print(f'v0.89 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
