"""HARO-PLUSPLUS-01 (D110): the old pipeline's tree of every .haro and .ring file of this machine, on two haro.exe -- before and after the
grammar change -- compared file by file. A file whose tree differs is listed with both trees' first differing line. One process per file
and per build, one file at a time (a corpus sweep is a heavy job: run it alone).

Files: stzlib's origin/main (paths.stzlib_main(), a git archive copy), and every other repository of this machine that tracks .haro
files, at its HEAD (git ls-files). A file neither build can read is counted apart.

  python -I spike/v88/tree_sweep.py OLD.exe NEW.exe OUT.txt
"""
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import paths

OLD, NEW, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
OTHERS = ['_hwc', 'aicha', 'hardware-study', 'harness-vision', 'iris', 'maqeen', 'marbooha', 'stzfoundry', 'stzradar', 'takamba',
          'testoor-book', 'zindara', 'haro']


def tree(exe, f):
    r = subprocess.run([exe, 'twin', '--old', f], capture_output=True, timeout=120, cwd=os.path.dirname(f))
    return (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')


files = []
main, sha = paths.stzlib_main()
for dp, _, fns in os.walk(main):
    files += [os.path.join(dp, n) for n in fns if n.endswith(('.haro', '.ring'))]
for name in OTHERS:
    repo = os.path.join(os.path.dirname(ROOT), name)
    if not os.path.isdir(repo):
        continue
    r = subprocess.run(['git', '-C', repo, 'ls-files', '*.haro', '*.ring'], capture_output=True, text=True)
    files += [os.path.join(repo, p) for p in r.stdout.splitlines() if os.path.isfile(os.path.join(repo, p))]

same, differ, unread = 0, [], 0
out = open(OUT, 'w', encoding='utf-8', newline='\n')
out.write(f'# tree sweep: stzlib origin/main {sha} and the others at HEAD; old {OLD}; new {NEW}\n')
for k, f in enumerate(files):
    a, b = tree(OLD, f), tree(NEW, f)
    if 'source_file' not in a and 'source_file' not in b:
        unread += 1
        continue
    if a == b:
        same += 1
        continue
    la, lb = a.split('\n'), b.split('\n')
    i = next((j for j in range(min(len(la), len(lb))) if la[j] != lb[j]), min(len(la), len(lb)))
    differ.append(f)
    out.write(f'DIFFER {f}\n  old {i + 1}: {la[i] if i < len(la) else "(end)"}\n  new {i + 1}: {lb[i] if i < len(lb) else "(end)"}\n')
    if k % 500 == 0:
        out.flush()
summary = f'files {len(files)}: same {same}, differ {len(differ)}, unread by both {unread}'
out.write(summary + '\n')
out.close()
print(summary)
