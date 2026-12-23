"""The release text held to its own words: every ```haro block of release/notes/<version>.md is run by the haro given, and must end with 0;
its text must hold none of build_release.py's refused phrases. Prints each program's output for its reader.

  python release/check_notes.py v0.94 path/to/haro.exe
"""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_release import REFUSED
text = open(os.path.join(HERE, 'notes', sys.argv[1] + '.md'), encoding='utf-8').read()
bad = [(p, m.group(0)) for p in REFUSED for m in [re.search(p, text)] if m]
for i, code in enumerate(re.findall(r'```haro\n(.*?)```', text, re.S), 1):
    with tempfile.TemporaryDirectory() as td:
        open(os.path.join(td, 'prog.haro'), 'w', encoding='utf-8', newline='\n').write(code)
        r = subprocess.run([os.path.abspath(sys.argv[2]), 'prog.haro'], cwd=td, capture_output=True, text=True, encoding='utf-8')
        c = subprocess.run([os.path.abspath(sys.argv[2]), 'check', 'prog.haro'], cwd=td, capture_output=True, text=True, encoding='utf-8')
    print(f'program {i}: exit {r.returncode}, check {c.returncode}\n' + (r.stdout + r.stderr))
    if r.returncode or c.returncode:
        bad.append((f'program {i}', (c.stdout + c.stderr)[-400:]))
print('REFUSED ' + repr(bad) if bad else 'the text holds')
sys.exit(1 if bad else 0)
