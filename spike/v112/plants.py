"""Each protection of v0.112, switched off in turn: the court must then fail, for the cases that protection exists for (PLANTS).

The protections of haro are in one build, made with the plants in; HARO_PLANT names the one that is off. With none off it must pass whole: that run is
first.

  bash runtime/rust/cargo.sh build --example planted --release --features plants
  python -I spike/v112/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and those that fail are listed
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
OUT = os.path.join(ROOT, 'runtime', 'v112', 'plants')
EXE = os.environ.get('HARO_PLANTED') or os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm', 'release', 'examples', 'planted.exe')

# the protection that is off, and the cases that must then fail
PLANTS = json.load(open(os.path.join(HERE, 'plants.json'), encoding='utf-8'))

def court(name, only, env):
    """the cases that fail, of those asked"""
    argv = [sys.executable, '-I', os.path.join(HERE, 'court.py'), '--vm', EXE] + (['--only', ','.join(only)] if only else [])
    env = {**os.environ, 'HARO_V112_WORK': os.path.join(OUT, re.sub(r'\W+', '-', name)), 'HARO_HOME': SPIKE, 'HARO_V112_SECONDS': '12', **env}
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
    jobs = [(n, want, {'HARO_PLANT': n}) for n, want in PLANTS.items() if not names or n in names]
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
