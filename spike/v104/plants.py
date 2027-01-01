"""Each protection of v0.104, switched off in turn: the court must then fail, for the cases that protection exists for (PLANTS, LIBRARY).

The protections of haro are in one build, made with the plants in; HARO_PLANT names the one that is off. With none off it must pass whole: that run is
first. Those of Haro's own libraries are texts taken out of a copy of spike/, which HARO_HOME then names.

  bash runtime/rust/cargo.sh build --example planted --release --features plants
  python -I spike/v104/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and those that fail are listed
"""
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
OUT = os.path.join(ROOT, 'runtime', 'v104', 'plants')
EXE = os.environ.get('HARO_PLANTED') or os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm', 'release', 'examples', 'planted.exe')

# the protection that is off, and the cases that must then fail
PLANTS = json.load(open(os.path.join(HERE, 'plants.json'), encoding='utf-8'))
# a file of spike/, what is taken out of it, what stands in its place, and the cases that must then fail
LIBRARY = {
    'a root whose variable is not set': ('judge_lib.haro', '	if tFolder = "" Raise("Error (ROOT_UNSET) : the root `" + ptRoot + "` stands " + tNone) end\n', '', ['L02', 'L04']),
    'a root of a variable stands in one place': ('doors.haro', re.compile(r'DEFINE CONSTRAINT a_variable_is_one_folder .*?RATIONALE "[^"]*"\n', re.S), '', ['L06', 'L07', 'L12']),
    'a root of an argument stands in one place': ('doors.haro', re.compile(r'DEFINE CONSTRAINT an_argument_is_one_folder .*?RATIONALE "[^"]*"\n', re.S), '', ['L08', 'L11']),
    'a court that a program loaded reads no file a text from outside names': ('court_lib.haro', '	if CtIsTheProgram() return HaroNamed(tPath, ["read"]) end\n	return tPath\n', '	return HaroNamed(tPath, ["read"])\n', ['P13']),
}


def court(name, only, env):
    """the cases that fail, of those asked"""
    argv = [sys.executable, '-I', os.path.join(HERE, 'court.py'), '--vm', EXE] + (['--only', ','.join(only)] if only else [])
    env = {**os.environ, 'HARO_V104_WORK': os.path.join(OUT, re.sub(r'\W+', '-', name)), 'HARO_HOME': SPIKE, **env}
    r = subprocess.run(argv, capture_output=True, env=env, timeout=600)
    out = r.stdout.decode('utf-8', 'replace')
    ran = re.search(r'(\d+) of (\d+) pass', out)
    if not ran or int(ran[2]) < (len(only) if only else 1):
        raise SystemExit(f'{name}: the court did not run -- {(out + r.stderr.decode("utf-8", "replace"))[-400:]}')
    return re.findall(r'^(\w+) FAIL', out, re.M)


def home(name, file, old, new):
    """a copy of Haro's libraries with one text taken out"""
    to = os.path.join(OUT, 'home-' + re.sub(r'\W+', '-', name))
    shutil.rmtree(to, ignore_errors=True)
    os.makedirs(to)
    for f in os.listdir(SPIKE):
        if f.endswith('.haro'):
            shutil.copy(os.path.join(SPIKE, f), to)
    # the file that the declaration of doors names as its COURT
    os.makedirs(os.path.join(to, 'v72'))
    shutil.copy(os.path.join(SPIKE, 'v72', 'fixtures.json'), os.path.join(to, 'v72'))
    p = os.path.join(to, file)
    text = open(p, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    got, n = (old.subn(lambda _: new, text)) if hasattr(old, 'subn') else (text.replace(old, new), text.count(old))
    if n != 1:
        raise SystemExit(f'{name}: its text stands {n} times in {file}')
    open(p, 'w', encoding='utf-8', newline='\n').write(got)
    return to


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    seen = '--seen' in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    os.makedirs(OUT, exist_ok=True)
    jobs = [(n, want, {'HARO_PLANT': n}) for n, want in PLANTS.items() if not names or n in names]
    jobs += [(n, want, {'HARO_HOME': home(n, f, old, new)}) for n, (f, old, new, want) in LIBRARY.items() if not names or n in names]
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
    if not names:
        # programs that start together: what is kept is written beside its place, or some of them read a part of it
        for plant, want in (('', 0), ('forge-beside', 1)):
            r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'together', 'court.py'), '--vm', EXE], capture_output=True, text=True,
                               env={**os.environ, 'HARO_PLANT': plant, 'HARO_HOME': SPIKE})
            bad += r.returncode != want
            print((plant or 'none').ljust(24), 'together:', (r.stdout.splitlines() or [r.stderr[-300:]])[0][:200], flush=True)
    print('every protection is asked for' if not bad else f'{bad} are not')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
