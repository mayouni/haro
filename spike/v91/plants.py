"""Every protection of v0.91 switched off in turn: the court must fail, for the fixtures that protection exists for.

ONE BUILD HOLDS THEM ALL. Each plant is a substitution in vm/src whose new text asks `plant(n)`, true only when HARO_PLANT is n, so the
build is made once (ReleaseFast, under jobcap.py's memory cap) into runtime/v91/plant-build and the court is run on it once per plant. With
HARO_PLANT unset the same build must pass whole: that run is first, and it is what says the substitutions change nothing by themselves.
Every file is restored byte for byte, verified by its digest, and restored even when the build fails or the script is stopped.

  python -I spike/v91/plants.py [--built]        --built: the build is there already, only the courts run
"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'vm', 'src')
OUT = os.path.join(ROOT, 'runtime', 'v91', 'plant-build')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
ON = '@import("sig.zig").plant'

PLANTS = [
    (1, ['F02'], 'a value the choice has not is let through', 'compile.zig', '@intCast(self.choiceValue(head, v) orelse return self.noValue(n, head, v))', f'@intCast(self.choiceValue(head, v) orelse if ({ON}(1)) head else return self.noValue(n, head, v))'),
    (2, ['F03', 'F30'], 'a choice is compared as the text of its name', 'main.zig', 'if ((isChoice(x) or isChoice(y)) and self.strictAt(pc)) {\n            if (!isChoice(x)', f'if ((isChoice(x) or isChoice(y)) and self.strictAt(pc) and !{ON}(2)) {{\n            if (!isChoice(x)'),
    (3, ['F04', 'F15'], 'a parameter takes a value of any choice', 'main.zig', 'if (v.p.s.err == konst[head].p.s.err & ~HEAD) return v;', f'if (v.p.s.err == konst[head].p.s.err & ~HEAD or {ON}(3)) return v;'),
    (4, ['F05'], 'a .ring caller\'s text must have the exact case', 'main.zig', 'if (ring and v.tag == .str) {\n            for (vals) |x| if (std.ascii.eqlIgnoreCase(textOf(x), textOf(v))) return x;', f'if (ring and v.tag == .str) {{\n            for (vals) |x| if (if ({ON}(4)) std.mem.eql(u8, textOf(x), textOf(v)) else std.ascii.eqlIgnoreCase(textOf(x), textOf(v))) return x;'),
    (5, ['F06'], '`Named` ignores case', 'main.zig', 'for (vals) |x| if (std.mem.eql(u8, textOf(x), textOf(v))) return x;\n            return Value.none();', f'for (vals) |x| if (if ({ON}(5)) std.ascii.eqlIgnoreCase(textOf(x), textOf(v)) else std.mem.eql(u8, textOf(x), textOf(v))) return x;\n            return Value.none();'),
    (6, ['F07'], '`Named` is no maybe', 'compile.zig', '"Named") and self.choiceAt(f.namedChild(0)) != null) return "Named";', f'"Named") and !{ON}(6) and self.choiceAt(f.namedChild(0)) != null) return "Named";'),
    (7, ['F16', 'F30'], '`+` joins a choice as a text', 'main.zig', 'if ((isChoice(x) or isChoice(y)) and self.strictAt(pc)) return self.coerceErr', f'if ((isChoice(x) or isChoice(y)) and self.strictAt(pc) and !{ON}(7)) return self.coerceErr'),
    (8, ['F16'], 'a t name takes a choice', 'main.zig', "                    't' => v.tag == .str and !isChoice(v),", f"                    't' => v.tag == .str and (!isChoice(v) or {ON}(8)),"),
    (9, ['F17'], 'a choice is a map\'s key', 'main.zig', 'if ((k.tag == .str and !isChoice(k)) or k.tag == .int) return null;', f'if ((k.tag == .str and (!isChoice(k) or {ON}(9))) or k.tag == .int) return null;'),
    (10, ['F15'], 'a kept image forgets the marks', 'image.zig', 'const payload: u64 = if (v.tag == .str) vm.choiceMark(v) else', f'const payload: u64 = if (v.tag == .str) (if ({ON}(10)) 0 else vm.choiceMark(v)) else'),
    (11, ['F29'], '`Find` meets a choice with a text', 'main.zig', 'if (!ring and choiceMark(item) != choiceMark(needle)) continue;', f'if (!ring and !{ON}(11) and choiceMark(item) != choiceMark(needle)) continue;'),
    (12, ['F10'], 'the checker is silent on a value left out', 'check.zig', 'if (left.items.len == 0) return;', f'if (left.items.len == 0 or {ON}(12)) return;'),
    (13, ['F19'], 'a value declared twice', 'lift.zig', 'if (why == null and eq(v, w)) {', f'if (why == null and eq(v, w) and !{ON}(13)) {{'),
    (14, ['F22'], 'a second choice of one name is ignored', 'lift.zig', '!keepChoice(c2, name)) R_CHOICE3', f'!keepChoice(c2, name) and !{ON}(14)) R_CHOICE3'),
    (15, ['F23'], '`of` a choice nobody declares is let through', 'compile.zig', 'if (vm.choiceHead(self.konst.items, of) == null)\n', f'if (vm.choiceHead(self.konst.items, of) == null and !{ON}(15))\n'),
    (16, ['F16'], 'choices are ordered as texts', 'main.zig', 'x.tag != .boolean and !isChoice(x) and !isChoice(y))', f'x.tag != .boolean and ({ON}(16) or (!isChoice(x) and !isChoice(y))))'),
    (17, ['F18'], 'any word is a value', 'lift.zig', "if (line_prev != '\\n' or !std.ascii.isUpper(w[0]) or !endsLine(src, i)) R_CHOICE", f"if (!{ON}(17) and (line_prev != '\\n' or !std.ascii.isUpper(w[0]) or !endsLine(src, i))) R_CHOICE"),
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
    print(f'v0.91 plants: {len(PLANTS) - missed} of {len(PLANTS)} caught')
    sys.exit(1 if missed else 0)


main()
