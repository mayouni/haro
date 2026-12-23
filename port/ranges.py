"""ranges.py -- the ranges of a .haro tree written `1:4` written `1 to 4` (S3 of doc/SYMBOLS.md, D111 (d); Haro v0.92 on).

  python port/ranges.py plan  ROOT              each range, its file and line, and what it becomes; writes nothing
  python port/ranges.py apply ROOT --out DIR    the .haro files that hold one, converted, in DIR under their own paths; ROOT is not touched

It reads each file's parse tree (`haro twin --old`), so a map's key, a name an argument is given by, a symbol, a text or a comment is never
taken for a range. `:` bound tighter than every operator but a sign, and `to` binds looser than arithmetic, so the range is put in
parentheses where an operator of arithmetic stands beside it: `1:3 + 1` was (1:3) + 1 and becomes (1 to 3) + 1. What it writes is then read
again: the tree must be the same but for the word and those parentheses, or the file is refused, by name, and not written. .ring files
and declarations are left alone. HARO_VM names another haro.exe.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import paths

LINE = re.compile(r"^( *)(?:[a-z_]+: )?(\"(?:[^\"]|\"(?= \d))*\"|[A-Za-z_]+) (\d+)\.\.(\d+)")
# what a range may stand beside without parentheses: these bind looser than `to`, or enclose it
LOOSE = {'"="', '"!="', '"<"', '">"', '"<="', '">="', '"and"', '"or"', '"&&"', '"||"', '"|"', '"^"', '"&"'}


def tree(text):
    """[depth, kind, start, end, parent's index] of each node, from the bytes of a file"""
    d = os.path.join(ROOT, 'runtime', 'ranges')
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, 'one.haro')
    open(f, 'wb').write(text)
    out = subprocess.run([paths.need_bins()[0], 'twin', '--old', f], capture_output=True, timeout=300).stdout.decode('utf-8', 'replace')
    nodes, stack = [], []
    for l in out.splitlines():
        m = LINE.match(l)
        if not m:
            continue
        depth = len(m[1])
        while stack and nodes[stack[-1]][0] >= depth:
            stack.pop()
        nodes.append([depth, m[2], int(m[3]), int(m[4]), stack[-1] if stack else -1])
        stack.append(len(nodes) - 1)
    return nodes


def ranges(nodes):
    """(op's start, range's start, range's end, whether parentheses are needed)"""
    out = []
    for i, (_, kind, s, e, up) in enumerate(nodes):
        if kind != '":"' or up < 0 or nodes[up][1] != 'binary_expression':
            continue
        r = nodes[up]
        beside = nodes[r[4]] if r[4] >= 0 else None
        tight = False
        if beside and beside[1] in ('binary_expression', 'unary_expression'):
            ops = [n[1] for n in nodes if n[4] == r[4] and n[1].startswith('"')]
            tight = beside[1] == 'unary_expression' or not all(o in LOOSE for o in ops)
        elif beside and beside[1] in ('member_expression', 'subscript_expression', 'postfix_expression'):
            tight = nodes[r[4]][2] == r[2]
        out.append((s, r[2], r[3], tight))
    return out


def convert(text):
    found = ranges(tree(text))
    puts = []
    for op, s, e, tight in found:
        a, b = op, op + 1
        while a > 0 and text[a - 1:a] in (b' ', b'\t'):
            a -= 1
        while text[b:b + 1] in (b' ', b'\t'):
            b += 1
        puts.append((a, b, b' to '))
        if tight:
            puts += [(s, s, b'('), (e, e, b')')]
    out, at = b'', 0
    for a, b, t in sorted(puts, key=lambda x: (x[0], x[1])):
        out += text[at:a] + t
        at = b
    return out + text[at:], found


def shape(nodes, text):
    """the kinds of the tree without parentheses, a range's word one thing in both spellings"""
    out = []
    for _, kind, s, e, up in nodes:
        if kind in ('parenthesized_expression', '"("', '")"'):
            continue
        out.append('RANGE' if kind == '":"' or (kind == '"<<"' and text[s:e] == b'to') else kind)
    return out


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ('plan', 'apply') or (sys.argv[1] == 'apply' and '--out' not in sys.argv):
        sys.exit(__doc__)
    root = os.path.abspath(sys.argv[2])
    out = os.path.abspath(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else None
    if out and (out == root or out.startswith(root + os.sep)):
        sys.exit('--out names a folder outside ROOT')
    n = held = bad = 0
    for d, ds, fs in os.walk(root):
        ds[:] = sorted(x for x in ds if x != '.git')
        for f in sorted(fs):
            if not f.endswith('.haro'):
                continue
            p = os.path.join(d, f)
            text = open(p, 'rb').read()
            if b':' not in text or re.search(rb'^DEFINE ', text, re.M):
                continue
            new, found = convert(text)
            if not found:
                continue
            rel = os.path.relpath(p, root)
            held += 1
            n += len(found)
            for op, s, e, _ in found:
                line = text.count(b'\n', 0, op)
                print(f'{rel}:{line + 1}: {text[s:e].decode("utf-8", "replace")}  ->  {new.split(chr(10).encode())[line].strip().decode("utf-8", "replace")[:120]}')
            if shape(tree(text), text) != shape(tree(new), new) or ranges(tree(new)):
                bad += 1
                print(f'  REFUSED {rel}: what was written does not read as what was there; not converted')
                continue
            if out:
                q = os.path.join(out, rel)
                os.makedirs(os.path.dirname(q), exist_ok=True)
                open(q, 'wb').write(new)
    print(f'{n} ranges in {held} files' + (f', {held - bad} files written in {out}' if out else '') + f', {bad} refused')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
