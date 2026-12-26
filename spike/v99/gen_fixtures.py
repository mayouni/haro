"""Haro v0.99 (D127): `haro check` names a function that takes a built-in's place. The fixtures, written before any code.

HARNESS-NEAR-SHADOW-01, found by harness-vision on 2026-12-26: its probe named a helper `Near`, and a call of the built-in Near inside
Softanza's library then reached the helper and was refused there. A function of a program comes before a built-in for the whole
program, the libraries it loads included, and nothing said so: `haro check` reported 0 errors. Seventy-five functions of the estate's
.haro files carry a built-in's name.

This rung changes nothing a program does. In a .haro file `haro check` names such a function, as a warning:

    3:6  warn   haro/builtin-replaced
          the function `Near` takes the place of the built-in `Near` in every file of the program, the libraries it loads included

It names a function (`func`), never a method (`def`), and only a built-in haro.exe itself answers. The rule that says who may give a
built-in's name a new meaning, and for whom, is a question of design put to the Principal; it is not taken here.

  python spike/v99/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
CHECK = [['check', 'main.haro']]
# CHANGED AFTER THE COURT SPOKE, once: the checker prints its kinds in a column five letters wide, so `warn` is followed by three
# spaces where these cases were written with two. The behaviour they ask for is as written; the spacing was this file's mistake.
RULE = 'warn   haro/builtin-replaced'


def says(written, builtin):
    return f'the function `{written}` takes the place of the built-in `{builtin}` in every file of the program, the libraries it loads included'


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', lacks=None, runs=None):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': runs or [[name]], 'has': has, 'exit': exit_code}
    if lacks:
        c['lacks'] = lacks
    cases.append(c)


LIB = {'lib.haro': 'func IsClose(pfX)\n\treturn Near(pfX, 1.0f, 0.1f)\nend\n'}
case('K01', 'a function named as a built-in is named at its name, with the built-in it replaces; a warning, so the check ends with 0',
     'load "lib.haro"\n\nfunc Near(ptWhat, pxGot, pfWant)\n\treturn false\nend\n\nprint IsClose(1.05f)\n',
     ['  3:6  ' + RULE, says('Near', 'Near'), '0 error, 1 warn'], files=LIB, runs=CHECK)
case('K02', 'letter case does not hide it: `near` takes the place of `Near`',
     'func near(pfA, pfB, pfC)\n\treturn true\nend\nprint near(1.0f, 1.0f, 0.1f)\n',
     ['  1:6  ' + RULE, says('near', 'Near'), '0 error, 1 warn'], runs=CHECK)
case('K03', 'a method of that name replaces nothing, and is not named',
     'class Finder\n\tdef Find(ptX)\n\t\treturn 0\n\tend\n\tdef Sort(pvX)\n\t\treturn pvX\n\tend\nend\n\noF = new Finder\nprint oF.Find("x")\n',
     ['0 error, 0 warn'], lacks=['builtin-replaced'], runs=CHECK)
case('K04', 'a function no built-in is named after is not named',
     'func CloseTo(pfA, pfB, pfC)\n\treturn Near(pfA, pfB, pfC)\nend\nprint CloseTo(1.0f, 1.0f, 0.1f)\n',
     ['0 error, 0 warn'], lacks=['builtin-replaced'], runs=CHECK)
case('K05', 'a name of the old list that haro.exe does not answer replaces nothing: Lines, Space, Swap',
     'func Lines(ptA)\n\treturn 0\nend\nfunc Space(piN)\n\treturn ""\nend\nfunc Swap(pvA, piA, piB)\n\treturn pvA\nend\nprint Lines("a")\n',
     ['0 error, 0 warn'], lacks=['builtin-replaced'], runs=CHECK)
case('K06', 'the built-ins the compiler writes itself are named too: Len, Add',
     'func Len(pxA)\n\treturn 99\nend\nfunc Add(pvA, pxB)\n\treturn 0\nend\nprint Len("abc")\n',
     ['  1:6  ' + RULE, says('Len', 'Len'), '  4:6  ' + RULE, says('Add', 'Add'), '0 error, 2 warn'], runs=CHECK)
case('K07', 'each such function of a file is named, and the others are left',
     'func Round(pxA)\n\treturn pxA\nend\nfunc Abs(pxA)\n\treturn pxA\nend\nfunc Plain(pxA)\n\treturn pxA\nend\nprint Plain(1)\n',
     ['  1:6  ' + RULE, says('Round', 'Round'), '  4:6  ' + RULE, says('Abs', 'Abs'), '0 error, 2 warn'], runs=CHECK)
case('K08', 'a .ring file is not read by this rule',
     'func near a, b, c\n\treturn 1\n\n? near(1, 1, 1)\n', ['0 warn'], name='main.ring', lacks=['builtin-replaced'], runs=[['check', 'main.ring']])
case('K09', 'a library, which holds functions and runs nothing, is read the same way',
     'func Keys(pmA)\n\treturn []\nend\n\nfunc HasKey(pmA, pxK)\n\treturn false\nend\n',
     ['  1:6  ' + RULE, says('Keys', 'Keys'), '  5:6  ' + RULE, says('HasKey', 'HasKey'), '2 warn'], runs=CHECK)
case('K10', 'nothing a program does changes: its function still takes the built-in\'s place, in the library too',
     'load "lib.haro"\n\nfunc Left(ptA, piB)\n\treturn "the program\'s Left"\nend\n\nShow()\n', ["the program's Left\n"],
     files={'lib.haro': 'func Show\n\tprint Left("abcdef", 2)\nend\n'}, lacks=['ab\n'])
case('K11', 'a warning beside an error: the error decides how the check ends',
     'func Near(pfA, pfB, pfC)\n\treturn true\nend\nprint Left("abcdef", 2.5)\n',
     ['  1:6  ' + RULE, 'error  haro/integer-expected', '1 error, 1 warn'], exit_code=1, runs=CHECK)

fx = {
    'version': '0.99',
    'rows': ['HARNESS-NEAR-SHADOW-01'],
    'law': '`haro check` names, as a warning, a function of a .haro file that carries the name of a built-in haro.exe answers; nothing a '
           'program does changes',
    'cases': cases,
}
json.dump(fx, open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), indent=1, ensure_ascii=False)
print(len(cases), 'cases')
