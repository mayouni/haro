"""What the mark costs: haro before v0.104 against this one, on loops made of what the mark touches -- a letter, a join, a built-in, a list, a call, an engine's
function. Alternating runs, the least of N; the same program on both. Run `python %RINGPPSRC%/bench/heartbeat.py` first: on a slow clock no time is one.

  python spike/v104/time/timing.py <haro before> <this haro> [runs, 7]
"""
import os
import subprocess
import sys
import tempfile
import time

LETTERS = 'tS = Copy("abcdefghij", 30000)\niN = 0\nfor k = 1 to 12\n\tfor i = 1 to Len(tS)\n\t\tif tS[i] = "c" iN++ end\n\tend\nend\nprint iN\n'
JOINS = 'for k = 1 to 60\n\ttS = ""\n\tfor i = 1 to 20000\n\t\ttS += "ab"\n\t\ttT = "x" + "yz"\n\tend\nend\nprint Len(tS)\n'
BUILT = 'tS = "  Some Text  "\niN = 0\nfor i = 1 to 900000\n\tiN += Len(Lower(Trim(tS)))\n\tiN += Len(Left(tS, 4))\nend\nprint iN\n'
LISTS = 'vL = []\nfor i = 1 to 300000\n\tvL + ("k" + String(i))\nend\niN = 0\nfor k = 1 to 6\n\tfor tI in vL\n\t\tiN += Len(tI)\n\tend\nend\nprint iN\n'
CALLS = 'iN = 0\nfor i = 1 to 2500000\n\tiN = One(iN, "a")\nend\nprint iN\n\nfunc One(iN, tA)\n\tif tA = "b" return iN end\n\treturn iN + 1\nend\n'
ENGINE = ('hLib = LoadLib("%s")\nnS = StzEngineString("some text")\niN = 0\nfor i = 1 to 500000\n\tiN += Len(StzEngineStringData(nS))\nend\nprint iN\n'
          % (os.environ.get('STZ_ENGINE_DIR', '').replace('\\', '/') + '/zig-out/bin/stz_string.dll'))
# a text from outside all along: what is new, beside the same program on a text of its own before
OUTSIDE = 'tS = Read("big.txt")\niN = 0\nfor k = 1 to 12\n\tfor i = 1 to Len(tS)\n\t\tif tS[i] = "c" iN++ end\n\tend\nend\nvL = Str2List(tS)\ntT = ""\nfor k = 1 to 40\n\tfor tI in vL\n\t\ttT += tI\n\tend\nend\nprint iN + Len(tT)\n'


def main():
    before, now = (os.path.abspath(a) for a in sys.argv[1:3])
    runs = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    d = tempfile.mkdtemp(prefix='haro-v104-')
    open(os.path.join(d, 'big.txt'), 'w', newline='\n').write(('abcdefghi\n') * 30000)
    env = dict(os.environ, HARO_NOIMAGE='1')
    print(f'{"":10}{"before":>10}{"now":>10}  of it')
    for name, text in (('letters', LETTERS), ('joins', JOINS), ('built-ins', BUILT), ('lists', LISTS), ('calls', CALLS), ('engine', ENGINE), ('outside', OUTSIDE)):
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
