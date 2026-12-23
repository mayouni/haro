"""Haro v0.92 (S3 of doc/SYMBOLS.md, D111 (d), HARO-SYMBOL-RETIRE-01): ranges written with `to`. The fixtures, written before any code.

Changed after the court spoke, said so: F01 and F04 forgot the empty line `print` writes after a vector; K04, which held that an old parent
is refused already, failed for a class without a method, and is F14 and F15 now.

  python spike/v92/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []


def case(cid, what, main, has, exit_code=0, files=None, runs=None, lacks=None, env=None, peak_mb=None):
    """`runs`: the commands, in order, in the case's folder (one run of main.haro when absent); the exit code is the last one's; `peak_mb`: the
    most memory it may have held"""
    c = {'id': cid, 'what': what, 'files': dict({'main.haro': main}, **(files or {})), 'runs': runs or [['main.haro']], 'has': has,
         'exit': exit_code}
    if lacks:
        c['lacks'] = lacks
    if peak_mb:
        c['peak_mb'] = peak_mb
    if env:
        c['env'] = env
    cases.append(c)


case('F01', 'a range written with `to`: a value, an argument, an index, a list\'s item, a vector\'s own',
     'vR = 1 to 4\nprint Len(vR)\nprint vR\nprint Len(2 to 5)\nvA = [1 to 2, 5 to 7]\nprint Len(vA)\nprint Len(vA[2])\n', ['4\n1\n2\n3\n4\n\n4\n2\n3\n'])
case('F02', 'its ends are whole expressions: `1 to n - 1`, `n * 2 to n * 3`, a call, a minus, a read',
     'iN = 3\nvA = [2, 9]\nprint Len(1 to iN - 1)\nprint Len(iN * 2 to iN * 3)\nprint Len(1 to Len(vA) + 1)\nprint Len(-1 to 1)\nprint Len(vA[1] to vA[2])\n', ['2\n4\n3\n3\n8\n'])
case('F03', 'a `for` over one, and a `for` whose own `to` is as it was, with a step, and a range inside its ends',
     'for iA in 1 to 2\n\tprint iA\nend\nfor iB = 5 to 6\n\tprint iB\nend\nfor iC = 1 to 9 step 4\n\tprint iC\nend\nfor iD = 1 to Len(1 to 3)\n\tprint "d"\nend\n',
     ['1\n2\n5\n6\n1\n5\n9\nd\nd\nd\n'])
case('F04', 'going down, and letters', 'print 3 to 1\nprint "a" to "c"\n', ['3\n2\n1\n\na\nb\nc\n\n'])
case('F05', 'beside the other words: `=`, `and`, `else`, a name for an argument, a default\'s call',
     'func Pick(pvR, piN = 1)\n\treturn Len(pvR) + piN\nend\nmA = ["k": 3]\nprint Pick(R: 1 to 4, N: 2)\nprint Pick(1 to (mA["k"] else 9))\nprint Len(1 to 3) = 3 and Len(1 to 2) = 2\n', ['6\n4\ntrue\n'])
case('F06', 'over two lines', 'vR = 1 to\n\t3\nprint Len(vR)\n', ['3\n'])
case('F07', 'a range has two ends', 'vR = 1 to 2 to 3\n', ['a range has two ends'], 1)
case('F08', '`haro check` names a range written the old way, saying the new one, and counts no error', 'iN = 3\nvR = 1:3\nvS = (iN:9)\nprint Len(vR) + Len(vS) + Len(1:iN)\n',
     ['haro/old-range', '`1 to 3`', '`iN to 9`', '`1 to iN`', '0 error, 0 warn, 0 perf, 3 note'], runs=[['check', 'main.haro']])
case('F09', 'and says nothing of the new form', 'vR = 1 to 3\nprint Len(vR)\n', ['0 error, 0 warn, 0 perf, 0 note'], runs=[['check', 'main.haro']])
case('F10', 'Haro\'s own parser gives the same tree', 'iN = 3\nvR = 1 to iN - 1\nfor iA in 1 to 2\n\tprint Len(iN * 2 to iN * iA)\nend\nfor iB = 1 to 2\nend\n', ['1 same, 0 differ'], runs=[['twin', 'main.haro']])
case('F11', '`haro fmt` keeps it', 'if true\nvR = 1 to 3\nend\n', ['if true\n\tvR = 1 to 3\nend\n'], runs=[['fmt', 'main.haro']])
case('F12', 'an `Eval`, a kept image', 'print Len(Eval("return 1 to 5"))\nprint Len(1 to 2)\n', ['5\n2\n', 'path: kept image'], runs=[['main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None, 'HARO_PATH': '1'})
case('F13', 'the word where it is no range: a method called To, a text, a comment', 'class K\n\tdef to(piA)\n\t\treturn piA\n\tend\n\tdef M\n\t\treturn this.to(4)\n\tend\nend\noK2 = new K\nprint oK2.to(3) # 1 to 3\nprint oK2.M()\nprint "1 to 3"\n', ['3\n4\n1 to 3\n'])

case('K01', 'a range written the old way runs as it did, until the estate is converted (D111 (e))', 'vR = 1:3\nprint Len(vR)\n', ['3\n'])
case('F14', 'a parent written with `:` or `<` is refused whatever the class holds: since v0.55 it was only where a method stood in it',
     'class P\nend\nclass Q : P\nend\noQ = new Q\n', ['one spelling: `from`'], 1)
case('F15', 'and with `<`', 'class P\nend\nclass Q < P\n\tiA = 1\nend\noQ = new Q\n', ['one spelling: `from`'], 1)
case('K02', 'a .ring file reads `to` and `:` as it does', 'load "old.ring"\nprint 1\n', ['3\n1\n'], files={'old.ring': 'x = 1:3\n? len(x)\n'})
case('K03', 'the shift operators are as they were', 'print 1 << 3\nprint 16 >> 2\n', ['8\n4\n'])

fx = {
    'rung': 'v0.92',
    'rows': ['HARO-SYMBOL-RETIRE-01 (d)'],
    'about': ('S3 of doc/SYMBOLS.md (D111 (d)), its first half: a range is written `1 to 4`, and `haro check` names a range written '
              '`1:4`. The old range is refused when the estate is ready (D111 (e)); until then K01 holds. A parent written with `:` or `<` is refused in every class (F14, F15). Each case writes `files` into a '
              'folder of its own and makes `runs` there in order, on haro and on its checked build; it passes when the last run ends with `exit`, every '
              '`has` is in its output and no `lacks` is, and the two builds print the same bytes (D41).'),
    'cases': cases,
}
open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(fx, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
