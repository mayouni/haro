"""HAROPORT-LETTERBYVALUE-01 (a), 2026-12-15: a static sweep of .haro files for the three shapes stzlib-general measured (stzlib 66237180e). Reads, never runs.

usage: python -I port/letter_sweep.py <root> [<out.tsv>]
S1  an ALL_CAPS constant lettered b, or a family of ALL_CAPS constants (same prefix up to the last _) mixing b and i letters:
    a value-lettered enum
S2  (S2e, S2n, S2c) a name lettered h given "", a number literal, or a StzEngine* call (an engine integer handle-table id read as a
    VM handle); S2h a file that holds pX and hX for the same core (a rename that reached some sites)
S3  a parameter lettered n, i, d, t or b that its function tests with IsList or reads by key ([:k]); n, i, d or b read by index"""
import os
import re
import sys
from collections import defaultdict

root = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else None
rows = []

CONST = re.compile(r'^([bi])([A-Z][A-Z0-9]*_[A-Z0-9_]+)\s*=\s*(true|false|-?\d+)\s*$')
HSET = re.compile(r'\b(h[A-Z]\w*)\s*=\s*("[^"]*"|\'[^\']*\'|-?\d+\b|StzEngine\w*\s*\()')
NAME = re.compile(r'\b([ph])([A-Z]\w*)\b')
HEAD = re.compile(r'^\s*(?:def|func)\s+(\w+)\s*\(([^)]*)\)', re.I)
ENDDEF = re.compile(r'^\s*(?:def|func|class)\b', re.I)

for dp, dns, fns in os.walk(root):
    for fn in fns:
        if not fn.endswith('.haro'):
            continue
        path = os.path.join(dp, fn)
        rel = os.path.relpath(path, root).replace('\\', '/')
        try:
            lines = open(path, encoding='utf-8', errors='replace').read().split('\n')
        except OSError:
            continue
        fam = defaultdict(list)
        for n, ln in enumerate(lines, 1):
            code = ln.split('#')[0]
            m = CONST.match(code)
            if m:
                letter, core, val = m.groups()
                fam[core.rsplit('_', 1)[0] if '_' in core else core].append((letter, core, val, n))
            for m in HSET.finditer(code):
                g = m.group(2).rstrip('(').strip(); rows.append(('S2' + ('e' if g[:1] in '"\'' else 'c' if g.startswith('StzEngine') else 'n'), rel, n, '%s given %s' % (m.group(1), g)))
        for pre, members in fam.items():
            letters = {x[0] for x in members}
            for letter, core, val, n in members:
                if letter == 'b' or (len(letters) > 1 and len(members) > 1):
                    rows.append(('S1', rel, n, '%s%s = %s (family %s_*: %s)' % (
                        letter, core, val, pre, ' '.join(x[0] + x[1] + '=' + x[2] for x in members))))
        # S2 half rename: pX and hX in one file, same core, pX not a parameter
        seen = defaultdict(set)
        params = set()
        for ln in lines:
            h = HEAD.match(ln)
            if h:
                params.update(p.strip() for p in h.group(2).split(',') if p.strip())
            for m in NAME.finditer(ln.split('#')[0]):
                seen[m.group(2)].add(m.group(1))
        for core, ks in seen.items():
            if ks == {'p', 'h'} and 'p' + core not in params:
                rows.append(('S2h', rel, 0, 'p%s and h%s both written (a rename that reached some sites)' % (core, core)))
        # S3 a scalar-lettered parameter used as a list
        i = 0
        while i < len(lines):
            h = HEAD.match(lines[i])
            if not h:
                i += 1
                continue
            ps = [p.strip() for p in h.group(2).split(',') if p.strip()]
            j = i + 1
            while j < len(lines) and not ENDDEF.match(lines[j]):
                j += 1
            body = '\n'.join(x.split('#')[0] for x in lines[i + 1:j])
            for p in ps:
                core = p[1:] if p[:1] == 'p' and len(p) > 2 and p[2:3].isupper() else p
                if core[:1] in 'nidtb' and len(core) > 1 and core[1:2].isupper():
                    e = re.escape(p)
                    listy = re.search(r'\bIsList\s*\(\s*' + e + r'\s*\)', body, re.I)
                    keyed = re.search(r'\b' + e + r'\s*\[\s*:', body)
                    indexed = core[0] != 't' and re.search(r'\b' + e + r'\s*\[', body)
                    if listy or keyed or indexed:
                        rows.append(('S3', rel, i + 1, '%s(%s): %s is tested or read as a list' % (h.group(1), ', '.join(ps), p)))
            i = j

rows.sort()
counts = defaultdict(int)
for r in rows:
    counts[r[0]] += 1
text = '\n'.join('%s\t%s:%s\t%s' % r for r in rows)
if out:
    open(out, 'w', encoding='utf-8').write(text + '\n')
print(' | '.join('%s %d' % (k, counts[k]) for k in sorted(counts)) + '  in ' + root)
