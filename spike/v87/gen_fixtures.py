"""Writes spike/v87/fixtures.json (D109, HARO-NUMBERFORMS-01 (a)). Written before the code: on v0.86 N01 to N06, P02, P03 and P05
fail; P01, P04 and the K cases pass on both and pin what stays.

  python -I spike/v87/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

cases = []


def case(cid, what, files, has, exit_code, args=None):
    cases.append({'id': cid, 'what': what, 'files': files, 'args': args or ['main.haro'], 'has': has, 'exit': exit_code})


case('N01', "stzlib-general's case: `fRatio * Sqrt(iN)` runs for every n from 2 to 16 (on v0.86: NUMBER_MIX at n = 4)",
     {'main.haro': 'fRatio = 0.5f\nfSum = 0.0f\nfor iN = 2 to 16\n    fSum = fSum + fRatio * Sqrt(iN)\nend\nprint "ran to 16"\n'},
     ['ran to 16\n'], 0)
case('N02', 'an integer argument whose answer is whole gives a float: `fA = Sqrt(4)` holds the float 2 (on v0.86: TYPE_LETTER)',
     {'main.haro': 'fA = Sqrt(4)\nfB = fA * 1.5f\nprint fB\n'}, ['3\n'], 0)

ONE = {'Sin': '0', 'Cos': '0', 'Tan': '0', 'ASin': '0', 'ACos': '1', 'ATan': '0', 'SinH': '0', 'CosH': '0', 'TanH': '0',
       'Sqrt': '4', 'Exp': '0', 'Log': '1', 'Log10': '1'}
lines = [f'f{fn} = {fn}({a})\n' for fn, a in ONE.items()]
lines.append('fA = ATan2(0, 1)\nfD = Sqrt(4.0)\nfE = Cos(0.0)\nfG = Exp(0.0)\n')
lines.append('print "all floats"\n')
case('N03', 'every function of the family gives a float at an integer or decimal argument where its answer is whole: '
     + ', '.join(ONE) + ', ATan2(0, 1), and Sqrt, Cos, Exp of a decimal (on v0.86: TYPE_LETTER at the first)',
     {'main.haro': ''.join(lines)}, ['all floats\n'], 0)
case('N04', 'a float answer is no integer: `iN = Sqrt(4)` is refused, a float given to an i name (on v0.86: runs)',
     {'main.haro': 'iN = Sqrt(4)\nprint "not reached"\n'}, ['TYPE_LETTER', 'given a float'], 1)
case('N05', 'a decimal argument gives a float: `iR = Sqrt(4.0)` is refused, a float given to an i name (on v0.86: runs)',
     {'main.haro': 'iR = Sqrt(4.0)\nprint "not reached"\n'}, ['TYPE_LETTER', 'given a float'], 1)
case('N06', 'an integer meets the answer only by asking: `1 + Sqrt(4)` is NUMBER_MIX, `1 + Integer(Sqrt(4))` is 3',
     {'main.haro': 'iN = 1 + Integer(Sqrt(4))\nprint iN\niM = 1 + Sqrt(4)\nprint "not reached"\n'},
     ['3\n', 'NUMBER_MIX'], 1)

case('P01', 'Pow of an integer to a non-negative integer power stays an exact integer: `Pow(2, 10)` is 1024, `Pow(-2, 3)` is -8, '
     '`Pow(7, 0)` is 1, `Pow(0, 0)` is 1',
     {'main.haro': 'iA = Pow(2, 10)\niB = Pow(-2, 3)\niC = Pow(7, 0)\niD = Pow(0, 0)\nprint iA\nprint iB\nprint iC\nprint iD\n'},
     ['1024\n-8\n1\n1\n'], 0)
case('P02', 'the exact integer reaches 64 bits: `Pow(2, 62)` is 4611686018427387904 and `Pow(3, 39)` 4052555153018976267 '
     '(on v0.86: floats, past 2^53)',
     {'main.haro': 'iA = Pow(2, 62)\niB = Pow(3, 39)\nprint iA\nprint iB\n'}, ['4611686018427387904\n4052555153018976267\n'], 0)
case('P03', 'past 64 bits is INTEGER_OVERFLOW: `Pow(2, 63)` (on v0.86: a float)',
     {'main.haro': 'iA = Pow(2, 63)\nprint "not reached"\n'}, ['INTEGER_OVERFLOW'], 1)
case('P04', 'an integer to a negative power is a float: `Pow(2, -1)` is 0.5, and `Pow(4, -1)` is no integer',
     {'main.haro': 'fA = Pow(2, -1)\nprint fA\niB = Pow(4, -1)\nprint "not reached"\n'}, ['0.5\n', 'TYPE_LETTER'], 1)
case('P05', 'a decimal base gives a float: `fA = Pow(2.0, 3)` holds the float 8 (on v0.86: TYPE_LETTER, an integer)',
     {'main.haro': 'fA = Pow(2.0, 3)\nprint fA\n'}, ['8\n'], 0)

case('K01', 'a float argument gives a float as D107 ruled: `Sqrt(4.0f)` and `Pow(2.0f, 3)`',
     {'main.haro': 'fA = Sqrt(4.0f)\nfB = Pow(2.0f, 3)\nprint fA\nprint fB\n'}, ['2\n8\n'], 0)
case('K02', 'a fractional answer is a float as before: `Sqrt(2)`',
     {'main.haro': 'fA = Sqrt(2)\nprint fA\n'}, ['1.4142135623730951\n'], 0)
case('K03', 'a .ring file reads as Ring reads: its `sqrt(x)` of 4 answers the integer 2, given to an i name',
     {'lib.ring': 'func RSqrt x\n\treturn sqrt(x)\n', 'main.haro': 'load "lib.ring"\niA = RSqrt(4)\nprint iA\n'}, ['2\n'], 0)
case('K04', 'outside the domain is still R51: `Sqrt(-1)` and `Pow(0, -1)`',
     {'main.haro': 'try\n    fA = Sqrt(-1)\ncatch e\n    print "one " + e.Message()\nend\nfB = Pow(0, -1)\n'}, ['one ', 'R51'], 1)

fx = {
    'rung': 'v0.87',
    'rows': ['HARO-NUMBERFORMS-01'],
    'about': ('D109 (HARO-NUMBERFORMS-01 (a), stzlib-general 2026-12-20, routed by Central; the Principal 2026-12-21: "Yes, build it"): '
              'in a .haro file Sin, Cos, Tan, ASin, ACos, ATan, ATan2, SinH, CosH, TanH, Sqrt, Exp, Log, Log10 and Pow answer a float '
              'for every argument, whatever its value -- the type follows the call, never the value. One exception: Pow of an integer '
              'to a non-negative integer power is an exact integer, to 64 bits, then INTEGER_OVERFLOW. A .ring file reads as Ring '
              'reads. Supersedes v0.86\'s K01 to K03, which pinned the integer and decimal answers D107 kept. Each case writes `files` '
              'into a folder of its own and runs `haro` with `args` there, on haro and on its checked build; it passes when the exit '
              'code is the fixture\'s and every `has` is in the output, and the two builds print the same bytes (D41). Measured on v0.86 before the change: N01 to N06, P02, P03 and P05 fail; '
              'P01, P04 and K01 to K04 pass.'),
    'cases': cases,
}
open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(fx, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
