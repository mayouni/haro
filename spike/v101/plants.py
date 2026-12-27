"""Every protection of v0.101 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v101/plant-build and the court is run on it once per plant.
With HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by
themselves. Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v101/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v101', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = 'hook.plant'

REPORTED = ['H02', 'H03', 'H10', 'H19', 'H20', 'H21', 'H22', 'H23']
PLANTS = [
    (1, REPORTED, 'a report that counts an error ends with 1, as `haro check` does: the model is given nothing', 'haro.zig',
     '                std.process.exit(2);\n            }\n            return;\n        }\n        // v0.78',
     f'                std.process.exit(if ({ON}(1)) 1 else 2);\n            }}\n            return;\n        }}\n        // v0.78'),
    (2, ['H01', 'H04'], 'a report that counts no error is written too, and ends with 2', 'haro.zig',
     '        if (hook_mode) {\n            if (compiler_silent or c.err > 0) {\n',
     f'        if (hook_mode) {{\n            if (compiler_silent or c.err > 0 or {ON}(2)) {{\n'),
    (3, ['H01', 'H02', 'H03', 'H04', 'H10'], 'the report goes to the standard output, as `haro check` writes it', 'haro.zig',
     '    const w = if (hook_mode) &hook_kept.writer else &fw.interface;',
     f'    const w = if (hook_mode and !{ON}(3)) &hook_kept.writer else &fw.interface;'),
    (4, ['H08', 'H09'], 'a declaration is checked as a program', 'haro.zig',
     '                if (isDeclaration(src)) return;',
     f'                if (isDeclaration(src) and !{ON}(4)) return;'),
    (5, ['H05', 'H06', 'H07'], 'a file is checked whatever its name ends with', 'haro.zig',
     '                if (!lift.isHaro(p)) return;',
     f'                if (!lift.isHaro(p) and !{ON}(5)) return;'),
    (6, ['H17'], 'a file that cannot be read is given to the loader, which says `nothing parsed` and ends with 0', 'haro.zig',
     '                const src = std.fs.cwd().readFileAlloc(alloc, p, 64 << 20) catch |e| {\n'
     '                    std.debug.print("haro check --hook: could not read {s} ({s})\\n", .{ p, @errorName(e) });\n',
     '                const src = std.fs.cwd().readFileAlloc(alloc, p, 64 << 20) catch |e| unread: {\n'
     f'                    if ({ON}(6)) break :unread @as([]u8, &.{{}});\n'
     '                    std.debug.print("haro check --hook: could not read {s} ({s})\\n", .{ p, @errorName(e) });\n'),
    (7, ['H18'], 'an argument after --hook is not looked at', 'haro.zig',
     '        if (argv.len > 3) hookEnd(hook.extra);',
     f'        if (argv.len > 3 and !{ON}(7)) hookEnd(hook.extra);'),
    (8, ['H24'], 'the standard input is read whatever its size', 'hook.zig',
     '        if (held.items.len + n > cap) return error.Over;',
     '        if (!plant(8) and held.items.len + n > cap) return error.Over;'),
    (9, ['H16'], 'a file_path that is no text is an event that names no file', 'hook.zig',
     '        else => .{ .refused = not_text },',
     '        else => if (plant(9)) Asked.none else Asked{ .refused = not_text },'),
    (10, ['H13', 'H14'], 'a standard input that is no JSON is an event that names no file', 'hook.zig',
     'catch return .{ .refused = not_json };',
     'catch return if (plant(10)) Asked.none else Asked{ .refused = not_json };'),
    (11, ['H15'], 'JSON that is no object is an event that names no file', 'hook.zig',
     '        else => return .{ .refused = not_json },\n    };\n    const given',
     '        else => return if (plant(11)) Asked.none else Asked{ .refused = not_json },\n    };\n    const given'),
    (12, ['V01'], 'the version is not this rung\'s', 'haro.zig',
     '@import("version.zig").number',
     f'if ({ON}(12)) "0.100" else @import("version.zig").number'),
    (13, ['U01'], 'haro alone does not name the command', 'haro.zig',
     '        std.debug.print("       haro check --hook               for an AI assistant\'s hook',
     f'        if (!{ON}(13)) std.debug.print("       haro check --hook               for an AI assistant\'s hook'),
    (14, ['H02', 'H03', 'H10', 'H19', 'H22', 'H23'], 'the report written is not `haro check`\'s own: a line stands before it', 'haro.zig',
     '                std.fs.File.stderr().writeAll(hook_kept.written()) catch {};',
     f'                if ({ON}(14)) std.fs.File.stderr().writeAll("haro check --hook\\n") catch {{}};\n'
     '                std.fs.File.stderr().writeAll(hook_kept.written()) catch {};'),
    (15, ['H11', 'H12'], 'an event that names no file is refused as no hook\'s input', 'haro.zig',
     '            .none => return,',
     f'            .none => if ({ON}(15)) hookEnd(hook.not_json) else return,'),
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
    print(f'v0.101 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
