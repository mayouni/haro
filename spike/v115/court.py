"""Haro v0.115 (HF-245 to HF-247, D161): every case of v115/fixtures.json on haro and on its checked build, the same bytes on both. A case is a program and
the files beside it: it passes when every `has` is in what it says, no `lacks` is, and it ends as the fixture says. Softanza's engine is asked of the grammars alone.
What runs them is v108/court.py's own. The repair is of libraries alone: the haro.exe that is shared runs it.

  python spike/v115/court.py                  haro and the checked build as paths.py finds them (HARO_VM, HARO_TWIN)
  python spike/v115/court.py --vm X.exe       one build only;   --only ID,ID  those cases
  python spike/v115/court.py --plant          the guard's own plant: one fixture doctored, so the court must fail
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
WORK = os.environ.get('HARO_V115_WORK') or os.path.join(c8.ROOT, 'runtime', 'v115', 'court')
c8.KEPT = os.path.join(WORK, 'kept', 'images')
HAS_ENGINE = bool(c8.ENGINE) and os.path.exists(c8.ENGINE + ('/zig-out/bin/stz_neural.dll' if os.name == 'nt' else '/zig-out/lib/libstz_neural.so'))
FX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))


def grammar(exe, base, c):
    """the grammar that the forge writes for a language: its lines, and what Softanza's engine lets a model write under it, where the engine is there"""
    d = os.path.join(base, c['id'])
    c8.write(d, c['files'])
    out = os.path.join(d, 'out')
    os.makedirs(out)
    said = c8.start(exe, [os.path.join(c8.SPIKE, 'forge.haro'), os.path.join(d, 'acc.haro'), out], c8.SPIKE)[1]
    at = os.path.join(out, 'acc.gbnf')
    if not os.path.exists(at):
        return c['id'], 'no grammar was written', said
    lines = open(at, encoding='utf-8').read().split('\n')
    why = next((f'lacks the line {h!r}' for h in c['has'] if h not in lines), '') or next((f'holds {h!r}' for h in c['lacks'] if any(h in n for n in lines)), '')
    for n, (text, want) in enumerate([(t, True) for t in c['accepts']] + [(t, False) for t in c['rejects']]):
        if why or not HAS_ENGINE:
            break
        open(os.path.join(d, f's{n}.txt'), 'w', encoding='utf-8', newline='\n').write(text)
        told = c8.start(exe, [c8.paths.GBNF_ENGINE, 'probe', at, os.path.join(d, f's{n}.txt')], d)[1]
        if f'accepts: {int(want)}' not in told:
            why = f'{text!r} is {"refused" if want else "accepted"}: {told.strip()[:200]}'
    return c['id'], why, '\n'.join(lines)


def one(exe, base, c):
    if c['kind'] == 'grammar':
        return grammar(exe, base, c)
    for name, of in c.get('own', {}).items():                       # a language of Haro's own, as the forge's folder holds it
        c = {**c, 'files': {**c['files'], name: open(os.path.join(c8.SPIKE, of), encoding='utf-8').read()}}
    i, why, said = c8.run_case(exe, base, c)
    for text, n in c.get('count', {}).items():
        if said.count(text) != n:
            why = why or f'holds {text!r} {said.count(text)} times, not {n}'
    return i, why, said


def main():
    cases = [c for c in FX['cases'] if not c8.ONLY or c['id'] in c8.ONLY]
    if c8.PLANT:
        next(c for c in cases if c['id'] == 'N01')['has'] = ['admitted\nadmitted\n']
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
    print(f'v0.115: {len(cases) - failed} of {len(cases)} pass on {" and ".join(t for t, _ in builds)}')
    if not HAS_ENGINE:
        print('  not asked: what a model may write under the grammar (STZ_ENGINE_DIR names no engine)')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
