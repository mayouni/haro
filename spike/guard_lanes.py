"""The guard, its stages run side by side: every stage of spike/haro_forge.py, each as `haro_forge.py --stage=N`, in four lanes.

Nothing is left out and nothing is run less often: the stages are the ones haro_forge.py's own dispatch names, read from it, and the run
ends with a count of the stages owned, run and failed. The lanes are the ones that ran the guard of v0.97, v0.98 and v0.99 (922 s for
105 stages, where one line took 2,350 s), kept in runtime/ until v0.101:

  lane A         stages 1 to 19 but 6: they forge into the one folder spike/, so they stay one after another, in their order
  lane B         stage 24, the longest that writes nowhere another stage reads
  lanes C, D     every other stage from 20 on: each is a court with a folder of its own
  last, alone    stage 90, which reads every .haro file of this machine, then stage 6, the timing: a measurement, so nothing runs beside it

Each lane is one small process at a time; no lane builds a compiler. The wall time of every stage is printed (PX: a budget nobody can
attribute is unenforceable).

  python spike/guard_lanes.py                  the whole guard
  python spike/guard_lanes.py --from=84        the stages from 84 on
  python spike/guard_lanes.py --only=100,107   those stages

HARO_VM, HARO_TWIN, HARO_WASM and HARO_WASM_ENGINE name the builds judged, as for haro_forge.py. A build outside vm/ finds the forge by
HARO_HOME; this script names spike/ there when nothing else is said (stage 20 failed for its absence, 2026-12-28). What each stage said is in
runtime/guard/stage<N>.txt.
"""
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GUARD = os.path.join(HERE, 'haro_forge.py')
OUT = os.path.join(ROOT, 'runtime', 'guard')
FORGES = [n for n in range(1, 20) if n != 6]
ALONE = [90, 6]


def stages():
    """The stage numbers the guard's dispatch knows."""
    text = open(GUARD, encoding='utf-8').read()
    main = text[text.index("if __name__ == '__main__':"):]
    found = set()
    for m in re.finditer(r'stage in \(([^)]*)\)', main):
        found.update(int(x) for x in re.findall(r'\d+', m.group(1)))
    return sorted(found)


def run(n, results, say):
    t0 = time.perf_counter()
    r = subprocess.run([sys.executable, GUARD, f'--stage={n}'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=ROOT)
    took = time.perf_counter() - t0
    out = r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    open(os.path.join(OUT, f'stage{n}.txt'), 'w', encoding='utf-8', newline='\n').write(out)
    ended = [x for x in out.split('\n') if x.startswith('haro_forge:')]
    ok = r.returncode == 0 and bool(ended) and 'PASS' in ended[-1] and '\nstage ' in '\n' + out
    results[n] = (ok, took)
    with say:
        print(f'stage {n:3d} {"pass" if ok else "FAIL"} {took:7.1f} s', flush=True)
        if not ok:
            for line in [x for x in out.split('\n') if 'FAIL' in x][:6] or out.split('\n')[-6:]:
                print('    ' + line[:300], flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.environ.setdefault('HARO_HOME', HERE)
    owned = stages()
    want = owned
    for a in sys.argv[1:]:
        if a.startswith('--from='):
            want = [n for n in owned if n >= int(a.split('=')[1])]
        elif a.startswith('--only='):
            want = [int(x) for x in a.split('=')[1].split(',')]
        else:
            sys.exit(f'{a}: not an argument of this script')
    unknown = [n for n in want if n not in owned]
    if unknown:
        sys.exit(f'the guard has no stage {unknown}')
    t0 = time.perf_counter()
    results, say = {}, threading.Lock()
    rest = [n for n in want if n not in FORGES and n not in ALONE and n != 24]
    queues = ([n for n in FORGES if n in want], [n for n in (24,) if n in want], rest, rest)
    take = threading.Lock()

    def lane(queue):
        while True:
            with take:
                if not queue:
                    return
                n = queue.pop(0)
            run(n, results, say)

    lanes = [threading.Thread(target=lane, args=(q,)) for q in queues]
    for t in lanes:
        t.start()
    for t in lanes:
        t.join()
    for n in ALONE:
        if n in want:
            run(n, results, say)
    failed = sorted(n for n, (ok, _) in results.items() if not ok)
    left = [n for n in owned if n not in results]
    slow = sorted(results, key=lambda n: -results[n][1])[:8]
    print('the slowest: ' + ', '.join(f'{n} ({results[n][1]:.0f} s)' for n in slow))
    print(f'guard: {len(owned)} stages owned, {len(results)} run, {len(failed)} failed' + (f' ({", ".join(map(str, failed))})' if failed else '')
          + (f'; not run: {", ".join(map(str, left))}' if left else '') + f'; {time.perf_counter() - t0:.0f} s, against {sum(t for _, t in results.values()):.0f} s one after another')
    sys.exit(1 if failed else 0)


main()
