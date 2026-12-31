"""HARO-KEPTLIB-01 (HF-219): what a program says does not depend on what was kept. Each case of cases.json is a library and a program on it, run four
times: whole, on the library kept by `haro prefix`, on it again while its own image is written, and from that image. Every run says the words
written by hand in make_cases.py, on both outputs, and ends with the same number; HARO_PATH's line says which way it went.

  python -I spike/v97/kept/court.py                 haro and the checked build, as paths.py finds them
  python -I spike/v97/kept/court.py <haro.exe>...   these builds
  --plant                                            one answer doctored, so the court must fail
"""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
import paths

exes = [a for a in sys.argv[1:] if not a.startswith('--')] or [paths.HARO_VM, paths.TWIN]
cases = json.load(open(os.path.join(HERE, 'cases.json'), encoding='utf-8'))['cases']
if '--plant' in sys.argv:
    cases[0]['stdout'] += 'planted\n'
base = {k: v for k, v in os.environ.items() if k not in ('HARO_NOCACHE', 'HARO_NOIMAGE', 'HARO_IMAGE')}
bad, said = 0, []
for i, exe in enumerate(exes):
    answers = []
    for c in cases:
        d = os.path.join(ROOT, 'runtime', 'v0974', 'kept', str(i), c['id'])
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        for name, text in c['files'].items():
            with open(os.path.join(d, name), 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)

        def run(*args, **env):
            try:
                r = subprocess.run([os.path.abspath(exe), *args], cwd=d, stdin=subprocess.DEVNULL, capture_output=True, timeout=10, env=dict(base, HARO_CACHE=os.path.join(d, 'cache'), HARO_PATH='1', **env))
            except subprocess.TimeoutExpired:
                return 'no end in 10 s', '', None, None
            out, err = (b.decode('utf-8', 'replace').replace('\r\n', '\n').replace(d, '<case>').replace('<case>' + os.sep, '<case>\\') for b in (r.stdout, r.stderr))
            way = re.search(r'(?m)^path: (.*)\n', err)
            return out, re.sub(r'(?m)^path: .*\n', '', err), r.returncode, way and way[1]

        faults = []
        for how, env, way in (('whole', {'HARO_NOCACHE': '1'}, 'whole'), (None, {}, None), ('on the library', {'HARO_NOIMAGE': '1'}, c['path']), ('as its image is written', {}, c['path']), ('from its image', {}, 'kept image')):
            if how is None:
                if run('prefix', 'lib.haro')[2]:
                    faults.append('the library is not kept')
                continue
            got = run('main.haro', **env)
            answers.append(got)
            for what, a, b in zip(('says', 'notes', 'ends with', 'goes by'), got, (c['stdout'], c['stderr'], c['exit'], way)):
                if a != b:
                    faults.append(f'{how} it {what} {a!r}, not {b!r}')
        if faults:
            bad += 1
            print(f'  FAIL {c["id"]} {c["what"]}, on {exe}: ' + '; '.join(faults[:3]))
    said.append(answers)
if any(a != said[0] for a in said[1:]):
    bad += 1
    print('  FAIL the builds answer different things')
print(f'v0.97.6 kept: {len(cases) * len(exes) - bad} of {len(cases) * len(exes)} programs say on a kept library what they say whole')
sys.exit(1 if bad else 0)
