"""What a stand-in for a root costs: haro before v0.107 against this one, on loops of the doors of a file and of the judge of places, without a stand-in;
then this haro alone, without and with a folder that stands in. Alternating runs, the least of N; the same program on both. Ask the machine's speed
first: on a slow clock no time is one.

  python spike/v107/time/timing.py <haro before> <this haro> [runs, 7]
"""
import os
import subprocess
import sys
import tempfile
import time

DOORS = 'load "doors.haro"\nsDoors = doors\'DEFINE ROOT data AS (AT "data", ALLOWS [read]) RATIONALE "x"\'\n'
PROGRAMS = {
    'door, text': 'iSum = 0\nfor i = 1 to 20000\n\tif FExists("none") iSum++ end\nend\nprint iSum\n',
    'door, place': DOORS + 'hP = sDoors.Place("data", "none")\niSum = 0\nfor i = 1 to 10000\n\tif FExists(hP) iSum++ end\nend\nprint iSum\n',
    'judge': DOORS + 'iSum = 0\nfor i = 1 to 10000\n\tif Len(sDoors.Place("data", "none").Path()) = 9 iSum++ end\nend\nprint iSum\n',
    'native': 'iSum = 0\nfor i = 1 to 20000\n\tif Len(Date()) = 10 iSum++ end\nend\nprint iSum\n',
    'nothing': 'print 0\n',
}


def main():
    before, now = (os.path.abspath(a) for a in sys.argv[1:3])
    runs = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    d = tempfile.mkdtemp(prefix='haro-v107-')
    env = dict(os.environ, HARO_NOIMAGE='1')
    print(f'{"":12}{"before":>10}{"now":>10}  of it')
    for name, text in PROGRAMS.items():
        p = os.path.join(d, name + '.haro')
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
        least, said = [9e9, 9e9], [None, None]
        for _ in range(runs):
            for k, exe in enumerate((before, now)):
                t = time.perf_counter()
                r = subprocess.run([exe, p], cwd=d, env=env, capture_output=True)
                least[k] = min(least[k], time.perf_counter() - t)
                said[k] = r.stdout
        same = '' if said[0] == said[1] and said[0].strip().isdigit() else f'  NOT THE SAME ANSWER {said}'
        print(f'{name:12}{least[0] * 1000:8.0f}ms{least[1] * 1000:8.0f}ms  {least[1] / least[0]:.2f}{same}', flush=True)
    open(os.path.join(d, 'day.standins'), 'w').write('DEFINE ROOT data AS (AT "elsewhere") RATIONALE "x"\n')
    env.pop('HARO_NOIMAGE')     # as a person starts it: what judges the stand-in is kept from the first run
    print(f'{"":12}{"without":>10}{"with":>10}  a folder that stands in')
    for name in ('door, place', 'judge', 'nothing'):
        least = [9e9, 9e9]
        for _ in range(runs):
            for k, given in enumerate(([], ['--standins', 'day.standins'])):
                t = time.perf_counter()
                subprocess.run([now, *given, os.path.join(d, name + '.haro')], cwd=d, env=env, capture_output=True)
                least[k] = min(least[k], time.perf_counter() - t)
        print(f'{name:12}{least[0] * 1000:8.0f}ms{least[1] * 1000:8.0f}ms  {least[1] / least[0]:.2f}', flush=True)


main()
