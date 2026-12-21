"""Writes spike/v88/fixtures.json (D110, HARO-PLUSPLUS-01). Written before the code: on v0.87 the F cases fail; the K cases pass on
both and pin what stays.

  python -I spike/v88/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

cases = []


def case(cid, what, files, has, exit_code, args=None, lacks=None):
    c = {'id': cid, 'what': what, 'files': files, 'args': args or ['main.haro'], 'has': has, 'exit': exit_code}
    if lacks:
        c['lacks'] = lacks
    cases.append(c)


case('F01', "stzlib-general's probe: `iN++` as a while's last statement counts 2 to 5 (on v0.87: refused)",
     {'main.haro': 'iN = 2\nwhile iN <= 5\n\t? iN\n\tiN++\nend\n'}, ['2\n3\n4\n5\n'], 0)
case('F02', '`iN++` before `else` is a statement and `else` the keyword (on v0.87: `iN + +else`, R24 at run time, 0 errors in check)',
     {'main.haro': 'iN = 0\nif iN = 0\n\tiN++\nelse\n\tiN = 9\nend\nprint String(iN)\n'}, ['1\n'], 0)
case('F03', '`iN--` before `else` the same', {'main.haro': 'iN = 5\nif iN = 5\n\tiN--\nelse\n\tiN = 0\nend\nprint String(iN)\n'},
     ['4\n'], 0)
case('F04', '`iN++` at the top level, then a statement (on v0.87: refused)',
     {'main.haro': 'iN = 0\niN++\nprint String(iN)\n'}, ['1\n'], 0)
case('F05', '`iN++` as a bare if\'s last statement, then `end` and a statement (on v0.87: refused)',
     {'main.haro': 'iN = 0\nif iN = 0\n\tiN++\nend\nprint String(iN)\n'}, ['1\n'], 0)
case('F06', '`iN++` in a for and in a function',
     {'main.haro': 'func Count(piTimes)\n\tiN = 0\n\tfor i = 1 to piTimes\n\t\tiN++\n\tend\n\treturn iN\nend\n\nprint String(Count(3))\n'},
     ['3\n'], 0)
case('F07', '`haro check` reads it as the run does: 0 errors on stzlib-general\'s probe (on v0.87: 1 error, refused-form)',
     {'main.haro': 'iN = 2\nwhile iN <= 5\n\t? iN\n\tiN++\nend\n'}, ['0 error'], 0, args=['check', 'main.haro'])
case('F08', 'a .ring file: each of `in`, `to`, `step` and `from` as a name takes `++` and `--` as a statement (on v0.87: R24 at `in`). Ring 1.27 was not run: paths.RING_ORACLE names a folder this machine no longer holds',
     {'main.ring': 'in = 0\nto = 5\nstep = 1\nfrom = 9\nif in = 0\n\tin++\nelse\n\tin = 9\nok\nto--\nstep++\nfrom--\n? "" + in + " " + to + " " + step + " " + from\n'},
     ['1 4 2 8\n'], 0, args=['main.ring'])

case('K01', 'the value form is as before: `iB = iA++ + 0` gives the new value to both',
     {'main.haro': 'iA = 1\niB = iA++ + 0\nprint String(iA) + " " + String(iB)\n'}, ['2 2\n'], 0)
case('K02', 'a unary plus after a binary one is as before: `1 + +2` is 3',
     {'main.haro': 'iC = 1 + +2\nprint String(iC)\n'}, ['3\n'], 0)
case('K03', 'a subscript `vA[1]++` before `else`, as before',
     {'main.haro': 'vA = [1, 2]\nif vA[1] = 1\n\tvA[1]++\nelse\n\tvA[2] = 9\nend\nprint String(vA[1])\n'}, ['2\n'], 0)
case('K04', '`iN += 1` and `iN = iN + 1` before `else`, as before',
     {'main.haro': 'iN = 0\nif iN = 0\n\tiN += 1\nelse\n\tiN = 9\nend\niN = iN + 1\nprint String(iN)\n'}, ['2\n'], 0)
case('K06', 'a name that is no keyword in any case took `++` before `else` before this rung too: `nN++`',
     {'main.haro': 'nN = 0\nif nN = 0\n\tnN++\nelse\n\tnN = 9\nend\nprint String(nN)\n'}, ['1\n'], 0)
case('K05', 'a line that continues with a binary operator on the next line is still one expression',
     {'main.haro': 'iA = 1 +\n\t2\nprint String(iA)\n'}, ['3\n'], 0)

fx = {
    'rung': 'v0.88',
    'rows': ['HARO-PLUSPLUS-01'],
    'about': ('D110 (HARO-PLUSPLUS-01, found from stzlib-general\'s probe of 2026-12-20, routed by Central as HARO-NUMBERFORMS-01 (b); the '
              'spelling is this desk\'s, D84): `x++` and `x--` as a statement end there, wherever they stand, in a .haro and a .ring '
              'file. The grammar took a name the scanner demotes from `to`, `in`, `from` or `step` -- in any case, so `iN` -- as an assignment\'s '
              'target and not as a postfix one, so `iN++` had no postfix reading and was read with the next line\'s first word, as '
              '`iN + +else`. Each case writes '
              '`files` into a folder of its own and runs `haro` with `args` there, on haro and on its checked build; it passes when the '
              'exit code is the fixture\'s and every `has` is in the output, and the two builds print the same bytes (D41). Measured on '
              'v0.87 before the change: the F cases fail; the K cases pass.'),
    'cases': cases,
}
open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(fx, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
