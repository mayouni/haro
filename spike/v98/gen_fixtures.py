"""Haro v0.98 (D125, D126): a whole-number built-in takes an integer. The fixtures, written before any code.

HARO-WHOLE-FAMILY-01: LEDGER 559 rules that the natives which take a whole number refuse a number with a fraction, and the Principal
ruled its two open points on 2026-12-26, "Yes, both": all twenty built-ins that cut a fraction without a word, and refused by type.
In a .haro file the argument takes an integer; a decimal or a float is refused whatever its value, as a list's index is:

    Error (INTEGER_EXPECTED) : Left's count takes an integer, and this is the decimal 2.5 -- say what is meant: Floor(x), Ceil(x), or Integer(x) when it is whole

One case a built-in and an argument (N), as LEDGER 559's first condition asks: "one guard per native, each showing the refusal by name
and by argument". Then the type and not the value (T), what `haro check` names from the file alone (C), and the browser build (B).

A case may carry `runs` (the arguments of each run: a file, or `check` and a file), `env`, `reads` (a file the run must leave, `is` its
exact text) and `on` ("wasm").

  python spike/v98/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
TODO = ' -- say what is meant: Floor(x), Ceil(x), or Integer(x) when it is whole'
TEN = {'ten.txt': '0123456789'}
OPEN = 'hF = FOpen("ten.txt", "rb")\n'


def msg(native, arg, value='the decimal 2.5'):
    return f"Error (INTEGER_EXPECTED) : {native}'s {arg} takes an integer, and this is {value}{TODO}"


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', lacks=None, env=None, reads=None, on=None, runs=None):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': runs or [[name]], 'has': has, 'exit': exit_code}
    for k, v in (('lacks', lacks), ('env', env), ('reads', reads), ('on', on)):
        if v:
            c[k] = v
    cases.append(c)


def caught(call, before='', after=''):
    return before + f'try\n\t{call}\ncatch e\n\tprint e.Message()\n\tprint e.Code()\nend\n' + after


# ---- one case a built-in and an argument ------------------------------------------------------------------------------------------------
LIST = 'vA = [10, 20, 30]\n'
SHOW = 'print Len(vA)\nprint vA[1]\n'
NATIVES = [
    ('Left', 'count', 'print Left("abcdef", 2.5)', '', '', '', None),
    ('Right', 'count', 'print Right("abcdef", 2.5)', '', '', '', None),
    ('Copy', 'count', 'print Copy("ab", 2.5)', '', '', '', None),
    ('SubStr', 'start', 'print SubStr("abcdef", 2.5, 2)', '', '', '', None),
    ('SubStr', 'count', 'print SubStr("abcdef", 2, 2.5)', '', '', '', None),
    ('FRead', 'count', 'print FRead(hF, 2.5)', OPEN, 'print FTell(hF)\nFClose(hF)\n', '0\n', TEN),
    ('FGets', 'count', 'print FGets(hF, 2.5)', OPEN, 'print FTell(hF)\nFClose(hF)\n', '0\n', TEN),
    ('FSeek', 'offset', 'print FSeek(hF, 2.5, 0)', OPEN + 'FSeek(hF, 4, 0)\n', 'print FTell(hF)\nFClose(hF)\n', '4\n', TEN),
    ('FSeek', 'origin', 'print FSeek(hF, 2, 2.5)', OPEN + 'FSeek(hF, 4, 0)\n', 'print FTell(hF)\nFClose(hF)\n', '4\n', TEN),
    ('Char', 'code', 'print Char(2.5)', '', '', '', None),
    ('Hex', 'number', 'print Hex(2.5)', '', '', '', None),
    ('List', 'size', 'print Len(List(2.5))', '', '', '', None),
    ('List', 'rows', 'print Len(List(2.5, 2))', '', '', '', None),
    ('List', 'columns', 'print Len(List(2, 2.5))', '', '', '', None),
    ('NewList', 'size', 'print Len(NewList(2.5))', '', '', '', None),
    ('NewList', 'rows', 'print Len(NewList(2.5, 2))', '', '', '', None),
    ('NewList', 'columns', 'print Len(NewList(2, 2.5))', '', '', '', None),
    ('Insert', 'index', 'Insert(vA, 2.5, 99)', LIST, SHOW, '3\n10\n', None),
    ('Del', 'index', 'Del(vA, 2.5)', LIST, SHOW, '3\n10\n', None),
    ('Find', 'column', 'print Find([[1, 2], [3, 4]], 4, 2.5)', '', '', '', None),
    ('Sort', 'column', 'print Len(Sort([[2, "b"], [1, "a"]], 2.5))', '', '', '', None),
    ('List2Str', 'start', 'print List2Str(["a", "b", "c"], 2.5, 3)', '', '', '', None),
    ('List2Str', 'end', 'print List2Str(["a", "b", "c"], 1, 2.5)', '', '', '', None),
    ('Random', 'limit', 'print Random(2.5)', '', '', '', None),
    ('SRandom', 'seed', 'SRandom(2.5)', '', '', '', None),
    ('AddDays', 'days', 'print AddDays("01/01/2026", 2.5)', '', '', '', None),
    ('Int2Bytes', 'number', 'print Len(Int2Bytes(2.5))', '', '', '', None),
    ('SysSleep', 'milliseconds', 'SysSleep(2.5)', '', '', '', None),
]
for n, (native, arg, call, before, after, state, files) in enumerate(NATIVES, 1):
    case('N%02d' % n, f"{native}'s {arg} takes an integer: a decimal is refused by name" + (', and nothing has moved' if state else ''),
         caught(call, before, after), [msg(native, arg) + '\nINTEGER_EXPECTED\n' + state], files=files)

# ---- the type, never the value ------------------------------------------------------------------------------------------------------
case('T01', 'a decimal that holds no fraction is refused: 2.0', caught('print Left("abcdef", 2.0)'),
     [msg('Left', 'count', 'the decimal 2.0') + '\nINTEGER_EXPECTED\n'])
case('T02', 'a quotient is a decimal, and is refused when it comes out whole too', caught('print Left("abcdef", 8 / 2)'),
     [msg('Left', 'count', 'the decimal 4') + '\nINTEGER_EXPECTED\n'])
case('T03', 'a float is refused, whole or not, and named a float',
     caught('print Left("abcdef", 3.0f)') + caught('print Left("abcdef", 2.5f)'),
     [msg('Left', 'count', 'the float 3f') + '\nINTEGER_EXPECTED\n' + msg('Left', 'count', 'the float 2.5f') + '\nINTEGER_EXPECTED\n'])
case('T04', 'the three forms the refusal names are taken, and so is an integer however it is made',
     'print Left("abcdef", Floor(7 / 2))\nprint Left("abcdef", Ceil(7 / 2))\nprint Left("abcdef", Integer(8 / 2))\n'
     'iN = 2\nprint Left("abcdef", iN + 1)\nprint Left("abcdef", Len("ab"))\nprint Copy("ab", 7 % 4)\n',
     ['abc\nabcd\nabcd\nabc\nab\nababab\n'], lacks=['INTEGER_EXPECTED'])
case('T05', 'Integer(x) of a number with a fraction is refused by its own name, before the built-in is reached',
     caught('print Left("abcdef", Integer(7 / 2))'), ['Error (NOT_WHOLE)', 'NOT_WHOLE\n'], lacks=['INTEGER_EXPECTED'])
case('T06', 'a function that halves a length is refused for an even length as for an odd one',
     'func Half(ptText)\n\treturn Left(ptText, Len(ptText) / 2)\nend\n\n' + caught('print Half("abcdef")') + caught('print Half("abcde")'),
     [msg('Left', 'count', 'the decimal 3') + '\nINTEGER_EXPECTED\n' + msg('Left', 'count', 'the decimal 2.5') + '\nINTEGER_EXPECTED\n'])
case('T07', 'not caught, the refusal ends the program at its line, with 1',
     'print "before"\nprint Left("abcdef", 2.5)\nprint "after"\n', ['before\n', 'Line 2 ' + msg('Left', 'count')], exit_code=1, lacks=['after'])
case('T08', 'a .ring file reads as Ring reads: the fraction is cut',
     '? left("abcdef", 2.5)\n? copy("ab", 2.5)\n? substr("abcdef", 2.5, 2)\naL = [10, 20, 30]\ndel(aL, 1.5)\n? len(aL)\n', ['ab\nabab\nbc\n2\n'],
     name='main.ring', lacks=['INTEGER_EXPECTED'])
case('T09', 'what is no number is refused as it was',
     caught('print Left("abcdef", "2")'), ['Bad parameter type!\n'], lacks=['INTEGER_EXPECTED'])
case('T10', "SubStr's forms that take a text are as they were",
     'print SubStr("abcdef", "cd", "X")\nprint SubStr("abcdef", "cd")\n', ['abXef\n3\n'], lacks=['INTEGER_EXPECTED'])
case('T11', 'FSeek refuses by type too: 2.0, which v0.96 took',
     caught('print FSeek(hF, 2.0, 0)', OPEN + 'FSeek(hF, 4, 0)\n', 'print FTell(hF)\nprint FSeek(hF, Floor(2.5), 0)\nprint FTell(hF)\nFClose(hF)\n'),
     [msg('FSeek', 'offset', 'the decimal 2.0') + '\nINTEGER_EXPECTED\n4\n0\n2\n'], files=TEN, lacks=['NOT_WHOLE'])
case('T12', 'a call that is refused is still written by the report',
     caught('print Left("abcdef", 2.5)') + caught('print Copy("ab", 2.0)'), ['INTEGER_EXPECTED\n'], env={'HARO_WHOLE_LOG': 'whole.log'},
     reads={'whole.log': {'is': 'fraction\tLeft\tcount\tdecimal 2.5\tmain.haro\t2\nwhole\tCopy\tcount\tdecimal 2.0\tmain.haro\t8\n'}})
case('T13', 'an integer is taken by every one of them',
     'print Left("abcdef", 2)\nprint Right("abcdef", 2)\nprint Copy("ab", 2)\nprint SubStr("abcdef", 2, 2)\nprint Char(65)\nprint Hex(255)\n'
     'print Len(List(2))\nvA = [10, 20, 30]\nInsert(vA, 1, 99)\nprint vA[2]\nDel(vA, 2)\nprint vA[2]\nprint Find([[1, 2], [3, 4]], 4, 2)\n'
     'print AddDays("01/01/2026", 2)\nprint Len(Int2Bytes(65))\nSysSleep(1)\nprint "end"\n',
     ['ab\nef\nabab\nbc\nA\nff\n2\n99\n20\n2\n03/01/2026\n4\nend\n'], lacks=['INTEGER_EXPECTED'])

# ---- what `haro check` names from the file alone ----------------------------------------------------------------------------------------
CHECK = [['check', 'main.haro']]
case('C01', '`haro check` names a quotient given to a built-in that takes an integer, at its place, and ends with 1',
     'tText = "abcdef"\nprint Left(tText, Len(tText) / 2)\n', ['  2:19  error  haro/integer-expected', 'Error (INTEGER_EXPECTED)', '1 error'],
     exit_code=1, runs=CHECK)
case('C02', '`haro check` names a decimal written, a float written, and a d name and an f name',
     'dHalf = 1.5\nfStep = 2.0f\nprint Left("abcdef", 2.5)\nprint Copy("ab", 2.0f)\nprint Right("abcdef", dHalf)\nprint Char(fStep)\n'
     'vA = [1, 2, 3]\nInsert(vA, 1.5, 9)\nDel(vA, dHalf)\n',
     ['  3:22  error  haro/integer-expected', '  4:18  error  haro/integer-expected', '  5:23  error  haro/integer-expected',
      '  6:12  error  haro/integer-expected', '  8:12  error  haro/integer-expected', '  9:9  error  haro/integer-expected', '6 error'],
     exit_code=1, runs=CHECK)
case('C03', '`haro check` names nothing where the file shows an integer, a text form, or what it cannot read',
     'iN = 2\nprint Left("abcdef", iN)\nprint Left("abcdef", Floor(7 / 2))\nprint Left("abcdef", Integer(8 / 2))\nprint SubStr("abcdef", "cd", "X")\n'
     'xAny = 2\nprint Left("abcdef", xAny)\n', ['0 error'], lacks=['integer-expected'], runs=CHECK)
case('C04', '`haro check` names both arguments of one call, each at its place',
     'print SubStr("abcdef", 2.5, 7 / 2)\n', ['  1:24  error  haro/integer-expected', '  1:29  error  haro/integer-expected', '2 error'],
     exit_code=1, runs=CHECK)

# ---- the browser build ------------------------------------------------------------------------------------------------------------------
case('B01', 'the browser build refuses in the same words', caught('print Left("abcdef", 2.5)') + 'print Left("abcdef", Floor(2.5))\n',
     [msg('Left', 'count') + '\nINTEGER_EXPECTED\nab\n'], on='wasm')

fx = {
    'version': '0.98',
    'rows': ['HARO-WHOLE-FAMILY-01'],
    'law': 'in a .haro file a built-in that takes a whole number takes an integer: a decimal or a float is refused by name, whatever its '
           'value; `haro check` names the calls a file itself shows',
    'cases': cases,
}
json.dump(fx, open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), indent=1, ensure_ascii=False)
print(len(cases), 'cases')
