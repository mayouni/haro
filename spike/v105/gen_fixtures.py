"""Haro v0.105 (D83 (5) and (8), D88; doc/DOORS.md rung 5): what an attribute holds. The fixtures, written before any code.

`of` says what a name's letter does not: which language's sentence an `s` holds, which choice's value a `k`, and which of the three things a program's
doors judge an `h` -- a place, an endpoint, an invocation. It is written in three places, each for the three of them:

    sLamp of signal                          an attribute, where its class or its record declares it, its first value after it when it has one
    func Show(psLamp of signal)              a parameter
    func Lamp(ptColour) of signal            what a definition answers

An attribute holds what it is declared to hold wherever it is written: in a method, from outside its class, in braces, when its record is built, by
SetAttribute. That is asked of its letter too, which v0.104 asks in a method alone: `rUser.tName = 5` left a number in a text's field (HF-237).
What is refused is not written: the attribute keeps what it held.

    Error (SENTENCE_OF_ANOTHER) : `sLamp` is a sentence of signal, and is given a sentence of gate
    Error (CHOICE_OF_ANOTHER) : `kWay` is of Direction, and is given a value of Mode
    Error (HANDLE_OF_ANOTHER) : `hNote` holds a place, and is given an endpoint

A a sentence, K a choice, H a handle, L the letter of an attribute written from outside, F the forms and what is refused when compiling, E an
Eval, a kept image and a kept library, C what `haro check` says.

  python spike/v105/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []


def language(name, seat, words, verb, clause):
    return f'''DEFINE LANGUAGE {name} AS (
  VERSION "1.0", GRAMMAR "1.0", COURT "cases.json", EXTENSION ".{name}"
) RATIONALE "What a {name} may say"

DEFINE MENU words AS (
  WORDS [{words}], MESSAGE "a {name} says {words}", CODE "UNKNOWN_WORD"
) RATIONALE "The words"

DEFINE DECLARATION {name}_kind AS (
  VERB "{verb}", SEATS [{seat}: words]
) RATIONALE "A {name}"
'''


SIGNAL = language('signal', 'shows', 'red, amber, green', 'LAMP', 'SHOWS')
GATE = language('gate', 'state', 'open, shut', 'GATE', 'STATE')
LANGS = {'signal.haro': SIGNAL, 'gate.haro': GATE, 'cases.json': '{"cases": []}\n'}
LOAD = 'load "signal.haro"\nload "gate.haro"\n'
GREEN = "signal'DEFINE LAMP north AS (SHOWS green) RATIONALE \"x\"'"
RED = "signal'DEFINE LAMP south AS (SHOWS red) RATIONALE \"x\"'"
SHUT = "gate'DEFINE GATE east AS (STATE shut) RATIONALE \"x\"'"
GREEN_TEXT, RED_TEXT = (x[len('signal') + 1:-1] for x in (GREEN, RED))
ANY = 'func Any(pxAny)\n\treturn pxAny\nend\n'
WAYS = 'choice Direction\n\tUp\n\tDown\nend\nchoice Mode\n\tUp\n\tSlow\nend\n'
DOORS = '''load "doors.haro"
sDoors = doors'
DEFINE ROOT notes AS (AT "notes", ALLOWS [read, write]) RATIONALE "x"
DEFINE PEER github AS (HOST "api.github.com", SCHEMES [https]) RATIONALE "x"
DEFINE COMMAND check AS (ITSELF yes, TAKES [word]) RATIONALE "x"'
hPlace = sDoors.Place("notes", "one.txt")
hPoint = sDoors.Endpoint("github", "https://api.github.com/x")
hCall = sDoors.Invocation("check", ["version"])
'''
NOTE = {'notes/one.txt': 'the first note\n'}


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', **more):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': more.pop('runs', None) or [[name] + more.pop('args', [])],
         'has': has if isinstance(has, list) else [has], 'exit': exit_code}
    c.update({k: v for k, v in more.items() if v is not None})
    cases.append(c)


def caught(call, before='', after=''):
    """what the refused line says"""
    return before + f'try\n\t{call}\ncatch e\n\tprint e.Message()\nend\n' + after


def another(name, was, got, of='is'):
    return f'Error (SENTENCE_OF_ANOTHER) : `{name}` {"is" if of == "is" else "answers"} a sentence of {was}, and {"is given" if of == "is" else "answers"} a sentence of {got}\n'


# ---- A: an attribute of a sentence -------------------------------------------------------------------------------------------------------
POST = 'class Post\n\tsLamp of signal\n\tdef init(psAny)\n\t\tsLamp = psAny\n\tend\n\tdef Turn(psAny)\n\t\tthis.sLamp = psAny\n\tend\nend\n'
MADE = f'oPost = new Post({GREEN})\n'
KEPT = 'print oPost.sLamp\n'
case('A01', 'an attribute of a sentence takes one of its language', LOAD + MADE + KEPT + f'oPost.Turn({RED})\n' + KEPT + POST, [GREEN_TEXT + '\n' + RED_TEXT + '\n'], files=LANGS)
case('A02', 'a sentence of another language is refused in a method, by the attribute\'s bare name and by `this`, and the attribute keeps what it held',
     LOAD + caught(f'oOther = new Post({SHUT})') + MADE + caught(f'oPost.Turn({SHUT})') + KEPT + POST, [another('sLamp', 'signal', 'gate') * 2 + GREEN_TEXT + '\n'], files=LANGS)
case('A03', 'it is refused from outside the class, and the attribute keeps what it held', LOAD + MADE + caught(f'oPost.sLamp = {SHUT}') + KEPT + POST,
     [another('sLamp', 'signal', 'gate') + GREEN_TEXT + '\n'], files=LANGS)
case('A04', 'it is refused in braces', LOAD + MADE + caught(f'oPost {{ sLamp = {SHUT} }}') + KEPT + POST, [another('sLamp', 'signal', 'gate') + GREEN_TEXT + '\n'], files=LANGS)
REC = 'record Sight\n\tsLamp of signal\n\tiAge\nend\n'
case('A05', 'a record\'s field: when it is built, by place and by name, and when it is written', LOAD + f'rA = Sight({GREEN}, 3)\nprint rA.sLamp\n' + caught(f'rB = Sight({SHUT}, 3)')
     + caught(f'rB = Sight(Age: 3, Lamp: {SHUT})') + caught(f'rA.sLamp = {SHUT}') + 'print rA.sLamp\n' + REC,
     [GREEN_TEXT + '\n' + another('sLamp', 'signal', 'gate') * 3 + GREEN_TEXT + '\n'], files=LANGS)
case('A06', 'its first value stands after it', LOAD + f'oPost = new Post\nprint oPost.sLamp\n' + caught(f'oPost.sLamp = {SHUT}') + f'class Post\n\tsLamp of signal = {GREEN}\nend\n',
     [GREEN_TEXT + '\n' + another('sLamp', 'signal', 'gate')], files=LANGS)
case('A07', 'a first value of another language is refused when an object is made', LOAD + caught('oPost = new Post') + f'class Post\n\tsLamp of signal = {SHUT}\nend\n',
     [another('sLamp', 'signal', 'gate')], files=LANGS)
case('A08', 'SetAttribute is asked the same', LOAD + MADE + caught(f'SetAttribute(oPost, "sLamp", {SHUT})') + KEPT + f'SetAttribute(oPost, "sLamp", {RED})\n' + KEPT + POST,
     [another('sLamp', 'signal', 'gate') + GREEN_TEXT + '\n' + RED_TEXT + '\n'], files=LANGS)
case('A09', 'an attribute that may hold none', LOAD + f'oPost = new Post\nprint oPost.Said()\noPost.Turn({GREEN})\nprint oPost.Said()\n' + caught(f'oPost.Turn({SHUT})')
     + 'class Post\n\tsLamp of signal = none maybe\n\tdef Turn(psAny)\n\t\tsLamp = psAny\n\tend\n\tdef Said\n\t\tsOne = sLamp else ' + RED + '\n\t\treturn sOne.Text()\n\tend\nend\n',
     [RED_TEXT + '\n' + GREEN_TEXT + '\n' + another('sLamp', 'signal', 'gate')], files=LANGS)
case('A10', 'a class that comes from another holds what that one declares', LOAD + f'oPost = new Tall({GREEN})\n' + caught(f'oPost.sLamp = {SHUT}') + caught(f'oPost.Turn({SHUT})')
     + caught(f'oPost.Lower({SHUT})') + KEPT + POST + 'class Tall from Post\n\tdef Lower(psAny)\n\t\tsLamp = psAny\n\tend\nend\n', [another('sLamp', 'signal', 'gate') * 3 + GREEN_TEXT + '\n'], files=LANGS)
case('A11', 'an object whose class is known only when the program runs', LOAD + MADE + 'vAll = [oPost]\n' + caught(f'vAll[1].sLamp = {SHUT}') + caught(f'Any(oPost).sLamp = {SHUT}') + KEPT + ANY + POST,
     [another('sLamp', 'signal', 'gate') * 2 + GREEN_TEXT + '\n'], files=LANGS)
case('A12', 'two classes give one name to sentences of two languages', LOAD + f'oPost = new Post({GREEN})\noDoor = new Door\noDoor.sLamp = {SHUT}\nprint oDoor.sLamp.Language()\n'
     + caught(f'oDoor.sLamp = {GREEN}') + caught(f'oPost.sLamp = {SHUT}') + POST + 'class Door\n\tsLamp of gate\nend\n',
     ['gate\n' + another('sLamp', 'gate', 'signal') + another('sLamp', 'signal', 'gate')], files=LANGS)
case('A13', 'a text is none of its language: the letter says so', LOAD + MADE + caught(f'oPost.sLamp = Any("green")') + caught('oPost.Turn(Any("green"))') + KEPT + ANY + POST,
     ['Error (TYPE_LETTER) : `sLamp` is lettered s', GREEN_TEXT + '\n'], files=LANGS)
case('A14', 'an answer that may be none', LOAD + f'print Lamp("") else {RED}\nprint Lamp("green") else {RED}\n' + caught('print Lamp("gate") else ' + RED)
     + f'func Lamp(ptWant) of signal maybe\n\tif ptWant = "" return none end\n\tif ptWant = "gate" return {SHUT} end\n\treturn {GREEN}\nend\n',
     [RED_TEXT + '\n' + GREEN_TEXT + '\n' + another('Lamp', 'signal', 'gate', 'answers')], files=LANGS)

# ---- K: a choice --------------------------------------------------------------------------------------------------------------------------
CAR = 'class Car\n\tkWay of Direction = Direction.Up\n\tdef Turn(pxAny)\n\t\tkWay = pxAny\n\tend\nend\n'
KEXP = 'Error (CHOICE_EXPECTED) : `kWay` is of Direction, and is given '
KOTH = 'Error (CHOICE_OF_ANOTHER) : `kWay` is of Direction, and is given a value of Mode'
case('K01', 'an attribute of a choice takes its values, and nothing else', 'oCar = new Car\nprint oCar.kWay\noCar.Turn(Direction.Down)\nprint oCar.kWay\n' + caught('oCar.Turn(Mode.Up)')
     + caught('oCar.Turn("Up")') + caught('oCar.Turn(3)') + 'print oCar.kWay\n' + WAYS + CAR, ['Up\nDown\n' + KOTH, KEXP + 'a text', KEXP + 'an integer', '\nDown\n'])
case('K02', 'from outside, and by SetAttribute', 'oCar = new Car\noCar.kWay = Direction.Down\n' + caught('oCar.kWay = Mode.Up') + caught('oCar.kWay = Any("Up")')
     + caught('SetAttribute(oCar, "kWay", Mode.Up)') + 'print oCar.kWay\n' + WAYS + ANY + CAR, [KOTH, KEXP + 'a text', '\nDown\n'])
case('K03', 'a record\'s field', 'rA = Step(Direction.Up, 2)\nprint rA.kWay\n' + caught('rB = Step(Mode.Up, 2)') + caught('rA.kWay = Mode.Up') + 'print rA.kWay\n' + WAYS
     + 'record Step\n\tkWay of Direction\n\tiSize\nend\n', ['Up\n' + KOTH, '\nUp\n'])
TURN = 'func Turn(pxAny) of Direction\n\treturn pxAny\nend\n'
case('K04', 'a definition answers a value of its choice', 'print Turn(Direction.Down)\n' + caught('print Turn(Mode.Up)') + caught('print Turn("Up")') + caught('print Turn(3)') + WAYS + TURN,
     ['Down\nError (CHOICE_OF_ANOTHER) : `Turn` answers a value of Direction, and answers a value of Mode\nError (CHOICE_EXPECTED) : `Turn` answers a value of Direction, and answers a text\n'
      'Error (CHOICE_EXPECTED) : `Turn` answers a value of Direction, and answers an integer\n'])
case('K05', 'a method, a definition with no parameters, and one that may answer none', 'oCar = new Car\nprint oCar.Way()\nprint First()\nprint Maybe(1) else Direction.Down\nprint Maybe(2) else Direction.Down\n'
     + caught('print Maybe(3) else Direction.Down') + WAYS + 'class Car\n\tdef Way of Direction\n\t\treturn Direction.Down\n\tend\nend\nfunc First of Direction\n\treturn Direction.Up\nend\n'
     'func Maybe(piAt) of Direction maybe\n\tif piAt = 1 return none end\n\tif piAt = 2 return Direction.Up end\n\treturn Mode.Slow\nend\n',
     ['Down\nUp\nDown\nUp\nError (CHOICE_OF_ANOTHER) : `Maybe` answers a value of Direction, and answers a value of Mode\n'])
case('K06', 'an attribute of a choice that no file declares', 'oCar = new Car\nprint 1\nclass Car\n\tkWay of Direction\nend\n', ['CHOICE_UNDECLARED', '`Direction`'], 1, lacks=['\n1\n'])
case('K07', 'an answer of a choice that no file declares', 'print Turn(3)\n' + TURN, ['CHOICE_UNDECLARED', '`Direction`'], 1)
case('K08', 'a `.ring` file reads the answer as the text of its name', '', ['Down|4'], files={'main.ring': 'load "lib.haro"\nsee Turn(Way()) + "|" + len(Turn(Way())) + nl\n',
     'lib.haro': WAYS + TURN + 'func Way\n\treturn Direction.Down\nend\n'}, runs=[['main.ring']])
case('K09', 'a choice that another file declares, read after the class', 'load "car.haro"\nload "ways.haro"\noCar = new Car\n' + caught('oCar.kWay = Mode.Up') + 'print oCar.kWay\n', [KOTH, '\nUp\n'],
     files={'car.haro': CAR, 'ways.haro': WAYS})
case('K10', 'an answer given on through another definition, and one from a loop in a try', 'print Twice(Direction.Up)\n' + caught('print Found(0)') + 'print Found(1)\n' + WAYS + TURN
     + 'func Twice(pkWay) of Direction\n\treturn Turn(pkWay)\nend\nfunc Found(piAt) of Direction\n\tfor iOne = 1 to 3\n\t\ttry\n\t\t\tif piAt = 1 return Direction.Down end\n\t\t\treturn Mode.Slow\n\t\tfinally\n\t\t\tprint "left"\n\t\tend\n\tend\n\treturn Direction.Up\nend\n',
     ['Up\n', 'Error (CHOICE_OF_ANOTHER) : `Found` answers a value of Direction, and answers a value of Mode\n', 'left\nDown\n'])

# ---- H: what the program's doors judged -----------------------------------------------------------------------------------------------------
HOTH = 'Error (HANDLE_OF_ANOTHER) : `{}` holds {}, and is given {}\n'
ONE = 'func Of{0}(ph{0} of {1})\n\tprint "{1}"\nend\n'
THREE = ONE.format('Place', 'place') + ONE.format('Point', 'endpoint') + ONE.format('Call', 'invocation')
case('H01', 'a parameter of a place, of an endpoint, of an invocation takes its own', DOORS + 'OfPlace(hPlace)\nOfPoint(hPoint)\nOfCall(hCall)\n' + THREE, ['place\nendpoint\ninvocation\n'], files=NOTE)
case('H02', 'and refuses the two others', DOORS + caught('OfPlace(hPoint)') + caught('OfPlace(hCall)') + caught('OfPoint(hPlace)') + caught('OfPoint(hCall)') + caught('OfCall(hPlace)') + caught('OfCall(hPoint)') + THREE,
     [HOTH.format('phPlace', 'a place', 'an endpoint') + HOTH.format('phPlace', 'a place', 'an invocation') + HOTH.format('phPoint', 'an endpoint', 'a place')
      + HOTH.format('phPoint', 'an endpoint', 'an invocation') + HOTH.format('phCall', 'an invocation', 'a place') + HOTH.format('phCall', 'an invocation', 'an endpoint')], files=NOTE)
case('H03', 'a handle that no door of the program judged is none of them', DOORS + 'hFile = FOpen("main.haro", "r")\n' + caught('OfPlace(hFile)') + 'FClose(hFile)\n' + caught('OfPlace(Any("x"))') + ANY + THREE,
     [HOTH.format('phPlace', 'a place', 'a handle'), 'Error (TYPE_LETTER) : `phPlace` is lettered h'], files=NOTE)
case('H04', 'what a definition answers', DOORS + 'print Open(hPlace)\n' + caught('print Open(hPoint)') + caught('print Open("x")') + 'func Open(pxAny) of place\n\treturn pxAny\nend\n',
     ['notes/one.txt\nError (HANDLE_OF_ANOTHER) : `Open` answers a place, and answers an endpoint\nError (HANDLE_EXPECTED) : `Open` answers a place, and answers a text\n'], files=NOTE)
BOOK = 'class Book\n\thNote of place\n\thFrom of endpoint = none maybe\n\tdef init(phAny)\n\t\thNote = phAny\n\tend\n\tdef Site(phAny)\n\t\thFrom = phAny\n\tend\nend\n'
case('H05', 'an attribute', DOORS + 'oBook = new Book(hPlace)\n' + caught('oBook.hNote = hPoint') + caught('oOther = new Book(hCall)') + 'oBook.Site(hPoint)\n' + caught('oBook.Site(hPlace)') + 'print Read(oBook.hNote)\n' + BOOK,
     [HOTH.format('hNote', 'a place', 'an endpoint') + HOTH.format('hNote', 'a place', 'an invocation') + HOTH.format('hFrom', 'an endpoint', 'a place') + 'the first note\n'], files=NOTE)
case('H06', 'a record\'s field', DOORS + 'rA = Page(hPlace, 1)\n' + caught('rB = Page(hPoint, 1)') + 'print rA.hNote\nrecord Page\n\thNote of place\n\tiAt\nend\n',
     [HOTH.format('hNote', 'a place', 'an endpoint') + 'notes/one.txt\n'], files=NOTE)
case('H07', 'a library that loads no doors itself says `of place`', DOORS.replace('load "doors.haro"\n', 'load "doors.haro"\nload "lib.haro"\n') + 'print Whole(hPlace)\n' + caught('print Whole(hPoint)'),
     ['the first note\n', HOTH.format('phNote', 'a place', 'an endpoint')], files={**NOTE, 'lib.haro': 'func Whole(phNote of place)\n\treturn Read(phNote)\nend\n'})
case('H08', 'a program with no doors at all may say it, and nothing it holds is a place', caught('OfPlace(Any("x"))') + 'OfPlace("")\n' + ANY + ONE.format('Place', 'place'),
     ['Error (TYPE_LETTER) : `phPlace` is lettered h', '\nplace\n'])

# ---- L: an attribute's letter, asked wherever it is written ---------------------------------------------------------------------------------
BOX = 'class Box\n\ttTitle = "a box"\n\tiSize = 1\n\tviAt = [1, 2]\n\toNext = none maybe\n\txAny = 0\n\tdef Name(pxAny)\n\t\ttTitle = pxAny\n\tend\n\tdef Size(pxAny)\n\t\tthis.iSize = pxAny\n\tend\nend\n'
LET = 'Error (TYPE_LETTER) : `{}` is lettered {}'
USER = 'record User\n\ttName\n\tiAge\nend\n'
case('L01', 'a literal of another type is refused when compiling', 'rUser = User("ada", 36)\nprint rUser.tName\nrUser.tName = 5\nprint "on"\n' + USER,
     ['ada\n', 't is the letter of a text, and this literal is an integer', '`tName`'], 1, lacks=['\non\n'])
case('L02', 'any other value is asked where it is given, and the field keeps what it held', 'rUser = User("ada", 36)\n' + caught('rUser.tName = Any(5)') + caught('rUser.iAge = Any("old")') + 'print rUser.tName + String(rUser.iAge)\n' + ANY + USER,
     [LET.format('tName', 't'), 'and is given an integer', LET.format('iAge', 'i'), '\nada36\n'])
case('L03', 'an object whose class is known only when the program runs', 'oBox = new Box\nvAll = [oBox]\n' + caught('vAll[1].tTitle = Any(5)') + caught('Any(oBox).tTitle = Any(5)') + 'print oBox.tTitle\n' + ANY + BOX,
     [LET.format('tTitle', 't'), '\na box\n'])
case('L04', 'in braces', 'oBox = new Box\n' + caught('oBox { tTitle = Any(5) }') + 'print oBox.tTitle\n' + ANY + BOX, [LET.format('tTitle', 't'), '\na box\n'])
case('L05', 'by SetAttribute', 'oBox = new Box\n' + caught('SetAttribute(oBox, "tTitle", 5)') + 'print oBox.tTitle\nSetAttribute(oBox, "tTitle", "new")\nprint oBox.tTitle\n' + BOX,
     [LET.format('tTitle', 't'), '\na box\nnew\n'])
case('L06', 'in a method, where it was asked before, the attribute keeps what it held now', 'oBox = new Box\n' + caught('oBox.Name(5)') + caught('oBox.Size("x")') + 'print oBox.tTitle + String(oBox.iSize)\n' + BOX,
     [LET.format('tTitle', 't'), LET.format('iSize', 'i'), '\na box1\n'])
case('L07', 'a value put together with the old one', 'oBox = new Box\noBox.iSize += 2\nprint oBox.iSize\n' + caught('oBox.iSize += 0.5') + 'print oBox.iSize\noBox.tTitle += "!"\nprint oBox.tTitle\n' + BOX,
     ['3\n' + LET.format('iSize', 'i'), '\n3\na box!\n'])
case('L08', 'a vector\'s items', 'oBox = new Box\n' + caught('oBox.viAt = [3, Any("x")]') + 'print oBox.viAt[1]\noBox.viAt = [7]\nprint oBox.viAt[1]\n' + ANY + BOX, ['`viAt` is lettered vi', '\n1\n7\n'])
case('L09', 'what every letter lets pass: the empty text, any value in an x', 'oBox = new Box\noBox.tTitle = ""\noBox.xAny = "text"\noBox.xAny = [1]\noBox.iSize = Any("")\nprint "on"\n' + ANY + BOX, ['on\n'])
case('L10', 'a `.ring` file writes as it did', '', ['NUMBER'], files={'main.ring': 'load "lib.haro"\no1 = new Box\no1.tTitle = 5\nsee type(o1.tTitle) + nl\n', 'lib.haro': BOX}, runs=[['main.ring']])
case('L11', 'a name with no letter is asked nothing, and an engine\'s class neither', 'load "old.ring"\noOld = new Old\noOld.content = 5\nprint oOld.content\n', ['5\n'],
     files={'old.ring': 'class Old\n\tcontent = "x"\n'})
case('L13', 'the letters of a `.ring` class are its own, and no type\'s: a .haro file writes its attributes as it did, and a class that comes from it too',
     'load "old.ring"\noOld = new Old\noOld.sName = "ada"\noOld.nCount = "many"\noOld.bFlag = 0\nprint oOld.sName + oOld.nCount\nSetAttribute(oOld, "sName", "eve")\nprint oOld.sName\nRename(oOld)\nprint oOld.sName\n'
     'func Rename(pxTo)\n\tpxTo.sName = "zed"\nend\n', ['adamany\neve\nzed\n'], files={'old.ring': 'class Old\n\tsName = "x"\n\tnCount = 1\n\tbFlag = 1\n'})
case('L12', 'the names of a loop and of a caught error, which are no attributes, are as they were', 'for iOne = 1 to 2\n\tprint iOne\nend\noBox = new Box\nfor iOne in oBox.viAt\n\tprint iOne\nend\n' + BOX, ['1\n2\n1\n2\n'])

# ---- F: the forms ---------------------------------------------------------------------------------------------------------------------------
HELD = ' is held by a name lettered '
case('F01', 'a sentence is held by an s: a parameter and an attribute of another letter', LOAD + 'print "ran"\nfunc Show(ptLamp of signal)\n\tprint 1\nend\n', ['a sentence of signal' + HELD + 's', '`ptLamp`'], 1, files=LANGS, lacks=['\nran'])
case('F02', 'the same of an attribute', LOAD + 'print "ran"\nclass Post\n\ttLamp of signal\nend\n', ['a sentence of signal' + HELD + 's', '`tLamp`'], 1, files=LANGS, lacks=['\nran'])
case('F03', 'a value of a choice is held by a k', 'print "ran"\n' + WAYS + 'record Step\n\ttWay of Direction\nend\n', ['a value of Direction' + HELD + 'k', '`tWay`'], 1, lacks=['\nran'])
case('F04', 'a place is held by an h', 'print "ran"\nfunc Show(pxNote of place)\n\tprint 1\nend\n', ['a place' + HELD + 'h', '`pxNote`'], 1, lacks=['\nran'])
NONE = '`of` names a language this file loads, a choice, or a place, an endpoint or an invocation'
case('F05', 'a name that is none of them: a parameter\'s', 'print "ran"\nfunc Show(psLamp of lamp)\n\tprint 1\nend\n', [NONE, '`lamp`'], 1, lacks=['\nran'])
case('F06', 'an attribute\'s, in a file that loads a language', LOAD + 'print "ran"\nclass Post\n\tsLamp of lamp\nend\n', [NONE, '`lamp`'], 1, files=LANGS, lacks=['\nran'])
case('F07', 'an answer\'s', 'print "ran"\nfunc Show(ptA) of lamp\n\treturn 1\nend\n', [NONE, '`lamp`'], 1, lacks=['\nran'])
AWAY = '`of` stands after a parameter, after the header of a definition that answers, or after an attribute where its class declares it'
case('F08', '`of` after a name in a body is refused by name', LOAD + 'print "ran"\nfunc Show\n\tsLamp of signal\nend\n', [AWAY, '`of`'], 1, files=LANGS, lacks=['\nran'])
case('F09', 'after a name at the top', 'print "ran"\nhNote of place\n', [AWAY, '`of`'], 1, lacks=['\nran'])
case('F10', 'a class that comes from another may say the same again, and not another', LOAD + 'print "ran"\n' + POST + 'class Tall from Post\n\tsLamp of gate\nend\n',
     ['`sLamp` is of signal in Post, and a class that comes from it holds the same', '`sLamp`'], 1, files=LANGS, lacks=['\nran'])
case('F11', 'the same again is right', LOAD + f'oPost = new Tall({GREEN})\nprint oPost.sLamp\n' + POST + f'class Tall from Post\n\tsLamp of signal = {RED}\nend\n', [GREEN_TEXT + '\n'], files=LANGS)
case('F12', 'no word is reserved: a method named Of, a name after `of` in a text or a comment, a class Place and a method place',
     'oMap = new Map1\nprint oMap.Of(2)\nprint oMap.Place(3)   # a note of place\nprint "a lamp of signal"\nclass Map1\n\tiAt = 1\n\tdef Of(piA)\n\t\treturn piA * 2\n\tend\n\tdef Place(piA)\n\t\treturn piA * 3\n\tend\nend\n',
     ['4\n9\na lamp of signal\n'])
case('F13', 'a private attribute, and attributes around it', 'oCar = new Car\n' + caught('oCar.Turn(Mode.Up)') + 'print oCar.iAge\n' + WAYS
     + 'class Car\n\tiAge = 3\n\tkWay of Direction   # the way it goes\n\ttName = "x"\n\tdef Turn(pxAny)\n\t\tkWay = pxAny\n\tend\nend\n', [KOTH, '\n3\n'])
case('F14', 'an attribute with no first value reads as one without `of` does', 'oCar = new Car\nprint oCar.kWay\nprint oCar.kOld\n' + WAYS + 'class Car\n\tkWay of Direction\n\tkOld\nend\n', ['NULL\nNULL\n'])

# ---- E: an Eval, what is kept -----------------------------------------------------------------------------------------------------------------
case('E01', 'an `Eval` written in a .haro file is asked the same', 'oBox = new Box\noCar = new Car\n' + caught('Eval("oBox.tTitle = Any(5)")') + caught('Eval("oCar.kWay = Mode.Up")') + 'print oBox.tTitle + Text(oCar.kWay)\n' + ANY + BOX + WAYS + CAR,
     [LET.format('tTitle', 't'), KOTH, '\na boxUp\n'])
case('E02', 'a kept image, run again', 'oCar = new Car\n' + caught('oCar.kWay = Mode.Up') + caught('print Turn(Mode.Up)') + WAYS + CAR + TURN, [KOTH, '`Turn` answers a value of Direction', 'path: kept image'],
     runs=[['main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None, 'HARO_PATH': '1'}, on='native')
LIB = WAYS + CAR + TURN + BOX + 'func Hand(pxTo, pxWhat)\n\tpxTo.kWay = pxWhat\nend\nfunc Name(pxTo, pxWhat)\n\tpxTo.tName = pxWhat\nend\n'
case('E03', 'a kept library: its class written by the root, a root\'s class written by the library, and a root\'s class that comes from the library\'s',
     'load "lib.haro"\noCar = new Car\n' + caught('oCar.kWay = Mode.Up') + 'oMine = new Mine\n' + caught('Hand(oMine, Mode.Up)') + 'oFast = new Fast\n' + caught('oFast.kWay = Mode.Up') + caught('print Turn(Mode.Up)')
     + 'rUser = User("ada", 1)\n' + caught('Name(rUser, 5)') + 'print oCar.kWay\nprint oMine.kWay\nprint oFast.kWay\nprint rUser.tName\nclass Mine\n\tkWay of Direction = Direction.Down\nend\nclass Fast from Car\n\tiSpeed = 2\nend\n' + USER,
     ['path: kept library', (KOTH + '\n') * 3, LET.format('tName', 't'), '\nUp\nDown\nUp\nada\n'], files={'lib.haro': LIB}, runs=[['prefix', 'lib.haro'], ['main.haro']], env={'HARO_PATH': '1'}, on='native')
case('E04', 'and the same with no library kept', cases[-1]['files']['main.haro'], [(KOTH + '\n') * 3, LET.format('tName', 't'), '\nUp\nDown\nUp\nada\n'], files={'lib.haro': LIB}, env={'HARO_NOCACHE': '1'})
case('E05', 'a library that names a choice the program declares', 'load "lib.haro"\noCar = new Car\n' + caught('oCar.kWay = Mode.Up') + caught('print Turn(Mode.Up)') + 'oCar.kWay = Direction.Up\nprint Turn(oCar.kWay)\n' + WAYS,
     [KOTH, '`Turn` answers a value of Direction', '\nUp\n'], files={'lib.haro': CAR.replace(' = Direction.Up', '') + TURN + 'class Cart from Car\n\tiLoad = 1\nend\n'}, runs=[['prefix', 'lib.haro'], ['main.haro']], env={'HARO_PATH': '1'})
case('E06', 'a resident: a class that a later file defines again holds what it says now, and so does one below it', 'oCar = new Car\noFast = new Fast\n' + caught('oCar.kWay = Mode.Up') + WAYS + CAR + 'class Fast from Car\n\tiSpeed = 2\nend\n',
     [KOTH + '\n', ('Error (CHOICE_OF_ANOTHER) : `kWay` is of Mode, and is given a value of Direction\n') * 2 + 'SlowSlow\n'],
     files={'again.haro': CAR.replace('Direction', 'Mode'), 'then.haro': caught('oCar.kWay = Direction.Down') + caught('oFast.kWay = Direction.Down') + 'oCar.kWay = Mode.Slow\noFast.kWay = Mode.Slow\nprint Text(oCar.kWay) + Text(oFast.kWay)\n'},
     runs=[['resident', 'main.haro', '--replace', 'again.haro', 'then.haro']], on='native')

# ---- C: what `haro check` says ------------------------------------------------------------------------------------------------------------------
GOOD = WAYS + CAR + TURN + USER + ANY + 'oCar = new Car\noCar.kWay = Turn(Direction.Down)\nrUser = User("ada", 3)\nrUser.tName = Any("eve")\nrUser.iAge += 1\nprint rUser.tName\n'
case('C01', 'a right program has no error', GOOD, ['0 error'], runs=[['check', 'main.haro']])
case('C02', 'a literal of another type given from outside is named at its line', 'rUser = User("ada", 3)\nrUser.tName = 5\nprint rUser.tName\n' + USER, ['2:', 'haro/refused-form', 't is the letter of a text', '1 error'], 1, runs=[['check', 'main.haro']])
case('C06', 'the class of a record at the top of a program is known when it is compiled: a field it lacks is named at its line', 'rUser = User("ada", 3)\nprint rUser.tNme\n' + USER, ['2:', 'haro/refused-form', '`User` has no field `tNme` -- did you mean tName', '1 error'], 1, runs=[['check', 'main.haro']])
ONLIB = {'runs': [['prefix', 'lib.haro'], ['check', 'main.haro']], 'env': {'HARO_PATH': '1'}, 'on': 'native'}
case('C07', 'a library kept compiled that loads an engine: a function the engine brings is not called undefined, as it is not when the library is read whole', 'load "lib.haro"\nOpen("no.dll")\nprint EngineSays(1)\n',
     ['path: kept library', '0 error', 'undefined-function, unknown-class/-package: NOT checked -- the unit calls loadlib() or eval()'], files={'lib.haro': 'func Open(ptFile)\n\treturn LoadLib(ptFile)\nend\n'}, **ONLIB)
case('C08', 'one whose Eval may give a name a value: a read of a name is not looked at', 'load "lib.haro"\nRun("iGiven = 1")\nprint $iGiven\n',
     ['path: kept library', '0 error', 'uninitialized-variable: NOT checked -- the unit calls loadlib() or eval()'], files={'lib.haro': 'func Run(ptCode)\n\tEval(ptCode)\nend\n'}, **ONLIB)
case('C09', 'and one that does neither: a function that nothing defines is named', 'load "lib.haro"\nprint Absent(Twice(1))\n',
     ['path: kept library', 'haro/undefined-function', 'Absent() is not defined anywhere this file can reach', '1 error'], 1, files={'lib.haro': 'func Twice(piX)\n\treturn piX * 2\nend\n'}, **ONLIB)
case('C03', 'an `of` that names nothing is named at its line', 'print "ran"\nclass Car\n\tkWay of Direction\nend\n', ['haro/refused-form', 'CHOICE_UNDECLARED', '1 error'], 1, runs=[['check', 'main.haro']])
case('C04', '`haro fmt` reads an attribute\'s `of`', 'class Car\n  kWay of Direction = Direction.Up\n    hNote of place\n  def Way of Direction\n  return kWay\n  end\nend\n' + WAYS,
     ['class Car\n\tkWay of Direction = Direction.Up\n\thNote of place\n\tdef Way of Direction\n\t\treturn kWay\n\tend\nend\n'], runs=[['fmt', 'main.haro']])
case('C05', '`haro fmt` reads a file alone: what it says `of` a language is laid out, whether the language is there or not',
     'class Post\n  sLamp of signal\n sNext of signal = none maybe\n  def Show(psLamp of signal) of signal maybe\n return sLamp\n end\nend\n',
     ['class Post\n\tsLamp of signal\n\tsNext of signal = none maybe\n\tdef Show(psLamp of signal) of signal maybe\n\t\treturn sLamp\n\tend\nend\n'], runs=[['fmt', 'main.haro']])

for c in cases:
    text = str(c['files'])
    # a declaration's load asks for a second program, the forge; and the browser build holds no reader of .ring files (D116)
    if 'load "doors' in text or 'signal.haro' in c['files'] or any(f.endswith('.ring') for f in c['files']):
        c['on'] = 'native'
    c['files'] = {f: t for f, t in c['files'].items() if t}
ids = [c['id'] for c in cases]
assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]
json.dump({'version': '0.105', 'task': 'HARO-OFHOLDS-01', 'law': 'D83 (5), (8); D88; D55 T2 and T7; doc/DOORS.md rung 5', 'cases': cases},
          open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(len(cases), 'cases')
