"""U0 of doc/RUST.md: the table of instructions in Rust is the one in vm/src/main.zig -- the same names in the same order, so the same
numbers -- and an instruction is 8 bytes, a value 16.

  python -I spike/rust/u0/table.py [--plant]     --plant exchanges two names of the Zig table: it must fail
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm')
RUST = [os.environ.get('HARO_RUST', os.path.join(OUT, 'release', 'examples', 'u0.exe')),
        os.environ.get('HARO_RUST_SAFE', os.path.join(OUT, 'checked', 'examples', 'u0.exe'))]


def names(kind):
    """the fields of an enum of main.zig, in their order"""
    src = open(os.path.join(ROOT, 'vm', 'src', 'main.zig'), encoding='utf-8').read()
    body = src[src.index('pub const Op = enum(u8) {'):]
    body = re.sub(r'//.*', '', body[body.index('{') + 1:body.index('\n};')])
    return [n.strip() for n in body.split(',') if n.strip()]


want = names('Op')
if '--plant' in sys.argv:
    want[3], want[4] = want[4], want[3]
bad = 0
for exe, name in zip(RUST, ('the build', 'the checked build')):
    r = subprocess.run([exe, 'table'], capture_output=True, text=True)
    got = r.stdout.split('\n')
    sizes, got = got[0], [g for g in got[1:] if g]
    off = [(i, w, g) for i, (w, g) in enumerate(zip(want, got)) if w != g]
    ok = not off and len(want) == len(got) and sizes == 'instruction 8 value 16'
    print(f'{name}: {len(got)} instructions, {len(want)} in main.zig; {sizes}; ' + ('the same' if ok else f'NOT the same: {off[:4]} {r.stderr[-200:]}'))
    bad += not ok
sys.exit(1 if bad else 0)
