"""Haro v0.89 (S1 of doc/SYMBOLS.md, D111 (b), HARO-SYMBOL-RETIRE-01): named arguments and defaults. The fixtures, written before any code.

Changed after the court spoke, said so: F04 named an object `oK`, the keyword `ok` in another case, and F15 wrote `def N()`, which has no
parentheses since v0.55. Both refused the case before what it asks. Added with the code: F30, which
reading an Eval's text by a file's rules gave, F31, F32 (memory), and in F21 the call shown as it
was written; F24 runs without its root's own image, since a second run of the court found one.

  python spike/v89/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
# a value changes type only when asked (D55), so the cases print by a joiner of their own
J = ('func J(pvParts)\n\ttAll = ""\n\tfor iAt = 1 to Len(pvParts)\n\t\tif iAt > 1\n\t\t\ttAll += "|"\n\t\tend\n\t\ttAll += String(pvParts[iAt])\n'
     '\tend\n\treturn tAll\nend\n')


def case(cid, what, main, has, exit_code=0, files=None, runs=None, lacks=None, env=None, peak_mb=None):
    """`runs`: the commands, in order, in the case's folder (one run of main.haro when absent); the exit code is the last one's; `peak_mb`: the
    most memory it may have held"""
    if 'J([' in main + ''.join((files or {}).values()):
        home = 'lib.haro' if files and 'J([' in files.get('lib.haro', '') else None
        if home:
            files = dict(files, **{home: files[home] + J})
        else:
            main += J
    c = {'id': cid, 'what': what, 'files': dict({'main.haro': main}, **(files or {})), 'runs': runs or [['main.haro']], 'has': has,
         'exit': exit_code}
    if lacks:
        c['lacks'] = lacks
    if peak_mb:
        c['peak_mb'] = peak_mb
    if env:
        c['env'] = env
    cases.append(c)


FIND = ('func FindNext(ptSub, piStartingAt = 1, pbCaseSensitive = true)\n'
        '\treturn J([ptSub, piStartingAt, pbCaseSensitive])\n'
        'end\n')
CLASS = ('class Finder\n'
         '\ttName = "f"\n'
         '\tdef FindNext(ptSub, piStartingAt = 1, pbCaseSensitive = true)\n'
         '\t\treturn J([ptSub, piStartingAt, pbCaseSensitive])\n'
         '\tend\n'
         'end\n')
ANY = 'func Any(poAny)\n\treturn poAny\nend\n'       # an object whose class the compiler does not know


def caught(call):
    return f'try\n\tprint {call}\ncatch e\n\tprint e.Code()\n\tprint e.Message()\nend\n'


case('F01', 'a function: named after positional, in any order, a default where one is left out',
     FIND + 'print FindNext("x", StartingAt: 5)\nprint FindNext("x", CaseSensitive: false, StartingAt: 7)\nprint FindNext("x")\n'
     'print FindNext(StartingAt: 3, Sub: "y")\nprint FindNext("x", 2, false)\n',
     ['x|5|true\nx|7|false\nx|1|true\ny|3|true\nx|2|false\n'])
case('F02', 'a method of an object whose class is known only when the program runs: the same rules',
     CLASS + ANY + 'oF = Any(new Finder)\nprint oF.FindNext("x", StartingAt: 5)\n'
     'print oF.FindNext("x", CaseSensitive: false, StartingAt: 7)\nprint oF.FindNext("x")\n'
     'print oF.FindNext(StartingAt: 3, Sub: "y")\nprint oF.FindNext("x", 2, false)\n',
     ['x|5|true\nx|7|false\nx|1|true\ny|3|true\nx|2|false\n'])
case('F03', 'every literal a default may be, and a vector or a map made new at each call',
     'func D(piA = 7, piB = -2, pdC = 1.50, pfD = 0.5f, ptE = "a, b = (c)", pbF = false, pvG = [], pmH = [:], ptI = "")\n'
     '\tAdd(pvG, piA)\n\tpmH["k"] = 1\n'
     '\treturn J([piA, piB, pdC, pfD, ptE, pbF, Len(pvG), Len(Keys(pmH)), ptI])\n'
     'end\nprint D()\nprint D(B: 4)\n',
     ['7|-2|1.50|0.5|a, b = (c)|false|1|1|\n7|4|1.50|0.5|a, b = (c)|false|1|1|\n'])
case('F04', 'the same defaults through a late call',
     'class K\n\tdef D(piA = 7, pdC = 1.50, pfD = 0.5f, ptE = "a, b", pbF = false, pvG = [], pmH = [:])\n'
     '\t\tAdd(pvG, piA)\n\t\tpmH["k"] = 1\n'
     '\t\treturn J([piA, pdC, pfD, ptE, pbF, Len(pvG), Len(Keys(pmH))])\n\tend\nend\n'
     + ANY + 'oD = Any(new K)\nprint oD.D()\nprint oD.D()\nprint oD.D(F: true)\n',
     ['7|1.50|0.5|a, b|false|1|1\n7|1.50|0.5|a, b|false|1|1\n7|1.50|0.5|a, b|true|1|1\n'])
case('F05', 'a name the function does not have is refused when compiling, and the words list the names it has',
     FIND + 'print "before"\nprint FindNext("x", Foo: 5)\n',
     ['UNKNOWN_NAMED_ARGUMENT', '`FindNext` has no parameter Foo', 'Sub, StartingAt, CaseSensitive'], 1)
case('F06', 'the same through a late call is raised, and caught by its code',
     CLASS + ANY + 'oF = Any(new Finder)\n' + caught('oF.FindNext("x", Foo: 5)'),
     ['UNKNOWN_NAMED_ARGUMENT\n', 'has no parameter Foo', 'Sub, StartingAt, CaseSensitive'])
case('F07', 'a parameter given twice, by two names: refused when compiling',
     FIND + 'print FindNext("x", StartingAt: 5, StartingAt: 6)\n', ['ARGUMENT_TWICE', 'StartingAt'], 1)
case('F08', 'a parameter given by position and by name: a function when compiling, a late call when it runs',
     CLASS + ANY + 'oF = Any(new Finder)\n' + caught('oF.FindNext("x", 2, StartingAt: 5)') + FIND + 'print FindNext("x", Sub: "y")\n',
     ['ARGUMENT_TWICE\n', 'StartingAt', '`FindNext` is given Sub twice'], 1)
case('F09', 'a parameter without a default left out: a function when compiling, naming it',
     FIND + 'print FindNext(StartingAt: 5)\n', ['ARGUMENT_MISSING', '`FindNext`', 'Sub'], 1)
case('F10', 'the same through a late call', CLASS + ANY + 'oF = Any(new Finder)\n' + caught('oF.FindNext(StartingAt: 5)') + caught('oF.FindNext()'),
     ['ARGUMENT_MISSING\n', 'Sub'])
case('F11', 'a positional argument after a named one is refused when compiling',
     FIND + 'print FindNext(Sub: "x", 5)\n', ['POSITIONAL_AFTER_NAMED'], 1)
case('F12', 'a constructor: `new Box(Width: 3)`, and a default of init',
     'class Box\n\tiWidth = 0\n\tiHeight = 0\n\tdef init(piWidth, piHeight = 9)\n\t\tiWidth = piWidth\n\t\tiHeight = piHeight\n\tend\nend\n'
     'oA = new Box(Width: 3)\nprint J([oA.iWidth, oA.iHeight])\n'
     'oB = new Box(Height: 4, Width: 5)\nprint J([oB.iWidth, oB.iHeight])\n'
     'oC = new Box(6)\nprint J([oC.iWidth, oC.iHeight])\n', ['3|9\n5|4\n6|9\n'])
SEE = 'func Say(piN)\n\tprint "said " + String(piN)\n\treturn piN\nend\n'
case('F13', 'the arguments are evaluated in the order they are written, for a function and for a late call',
     SEE + 'func Two(piA, piB)\n\treturn J([piA, piB])\nend\nclass T\n\tdef Two(piA, piB)\n\t\treturn J([piA, piB])\n\tend\nend\n' + ANY +
     'print Two(B: Say(2), A: Say(1))\noT = Any(new T)\nprint oT.Two(B: Say(4), A: Say(3))\n',
     ['said 2\nsaid 1\n1|2\nsaid 4\nsaid 3\n3|4\n'])
case('F14', 'a whole expression after the name: `and`, `=`, `else`, a nested call with its own names, a range',
     'func Pick(pbYes, piN = 0, pvR = [])\n\treturn J([pbYes, piN, Len(pvR)])\nend\n'
     'func Add2(piA, piB = 10)\n\treturn piA + piB\nend\n'
     'iX = 3\nmA = ["k": 5]\n'
     'print Pick(Yes: iX = 3 and iX < 4, N: mA["z"] else 8)\n'
     'print Pick(N: Add2(1, B: Add2(A: 2)), Yes: not iX = 3)\n'
     'print Pick(\n\tYes: true,\n\tR: 1:4\n)\n',
     ['true|8|0\nfalse|13|0\ntrue|0|4\n'])
case('F15', 'a method of the class itself called bare, and a parent\'s through super',
     'class P\n\tdef M(piA, piB = 2)\n\t\treturn J([piA, piB])\n\tend\nend\n'
     'class Q from P\n\tdef M(piA, piB = 3)\n\t\treturn super.M(B: 8, A: piA) + super.M(piA) + "/" + String(piB)\n\tend\n'
     '\tdef N\n\t\treturn M(A: 5) + " " + this.M(5, B: 6)\n\tend\nend\noQ = new Q\nprint oQ.N()\n', ['5|85|2/3 5|85|2/6\n'])
case('F16', '`Eval` and a call by a function\'s name: the same rules, the same codes',
     FIND + 'print Eval("return FindNext(CaseSensitive: false, Sub: \'a\' + \'b\')")\ntF = "FindNext"\n'
     'print call tF("x", StartingAt: 4)\nprint call tF("x")\n' + caught('call tF("x", Foo: 4)'),
     ['ab|1|false\nx|4|true\nx|1|true\nUNKNOWN_NAMED_ARGUMENT\n'])
case('F17', 'a .ring caller gives its arguments by position, and a default fills what it leaves out, for a function and a method',
     'load "old.ring"\n' + FIND + CLASS, ['r|1|true\nr|6|true\ns|1|true\n'],
     files={'old.ring': '? OldCall()\nfunc OldCall\n\tsee FindNext("r") + nl\n\tsee FindNext("r", 6) + nl\n\to = new Finder\n\treturn o.FindNext("s")\n'})
case('F18', 'a default is a literal: anything else is refused, by name',
     'func F(piA, piB = Len("abc"))\n\treturn piA + piB\nend\nprint F(1)\n', ['a default is a literal', 'piB'], 1)
case('F19', 'a default of another type than its parameter\'s letter is refused',
     'func F(piA, piB = "abc")\n\treturn piA\nend\nprint F(1)\n', ['i is the letter of an integer, and this default is a text', 'piB'], 1)
case('F20', 'a name is spelled as it is declared',
     FIND + 'print FindNext("x", StartingAT: 5)\n', ['UNKNOWN_NAMED_ARGUMENT', 'StartingAT', 'StartingAt'], 1)
case('F21', 'a built-in takes its arguments by position', 'print Len(Text: "abc")\n', ['UNKNOWN_NAMED_ARGUMENT', '`Len`', 'by position', '`Len(Text: "abc")`'], 1)
case('F22', 'two parameters with one name after their letters (`piAt`, `ptAt`): the program runs, a call that names it is refused',
     'func F(piAt, ptAt)\n\treturn J([piAt, ptAt])\nend\nprint F(1, "a")\nprint F(At: 1, At: "b")\n', ['1|a\n', 'ARGUMENT_AMBIGUOUS', 'At'], 1)
case('F23', 'the kept image of a program answers as the first run did', CLASS + ANY + FIND +
     'oF = Any(new Finder)\nprint oF.FindNext("x", CaseSensitive: false)\nprint FindNext("y", StartingAt: 2)\ntF = "FindNext"\nprint call tF("z")\n',
     ['x|1|false\ny|2|true\nz|1|true\n', 'path: kept image'], runs=[['main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None, 'HARO_PATH': '1'})
case('F24', 'a library kept compiled: a root on top of it names its parameters and leaves its defaults out',
     'load "lib.haro"\noF = Any(new Finder)\nprint oF.FindNext("x", CaseSensitive: false)\nprint FindNext("y", StartingAt: 2)\nprint FindNext("w")\n',
     ['x|1|false\ny|2|true\nw|1|true\n', 'path: kept library'], files={'lib.haro': CLASS + ANY + FIND},
     runs=[['prefix', 'lib.haro'], ['main.haro']], env={'HARO_PATH': '1'})
case('F25', 'a record is built by its fields\' names',
     'record User\n\ttName\n\tiAge\nend\nrA = User(Age: 36, Name: "ada")\nprint J([rA.tName, rA.iAge])\nrB = User("bob", Age: 4)\nprint J([rB.tName, rB.iAge])\n',
     ['ada|36\nbob|4\n'])
case('F26', '`haro check` counts no error on a right call and one on a wrong one',
     FIND + 'print FindNext("x", StartingAt: 5)\nprint FindNext("x")\n', ['0 error'], runs=[['check', 'main.haro']])
case('F27', 'and names the wrong one', FIND + 'print FindNext("x", Foo: 5)\n', ['UNKNOWN_NAMED_ARGUMENT', '1 error'], 1, runs=[['check', 'main.haro']])
case('F28', 'Haro\'s own parser gives the same tree', FIND + 'print FindNext("x", StartingAt: 5 + 1)\nprint FindNext(Sub: "a", CaseSensitive: 1 = 1)\n',
     ['1 same, 0 differ'], runs=[['twin', 'main.haro']])

case('F29', 'a long chain of `+` in a .ring file is read by a .ring file\'s rules, whatever was compiled before it (found writing K03)',
     'load "old.ring"\nprint OldF(["a", "b"])\n', ['x-b 2\n'], files={'old.ring': 'func OldF(p)\n\treturn "x-" + p[2] + " " + len(p)\n'})
case('F30', 'an `Eval` reads `print` and a map literal as a file does (on v0.88: R24 and a bad parameter); and an `else` there resolves a maybe since v0.94 (D117; it was refused by name)',
     'mA = ["k": 1]\nEval("print 5")\nprint Eval("return Len(Keys([\'a\': 1, \'b\': 2]))")\n' + caught('Eval("return mA[\'z\'] else 9")'),
     ['5\n2\n9\n'])
case('F31', 'a name an argument is given by, where a method asks another object: `This` fields, a call on a call, a statement of its own',
     'class Log\n\tiLines = 0\n\ttLast = ""\n\tdef Put2(ptLine, piTimes = 1)\n\t\tiLines += piTimes\n\t\ttLast = ptLine\n\t\treturn this\n\tend\nend\n'
     'class Holder\n\toLog = new Log\n\tdef init(poLog)\n\t\toLog = poLog\n\tend\n\tdef Say(ptLine)\n\t\toLog.Put2(Times: 2, Line: ptLine)\n\tend\nend\n'
     'oL = new Log\noH = new Holder(Log: oL)\noH.Say(Line: "a")\noL.Put2("b").Put2(Line: "c", Times: 3)\nprint String(oL.iLines) + oL.tLast + String(oH.oLog.iLines) + oH.oLog.tLast\n', ['4c2a\n'])
case('F32', 'a parameter that every call by position gives an integer, and a default gives a vector, lets each vector go (one million calls)',
     'func Q(xA, xB = [])\n\treturn 1\nend\niSum = Q(1, 2)\nfor iAt = 1 to 1000000\n\tiSum += Q(iAt)\nend\nprint iSum\n', ['1000001\n'], peak_mb=100)
case('K01', 'a range is a range: between values, between variables, between a call and a number, in an argument',
     'iA = 2\nprint Len(1:3)\nprint Len(iA:5)\nprint Len(iA : iA + 2)\nfunc Last(pvR)\n\treturn pvR[Len(pvR)]\nend\nprint Last(Len("ab"):6)\n',
     ['3\n4\n', '6\n'])
case('K02', 'a call by position of a function that has no default keeps its errors',
     'func F(piA, piB)\n\treturn piA + piB\nend\n' + caught('F(1)') + caught('F(1, 2, 3)'), ['R19', 'R20'])
case('K03', 'a .ring file keeps its pair: `F(:With = "b")` gives a list of two',
     'load "old.ring"\nprint 1\n', ['withb2\n', '1\n'],
     files={'old.ring': '? OldF(:With = "b")\nfunc OldF(p)\n\treturn p[1] + p[2] + len(p)\n'})
case('K04', 'a map literal in an argument is a map', 'func F(pmA)\n\treturn pmA["a"] else 0\nend\nprint F(["a": 7])\n', ['7\n'])
case('K05', 'a group in parentheses is no call: a range there is a range', 'iA = 1\nvR = (iA:4)\nprint Len(vR)\nif (iA < 2)\n\tprint "y"\nend\n',
     ['4\ny\n'])

fx = {
    'rung': 'v0.89',
    'rows': ['HARO-SYMBOL-RETIRE-01 (b)'],
    'about': ('S1 of doc/SYMBOLS.md (D111 (b), D4 carried out): a parameter\'s default in the header, `piStartingAt = 1`, and an argument '
              'given by its parameter\'s name without `p` and its letter, `StartingAt: 5`. Each case writes `files` into a folder of its '
              'own and makes `runs` there in order, on haro and on its checked build; it passes when the last run ends with `exit`, every '
              '`has` is in the last run\'s output and no `lacks` is, and the two builds print the same bytes (D41).'),
    'cases': cases,
}
open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(fx, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
