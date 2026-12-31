"""Each protection that U6 added, switched off in turn: a court must then fail, for the fixtures it exists for (fixtures.json, `plants`).

  python -I spike/rust/u6/plants.py [name ...]

A page's protections are asked of v0.100's court, in its page (spike/v100/court.py --page), from one browser build that holds the engine and the plants:
  bash runtime/rust/cargo.sh build --release --bin haro --target wasm32-wasip1 --features engine,plants --target-dir ../../runtime/rust/target-plants
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
WASM = os.path.join(ROOT, 'runtime', 'rust', 'target-plants', 'wasm32-wasip1', 'release', 'haro.wasm')


def page(name):
    """the cases of v0.100 that fail in a page with this protection off"""
    env = dict(os.environ, HARO_WASM=WASM, HARO_WASM_ENGINE=WASM)
    env.pop('HARO_PLANT', None)
    if name != 'none':
        env['HARO_PLANT'] = name
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'spike', 'v100', 'court.py'), '--page'], stdin=subprocess.DEVNULL, capture_output=True, env=env, cwd=ROOT)
    out = r.stdout.decode('utf-8', 'replace')
    if 'v0.100:' not in out:
        raise SystemExit('%s: the court did not run to its end: %s' % (name, (out + r.stderr.decode('utf-8', 'replace'))[-600:]))
    return set(re.findall(r'^(\w\d\d) FAIL', out, re.M))


def main():
    names = sys.argv[1:] or list(FIX['plants'])
    # the build with no protection off must fail nothing, or the others show nothing
    clean = page('none')
    if clean:
        raise SystemExit('with every protection on, the court fails %s: nothing is proved' % ' '.join(sorted(clean)))
    missed = []
    for name in names:
        want, what = FIX['plants'][name]
        got = page(name)
        if not set(want) <= got:
            missed.append(name)
        print('%-10s %s  %s -- fails %s' % (name, 'MISSED' if name in missed else 'caught', what, ' '.join(sorted(got)) or 'nothing'), flush=True)
    print('%d of %d protections are asked for%s' % (len(names) - len(missed), len(names), ': not ' + ', '.join(missed) if missed else ''))
    return 1 if missed else 0


if __name__ == '__main__':
    sys.exit(main())
