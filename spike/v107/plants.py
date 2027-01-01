"""Each protection of v0.107, switched off in turn: the court must then fail, for the cases that protection exists for (PLANTS).

The protections of haro are in one build, made with the plants in; HARO_PLANT names the one that is off. Those of the library that judges a stand-in
(`lib:...`) are switched off by one change of text, in a copy of the forge's folder that HARO_HOME names. With none off the court must pass whole: that
run is first.

  bash runtime/rust/cargo.sh build --example planted --release --features plants
  python -I spike/v107/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and those that fail are listed
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SPIKE = os.environ.get('HARO_HOME') or os.path.join(ROOT, 'spike')
OUT = os.path.join(ROOT, 'runtime', 'v107', 'plants')
EXE = os.environ.get('HARO_PLANTED') or os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm', 'release', 'examples', 'planted.exe')

# the protection that is off, and the cases that must then fail
PLANTS = json.load(open(os.path.join(HERE, 'plants.json'), encoding='utf-8'))

# what each `lib:` plant changes: the file, the text that protects, and what stands in its place
LIBRARY = {
    'anywhere': ('judge_lib.haro', 'if Lower(pvClauses[k][1]) = "anywhere" and', 'if false and'),
    'variable': ('judge_lib.haro', '			if tStands = ""\n', '			if true\n'),
    'in-root': ('judge_lib.haro', 'tFolder = HaroTrimSlash(HaroFolderInPlace(tIn, xClauses))', 'tFolder = ""'),
    'empty': ('standin_lib.haro', 'if tFolder = "" or ', 'if '),
    'control': ('standin_lib.haro', ' or HaroPlainly(tFolder) != tFolder', ''),
    'one-clock': ('standin_lib.haro', 'if tClock != ""', 'if false'),
    'plainly': ('standin_lib.haro', "HaroPlainly(ptAt) + '", "ptAt + '"),
}


def home(name):
    """a copy of the forge's folder with one protection of its libraries off"""
    to = os.path.join(OUT, 'home-' + name)
    shutil.rmtree(to, ignore_errors=True)
    os.makedirs(to)
    for f in glob.glob(os.path.join(SPIKE, '*.haro')):
        shutil.copy2(f, to)
    for f in ('doors.haro', 'standins.haro'):
        at = re.search(r'COURT "([^"]+)"', open(os.path.join(SPIKE, f), encoding='utf-8').read())[1]
        os.makedirs(os.path.dirname(os.path.join(to, at)), exist_ok=True)
        shutil.copy2(os.path.join(SPIKE, at), os.path.join(to, at))
    f, protects, instead = LIBRARY[name]
    p = os.path.join(to, f)
    text = open(p, encoding='utf-8', newline='').read()
    if text.count(protects) != 1:
        raise SystemExit(f'lib:{name}: {protects!r} stands {text.count(protects)} times in {f}')
    open(p, 'w', encoding='utf-8', newline='').write(text.replace(protects, instead))
    return to


def court(name, only, env):
    """the cases that fail, of those asked"""
    argv = [sys.executable, '-I', os.path.join(HERE, 'court.py'), '--vm', EXE] + (['--only', ','.join(only)] if only else [])
    env = {**os.environ, 'HARO_V107_WORK': os.path.join(OUT, re.sub(r'\W+', '-', name)), 'HARO_HOME': SPIKE, **env}
    r = subprocess.run(argv, capture_output=True, env=env, timeout=600)
    out = r.stdout.decode('utf-8', 'replace')
    ran = re.search(r'(\d+) of (\d+) pass', out)
    if not ran or int(ran[2]) < (len(only) if only else 1):
        raise SystemExit(f'{name}: the court did not run -- {(out + r.stderr.decode("utf-8", "replace"))[-400:]}')
    return re.findall(r'^(\w+) FAIL', out, re.M)


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    seen = '--seen' in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    os.makedirs(OUT, exist_ok=True)
    jobs = [(n, want, {'HARO_HOME': home(n[4:])} if n.startswith('lib:') else {'HARO_PLANT': n}) for n, want in PLANTS.items() if not names or n in names]
    bad = 0
    if not names:
        fails = court('none', None, {})
        print('none'.ljust(24), 'every case passes' if not fails else 'FAIL ' + ', '.join(fails), flush=True)
        bad += bool(fails)
    with ThreadPoolExecutor(4) as pool:
        def one(job):
            n, want, env = job
            return n, want, court(n, None if seen else want, env)
        for n, want, fails in pool.map(one, jobs):
            missed = [w for w in want if w not in fails]
            good = want and not missed
            bad += not good
            print(n.ljust(24), ('the court fails for ' + ', '.join(want)) if good else 'FAIL: not asked for by ' + (', '.join(missed) or 'any case'),
                  ('| ' + ', '.join(fails)) if seen else '', flush=True)
    print('every protection is asked for' if not bad else f'{bad} are not')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
