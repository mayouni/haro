"""Programs that start at the same moment and load one declaration (HARO-FORGERACE-01, doc/FINDINGS.md): each answers as if it were alone. The
declaration is forged by whichever comes first, and its court and its literals are kept where the others read them; HARO_NOCACHE=1 has every
program forge it again, so that each round is a first time.

  python spike/v104/together/court.py                 haro and its checked build, as paths.py finds them
  python spike/v104/together/court.py --vm X.exe       one build;  --rounds N  (12)
  python spike/v104/together/court.py --plant          the guard's own plant: another answer is asked for, so it must fail
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
ROUNDS = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 12
sys.argv = [sys.argv[0]]
import paths

TOGETHER = 8
WORK = os.environ.get('HARO_V104_WORK') or os.path.join(ROOT, 'runtime', 'v104', 'together')
MAIN = '''load "doors.haro"
sDoors = doors'DEFINE ROOT notes AS (AT "notes", ALLOWS [read]) RATIONALE "the notes"'
print Read(sDoors.Place("notes", "one.txt"))
'''


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(os.path.join(WORK, 'notes'))
    open(os.path.join(WORK, 'main.haro'), 'w', newline='\n').write(MAIN)
    open(os.path.join(WORK, 'notes', 'one.txt'), 'w', newline='\n').write('the first note\n')
    want = 'another note' if PLANT else 'the first note'
    env = dict(os.environ, HARO_NOIMAGE='1', HARO_NOCACHE='1')
    bad = 0
    for exe in [VM] if VM else paths.need_bins():
        other = []
        for _ in range(ROUNDS):
            runs = [subprocess.Popen([exe, 'main.haro'], cwd=WORK, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for _ in range(TOGETHER)]
            said = [r.communicate(timeout=120)[0].decode('utf-8', 'replace') for r in runs]
            other += [s for s in said if want not in s]
        bad += bool(other)
        print(f'{"FAIL" if other else "pass"}  {os.path.basename(exe)}: {ROUNDS * TOGETHER - len(other)} of {ROUNDS * TOGETHER} programs, {TOGETHER} at a time, answer as if alone'
              + (f' -- one said {" ".join(other[0].split())[:300]!r}' if other else ''))
    print('v0.104, together: ' + ('FAIL' if bad else 'pass'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
