"""Writes spike/v86/fixtures.json (D107, HARO-MATHWHOLE-01). Written before the code: on v0.85 the F cases end with 1 and fail.

  python -I spike/v86/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

ONE = ['Sin', 'Cos', 'Tan', 'ASin', 'ACos', 'ATan', 'SinH', 'CosH', 'TanH', 'Sqrt', 'Exp', 'Log', 'Log10']
# the argument for which each answer is whole: 0 or 1
WHOLE_AT = {'Cos': '0.0f', 'ACos': '1.0f', 'CosH': '0.0f', 'Exp': '0.0f', 'Log': '1.0f', 'Log10': '1.0f', 'Sqrt': '4.0f'}

cases = []


def case(cid, what, files, has, exit_code, args=None):
    cases.append({'id': cid, 'what': what, 'files': files, 'args': args or ['main.haro'], 'has': has, 'exit': exit_code})


case('F01', "stzlib-math's case: `fS = Sin(0.0f)` is a float, and `2.0f * fS` multiplies (on v0.85: TYPE_LETTER, an integer)",
     {'main.haro': 'fS = Sin(0.0f)\nfT = 2.0f * fS\nprint fT\nprint "ok"\n'}, ['0\nok\n'], 0)
case('F02', "`2.0f * Sin(0.0f)` written in one expression (on v0.85: NUMBER_MIX)",
     {'main.haro': 'fT = 2.0f * Sin(0.0f) + 1.5f\nprint fT\n'}, ['1.5\n'], 0)

lines = []
for k, fn in enumerate(ONE):
    lines.append(f'f{fn} = {fn}({WHOLE_AT.get(fn, "0.0f")})\n')
lines.append('fP = Pow(2.0f, 3.0f)\nfQ = Pow(2.0f, 3)\nfR = Pow(2, 3.0f)\nfA = ATan2(0.0f, 1.0f)\nfB = ATan2(0, 1.0f)\n')
lines.append('print "all floats"\n')
case('F03', 'every function of the family, at a float argument where its answer is whole, gives a float: '
     + ', '.join(ONE) + ', Pow and ATan2 with a float on either side',
     {'main.haro': ''.join(lines)}, ['all floats\n'], 0)

for k, fn in enumerate(['Sin', 'Sqrt', 'Pow', 'ATan2']):
    call = {'Sin': 'Sin(0.0f)', 'Sqrt': 'Sqrt(4.0f)', 'Pow': 'Pow(2.0f, 3)', 'ATan2': 'ATan2(0.0f, 1)'}[fn]
    case(f'F{4 + k:02d}', f'a float answer is no integer: `iN = {call}` is refused, a float given to an i name',
         {'main.haro': f'iN = {call}\nprint "not reached"\n'}, ['TYPE_LETTER', 'given a float'], 1)

case('K01', 'an integer argument keeps its answer: `Sqrt(4)` is the integer 2, and `1 + Sqrt(4)` is 3 (D107 (b))',
     {'main.haro': 'iR = Sqrt(4)\niN = 1 + Sqrt(4)\nxP = Pow(2, 10)\niP = xP + 0\nprint iN\nprint iP\n'}, ['3\n1024\n'], 0)
case('K02', 'an integer argument whose answer is whole is still no float: `fA = Sqrt(4)` is refused (D107 (b))',
     {'main.haro': 'fA = Sqrt(4)\nprint "not reached"\n'}, ['TYPE_LETTER', 'given an integer'], 1)
case('K03', 'a decimal argument keeps its answer: `Sqrt(4.0)` is the integer 2 (D107 (b))',
     {'main.haro': 'iR = Sqrt(4.0)\nprint iR\n'}, ['2\n'], 0)
case('K04', 'a fractional answer is a float as before: `Sin(0.5f)` and `Sqrt(2)`',
     {'main.haro': 'fA = Sin(0.5f)\nfB = Sqrt(2)\nprint fA\n'}, ['0.479425538604203\n'], 0)
case('K05', 'a .ring file reads as Ring reads (D107 (c)): its `sin(x)` of a float passed from .haro is the integer 0, refused at an f name',
     {'lib.ring': 'func RSin x\n\treturn sin(x)\n', 'main.haro': 'load "lib.ring"\nfA = RSin(0.0f)\nprint "not reached"\n'},
     ['TYPE_LETTER', 'given an integer'], 1)
case('K06', 'outside the domain is still R51: `Sqrt(-1.0f)`',
     {'main.haro': 'fA = Sqrt(-1.0f)\nprint "not reached"\n'}, ['R51'], 1)

fx = {
    'rung': 'v0.86',
    'rows': ['HARO-MATHWHOLE-01'],
    'about': ('D107 (HARO-MATHWHOLE-01, stzlib-math 2026-12-17, routed by Central): in a .haro file Sin, Cos, Tan, ASin, ACos, ATan, '
              'ATan2, SinH, CosH, TanH, Sqrt, Exp, Log, Log10 and Pow answer a float whenever an argument is a float, whatever the '
              'value. An integer or decimal argument keeps its answer (an integer when whole), and a .ring file reads as Ring reads. '
              'Each case writes `files` into a folder of its own and runs `haro` with `args` there, on haro and on its checked build; '
              'it passes when the exit code is the fixture\'s and every `has` is in the output, and the two builds print the same '
              'bytes (D41). Measured on v0.85 before the change: F01 to F07 fail, the K cases pass.'),
    'cases': cases,
}
open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(fx, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
