"""Haro v0.94 (HARO-EVAL-RULES-01, D117): an Eval follows the rules of the file it is written in. The fixtures, written before any code.

  python spike/v94/gen_fixtures.py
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


def caught(call):
    return f'try\n\tprint {call}\ncatch e\n\tprint e.Code()\nend\n'


case('F01', 'no value changes type unasked in the text of an Eval, as in the file that calls it', caught('Eval("return \'a\' + 1")') + caught('Eval("return 1 = \'1\'")') + caught('Eval("return 0.5f + 1")'),
     ['NO_COERCION\nTYPE_MISMATCH\nNUMBER_MIX\n'])
case('F02', 'a comparison gives a boolean, a condition takes one', 'print Eval("return 1 = 1")\nprint Type(Eval("return 2 > 3"))\n' + 'iOne = 1\n' + caught('Eval("if iOne" + Char(10) + "return 2" + Char(10) + "end")'),
     ['true\nBOOLEAN\nBOOLEAN_EXPECTED\n'])
case('F03', 'numbers are the file\'s: exact decimals, and floats that are never claimed equal', 'print Eval("return 0.1 + 0.2 = 0.3")\n' + caught('Eval("return 0.5f = 0.5f")'), ['true\nFLOAT_EQUALITY\n'])
case('F04', 'a choice equals no text there', 'choice Direction\n\tUp\n\tDown\nend\nkDir = Direction.Up\nprint Eval("return kDir = Direction.Up")\n' + caught('Eval("return kDir = \'Up\'")'), ['true\nTYPE_MISMATCH\n'])
case('F05', '`else` resolves a maybe there, a key that is not in the map with it', 'mA = ["k": 1]\nprint Eval("return mA[\'z\'] else 9")\nprint Eval("return mA[\'k\'] else 9")\nEval("tB = mA[\'z\'] else \'none\'")\nprint tB\n', ['9\n1\nnone\n'])
case('F06', 'a form of the older surface is refused in it, in the words the file gives', 'try\n\tEval("if true" + Char(10) + "print 1" + Char(10) + "ok")\ncatch e\n\tprint "refused"\nend\n', ['refused\n', '`ok`'], lacks=['1\nrefused'])
case('F07', 'an Eval written in a .ring file is read and run as a .ring file is, whatever file the program begins with',
     'load "old.ring"\nprint "end"\n', ['a1\n1\nyes\n2\n6\nend\n'],
     files={'old.ring': '? eval("return \'a\' + 1")\n? eval("return 1 = 1")\neval("if 1 SEE \'yes\' + nl ok")\neval("x = 1  x++  ? x")\nF()\nfunc F\n\ty = 5\n\teval("y = y + \'1\'")\n\t? y\n'})
case('F08', 'and one written in a .haro file by a .haro file\'s rules, in a program that begins with a .ring file',
     'func Join(ptA)\n\treturn Eval("return ptA + 1")\nend\nfunc Same(piA)\n\treturn Eval("return piA = 1")\nend\n', ['NO_COERCION', '1\n'], runs=[['root.ring']],
     files={'root.ring': 'load "main.haro"\n? Same(1)\ntry\n\t? Join("a")\ncatch\n\t? cCatchError\ndone\n'})
case('F09', 'the same text, evaluated from the two kinds of file, answers each by its own rules, again and again',
     'load "old.ring"\nfunc Fresh(ptX)\n\ttry\n\t\treturn String(Eval("return ptX + 1"))\n\tcatch e\n\t\treturn e.Code()\n\tend\nend\nfor i = 1 to 3\n\tprint Old("a") + " " + Fresh("a")\nend\n',
     ['a1 NO_COERCION\na1 NO_COERCION\na1 NO_COERCION\n'], files={'old.ring': 'func Old ptX\n\treturn eval("return ptX + 1")\n'})
case('F10', 'an Eval in the text of an Eval has its rules', caught('Eval("return Eval(\'return 2 = Char(50)\')")') , ['TYPE_MISMATCH\n'])
case('F11', 'a call from it is a .haro file\'s: a parameter lettered b takes no 1', 'func Is(pbA)\n\treturn pbA\nend\nprint Eval("return Is(true)")\n' + caught('Eval("return Is(1)")'), ['true\nTYPE_LETTER\n'])
case('F12', 'a kept image, run again', 'mA = ["k": 1]\nprint Eval("return mA[\'z\'] else 9")\nprint Eval("return 1 = 1")\n', ['9\ntrue\n', 'path: kept image'], runs=[['main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None, 'HARO_PATH': '1'})
case('F13', 'a W condition of a library: its text decides a boolean, and a text that decides none is refused where it is tested',
     'func Keep(pvAll, ptCond)\n\tvOut = []\n\tfor xOne in pvAll\n\t\tif Eval("return " + ptCond)\n\t\t\tAdd(vOut, xOne)\n\t\tend\n\tend\n\treturn vOut\nend\nprint Len(Keep([1, 5, 9], "xOne > 2 and xOne < 9"))\n' + caught('Len(Keep([1, 5], "xOne"))'),
     ['1\nBOOLEAN_EXPECTED\n'])

case('K01', 'names: it reads and writes the names of the place that calls it', 'iA = 4\nEval("iA = iA + 1")\nprint iA\nfunc F(piB)\n\tEval("piB = piB * 2")\n\treturn piB\nend\nprint F(3)\n', ['5\n6\n'])
case('K02', 'what it gave already: a range, a named argument, a map, print', 'func F(piA, piB = 2)\n\treturn piA * 10 + piB\nend\nprint Len(Eval("return 1 to 4"))\nprint Eval("return F(B: 3, A: 1)")\nprint Len(Keys(Eval("return [\'a\': 1]")))\nEval("print 5")\n',
     ['4\n13\n1\n5\n'])
case('K03', 'a program of .ring files alone is as it was', 'print 1\n', ['a1\n1\n'], runs=[['old.ring']], files={'old.ring': '? eval("return \'a\' + 1")\n? eval("return 1 = 1")\n'})

fx = {
    'rung': 'v0.94',
    'rows': ['HARO-EVAL-RULES-01'],
    'about': ('HARO-EVAL-RULES-01 (D117, found writing v0.89): the text given to an Eval is read and run by the rules of the file the Eval is written in. It '
              'was read by the rules of the program\'s first file (D54) and run by a .ring file\'s, so Eval("return \'a\' + 1") gave a1 in a .haro program. '
              'Each case writes `files` into a folder of its own and makes `runs` there in order, on haro and on its checked build; it passes when the last '
              'run ends with `exit`, every `has` is in its output and no `lacks` is, and the two builds print the same bytes (D41).'),
    'cases': cases,
}
open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(fx, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
