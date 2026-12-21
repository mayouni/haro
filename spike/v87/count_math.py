"""D109's estate count, read from the text. Every call of the family (Sin ... Pow) in every .haro file of every repository of this machine
that tracks .haro files: stzlib at its origin/main (git grep on the ref), the others at their HEAD, haro included.

A call whose arguments show a float (a literal with f, an f name, a vf item, Float(...)) is UNCHANGED: D107 already answered a float.
So is Pow whose two arguments are integer literals or i names: it stays an exact integer. Every other call CHANGES -- a whole
answer was an integer and is a float now -- and is sorted by where the answer goes, read from its line:
  TO_I    the line gives it to an i or d name (`iN = Sqrt(...)`): refused now, TYPE_LETTER
  EQ      the line compares it with `=` (a float's `=` is refused, use Near)
  TO_F    the line gives it to an f name: refused before when whole, accepted now
  WRAPPED the call sits inside Float(...), Integer(...), Round(...), String(...) or Text(...)
  OPEN    anything else: an n or x name, an argument, a return -- known only at run time

  python -I spike/v87/count_math.py
"""
import os
import re
import subprocess

FAM = r'(?<![.\w])(Sin|Cos|Tan|ASin|ACos|ATan2|ATan|SinH|CosH|TanH|Sqrt|Exp|Log10|Log|Pow)\('
OTHERS = ['_hwc', 'aicha', 'hardware-study', 'harness-vision', 'iris', 'maqeen', 'marbooha', 'stzfoundry', 'stzradar', 'takamba',
          'testoor-book', 'zindara', 'haro']
KINDS = ['UNCHANGED', 'TO_I', 'EQ', 'TO_F', 'WRAPPED', 'OPEN']


def args_of(line, start):
    depth, i = 1, start
    while i < len(line) and depth:
        depth += {'(': 1, ')': -1}.get(line[i], 0)
        i += 1
    return line[start:i - 1]


def shows_float(a):
    return bool(re.search(r'\b\d+(\.\d+)?(e-?\d+)?f\b', a) or re.search(r'\bv?p?f[A-Z]\w*', a) or 'Float(' in a)


def int_only(a):
    parts = [p.strip() for p in a.split(',')]
    return len(parts) == 2 and all(re.fullmatch(r'-?\d+|p?i[A-Z]\w*', p) for p in parts)


def kind(code, m):
    fn, a = m.group(1), args_of(code, m.end())
    if shows_float(a) or (fn == 'Pow' and int_only(a)):
        return 'UNCHANGED'
    before = code[:m.start()]
    if re.search(r'\b(Float|Integer|Round|String|Text)\(\s*$', before):
        return 'WRAPPED'
    lhs = re.match(r'\s*(\w+)\s*=[^=]', code)
    if re.search(r'(^|[^<>!=])=\s*$', before.rstrip()) is None and re.search(r'\bif\b|\bwhile\b|\belseif\b', code) and \
            re.search(r'[^<>!:]=[^=]', code[m.start():] + ' ' + before):
        return 'EQ'
    if lhs and lhs.group(1) != 'return':
        name = lhs.group(1)
        if re.fullmatch(r'p?[id][A-Z]\w*', name):
            return 'TO_I'
        if re.fullmatch(r'p?f[A-Z]\w*', name):
            return 'TO_F'
    return 'OPEN'


def grep(repo, ref=None):
    cmd = ['git', '-C', repo, 'grep', '-n', '-E', r'\b(Sin|Cos|Tan|ASin|ACos|ATan2|ATan|SinH|CosH|TanH|Sqrt|Exp|Log10|Log|Pow)\(']
    if ref:
        cmd.append(ref)
    cmd += ['--', '*.haro']
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return r.stdout.splitlines()


stz = subprocess.run(['git', '-C', 'D:/GitHub/stzlib', 'rev-parse', '--short', 'origin/main'], capture_output=True, text=True).stdout.strip()
sources = [('stzlib', 'D:/GitHub/stzlib', 'origin/main')] + [(n, 'D:/GitHub/' + n, None) for n in OTHERS if os.path.isdir('D:/GitHub/' + n)]
counts, rows = {}, {k: [] for k in KINDS}
for name, repo, ref in sources:
    for line in grep(repo, ref):
        if ref:
            line = line.split(':', 1)[1]
        path, ln, text = line.split(':', 2)
        code = text.split('#', 1)[0] if not text.lstrip().startswith('#') else ''
        for m in re.finditer(FAM, code):
            k = kind(code, m)
            counts.setdefault(name, {x: 0 for x in KINDS})[k] += 1
            rows[k].append(f'{name}:{path}:{ln}: {text.strip()[:150]}')

out = open('runtime/v87/count_math.txt', 'w', encoding='utf-8', newline='\n')
out.write(f'# D109 estate count, read from the text: stzlib origin/main {stz}, the others at HEAD\n')
for name, c in counts.items():
    out.write(f'{name:16} ' + '  '.join(f'{k} {c[k]:4}' for k in KINDS) + '\n')
for k in ['TO_I', 'EQ', 'TO_F', 'WRAPPED', 'OPEN']:
    out.write(f'\n# {k} calls\n' + '\n'.join(rows[k]) + '\n')
out.close()
print(open('runtime/v87/count_math.txt', encoding='utf-8').read()[:9000])
