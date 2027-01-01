"""What asking costs: haro before v0.105 against this one, on loops made of what it touches -- an attribute written in its class and from outside it, a
record's field, a parameter and an answer of a choice. Alternating runs, the least of N; the same program on both. Ask the machine's speed first: on a
slow clock no time is one.

  python spike/v105/time/timing.py <haro before> <this haro> [runs, 7]
"""
import os
import subprocess
import sys
import tempfile
import time

BOX = '\nclass Box\n\tiCount = 0\n\ttName = ""\n\tkWay = none maybe\n\n\tdef Turn(piTimes)\n\t\tfor i = 1 to piTimes\n\t\t\tiCount = i\n\t\tend\n\tend\nend\n'
PROGRAMS = {
    'inside': 'oBox = new Box\noBox.Turn(6000000)\nprint oBox.iCount\n' + BOX,
    'outside': 'oBox = new Box\nfor i = 1 to 3000000\n\toBox.iCount = i\nend\nprint oBox.iCount\n' + BOX,
    'given': 'oBox = new Box\nFill(oBox)\nprint oBox.iCount\n\nfunc Fill(poBox)\n\tfor i = 1 to 3000000\n\t\tpoBox.iCount = i\n\tend\nend\n' + BOX,
    'record': 'rUser = User("ada", 1)\nfor i = 1 to 3000000\n\trUser.iAge = i\nend\nprint rUser.iAge\n\nrecord User\n\ttName\n\tiAge\nend\n',
    'built': 'iSum = 0\nfor i = 1 to 900000\n\trUser = User("ada", i)\n\tiSum += rUser.iAge\nend\nprint iSum\n\nrecord User\n\ttName\n\tiAge\nend\n',
    'choice': 'iSum = 0\nfor i = 1 to 2500000\n\tif Turn(Way.Up) = Way.Down iSum++ end\nend\nprint iSum\n\nchoice Way\n\tUp\n\tDown\nend\n\nfunc Turn(pkWay of Way)\n\treturn Way.Down\nend\n',
    'objects': 'iSum = 0\nfor i = 1 to 500000\n\toBox = new Box { iCount = i }\n\tiSum += oBox.iCount\nend\nprint iSum\n' + BOX,
}


def main():
    before, now = (os.path.abspath(a) for a in sys.argv[1:3])
    runs = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    d = tempfile.mkdtemp(prefix='haro-v105-')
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
