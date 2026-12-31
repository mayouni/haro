"""Each protection that U6 added, switched off in turn: a court must then fail, for the fixtures it exists for (fixtures.json, `plants`).

  python -I spike/rust/u6/plants.py [name ...]

A page's protections are asked of v0.100's court, in its page (spike/v100/court.py --page), from one browser build that holds the engine and the plants:
  bash runtime/rust/cargo.sh build --profile page --bin haro --target wasm32-wasip1 --features engine,plants --target-dir ../../runtime/rust/target-plants
What only the comparison can see is asked of the program the fixtures name, on that build and on the Zig program's; what stands at the top of a disk is asked
of spike/v103/top/court.py, on the same program for Linux:
  bash runtime/rust/cargo.sh build --release --bin haro --target x86_64-unknown-linux-gnu --features plants --target-dir ../../runtime/rust/target-plants
"""
import importlib.util
import json
import os
import pickle
import re
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
COMPARED = r'u\w+:'
LINUX = os.path.join(ROOT, 'runtime', 'rust', 'target-plants', 'x86_64-unknown-linux-gnu', 'release', 'haro')
LEAN = os.path.join(ROOT, 'runtime', 'rust', 'target', 'wasm32-wasip1', 'page', 'haro.wasm')
WASM = os.path.join(ROOT, 'runtime', 'rust', 'target-plants', 'wasm32-wasip1', 'page', 'haro.wasm')


def page(name):
    """the cases of v0.100 that fail in a page with this protection off"""
    env = dict(os.environ, HARO_WASM=LEAN, HARO_WASM_ENGINE=WASM)
    env.pop('HARO_PLANT', None)
    if name != 'none':
        env['HARO_PLANT'] = name
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'spike', 'v100', 'court.py'), '--page'], stdin=subprocess.DEVNULL, capture_output=True, env=env, cwd=ROOT)
    out = r.stdout.decode('utf-8', 'replace')
    if 'v0.100:' not in out:
        raise SystemExit('%s: the court did not run to its end: %s' % (name, (out + r.stderr.decode('utf-8', 'replace'))[-600:]))
    return set(re.findall(r'^(\w\d\d) FAIL', out, re.M))


def compared(name):
    """the programs of the comparison that answer another thing in a page with this protection off, among those that ask for one"""
    spec = importlib.util.spec_from_file_location('away', os.path.join(HERE, 'away.py'))
    away = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(away)
    called = [re.fullmatch(r'(u\w+):(\w+)/(.*)', n).groups() for want, _ in FIX['plants'].values() for n in want if re.match(COMPARED, n)]
    ms = away.units()
    with open(away.PACK, 'rb') as f:
        out, blobs = pickle.loads(zlib.decompress(f.read()))
    page = away.pages.Pages(os.path.join(away.WORK, 'web-plants'), ms, away.boards.sequence)

    def asked(env):
        given = lambda unit, rest: rest[:2] + (dict(rest[2], **env),) + rest[3:] if unit == 'u3' else (
            [s[:3] + (dict(s[3], **env),) + s[4:] if s[0] == 'run' else s for s in rest[0]],) + rest[1:]
        return [(u, away.item(u, ms[u], k, n, held, given(u, rest), blobs)) for u, its in out.items() for k, n, held, rest in its if (u, k, n) in called]
    ps = asked({})
    if len(ps) != len(set(called)):
        raise SystemExit('the pack lacks a program that a protection is asked of: python -I spike/rust/u6/away.py web')
    zig = page.ask(os.path.join(ROOT, away.BUILDS['web']['zig']), ps)
    rust = page.ask(WASM, asked({} if name == 'none' else {'HARO_PLANT': name}))
    return {'%s:%s/%s' % (u, p.kind, p.name) for (u, p), a, b in zip(ps, zig, rust) if not (a == b if u == 'u3' else away.in_a_page(u, ms[u], p, a, b))}


def top(name):
    """the cases of a program at the top of a disk that fail with this protection off"""
    env = dict(os.environ)
    env.pop('HARO_PLANT', None)
    if name != 'none':
        env.update(HARO_PLANT=name, WSLENV='HARO_PLANT')
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'spike', 'v103', 'top', 'court.py'), LINUX], stdin=subprocess.DEVNULL, capture_output=True, env=env, cwd=ROOT)
    out = r.stdout.decode('utf-8', 'replace')
    if 'the top folder:' not in out:
        raise SystemExit('%s: the court did not run to its end: %s' % (name, (out + r.stderr.decode('utf-8', 'replace'))[-600:]))
    return set(re.findall(r'(T\d\d) FAIL', out))


def failing(name, want):
    return (compared if re.match(COMPARED, want[0]) else top if want[0].startswith('T') else page)(name)


def main():
    names = sys.argv[1:] or list(FIX['plants'])
    # the build with no protection off must fail nothing, or the others show nothing
    clean = set().union(*(failing('none', [w]) for w in {FIX['plants'][n][0][0][0]: FIX['plants'][n][0][0] for n in names}.values()))
    if clean:
        raise SystemExit('with every protection on, the court fails %s: nothing is proved' % ' '.join(sorted(clean)))
    missed = []
    for name in names:
        want, what = FIX['plants'][name]
        got = failing(name, want)
        if not set(want) <= got:
            missed.append(name)
        print('%-10s %s  %s -- fails %s' % (name, 'MISSED' if name in missed else 'caught', what, ' '.join(sorted(got)) or 'nothing'), flush=True)
    print('%d of %d protections are asked for%s' % (len(names) - len(missed), len(names), ': not ' + ', '.join(missed) if missed else ''))
    return 1 if missed else 0


if __name__ == '__main__':
    sys.exit(main())
