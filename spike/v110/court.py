"""Haro v0.110 (HARO-DECISIONS-01, D99, D156): every case of v110/fixtures.json on haro and on its checked build, the same bytes on both. A `meta` case is a
declaration that the meta-court judges; a `run` case is a program: it passes when every `has` is in what it says, no `lacks` is, each `count` stands as often
as it says, and it ends as the fixture says. The cases that ask Softanza's engine are NOT RUN, by name, where STZ_ENGINE_DIR names none. What runs them is
v108/court.py's own.

  python spike/v110/court.py                  haro and the checked build as paths.py finds them (HARO_VM, HARO_TWIN)
  python spike/v110/court.py --vm X.exe       one build only;   --only ID,ID  those cases
  python spike/v110/court.py --plant          the guard's own plant: one fixture doctored, so the court must fail
"""
import importlib.util
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('court_of_v108', os.path.join(os.path.dirname(HERE), 'v108', 'court.py'))
c8 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c8)              # it reads the same arguments: VM, ONLY, PLANT
WORK = os.environ.get('HARO_V110_WORK') or os.path.join(c8.ROOT, 'runtime', 'v110', 'court')
c8.KEPT = os.path.join(WORK, 'kept', 'images')
FX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))


def one(exe, base, c):
    i, why, said = c8.run_case(exe, base, c)
    for text in c.get('lacks', []):
        if text in said:
            why = why or f'holds {text!r}'
    for text, n in c.get('count', {}).items():
        if said.count(text) != n:
            why = why or f'holds {text!r} {said.count(text)} times, not {n}'
    return i, why, said


def main():
    cases = [c for c in FX['cases'] if not c8.ONLY or c['id'] in c8.ONLY]
    if c8.PLANT:
        next(c for c in cases if c['id'] == 'S01')['has'] = ['taught(maths, 9, attic)']
    skipped = [] if c8.HAS_ENGINE else [c['id'] for c in cases if c['kind'] == 'run' and not c.get('free')]
    cases = [c for c in cases if c['id'] not in skipped]
    builds = [('haro', c8.VM)] if c8.VM else list(zip(('haro', 'checked'), c8.paths.need_bins()))
    shutil.rmtree(os.path.join(WORK, 'kept'), ignore_errors=True)
    told = {}
    for tag, exe in builds:
        base = os.path.join(WORK, tag)
        shutil.rmtree(base, ignore_errors=True)
        os.makedirs(base)
        with ThreadPoolExecutor(4) as pool:
            told[tag] = {i: (why, said.replace(base.replace('\\', '/'), '<here>').replace(base, '<here>')) for i, why, said in c8.every(pool, lambda c: one(exe, base, c), cases)}
    failed = 0
    for c in cases:
        bad = [f'{t} FAIL ({told[t][c["id"]][0]} -- said {told[t][c["id"]][1][:600]!r})' for t, _ in builds if told[t][c['id']][0]]
        if not bad and len(builds) == 2 and told['haro'][c['id']][1] != told['checked'][c['id']][1]:
            bad = ['FAIL (the two builds differ)']
        if bad:
            failed += 1
            print(f'  {c["id"]} FAIL  {c["what"]}  -- ' + '; '.join(bad))
    if skipped:
        print('  NOT RUN, no logic engine at STZ_ENGINE_DIR: ' + ', '.join(skipped))
    print(f'v0.110: {len(cases) - failed} of {len(cases)} pass on {" and ".join(t for t, _ in builds)}')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
