"""v0.89 changes how a .haro file is given to the grammar only where a name stands before `:` in a call, or a default in a header. Every
.haro file of this machine, as S0 wrote it (runtime/s0, study/symbols/count_tree.py), is parsed by haro.exe before and after; a file whose
tree differs is listed. Then Haro's own parser is set against the grammar on the new build, forty files a process. One process at a time.

  python -I spike/v89/tree_sweep.py OLD.exe NEW.exe OUT.txt
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OLD, NEW, OUT = (os.path.abspath(x) for x in sys.argv[1:4])
S0 = os.path.join(ROOT, 'runtime', 's0')
files = sorted(os.path.join(d, n) for d, _, ns in os.walk(S0) for n in ns if n.endswith('.haro'))


def tree(exe, f):
    r = subprocess.run([exe, 'twin', '--old', f], capture_output=True, timeout=300, cwd=os.path.dirname(f))
    return r.stdout.replace(b'\r\n', b'\n')


differ = [f for f in files if tree(OLD, f) != tree(NEW, f)]
own = {}
for i in range(0, len(files), 40):
    r = subprocess.run([NEW, 'twin'] + files[i:i + 40], capture_output=True, timeout=600)
    for line in r.stdout.decode('utf-8', 'replace').splitlines():
        w = line.split(None, 1)
        if len(w) == 2 and w[1].strip().endswith('.haro'):
            own.setdefault(w[0], []).append(w[1].strip())
with open(OUT, 'w', encoding='utf-8', newline='\n') as o:
    print(f'files {len(files)}: the same tree on both {len(files) - len(differ)}, differ {len(differ)}', file=o)
    for f in differ:
        print('  DIFFER ' + os.path.relpath(f, S0), file=o)
    print("Haro's own parser against the grammar, on the new build: " + ', '.join(f'{k} {len(v)}' for k, v in sorted(own.items())), file=o)
    for f in own.get('differ', []):
        print('  OWN DIFFERS ' + f, file=o)
print(open(OUT, encoding='utf-8').read())
