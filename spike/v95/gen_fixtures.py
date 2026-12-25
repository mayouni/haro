"""Haro v0.95 (HARO-FSEEK-2GB-01, D121): FSeek and FTell reach every position of a file, past 2 GB too. The fixtures, written before any code.

The court makes one file for the cases, `big.bin`, beside their folders: 5 GB and one byte, with a letter at four positions and nothing
between them, so it takes a few kilobytes of the disk (`big` below says its length and its letters).

  python spike/v95/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []

GB = 1 << 30
BIG = {'name': 'big.bin', 'length': 5 * GB + 1,
       'marks': {str(2 * GB - 1): 'A', str(2 * GB): 'B', str(4 * GB): 'C', str(5 * GB): 'X'}}
OPEN = 'hF = FOpen("../big.bin", "rb")\n'
RANGE = 'Bad parameters value, error in range!'


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', lacks=None):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': [[name]], 'has': has, 'exit': exit_code}
    if lacks:
        c['lacks'] = lacks
    cases.append(c)


def caught(call):
    return f'try\n\tprint {call}\ncatch e\n\tprint e.Message()\nend\n'


case('F01', 'the end of a file of 5 GB, and where that is',
     OPEN + 'print FSeek(hF, 0, 2)\nprint FTell(hF)\nFClose(hF)\n', ['0\n5368709121\n'])
case('F02', 'a position past 4 GB, given from the start',
     OPEN + 'print FSeek(hF, 5368709120, 0)\nprint FRead(hF, 1)\nprint FTell(hF)\nFClose(hF)\n', ['0\nX\n5368709121\n'], lacks=[RANGE])
case('F03', 'the first byte a 32-bit position cannot name',
     OPEN + 'print FSeek(hF, 2147483648, 0)\nprint FRead(hF, 1)\nprint FTell(hF)\nFClose(hF)\n', ['0\nB\n2147483649\n'])
case('F04', 'the first byte past 4 GB',
     OPEN + 'print FSeek(hF, 4294967296, 0)\nprint FRead(hF, 1)\nprint FTell(hF)\nFClose(hF)\n', ['0\nC\n4294967297\n'])
case('F05', 'a step of 2 GB forward from where the file stands',
     OPEN + 'print FSeek(hF, 2147483647, 0)\nprint FRead(hF, 1)\nprint FSeek(hF, 2147483648, 1)\nprint FRead(hF, 1)\nprint FTell(hF)\nFClose(hF)\n',
     ['0\nA\n0\nC\n4294967297\n'])
case('F06', 'a step of 3 GB back from the end',
     OPEN + 'print FSeek(hF, -3221225473, 2)\nprint FRead(hF, 1)\nprint FTell(hF)\nFClose(hF)\n', ['0\nB\n2147483649\n'])
case('F07', 'steps of 1 GB say where they are, the way a model file is read today',
     OPEN + 'FSeek(hF, 0, 0)\nfor i = 1 to 3\n\tFSeek(hF, 1073741824, 1)\n\tprint FTell(hF)\nend\nFClose(hF)\n',
     ['1073741824\n2147483648\n3221225472\n'])
case('F08', 'a small file is as it was',
     'hF = FOpen("small.txt", "rb")\nprint FSeek(hF, 3, 0)\nprint FTell(hF)\nprint FRead(hF, 1)\nprint FSeek(hF, 0, 2)\nprint FTell(hF)\n'
     'print FSeek(hF, -2, 1)\nprint FRead(hF, 2)\nFClose(hF)\n', ['0\n3\n3\n0\n10\n0\n89\n'], files={'small.txt': '0123456789'})
case('F09', 'what FSeek refused, it refuses: an origin that is none of the three, an offset that is no number, a position before the start',
     'hF = FOpen("small.txt", "rb")\n' + caught('FSeek(hF, 0, 3)') + caught('FSeek(hF, "x", 0)') + 'print FSeek(hF, -1, 0)\nprint FTell(hF)\nFClose(hF)\n',
     [RANGE + '\nBad parameter type!\n-1\n0\n'], files={'small.txt': '0123456789'})
case('F10', 'the largest position is 9007199254740991, the last whole number a float holds exactly; one more is refused',
     OPEN + 'print FSeek(hF, 9007199254740991, 0)\nprint FTell(hF)\n' + caught('FSeek(hF, 9007199254740992, 0)') + caught('FSeek(hF, -9007199254740992, 1)')
     + 'FClose(hF)\n', ['0\n9007199254740991\n' + RANGE + '\n' + RANGE + '\n'])
case('F11', 'a .ring file reaches the same positions',
     'fp = fopen("../big.bin", "rb")\n? fseek(fp, 5368709120, 0)\n? fread(fp, 1)\n? ftell(fp)\n? fseek(fp, 0, 2)\n? ftell(fp)\nfclose(fp)\n',
     ['0\nX\n5368709121\n0\n5368709121\n'], name='main.ring')
case('F12', 'a position kept with FGetPos comes back past 4 GB, and FTell says it',
     OPEN + 'FSeek(hF, 4294967296, 0)\nxPos = FGetPos(hF)\nFSeek(hF, 0, 0)\nprint FSetPos(hF, xPos)\nprint FTell(hF)\nprint FRead(hF, 1)\nFClose(hF)\n',
     ['0\n4294967296\nC\n'])
case('F13', 'reading one character across the 2 GB line, FTell follows',
     OPEN + 'FSeek(hF, 2147483647, 0)\nprint FTell(hF)\nprint FGetC(hF)\nprint FTell(hF)\nprint FGetC(hF)\nprint FTell(hF)\nFClose(hF)\n',
     ['2147483647\nA\n2147483648\nB\n2147483649\n'])

fx = {
    'version': '0.95',
    'rows': ['HARO-FSEEK-2GB-01'],
    'law': 'FSeek and FTell name every position of a file with one whole number, in a .haro file and in a .ring file, on every platform',
    'big': BIG,
    'cases': cases,
}
json.dump(fx, open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), indent=1, ensure_ascii=False)
print(len(cases), 'cases')
