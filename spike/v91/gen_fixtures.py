"""Haro v0.91 (S2 of doc/SYMBOLS.md, D111 (c), HARO-SYMBOL-RETIRE-01): choice types. The fixtures, written before any code.

Added with the code, from forty programs written to break it: F29 to F33.

  python spike/v91/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
J = ''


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


DIR = 'choice Direction\n\tUp\n\tDown\n\tLeft\nend\n'
MODE = 'choice Mode\n\tUp\n\tSlow\nend\n'
MOVE = 'func Move(pkDir of Direction)\n\treturn "go " + Text(pkDir)\nend\n'
ANY = 'func Any(pxAny)\n\treturn pxAny\nend\n'       # a value whose type the compiler does not know


def caught(call):
    return f'try\n\tprint {call}\ncatch e\n\tprint e.Code()\n\tprint e.Message()\nend\n'


case('F01', 'a choice declared, its values written with its name, compared, printed, made a text',
     DIR + 'kDir = Direction.Up\nprint kDir\nprint kDir = Direction.Up\nprint kDir = Direction.Down\nprint kDir != Direction.Down\n'
     'print Text(kDir) + "!"\nprint String(Direction.Left) + "!"\nprint Any(kDir) = Any(Direction.Up)\n' + ANY,
     ['Up\ntrue\nfalse\ntrue\nUp!\nLeft!\ntrue\n'])
case('F02', 'a value the choice has not is refused when compiling, and the words list the ones it has',
     DIR + 'print "before"\nkDir = Direction.Upp\n', ['CHOICE_VALUE_UNKNOWN', '`Direction` has no value Upp', 'Up, Down, Left'], 1)
case('F03', 'nothing equals a choice by accident: a text, and a value of another choice with the same name',
     DIR + MODE + ANY + caught('Direction.Up = Any("Up")') + caught('Any("Up") != Direction.Up') + caught('Direction.Up = Any(Mode.Up)'),
     ['TYPE_MISMATCH\n', 'choice = text', 'text != choice', 'CHOICE_OF_ANOTHER\n', 'Direction', 'Mode'])
case('F04', 'a parameter `of` a choice takes its values and nothing else',
     DIR + MODE + MOVE + ANY + 'print Move(Direction.Left)\n' + caught('Move(Any("Up"))') + caught('Move(Any(Mode.Up))') + caught('Move(Any(3))'),
     ['go Left\nCHOICE_EXPECTED\n', '`pkDir` is of Direction, and is given a text', 'CHOICE_OF_ANOTHER\n', '`pkDir` is of Direction, and is given a value of Mode',
      'is given an integer'])
case('F05', 'a .ring caller gives a text: it becomes the value it names, whatever its case; one that names none is refused by name',
     'load "old.ring"\n' + DIR + MOVE + 'class R\n\tdef Go(pkDir of Direction)\n\t\treturn pkDir\n\tend\nend\n',
     ['go Up\ngo Down\ngo Left\ndown\nCHOICE_UNKNOWN', '`Direction` has no value sideways', 'Up, Down, Left'],
     files={'old.ring': 'see Move("up") + nl + Move(:DOWN) + nl + Move("Left") + nl\no = new R\nx = o.Go("down")\nif x = "Down" see lower(x) + nl ok\n'
                        'try\n\tMove("sideways")\ncatch\n\tsee substr(cCatchError, 8) + nl\ndone\n'})
case('F06', '`Named` gives the value a text names, exactly as it is spelled, and is a maybe',
     DIR + ANY + 'kA = Direction.Named("Down") else Direction.Up\nprint kA\nkB = Direction.Named(Any("down")) else Direction.Up\nprint kB\n', ['Down\nUp\n'])
case('F07', 'a `Named` not resolved is refused when compiling, as every maybe is', DIR + 'kA = Direction.Named("Down")\n', ['a maybe is resolved where it lands'], 1)
case('F08', '`Values` gives every value, in the order they are declared',
     DIR + 'print Len(Direction.Values())\nfor kOne in Direction.Values()\n\tprint kOne\n\tif kOne = Direction.Down\n\t\tprint "here"\n\tend\nend\n',
     ['3\nUp\nDown\nhere\nLeft\n'])
case('F09', 'a switch on a choice', DIR + 'func Say(pkDir of Direction)\n\tswitch pkDir\n\tcase Direction.Up\n\t\treturn "u"\n\tcase Direction.Down\n\t\treturn "d"\n\telse\n\t\treturn "other"\n\tend\nend\n'
     'print Say(Direction.Down) + Say(Direction.Left) + Say(Direction.Up)\n', ['dotheru\n'])
SW = DIR + 'kDir = Direction.Up\nswitch kDir\ncase Direction.Up\n\tprint 1\ncase Direction.Left\n\tprint 2\n'
case('F10', '`haro check` warns of a switch that names some of the values and has no else, naming those left out', SW + 'end\n',
     ['haro/choice-left-out', 'Down', '0 error, 1 warn'], runs=[['check', 'main.haro']])
case('F11', 'and says nothing when it has an else, or names them all', SW + 'else\n\tprint 3\nend\n', ['0 error, 0 warn'], runs=[['check', 'main.haro']])
case('F12', 'a value as a default, and an argument given by its name',
     DIR + 'func Go(ptWho, pkDir of Direction = Direction.Left, piBy = 1)\n\treturn ptWho + Text(pkDir) + String(piBy)\nend\nprint Go("a")\nprint Go("b", Dir: Direction.Down)\n'
     'print Go(By: 3, Dir: Direction.Up, Who: "c")\n', ['aLeft1\nbDown1\ncUp3\n'])
case('F13', 'declared after its use, and in another file', 'load "lib.haro"\nprint Move(Direction.Down)\nprint Mode.Slow\n' + MODE, ['go Down\nSlow\n'], files={'lib.haro': MOVE + DIR})
case('F14', 'a kept image, run again', DIR + MOVE + 'print Move(Direction.Down)\nprint Direction.Named("Left") else Direction.Up\nprint Len(Direction.Values())\n',
     ['go Down\nLeft\n3\n', 'path: kept image'], runs=[['main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None, 'HARO_PATH': '1'})
case('F15', 'a kept library\'s choices, used by the root on top of it, beside one of its own',
     'load "lib.haro"\nprint Move(Direction.Down)\nprint Mode.Slow\nprint Direction.Named("Left") else Direction.Up\n' + caught('Move(Any(Mode.Up))') + MODE,
     ['go Down\nSlow\nLeft\nCHOICE_OF_ANOTHER\n', 'path: kept library'], files={'lib.haro': DIR + MOVE + ANY}, runs=[['prefix', 'lib.haro'], ['main.haro']], env={'HARO_PATH': '1'})
case('F16', 'a choice is no text: a t name refuses it, `+` refuses it, and it has no order',
     DIR + ANY + 'func T(ptA)\n\treturn ptA\nend\n' + caught('T(Any(Direction.Up))') + caught('"a" + Any(Direction.Up)') + caught('Any(Direction.Up) + "a"') + caught('Any(Direction.Up) < Any(Direction.Down)'),
     ['TYPE_LETTER\n', 'is given a choice', 'NO_COERCION\n', 'text + choice', 'choice + text', 'choice < choice'])
case('F17', 'what it says it is, and a map\'s key is not a choice',
     DIR + 'print Type(Direction.Up)\nprint IsString(Direction.Up)\nmA = [:]\ntry\n\tmA[Direction.Up] = 1\ncatch e\n\tprint e.Code()\nend\n', ['CHOICE\nfalse\nKEY_TYPE\n'])
case('F18', 'a value of a choice begins with a capital', 'choice Direction\n\tup\nend\nprint 1\n', ['a choice holds names', '`up`'], 1)
case('F19', 'a value is declared once', 'choice Direction\n\tUp\n\tUp\nend\nprint 1\n', ['a choice names each value once', '`Up`'], 1)
case('F20', 'one value a line', 'choice Direction\n\tUp, Down\nend\nprint 1\n', ['a choice holds names'], 1)
case('F21', 'a choice holds something', 'choice Direction\nend\nprint 1\n', ['a choice holds names', '`Direction`'], 1)
case('F22', 'one name, one choice: declared again with other values in another file, it is refused', 'load "lib.haro"\nchoice Direction\n\tNorth\nend\nprint 1\n',
     ['`Direction`', 'declared already'], 1, files={'lib.haro': DIR})
case('F23', '`of` a choice no file declares', 'func Move(pkDir of Direction)\n\treturn 1\nend\nprint Move(3)\n', ['CHOICE_UNDECLARED', '`Direction`'], 1)
case('F24', '`haro fmt` lays it out', 'choice Direction\nUp   # the first\n\n    Down\nend\nfunc F(pkA of Direction = Direction.Up)\nreturn 1\nend\n',
     ['choice Direction\n\tUp   # the first\n\n\tDown\nend\nfunc F(pkA of Direction = Direction.Up)\n\treturn 1\nend\n'], runs=[['fmt', 'main.haro']])
case('F25', 'Haro\'s own parser gives the same tree', DIR + 'func Go(pkDir of Direction = Direction.Left)\n\treturn Direction.Up\nend\nprint Go(Dir: Direction.Down)\n',
     ['1 same, 0 differ'], runs=[['twin', 'main.haro']])
case('F26', 'an `Eval` knows the program\'s choices', DIR + 'kA = Eval("return Direction.Down")\nprint kA = Direction.Down\n', ['true\n'])
case('F27', 'a method found when the program runs, and a constructor', DIR + 'class K\n\tkWay = Direction.Up\n\tdef init(pkDir of Direction)\n\t\tkWay = pkDir\n\tend\n\tdef Is(pkDir of Direction)\n\t\treturn kWay = pkDir\n\tend\nend\n'
     + ANY + 'oA = Any(new K(Direction.Down))\nprint oA.Is(Direction.Down)\nprint oA.Is(Direction.Up)\n' + caught('oA.Is("Down")'), ['true\nfalse\nCHOICE_EXPECTED\n'])
case('F28', '`haro check` finds no error in the forms of a choice', DIR + MOVE + 'print Move(Direction.Up)\nkA = Direction.Named("Up") else Direction.Down\nprint kA\n', ['0 error'], runs=[['check', 'main.haro']])

case('F29', 'a text is not found by a value of its name, nor the value by the text', DIR +
     'vkAll = [Direction.Down, Direction.Up]\nprint Find(vkAll, Direction.Up)\nprint Find(["Up"], Direction.Up)\nprint Find(vkAll, "Up")\n', ['2\n0\n0\n'])
case('F30', 'the same refusals where the text is written in the code: `=`, a condition, a case, `+=`',
     DIR + 'kDir = Direction.Up\n' + ''.join('try\n' + t + 'catch e\n\tprint e.Code()\nend\n' for t in (
         '\tprint kDir = "Up"\n', '\tif "Up" != kDir\n\t\tprint 1\n\tend\n', '\tswitch kDir\n\tcase "Up"\n\t\tprint 1\n\tend\n',
         '\ttA = "a"\n\ttA += kDir\n', '\tif kDir\n\t\tprint 1\n\tend\n')), ['TYPE_MISMATCH\nTYPE_MISMATCH\nTYPE_MISMATCH\nNO_COERCION\nBOOLEAN_EXPECTED\n'])
case('F31', 'a choice\'s name alone is no value', DIR + 'kDir = Direction\n', ['a choice is no value', '`Direction`'], 1)
case('F32', 'in a .ring file a value is the text of its name, and it comes back as the value it is',
     'load "old.ring"\n' + DIR + 'func Back(pkDir of Direction)\n\treturn pkDir = Direction.Up\nend\nprint Old(Direction.Up)\nprint Direction.Up\n', ['Up!eqUPSTRING1Zp\ntrue\nUp\n'],
     files={'old.ring': 'func Old(x)\n\tsee x + "!"\n\tif x = "Up" see "eq" ok\n\tsee upper(x) + type(x) + isString(x)\n\ty = x\n\ty[1] = "Z"\n\tsee y + nl\n\treturn Back(x)\n'})
case('F33', '`Text` of one value is a choice\'s; a number and its places as before', DIR + 'print Text(1.256, 2)\n' + caught('Text(5)'), ['1.26\nTYPE_MISMATCH\n', 'String(x)'])
case('K01', 'a name lettered k holds any value, as before', 'kId = "x1"\nkNum = 3\nprint kId + String(kNum)\n', ['x13\n'])
case('K02', 'a class\'s attribute read by its class\'s object is no choice value', 'class Direction2\n\tiUp = 5\nend\noD = new Direction2\nprint oD.iUp\n', ['5\n'])
case('K03', 'a text and a text, an error and a text: compared as before', 'print "Up" = "Up"\ntry\n\tRaise("boom")\ncatch e\n\tprint e = "boom"\n\tprint e + "!"\nend\n', ['true\ntrue\nboom!\n'])

fx = {
    'rung': 'v0.91',
    'rows': ['HARO-SYMBOL-RETIRE-01 (c)'],
    'about': ('S2 of doc/SYMBOLS.md (D111 (c)): `choice Direction ... end` declares a closed set, `Direction.Up` is a value of it, `pkDir of Direction` '
              'a parameter that takes no other. Each case writes `files` into a folder of its own and makes `runs` there in order, on haro and on its '
              'checked build; it passes when the last run ends with `exit`, every `has` is in the last run\'s output and no `lacks` is, and the two '
              'builds print the same bytes (D41).'),
    'cases': cases,
}
open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(fx, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
