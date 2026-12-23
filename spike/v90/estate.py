"""`haro fmt` over every .haro file of this machine, as S0 wrote them (runtime/s0): how many it lays out, how many it refuses and why, and
three facts of each one laid out -- laid out again it does not change, its bytes without blanks are the file's, and `haro twin --old` reads
the same tree but for where its nodes stand. The files are copied to runtime/v90/estate/ and laid out there with --write.

  python -I spike/v90/estate.py HARO.exe OUT.txt
"""
import collections
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXE, OUT = (os.path.abspath(x) for x in sys.argv[1:3])
S0, DST = os.path.join(ROOT, 'runtime', 's0'), os.path.join(ROOT, 'runtime', 'v90', 'estate')
shutil.rmtree(DST, ignore_errors=True)
shutil.copytree(S0, DST)
files = sorted(os.path.join(d, n) for d, _, ns in os.walk(DST) for n in ns if n.endswith('.haro'))
was = {f: open(f, 'rb').read() for f in files}
why = {}


def fmt(flag, some):
    said = ''
    for i in range(0, len(some), 40):
        r = subprocess.run([EXE, 'fmt', flag] + [os.path.relpath(f, DST) for f in some[i:i + 40]], capture_output=True, cwd=DST, timeout=600)
        said += r.stderr.decode('utf-8', 'replace').replace('\r\n', '\n')
    return said


for line in fmt('--write', files).splitlines():
    m = re.match(r'haro fmt: (.*?\.haro): (.*)', line)
    if m:
        why[os.path.join(DST, m[1])] = m[2]
now = {f: open(f, 'rb').read() for f in files}
laid = [f for f in files if f not in why]
moved = [f for f in why if was[f] != now[f]]
again = [l for l in fmt('--check', laid).splitlines() if l]
strip = lambda b: re.sub(rb'[ \t\r\n]+', b'', b)
lost = [f for f in laid if strip(was[f]) != strip(now[f])]
changed = [f for f in laid if was[f] != now[f]]
kinds = lambda f: re.sub(r'\d+\.\.\d+', '', subprocess.run([EXE, 'twin', '--old', f], capture_output=True).stdout.decode('utf-8', 'replace'))
trees = [f for f in changed if kinds(os.path.join(S0, os.path.relpath(f, DST))) != kinds(f)]
groups = collections.Counter(re.sub(r'`[^`]*`, line \d+', '...', w)[:120] for w in why.values())
with open(OUT, 'w', encoding='utf-8', newline='\n') as o:
    print(f'files {len(files)}: laid out {len(laid)} ({len(changed)} changed, {len(laid) - len(changed)} as they were), refused {len(why)}', file=o)
    print(f'refused and yet changed: {len(moved)}; laid out again and changed: {len(again)}; a byte lost or added: {len(lost)}; another tree: {len(trees)}', file=o)
    for g, n in groups.most_common():
        print(f'  refused {n}: {g}', file=o)
    for t, l in (('lost', lost), ('tree', trees), ('again', again)):
        for f in l[:20]:
            print(f'  {t}: {f.replace(DST, "")}', file=o)
    lines = sum(sum(a != b for a, b in zip(was[f].split(b"\n"), now[f].split(b"\n"))) for f in changed)
    print(f'lines changed: {lines} of {sum(was[f].count(10) for f in laid)}', file=o)
print(open(OUT, encoding='utf-8').read())
