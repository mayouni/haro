"""Haro v0.97 (D123): a `for` loop counts exactly through decimals, and a report says where a whole-number built-in is given a
decimal or a float. The fixtures, written before any code.

Two rows.

  HARO-FORBOUND-DECIMAL-01   found 2026-12-25 by the probe of HARO-WHOLE-FAMILY-01's count. In a .haro file a `for` loop mishandles a
                             decimal in three ways, each measured on v0.96:
                               the bound   `for i = 1 to 2.5` runs 25 turns, `to 7 / 2` 35, `to 2.0` 20: an integer counter compares
                                           itself with the decimal's digits. `for i = 5 to 2.5 step -1` runs no turn at all
                               the counter `for d = 0.1 to 0.5 step 0.1` counts in floats: its third value is 0.30000000000000004, and
                                           `dSum + d` is refused as a decimal and a float (NUMBER_MIX)
                               the body    a loop whose bound is a decimal or a float, and whose body gives its counter an integer,
                                           runs past its bound: the integer is compared with the bound's bits
  HARO-WHOLE-REPORT-01       LEDGER 559 rules that the built-ins which take a whole number refuse one with a fraction. Before any
                             refusal, a report: with HARO_WHOLE_LOG=<file>, haro writes one line for each call site, in a .haro
                             file, that gives such a built-in a number with a fraction (`fraction`), or a decimal or a float that is
                             whole (`whole`). Nothing a program does changes.

A report line is six fields with a tab between: the kind, the built-in, its argument, the type and the value, the file, the line.

A case may carry `on` ("wasm": the browser build alone), `env` (variables of its run), `reads` (a file the run must leave: `is` its exact text, or `has` what it holds) and
`absent` (files the run must not leave).

CHANGED BY v0.98 (D125, the Principal's "Yes, both"): the built-ins the report lists now refuse a decimal or a float. The R cases held
that such a call "answers as it did"; they now hold that it is refused, under the name INTEGER_EXPECTED, and that the report still writes
it. A refusal ends the program, so a case that listed two calls lists the first. The loop's cases are as they were written.

  python spike/v97/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
LOG = {'HARO_WHOLE_LOG': 'whole.log'}
TEN = {'ten.txt': '0123456789'}


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', lacks=None, env=None, reads=None, absent=None, on=None):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': [[name]], 'has': has, 'exit': exit_code}
    for k, v in (('lacks', lacks), ('env', env), ('reads', reads), ('absent', absent), ('on', on)):
        if v:
            c[k] = v
    cases.append(c)


def loop(head, body='\tprint i\n'):
    return f'{head}\n{body}end\nprint "."\n'


def line(kind, native, arg, value, row, file='main.haro'):
    return f'{kind}\t{native}\t{arg}\t{value}\t{file}\t{row}\n'


# ---- the bound ------------------------------------------------------------------------------------------------------------------------
case('L01', 'a loop to 2.5 runs two turns', loop('for i = 1 to 2.5'), ['1\n2\n.\n'], lacks=['3'])
case('L02', 'a loop to 2.0 runs two turns', loop('for i = 1 to 2.0'), ['1\n2\n.\n'], lacks=['3'])
case('L03', 'a loop to a quotient that is not whole stops below it, and to an exact one reaches it',
     loop('for i = 1 to 7 / 2') + loop('for i = 1 to 8 / 2'), ['1\n2\n3\n.\n1\n2\n3\n4\n.\n'], lacks=['5'])
case('L04', 'a loop to 2.25 runs two turns, and a loop to 0.5 none', loop('for i = 1 to 2.25') + loop('for i = 1 to 0.5'), ['1\n2\n.\n.\n'], lacks=['3'])
case('L05', 'a loop going down stops above a decimal bound', loop('for i = 5 to 2.5 step -1'), ['5\n4\n3\n.\n'], lacks=['2'])
case('L06', 'a loop by twos to 6.5', loop('for i = 1 to 6.5 step 2'), ['1\n3\n5\n.\n'], lacks=['7'])
case('L07', 'the bound held by a name, and given to a function',
     'func Turns(pdTo)\n\tiN = 0\n\tfor i = 1 to pdTo\n\t\tiN = iN + 1\n\tend\n\treturn iN\nend\n\n'
     'dTo = 2.5\n' + loop('for i = 1 to dTo') + 'print Turns(3.75)\nprint Turns(7 / 2)\n', ['1\n2\n.\n3\n3\n'])
case('L08', 'the counter of such a loop is an integer: it indexes a list',
     'vL = ["a", "b", "c"]\n' + loop('for i = 1 to 2.5', '\tprint vL[i]\n'), ['a\nb\n.\n'], lacks=['INDEX_NOT_INTEGER', 'c\n'])

# ---- the counter ----------------------------------------------------------------------------------------------------------------------
case('L09', 'a loop from 1.5 counts in decimals: 1.5 and 2.5, which add to a decimal',
     loop('for dX = 1.5 to 3', '\tprint dX\n\tprint dX + 0.5\n\tprint Type(dX)\n'), ['1.5\n2.0\nDECIMAL\n2.5\n3.0\nDECIMAL\n.\n'], lacks=['NUMBER_MIX'])
case('L10', 'a loop by tenths counts exactly', loop('for dX = 0.1 to 0.5 step 0.1', '\tprint dX\n'), ['0.1\n0.2\n0.3\n0.4\n0.5\n.\n'], lacks=['0000'])
case('L11', 'the tenths of a loop add to a decimal',
     'dSum = 0.0\nfor dX = 0.1 to 0.3 step 0.1\n\tdSum = dSum + dX\nend\nprint dSum\n', ['0.6\n'], lacks=['NUMBER_MIX'])
case('L12', 'a loop from an integer by quarters holds two places from its first value',
     loop('for dX = 1 to 2 step 0.25', '\tprint dX\n'), ['1.00\n1.25\n1.50\n1.75\n2.00\n.\n'])
case('L13', 'a loop going down by halves', loop('for dX = 1 to 0 step -0.5', '\tprint dX\n'), ['1.0\n0.5\n0.0\n.\n'], lacks=['-0.5'])
case('L14', 'a loop by 0.3 stops at the last value below its bound, and reaches a bound it lands on',
     loop('for dX = 0.1 to 0.9 step 0.3', '\tprint dX\n') + loop('for dX = 0.1 to 1.0 step 0.3', '\tprint dX\n'),
     ['0.1\n0.4\n0.7\n.\n0.1\n0.4\n0.7\n1.0\n.\n'])

# ---- the body -------------------------------------------------------------------------------------------------------------------------
GIVEN = ('iN = 0\nfor xV = %s to %s\n\tprint xV\n\tif iN = 0\n\t\txV = 1\n\tend\n\tiN = iN + 1\n\tif iN > 6\n\t\tprint "past its bound"\n\t\texit\n\tend\nend\nprint "."\n')
case('L15', 'a decimal loop whose body gives its counter an integer still stops at its bound', GIVEN % ('0.5', '2.5'), ['0.5\n2\n.\n'],
     lacks=['past its bound', '3\n'])
case('L16', 'a float loop whose body gives its counter an integer still stops at its bound', GIVEN % ('0.5f', '2.5f'), ['0.5\n2\n.\n'],
     lacks=['past its bound', '3\n'])

# ---- what stays -----------------------------------------------------------------------------------------------------------------------
case('L17', 'integer loops are as they were: up, down, and a step of 0 runs nothing',
     loop('for i = 1 to 3') + loop('for i = 3 to 1 step -1') + loop('for i = 1 to 3 step 0'), ['1\n2\n3\n.\n3\n2\n1\n.\n.\n'])
case('L18', 'float loops are as they were', loop('for fX = 0.5f to 2.0f step 0.5f', '\tprint fX\n') + loop('for i = 1 to 2.5f'),
     ['0.5\n1\n1.5\n2\n.\n1\n2\n.\n'])
case('L19', 'a loop that mixes a decimal step with a float bound counts in floats, as it did',
     loop('for xM = 1 to 2.5f step 0.5', '\tprint xM\n'), ['1\n1.5\n2\n2.5\n.\n'])
case('L20', 'a .ring file loops as Ring loops',
     'for i = 1 to 2.5\n\t? i\nnext\nfor x = 0.1 to 0.5 step 0.1\n\t? x\nnext\n', ['1\n2\n0.10\n0.20\n0.30\n0.40\n0.50\n'], name='main.ring')

case('B01', 'the browser build loops the same way: to 2.5 two turns, by tenths exactly',
     loop('for i = 1 to 2.5') + loop('for dX = 0.1 to 0.3 step 0.1', '\tprint dX\n'), ['1\n2\n.\n0.1\n0.2\n0.3\n.\n'], on='wasm')

# ---- the report: one case a built-in, by its name and its argument ----------------------------------------------------------------------
OPEN = 'hF = FOpen("ten.txt", "rb")\n'
NATIVES = [
    ('Left', 'print Left("abcdef", 2.5)\n', 'ab\n', [('count', 'decimal 2.5', 1)], None),
    ('Right', 'print Right("abcdef", 2.5)\n', 'ef\n', [('count', 'decimal 2.5', 1)], None),
    ('Copy', 'print Copy("ab", 2.5)\n', 'abab\n', [('count', 'decimal 2.5', 1)], None),
    ('SubStr', 'print SubStr("abcdef", 2.5, 2)\nprint SubStr("abcdef", 2, 3.5)\n', 'bc\nbcd\n', [('start', 'decimal 2.5', 1), ('count', 'decimal 3.5', 2)], None),
    ('FRead', OPEN + 'print FRead(hF, 2.5)\nFClose(hF)\n', '01\n', [('count', 'decimal 2.5', 2)], TEN),
    ('FGets', OPEN + 'print FGets(hF, 3.5)\nFClose(hF)\n', '01\n', [('count', 'decimal 3.5', 2)], TEN),
    ('Char', 'print Char(65.5)\n', 'A\n', [('code', 'decimal 65.5', 1)], None),
    ('Hex', 'print Hex(255.5)\n', 'ff\n', [('number', 'decimal 255.5', 1)], None),
    ('List', 'print Len(List(2.5))\n', '2\n', [('size', 'decimal 2.5', 1)], None),
    ('NewList', 'vM = NewList(2.5, 3.5)\nprint Len(vM)\nprint Len(vM[1])\n', '2\n3\n', [('rows', 'decimal 2.5', 1), ('columns', 'decimal 3.5', 1)], None),
    ('Insert', 'vA = [10, 20, 30]\nInsert(vA, 1.5, 99)\nprint vA[2]\n', '99\n', [('index', 'decimal 1.5', 2)], None),
    ('Del', 'vB = [10, 20, 30]\nDel(vB, 1.5)\nprint vB[1]\n', '20\n', [('index', 'decimal 1.5', 2)], None),
    ('Find', 'print Find([[1, 2], [3, 4]], 4, 2.5)\n', '2\n', [('column', 'decimal 2.5', 1)], None),
    ('Sort', 'vS = Sort([[2, "b"], [1, "a"]], 1.5)\nprint vS[1][1]\n', '1\n', [('column', 'decimal 1.5', 2 - 1)], None),
    ('List2Str', 'print List2Str(["a", "b", "c"], 1.5, 2.5)\n', 'a\nb\n', [('start', 'decimal 1.5', 1), ('end', 'decimal 2.5', 1)], None),
    ('Random', 'print Random(10.5) < 11\n', 'true\n', [('limit', 'decimal 10.5', 1)], None),
    ('SRandom', 'SRandom(7.5)\nprint "seeded"\n', 'seeded\n', [('seed', 'decimal 7.5', 1)], None),
    ('AddDays', 'print AddDays("01/01/2026", 1.5)\n', '02/01/2026\n', [('days', 'decimal 1.5', 1)], None),
    ('Int2Bytes', 'print Len(Int2Bytes(65.5))\n', '4\n', [('number', 'decimal 65.5', 1)], None),
    ('SysSleep', 'SysSleep(1.5)\nprint "slept"\n', 'slept\n', [('milliseconds', 'decimal 1.5', 1)], None),
]
for n, (native, main, out, rows, files) in enumerate(NATIVES, 1):
    arg, value, row = rows[0]
    case('R%02d' % n, f'{native} given a fraction is refused, and the report names it and its argument', main,
         [f"Error (INTEGER_EXPECTED) : {native}'s {arg} takes an integer, and this is the {value}"], exit_code=1, env=LOG, files=files,
         reads={'whole.log': {'is': line('fraction', native, arg, value, row)}})

WHOLE = ('try\n\tprint Left("abcdef", 2.0)\ncatch e\n\tprint e.Code()\nend\ntry\n\tprint Left("abcdef", 3.0f)\ncatch e\n\tprint e.Code()\nend\n'
         'try\n\tprint Left("abcdef", 8 / 2)\ncatch e\n\tprint e.Code()\nend\n')
case('R21', 'a whole decimal and a whole float are reported as whole, with their type',
     WHOLE, ['INTEGER_EXPECTED\nINTEGER_EXPECTED\nINTEGER_EXPECTED\n'], env=LOG,
     reads={'whole.log': {'is': line('whole', 'Left', 'count', 'decimal 2.0', 2) + line('whole', 'Left', 'count', 'float 3f', 7)
                          + line('whole', 'Left', 'count', 'decimal 4', 12)}})
case('R22', 'a float with a fraction and a quotient that is not whole are reported as fractions',
     'try\n\tprint Left("abcdef", 2.5f)\ncatch e\n\tprint e.Code()\nend\ntry\n\tprint Left("abcdef", 7 / 2)\ncatch e\n\tprint e.Code()\nend\n',
     ['INTEGER_EXPECTED\nINTEGER_EXPECTED\n'], env=LOG,
     reads={'whole.log': {'is': line('fraction', 'Left', 'count', 'float 2.5f', 2) + line('fraction', 'Left', 'count', 'decimal 3.5', 7)}})
case('R23', 'an integer is not reported, and no file is left',
     'iN = 2\nprint Left("abcdef", iN)\nprint Copy("ab", 2)\nprint SubStr("abcdef", 2, 3)\n', ['ab\nabab\nbcd\n'], env=LOG, absent=['whole.log'])
case('R24', 'without the variable nothing is written',
     'print Left("abcdef", 2.5)\nprint Copy("ab", 2.0)\n', ['Error (INTEGER_EXPECTED)'], exit_code=1, absent=['whole.log'])
case('R25', 'a .ring file is not reported', '? left("abcdef", 2.5)\n? copy("ab", 2.5)\n', ['ab\nabab\n'], env=LOG, name='main.ring', absent=['whole.log'])
case('R26', 'a call that runs three times is written once',
     'for i = 1 to 3\n\ttry\n\t\tprint Left("abcdef", 2.5)\n\tcatch e\n\t\tprint e.Code()\n\tend\nend\n',
     ['INTEGER_EXPECTED\nINTEGER_EXPECTED\nINTEGER_EXPECTED\n'], env=LOG,
     reads={'whole.log': {'is': line('fraction', 'Left', 'count', 'decimal 2.5', 3)}})
case('R27', 'the report names the file that holds the call',
     'load "lib.haro"\nprint Half("abcdef")\n', ['Error (INTEGER_EXPECTED)'], exit_code=1, env=LOG,
     files={'lib.haro': 'func Half(ptText)\n\treturn Left(ptText, Len(ptText) / 2)\nend\n'},
     reads={'whole.log': {'has': ['whole\tLeft\tcount\tdecimal 3\t', 'lib.haro\t2\n'], 'lacks': ['main.haro']}})
case('R28', 'FSeek given a whole decimal, then a fraction: each is refused, and each is reported',
     OPEN + 'try\n\tprint FSeek(hF, 2.0, 0)\ncatch e\n\tprint e.Code()\nend\ntry\n\tprint FSeek(hF, 2.5, 0)\ncatch e\n\tprint e.Code()\nend\nFClose(hF)\n',
     ['INTEGER_EXPECTED\nINTEGER_EXPECTED\n'], env=LOG, files=TEN,
     reads={'whole.log': {'is': line('whole', 'FSeek', 'offset', 'decimal 2.0', 3) + line('fraction', 'FSeek', 'offset', 'decimal 2.5', 8)}})
case('R29', 'two runs add to one file',
     'print Left("abcdef", 2.5)\n', ['Error (INTEGER_EXPECTED)'], exit_code=1, env=LOG,
     reads={'whole.log': {'is': line('fraction', 'Left', 'count', 'decimal 2.5', 1) * 2}})
cases[-1]['runs'] = [['main.haro'], ['main.haro']]

fx = {
    'version': '0.97',
    'rows': ['HARO-FORBOUND-DECIMAL-01', 'HARO-WHOLE-REPORT-01'],
    'law': 'a for loop whose start, bound and step hold no float counts exactly: an integer counter to a decimal bound, a decimal '
           'counter from a decimal start or step; and HARO_WHOLE_LOG names each call that gives a whole-number built-in a decimal or a float',
    'cases': cases,
}
json.dump(fx, open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), indent=1, ensure_ascii=False)
print(len(cases), 'cases')
