"""Every protection of v0.100 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL, as in v0.98 and v0.99. A plant is a substitution in vm/src whose new text asks `plant(n)`, true only when
HARO_PLANT is n; the host of a page gives that variable to the module as a shell gives it to a program (court.py, run.mjs). So the
browser build is made once, with the engine (ReleaseSmall, under jobcap.py's memory cap, into runtime/v100/plant-build), and the
court's page half is run on it once per plant. With no plant on, the same build must pass whole: that run is first. Every file is
restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v100/plants.py [--built]     --built: the build is there already, only the courts run
                                               HARO_WASM names the build without the engine (one case runs on it)
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v100', 'plant-build')
ENGINE = os.path.join(ROOT, 'runtime', 'engine-web')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
P = '@import("sig.zig").plant'

# what each plant switches off, and the fixtures that must then fail
PLANTS = [
    (1, ['P05'], 'a program that goes on keeps the stack where its last wait left it: each wait takes its depth for good'),
    (2, ['P07'], 'a wait inside the text of an Eval is taken as a wait of the program\'s own code'),
    (3, ['P02'], 'a form that was read is left where it was: the next wait finds it at once'),
    (4, ['P06', 'L05'], 'haro takes every host for a page, whatever the host says'),
    (5, ['P02'], 'what a program printed is held back when it waits for a page'),
    (6, ['P01'], 'a page the program shows is kept from its host'),
    (9, ['I04'], 'a short read drops the rest of its line'),
    (10, ['I02'], 'the input is said to go on once its last line is read'),
    (11, ['E01'], 'a module is looked for by the whole path a program names'),
    (12, ['F03'], 'haro fmt writes its text at a place of the standard output'),
]
# the substitutions, each standing once in its file
SUBS = [
    ('page.zig', '    plat.setStackPointer(resume_sp);\n', f'    if (!{P}(1)) plat.setStackPointer(resume_sp);\n'),
    ('main.zig', '        return self.eval_nsites != 0 or self.hsp_floor != 0;', f'        return !{P}(2) and (self.eval_nsites != 0 or self.hsp_floor != 0);'),
    ('page.zig', '    std.fs.cwd().deleteFile(form_file) catch {};', f'    if (!{P}(3)) std.fs.cwd().deleteFile(form_file) catch {{}};'),
    ('page.zig', '    if (!plat.wasi) return false;\n    if (!held_known) {', f'    if (!plat.wasi) return false;\n    if ({P}(4)) return true;\n    if (!held_known) {{'),
    ('main.zig', '        outFlush();\n        _ = fflush(cStream(1));\n        _ = fflush(cStream(2));\n        page.who = self;',
     f'        if (!{P}(5)) outFlush();\n        _ = fflush(cStream(1));\n        _ = fflush(cStream(2));\n        page.who = self;'),
    ('main.zig', '                            page.show(strOf(regs[A]));\n', f'                            if (!{P}(6)) page.show(strOf(regs[A]));\n'),
    ('page.zig', '        if (n > 0) {\n            in_at += n;\n            return .{ .text = rest[0..n] };',
     f'        if (n > 0) {{\n            in_at += if ({P}(9)) rest.len else n;\n            return .{{ .text = rest[0..n] }};'),
    ('page.zig', '    return ended and in_at == in.items.len;', f'    return !{P}(10) and ended and in_at == in.items.len;'),
    ('native.zig', '    return if (std.mem.startsWith(u8, name, "libst")) name[3..] else name;',
     f'    if ({P}(11)) return path;\n    return if (std.mem.startsWith(u8, name, "libst")) name[3..] else name;'),
    ('fmt.zig', '            var wr = std.fs.File.stdout().writerStreaming(&buf);',
     f'            var wr = if ({P}(12)) std.fs.File.stdout().writer(&buf) else std.fs.File.stdout().writerStreaming(&buf);'),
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
        r = subprocess.run([sys.executable, '-I', JOBCAP, '--mb', '6000', '--', 'D:/Zig/zig.exe', 'build', '-j1', '-Dtarget=wasm32-wasi',
                            '-Doptimize=ReleaseSmall', '-Dstrip=true', '-Dengine=' + ENGINE.replace('\\', '/'), '-p', OUT,
                            '--cache-dir', os.path.join(ROOT, 'runtime', 'v100', 'zig-cache')],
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
    env = dict(os.environ, HARO_WASM_ENGINE=os.path.join(OUT, 'bin', 'haro.wasm'))
    env.pop('HARO_PLANT', None)
    if n:
        env['HARO_PLANT'] = str(n)
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'court.py'), '--page'], stdin=subprocess.DEVNULL, capture_output=True, env=env, cwd=ROOT)
    out = r.stdout.decode('utf-8', 'replace')
    if 'v0.100:' not in out:
        sys.exit('the court did not run to its end: ' + (out + r.stderr.decode('utf-8', 'replace'))[-600:])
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
    print(f'v0.100 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
