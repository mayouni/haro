"""What the clock costs: haro before v0.106 against this one, on loops of the built-ins that read the time, without a stand-in, and of the two that
draw. Alternating runs, the least of N; the same program on both. Ask the machine's speed first: on a slow clock no time is one.

  python spike/v106/time/timing.py <haro before> <this haro> [runs, 7]
"""
import os
import subprocess
import sys
import tempfile
import time

PROGRAMS = {
    'clock': 'iSum = 0\nfor i = 1 to 2000000\n\tif Clock() < 0 iSum++ end\nend\nprint iSum\n',
    'date': 'iSum = 0\nfor i = 1 to 200000\n\tif Len(Date()) = 10 iSum++ end\nend\nprint iSum\n',
    'time': 'iSum = 0\nfor i = 1 to 200000\n\tif Len(Time()) = 8 iSum++ end\nend\nprint iSum\n',
    'timelist': 'iSum = 0\nfor i = 1 to 20000\n\tiSum += Len(TimeList())\nend\nprint iSum\n',
    'diffdays': 'iSum = 0\nfor i = 1 to 200000\n\tiSum += DiffDays("02/11/2026", "01/11/2026")\nend\nprint iSum\n',
    'random': 'iSum = 0\nfor i = 1 to 2000000\n\tif Random(9) > 9 iSum++ end\nend\nprint iSum\n',
    'nothing': 'print 0\n',
}


def main():
    before, now = (os.path.abspath(a) for a in sys.argv[1:3])
    runs = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    d = tempfile.mkdtemp(prefix='haro-v106-')
    env = dict(os.environ, HARO_NOIMAGE='1')
    print(f'{"":10}{"before":>10}{"now":>10}  of it')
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
        print(f'{name:10}{least[0] * 1000:8.0f}ms{least[1] * 1000:8.0f}ms  {least[1] / least[0]:.2f}{same}', flush=True)


main()
