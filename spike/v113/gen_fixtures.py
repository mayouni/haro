"""Haro v0.113 (D56, D81 (a), D88 (b), D124 (d), D158 (a); doc/PROOF.md section 6): the proof profile, a strict mode that a file declares on its
first line. The fixtures, written before any code.

    profile proof needs [filesystem]

A profile adds no form: it refuses what an ordinary file may write. In a file that says it:

  1  a function that says no `uses` uses nothing outside the program: `uses []`, as if it were written;
  2  nothing the file does is left for the run to find out: no text run as code, no function that a value names, no library loaded, no method given
     to an object, no function of a .ring file, in what it calls too. Where a method is one of several, every one of them is held to what is said;
  3  `needs [...]` bounds the file: what its statements open, and what its functions say they use. Without it the file needs nothing. Or the file is
     of a language, `profile proof of station`, and its doors are those that the language's own declaration NEEDS;
  4  a door takes what the program's declaration of doors has judged: a place, an invocation. A text is refused, the program's own too, and so is a
     root that is ANYWHERE;
  5  a run with a stand-in is refused, and so is a place in a running program that takes files.

What the program's first file says holds for everything the program's statements reach.

    DOOR_NOT_DECLARED -- `Save` says no `uses`, which is none in the proof profile, and Write needs filesystem; written `Write`, line 5 of main.haro
    DOOR_NOT_NEEDED -- main.haro needs [clock], and Write needs filesystem; written `Write`, line 2 of main.haro
    DOOR_NOT_NEEDED -- `Save` uses clock, and main.haro needs [filesystem]; written `Save`, line 4 of main.haro
    NOT_CLOSED -- `Go` is in the proof profile, and Eval runs a text that only the run knows; written `Eval`, line 5 of main.haro
    UNJUDGED_DOOR -- in the proof profile `Read` takes a place, which sDoors.Place(root, text) judges; written `"note.txt"`, line 2 of main.haro

Nothing printed says that a program is proved (D108 (a)).

F the line itself, A a function that says nothing, M a method that is one of several, N what the file needs, C what only the run knows, D what a
door takes, S stand-ins and running programs, K kept images and libraries, G what `haro check` and its facts say.

  python spike/v113/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
NOT = 'Haro refused this statement (DOOR_NOT_DECLARED -- '
NEED = 'Haro refused this statement (DOOR_NOT_NEEDED -- '
SHUT = 'Haro refused this statement (NOT_CLOSED -- '
JUDGE = 'Haro refused this statement (UNJUDGED_DOOR -- in the proof profile '
NONE = ' says no `uses`, which is none in the proof profile, and '
CODES = ['DOOR_NOT_DECLARED', 'DOOR_NOT_NEEDED', 'NOT_CLOSED', 'UNJUDGED_DOOR', 'refused', 'Error (']


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', **more):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': more.pop('runs', None) or [[name] + more.pop('args', [])],
         'has': has if isinstance(has, list) else [has], 'exit': exit_code}
    c.update({k: v for k, v in more.items() if v is not None})
    if any('load "doors.haro"' in t or 'load "station.haro"' in t or 'load "signal.haro"' in t for t in c['files'].values()):
        c.setdefault('on', 'native')
    cases.append(c)


def held(cid, what, main, has, **more):
    """kept as it is written: what it prints, and no refusal"""
    case(cid, what, main, has, lacks=CODES, **more)


def caught(body, after='print "after"\n'):
    """statements at the top of a program, and what an error of them says"""
    return 'try\n' + ''.join('\t' + line + '\n' for line in body.rstrip('\n').split('\n')) + 'catch e\n\tprint e.Code() + ": " + e.Message()\nend\n' + after


P = 'profile proof\n'
CLOCK = 'profile proof needs [clock]\n'
DISK = 'profile proof needs [filesystem]\n'
DOORS = '''load "doors.haro"
$sDoors = doors'DEFINE ROOT notes AS (AT "notes", ALLOWS [read, write, list, remove]) RATIONALE "x"'
'''
NOTE = {'notes/one.txt': 'the first note'}
STATION = '''DEFINE LANGUAGE station AS (
  VERSION "1.0", GRAMMAR "1.0", COURT "cases.json", EXTENSION ".station",
  NEEDS [clock]  -- and not NEEDS [filesystem]
) RATIONALE "What a station may do: NEEDS [network]"

DEFINE DECLARATION hour AS (
  VERB "HOUR", SEATS [says: text],
  OPENS clock
) RATIONALE "An hour that the station tells"
'''
SIGNAL = '''DEFINE LANGUAGE signal AS (
  VERSION "1.0", GRAMMAR "1.0", COURT "cases.json", EXTENSION ".signal"
) RATIONALE "What a signal may say"

DEFINE MENU colour AS (
  WORDS [red, green], MESSAGE "a lamp is red or green", CODE "UNKNOWN_COLOUR"
) RATIONALE "The colours"

DEFINE DECLARATION lamp AS (
  VERB "LAMP", SEATS [shows: colour]
) RATIONALE "A lamp"
'''
LANG = {'signal.haro': SIGNAL, 'station.haro': STATION, 'cases.json': '{"cases": []}\n'}
STAMP = 'func Stamp\n\treturn Clock()\nend\n'

# ---- F: the line -----------------------------------------------------------------------------------------------------------------------------------
held('F01', 'a program in the proof profile runs as it would without it', P + 'print Mean([2, 4])\n\nfunc Mean(pvN)\n\tiSum = 0\n\tfor xN in pvN\n\t\tiSum = iSum + xN\n\tend\n\treturn Floor(iSum / Len(pvN))\nend\n', '3\n')
case('F02', 'a profile that is none', 'profile system\nprint "a"\n', ['PROFILE_UNKNOWN -- a profile is `proof`; written `system`, line 1 of main.haro'], 1, lacks=['\na\n'])
case('F03', 'in another case', 'profile Proof\nprint "a"\n', ['PROFILE_UNKNOWN -- a profile is `proof`; written `Proof`'], 1)
FIRST = 'a profile stands before every other statement of its file; written `profile`, line {} of main.haro'
case('F04', 'after a statement', 'print "a"\nprofile proof\n', [FIRST.format(2)], 1, lacks=['\na\n'])
case('F05', 'after a load', 'load "lib.haro"\nprofile proof\n', [FIRST.format(2)], 1, files={'lib.haro': 'print "lib"\n'}, lacks=['\nlib\n'])
case('F06', 'twice', P + P + 'print "a"\n', [FIRST.format(2)], 1)
held('F07', 'after comments and blank lines, with a comment at its end', '# what this file does\n\n/* and\nmore */\nprofile   proof   needs [ clock ,filesystem ]   # the doors\nprint Clock() >= 0\n', 'true\n')
LINE = 'a profile is one line: profile proof, profile proof needs [filesystem], or profile proof of doors; written `{}`'
for cid, what, line, word in [('F08', 'another word after it', 'profile proof uses [clock]', 'uses'), ('F09', 'a statement after it', 'profile proof print "a"', 'print'),
                              ('F10', 'no list', 'profile proof needs clock', 'needs'), ('F11', 'a list that is not closed', 'profile proof needs [clock', 'needs'),
                              ('F12', 'an empty list: the file needs nothing when it says nothing', 'profile proof needs []', 'needs'), ('F13', 'both a list and a language', 'profile proof needs [clock] of doors', 'of'),
                              ('F14', 'no language', 'profile proof of', 'of')]:
    case(cid, what, line + '\nprint "a"\n', [LINE.format(word)], 1, lacks=['\na\n'])
case('F15', 'a door that is none of the nine', 'profile proof needs [disk]\nprint "a"\n', ['DOOR_UNKNOWN -- a door is filesystem, process, network, environment, dynamic_load, gpio, threads, clock or inference; written `disk`, line 1 of main.haro'], 1)
case('F16', 'a door twice', 'profile proof needs [clock, clock]\nprint "a"\n', ['a door is named once; written `clock`'], 1)
case('F17', 'the one door that the profile has not', 'profile proof needs [dynamic_load]\nprint "a"\n', ['NOT_CLOSED -- a library that is loaded while the program runs is outside the proof profile; written `dynamic_load`'], 1)
case('F18', 'a language that the file does not load', 'profile proof of station\nprint "a"\n', ['`of` names a language that this file loads; written `station`'], 1)
held('F19', 'the word is a name everywhere else', 'oMan = new Man("ada")\nprint oMan.profile()\nprint profile(2)\n\nfunc profile(piN)\n\treturn piN\nend\nclass Man\n\ttProfile = ""\n\tdef init(ptName)\n\t\ttProfile = ptName\n\tend\n\tdef profile\n\t\treturn tProfile\n\tend\nend\n', 'ada\n2\n')
held('F20', 'haro fmt leaves the line as it is', 'profile proof  needs [clock]\nfunc Go uses [clock]\nprint Clock()\nend\n', 'profile proof  needs [clock]\nfunc Go uses [clock]\n\tprint Clock()\nend\n', runs=[['fmt', 'main.haro']])
held('F22', 'a byte order mark before it', '\ufeff' + CLOCK + 'print Clock() >= 0\n', 'true\n')
held('F23', 'and before a function, in a file that says no profile', '\ufefffunc Main\n\tprint "a"\nend\n', 'a\n')
held('F24', 'a file that holds nothing, and one that holds a comment', CLOCK + 'load "a.haro"\nload "b.haro"\nprint "a"\n', 'a\n', files={'a.haro': '', 'b.haro': '# nothing'})
held('F21', 'in a text it is a text', 'tSay = "\nprofile proof\n"\nprint Len(tSay)\n', '15\n')

# ---- A: a function that says nothing uses nothing -----------------------------------------------------------------------------------------------------
case('A01', 'a function that says nothing and opens a door', CLOCK + 'print "before"\nprint Now()\n\nfunc Now\n\tprint "inside"\n\treturn Clock()\nend\n',
     ['before', 'Line 7 ' + NOT + '`Now`' + NONE + 'Clock needs clock; written `Clock`, line 7 of main.haro)'], 1, lacks=['inside'])
held('A02', 'one that says it', CLOCK + 'print Now() >= 0\n\nfunc Now uses [clock]\n\treturn Clock()\nend\n', 'true\n')
held('A03', 'the same function in a file that says no profile', 'print Now() >= 0\n\nfunc Now\n\treturn Clock()\nend\n', 'true\n')
case('A04', 'a method', CLOCK + 'oDay = new Day\nprint oDay.Now()\n\nclass Day\n\tiAt = 0\n\tdef Now\n\t\treturn Clock()\n\tend\nend\n', ['Line 8 ' + NOT + '`Day.Now`' + NONE + 'Clock needs clock'], 1)
case('A05', 'the program\'s Main', CLOCK + 'func Main\n\tprint Clock()\nend\n', [NOT + '`Main`' + NONE + 'Clock needs clock'], 1)
held('A06', 'which says it', CLOCK + 'func Main uses [clock]\n\tprint Clock() >= 0\nend\n', 'true\n')
case('A07', 'through a function of a file that says no profile: the way is said', CLOCK + 'load "lib.haro"\nprint Now()\n\nfunc Now\n\treturn Stamp()\nend\n', [NOT + '`Now`' + NONE + '`Stamp` needs clock: Clock, line 2 of lib.haro; written `Stamp`, line 6 of main.haro)'], 1, files={'lib.haro': STAMP})
case('A08', 'the first values of a class have no header: what they open counts for who makes the object', CLOCK + 'oDay = Made()\n\nfunc Made\n\treturn new Day\nend\nclass Day\n\tiAt = Clock()\nend\n', [NOT + '`Made`' + NONE + '`Day` needs clock: Clock, line 8 of main.haro; written `Day`, line 5 of main.haro)'], 1)
held('A09', 'and nothing is asked of them alone', CLOCK + 'oDay = new Day\nprint oDay.iAt >= 0\n\nclass Day\n\tiAt = Clock()\nend\n', 'true\n')
held('A10', 'what a program prints is no door', P + 'Tell("a")\n\nfunc Tell(ptText)\n\tprint ptText\n\tFWrite(stdout, "b" + nl)\nend\n', 'a\nb\n')
held('A11', 'what the judge of places opens is its own affair', DISK + DOORS + 'print Where("one.txt")\n\nfunc Where(ptName)\n\thNote = $sDoors.Place("notes", ptName)\n\treturn hNote.Path()\nend\n', 'notes/one.txt\n', files=NOTE)
held('A12', 'a function that ends and says so', P + 'print Half(9)\n\nfunc Half(piN) total\n\treturn Floor(piN / 2)\nend\n', '4\n')
case('A13', 'a function written in place', CLOCK + 'xNow = func() { return Clock() }\nprint "a"\n', ['DOOR_NOT_DECLARED -- a function written in place says no `uses`, which is none in the proof profile, and Clock needs clock'], 1, runs=[['check', 'main.haro']])

# ---- M: a method that is one of several ---------------------------------------------------------------------------------------------------------------
TWO = 'class Memory\n\ttHeld = ""\n\tdef Keep(ptText)\n\t\ttHeld = ptText\n\tend\nend\nclass Clocked\n\tiAt = 0\n\tdef Keep(ptText) uses [clock]\n\t\tiAt = Clock()\n\tend\nend\n'
SAVE = '\nfunc Save(poStore, ptText)\n\tpoStore.Keep(ptText)\n\tprint "kept"\nend\n'
case('M01', 'the one that opens a door is refused when compiling, whichever object is given', CLOCK + 'Save(new Memory, "a")\n' + SAVE + TWO, [NOT + '`Save`' + NONE + '`Keep` may be `Clocked.Keep`, which uses [clock]; written `Keep`, line 5 of main.haro)'], 1, lacks=['kept'])
held('M02', 'without the profile the run finds out', 'Save(new Memory, "a")\n' + SAVE.replace('ptText)\n\tpo', 'ptText) uses []\n\tpo') + TWO, 'kept\n')
held('M03', 'the door is said', CLOCK + 'Save(new Memory, "a")\n' + SAVE.replace('ptText)\n\tpo', 'ptText) uses [clock]\n\tpo') + TWO, 'kept\n')
LOOSE = {'lib.haro': 'class Clocked\n\tiAt = 0\n\tdef Keep(ptText)\n\t\tiAt = Stamp()\n\tend\nend\n' + STAMP}
case('M04', 'one of a file that says no profile: the way is said', CLOCK + 'load "lib.haro"\nSave(new Memory, "a")\n' + SAVE + TWO.split('class Clocked')[0], [NOT + '`Save`' + NONE + '`Keep` may be `Clocked.Keep`, which needs clock: `Stamp`, then Clock, line 8 of lib.haro; written `Keep`, line 6 of main.haro)'], 1, files=LOOSE)
held('M05', 'an object that was just made is known', CLOCK + 'print Go()\n\nfunc Go\n\toMemory = new Memory\n\toMemory.Keep("a")\n\treturn oMemory.tHeld\nend\n' + TWO, 'a\n')
case('M09', 'nor after another object took its name', CLOCK + 'print Go(new Clocked)\n\nfunc Go(poOther)\n\toMemory = new Memory\n\tif poOther != ""\n\t\toMemory = poOther\n\tend\n\toMemory.Keep("a")\n\treturn 1\nend\n' + TWO, [NOT + '`Go`' + NONE + '`Keep` may be `Clocked.Keep`, which uses [clock]'], 1)
case('M06', "an object's operator", CLOCK + 'print Twice(new Money)\n\nfunc Twice(poMoney)\n\treturn poMoney + 1\nend\nclass Money\n\tiCents = 2\n\tdef operator(ptSign, pxWith) uses [clock]\n\t\treturn iCents + pxWith + Clock() * 0\n\tend\nend\n', [NOT + '`Twice`' + NONE + 'an operator may be `Money.operator`, which uses [clock]'], 1)
case('M07', "an object's own way to read an attribute", CLOCK + 'print Go(new Thing)\n\nfunc Go(poThing)\n\treturn poThing.tName\nend\nclass Thing\n\ttName = "a"\n\tdef GetTName uses [clock]\n\t\treturn Len(Date())\n\tend\nend\n', [NOT + '`Go`' + NONE + '`tName` may be `Thing.GetTName`, which uses [clock]; written `tName`, line 5 of main.haro)'], 1)
held('M08', 'a method that takes another number of arguments is none of them', CLOCK + 'print Go(new Memory)\n\nfunc Go(poStore)\n\tpoStore.Keep("a")\n\treturn poStore.tHeld\nend\n' + TWO.replace('Keep(ptText) uses', 'Keep(ptText, piTimes) uses'), 'a\n')

# ---- N: what the file needs ---------------------------------------------------------------------------------------------------------------------------
case('N01', 'a statement opens a door that the file does not name: nothing of the program runs', 'profile proof needs [environment]\nprint "before"\nprint Clock()\n', ['Line 3 ' + NEED + 'main.haro needs [environment], and Clock needs clock; written `Clock`, line 3 of main.haro)'], 1, lacks=['before'])
case('N02', 'a file that names none', P + 'print Clock()\n', [NEED + 'main.haro says no `needs`, which is none in the proof profile, and Clock needs clock; written `Clock`, line 2 of main.haro)'], 1)
case('N03', 'a function says a door that the file does not', CLOCK + 'print "before"\n\nfunc Save(phNote) uses [clock, filesystem]\n\tWrite(phNote, Text(Clock()))\nend\n', ['DOOR_NOT_NEEDED -- `Save` uses filesystem, and main.haro needs [clock]; written `Save`', '  4:'], 1, runs=[['check', 'main.haro']])
case('N04', 'and it is refused when it is called', CLOCK + 'print "before"\nSave(1)\n\nfunc Save(piN) uses [environment]\n\tprint "inside"\nend\n', ['before', 'Line 5 ' + NEED + '`Save` uses environment, and main.haro needs [clock]; written `Save`, line 5 of main.haro)'], 1, lacks=['inside'])
held('N05', 'of the language of doors: its doors are those that the language NEEDS', 'profile proof of doors\n' + DOORS + 'print Read($sDoors.Place("notes", "one.txt"))\n', 'the first note\n', files=NOTE)
case('N06', 'and no other', 'profile proof of doors\n' + DOORS + 'print Clock()\n', [NEED + 'main.haro is of doors, which needs [filesystem, process, network], and Clock needs clock; written `Clock`, line 4 of main.haro)'], 1)
held('N07', "of a program's own language", 'profile proof of station\nload "station.haro"\nprint Clock() >= 0\n', 'true\n', files=LANG)
case('N08', 'whose declaration bounds it', 'profile proof of station\nload "station.haro"\nload "doors.haro"\nprint Save()\n\nfunc Save uses [filesystem]\n\treturn 1\nend\n', [NEED + '`Save` uses filesystem, and main.haro is of station, which needs [clock]; written `Save`, line 6 of main.haro)'], 1, files=LANG)
case('N09', 'a language that NEEDS nothing', 'profile proof of signal\nload "signal.haro"\nprint Clock()\n', [NEED + 'main.haro is of signal, which needs [], and Clock needs clock'], 1, files=LANG)
case('N10', 'the first file speaks for the whole program: a statement of a file that it loads', CLOCK + 'load "lib.haro"\nprint "main"\n', [NEED + 'main.haro needs [clock], and FExists needs filesystem; written `FExists`, line 2 of lib.haro)'], 1, files={'lib.haro': 'print "lib"\nprint FExists("note.txt")\n'}, lacks=['\nlib\n', 'main\n'])
case('N11', 'and what such a statement calls', CLOCK + 'load "lib.haro"\nprint "main"\n', [NEED + 'main.haro needs [clock], and `Look` needs filesystem: FExists, line 3 of lib.haro; written `Look`, line 1 of lib.haro)'], 1, files={'lib.haro': 'print Look()\nfunc Look\n\treturn FExists("note.txt")\nend\n'})
held('N12', 'a function of such a file that no one calls is nothing to it', CLOCK + 'load "lib.haro"\nprint Len(Date())\n', '10\n', files={'lib.haro': 'func Look\n\treturn FExists("note.txt")\nend\n'})
case('N13', 'a file in the profile, in a program that is not: its own statements', 'load "lib.haro"\nprint Len(Date())\n', [NEED + 'lib.haro needs [clock], and CurrentDir needs filesystem; written `CurrentDir`, line 2 of lib.haro)'], 1, files={'lib.haro': CLOCK + 'tHere = CurrentDir()\n'})
held('N14', 'and not those of the others', 'load "lib.haro"\nprint Len(CurrentDir()) > 0\nprint Now() >= 0\n', 'true\ntrue\n', files={'lib.haro': CLOCK + 'func Now uses [clock]\n\treturn Clock()\nend\n'})
case('N15', 'a file in the profile that is loaded by another in it: each holds to its own', 'profile proof needs [clock, environment]\nload "lib.haro"\nprint "main"\n', [NEED + 'lib.haro needs [clock], and ExeFolder needs environment; written `ExeFolder`, line 2 of lib.haro)'], 1, files={'lib.haro': CLOCK + 'print Len(ExeFolder())\n'})
case('N16', 'what Main opens', CLOCK + 'func Main uses [clock, environment]\n\tprint Len(ExeFolder()) + Clock()\nend\n', ['DOOR_NOT_NEEDED -- `Main` uses environment, and main.haro needs [clock]; written `Main`, line 2 of main.haro'], 1)

case('N17', 'the Main of a file that says no profile', CLOCK + 'load "lib.haro"\nprint "main"\n', [NEED + 'main.haro needs [clock], and `Main` needs environment: ExeFolder, line 2 of lib.haro; written `Main`, line 1 of lib.haro)'], 1, files={'lib.haro': 'func Main\n\tprint Len(ExeFolder())\nend\n'}, lacks=['main\n'])

# ---- C: what only the run knows -----------------------------------------------------------------------------------------------------------------------
IN = '`Go` is in the proof profile, and '
case('C01', 'an Eval', P + 'print "before"\nGo()\n\nfunc Go\n\tprint "inside"\n\tEval("print 1")\nend\n', ['before', 'Line 7 ' + SHUT + IN + 'Eval runs a text that only the run knows; written `Eval`, line 7 of main.haro)'], 1, lacks=['inside'])
case('C02', 'a function that a value names', P + 'Go("Say")\n\nfunc Go(ptName)\n\tcall ptName()\nend\nfunc Say\n\tprint "said"\nend\n', [SHUT + IN + '`call` runs a function that only the run knows; written `call`, line 5 of main.haro)'], 1)
case('C03', 'a statement of the program: nothing of it runs', P + 'print "before"\nEval("print 1")\n', ['Line 3 ' + SHUT + 'main.haro is in the proof profile, and Eval runs a text that only the run knows; written `Eval`, line 3 of main.haro)'], 1, lacks=['before'])
case('C04', 'a library that is loaded', P + 'Go()\n\nfunc Go\n\tLoadLib("x.dll")\nend\n', [SHUT + IN + 'LoadLib loads functions that Haro does not read; written `LoadLib`, line 5 of main.haro)'], 1)
case('C05', 'a function that no file declares', P + 'Go()\n\nfunc Go\n\treturn StzEngineNone(1)\nend\n', [SHUT + IN + 'no file of the program declares `StzEngineNone`; written `StzEngineNone`, line 5 of main.haro)'], 1)
case('C06', 'a method given to an object', P + 'oThing = new Thing\nGo(oThing)\n\nfunc Go(poThing)\n\tAddMethod(poThing, "Late", "Say")\nend\nfunc Say\n\tprint "said"\nend\nclass Thing\n\tiSize = 1\nend\n', [SHUT + IN + 'AddMethod gives an object a method that only the run knows; written `AddMethod`, line 6 of main.haro)'], 1)
ADD = {'lib.haro': 'func Give(poThing)\n\tAddMethod(poThing, "Size", "Other")\nend\nfunc Other\n\treturn 9\nend\n'}
case('C07', 'where another file gives methods, a method is no longer known', P + 'load "lib.haro"\nprint Go(new Thing)\n\nfunc Go(poThing)\n\treturn poThing.Size()\nend\nclass Thing\n\tiSize = 1\n\tdef Size\n\t\treturn iSize\n\tend\nend\n', [SHUT + IN + 'AddMethod, line 2 of lib.haro, may give an object another `Size`; written `Size`, line 6 of main.haro)'], 1, files=ADD)
case('C08', 'through another file: the way there is said', P + 'load "lib.haro"\nGo()\n\nfunc Go\n\tStore()\nend\n', [SHUT + IN + '`Store` is not closed: through `Keep`, Eval runs a text that only the run knows, line 5 of lib.haro; written `Store`, line 6 of main.haro)'], 1, files={'lib.haro': 'func Store\n\tKeep()\nend\nfunc Keep\n\tEval("print 1")\nend\n'})
case('C09', 'one that says what it uses may still run a text', P + 'load "lib.haro"\nGo()\n\nfunc Go\n\tKeep()\nend\n', [SHUT + IN + '`Keep` is not closed: Eval runs a text that only the run knows, line 2 of lib.haro; written `Keep`, line 6 of main.haro)'], 1, files={'lib.haro': 'func Keep uses []\n\tEval("print 1")\nend\n'})
held('C10', 'an Eval that nothing of the program reaches', P + 'load "lib.haro"\nprint "main"\n', 'main\n', files={'lib.haro': 'func Keep\n\tEval("print 1")\nend\n'})
case('C11', 'a function of a .ring file', P + 'load "old.ring"\nprint Go()\n\nfunc Go\n\treturn OldPlain(1)\nend\n', [SHUT + IN + '`OldPlain` is of old.ring: a .ring file is outside the proof profile; written `OldPlain`, line 6 of main.haro)'], 1, files={'old.ring': 'func OldPlain n\n\treturn n + 1\n'}, on='native')
case('C12', 'a statement of a .ring file', P + 'load "old.ring"\nprint "main"\n', [SHUT + 'main.haro is in the proof profile, and old.ring is a .ring file, which is outside it'], 1, files={'old.ring': 'x = 1\n'}, on='native')
case('C13', 'a program that is not in the profile calls one of it: the Eval of that program is nothing to it', 'load "lib.haro"\nEval("print Half(8)")\n', ['4\n'], files={'lib.haro': P + 'func Half(piN)\n\treturn Floor(piN / 2)\nend\n'}, lacks=CODES)
case('C14', 'an Eval in a program that is not in the profile gives a method: the run holds the function', 'load "lib.haro"\noThing = new Thing\nEval("AddMethod(oThing, `Size`, `Other`)")\n' + caught('print Go(oThing)') + '\nfunc Other\n\treturn Len(Date())\nend\nclass Thing\n\tiSize = 1\n\tdef Size\n\t\treturn iSize\n\tend\nend\n', ['DOOR_NOT_DECLARED: Error (DOOR_NOT_DECLARED) : `Go` uses [], and Date needs clock\nafter\n'], files={'lib.haro': P + 'func Go(poThing)\n\treturn poThing.Size()\nend\n'})
case('C15', 'a door first, when both are broken', CLOCK + 'Go()\n\nfunc Go\n\tEval("print 1")\n\tprint Clock()\nend\n', ['Line 6 ' + NOT + '`Go`' + NONE + 'Clock needs clock'], 1)
held('C16', 'the program asks for the name of a class, of its attributes and of its methods', P + 'oThing = new Thing\nprint ClassName(oThing)\nprint Len(Attributes(oThing))\nprint IsMethod(oThing, "size")\n\nclass Thing\n\tiSize = 1\n\tdef Size\n\t\treturn iSize\n\tend\nend\n', 'thing\n1\ntrue\n')

case('C17', 'nor is what reads an attribute, where an object may be asked for its own way', P + 'load "lib.haro"\nprint Go(new Thing)\n\nfunc Go(poThing)\n\treturn poThing.iSize\nend\nclass Thing\n\tiSize = 1\nend\n', [SHUT + IN + 'AddMethod, line 2 of lib.haro, may give an object its own way to hold `iSize`; written `iSize`, line 6 of main.haro)'], 1,
     files={'lib.haro': 'func Give(poAny)\n\tAddMethod(poAny, "GetISize", "Other")\n\treturn poAny.GetISize()\nend\nfunc Other\n\treturn 2\nend\n'})
case('C18', 'nor what answers an operator', P + 'load "lib.haro"\nprint Go(new Money)\n\nfunc Go(poMoney)\n\treturn poMoney + 1\nend\nclass Money\n\tiCents = 2\n\tdef operator(ptSign, pxWith)\n\t\treturn iCents + pxWith\n\tend\nend\n', [SHUT + IN + 'AddMethod, line 2 of lib.haro, may give an object another `operator`; written `+`, line 6 of main.haro)'], 1, files=ADD)

# ---- D: what a door takes -----------------------------------------------------------------------------------------------------------------------------
PLACE = '`{}` takes a place, which sDoors.Place(root, text) judges; written `{}`, line {} of main.haro)'
case('D01', "the program's own text", DISK + 'print "before"\nprint Read("one.txt")\n', ['before', 'Line 3 ' + JUDGE + PLACE.format('Read', '"one.txt"', 3)], 1)
held('D02', 'a place, as it is judged', DISK + DOORS + 'print Read($sDoors.Place("notes", "one.txt"))\n', 'the first note\n', files=NOTE)
held('D03', 'a place in a name', DISK + DOORS + 'hNote = $sDoors.Place("notes", "one.txt")\nprint Read(hNote)\n', 'the first note\n', files=NOTE)
held('D04', 'in a parameter, an attribute, and what a function answers', DISK + DOORS + 'print First(Note("one.txt"))\noShelf = new Shelf\noShelf.hAt = Note("one.txt")\nprint oShelf.First()\nprint Read(Note("one.txt"))\n\nfunc Note(ptName) of place\n\treturn $sDoors.Place("notes", ptName)\nend\nfunc First(phNote) uses [filesystem]\n\treturn Read(phNote)\nend\nclass Shelf\n\thAt = none maybe\n\tdef First uses [filesystem]\n\t\treturn Read(hAt else Raise("no note"))\n\tend\nend\n',
     'the first note\nthe first note\nthe first note\n', files=NOTE)
case('D05', 'a text in a name', DISK + 'tName = "one.txt"\nprint Read(tName)\n', [JUDGE + PLACE.format('Read', 'tName', 3)], 1)
case('D06', 'a text put together', DISK + 'print Read("notes/" + "one.txt")\n', [JUDGE + PLACE.format('Read', '"notes/" + "one.txt"', 2)], 1)
case('D07', 'a value that may be anything', DISK + 'print First("one.txt")\n\nfunc First(pxName) uses [filesystem]\n\treturn Read(pxName)\nend\n', [JUDGE + PLACE.format('Read', 'pxName', 5)], 1)
case('D08', 'the answer of a function that does not say what it answers', DISK + 'print Read(Name())\n\nfunc Name\n\treturn "one.txt"\nend\n', [JUDGE + PLACE.format('Read', 'Name()', 2)], 1)
case('D09', 'the second of two', DISK + DOORS + 'Rename($sDoors.Place("notes", "one.txt"), "two.txt")\n', [JUDGE + PLACE.format('Rename', '"two.txt"', 4)], 1, files=NOTE)
held('D10', 'every door of the files', DISK + DOORS + 'hTwo = $sDoors.Place("notes", "two.txt")\nWrite(hTwo, "second")\nprint FExists(hTwo)\nhFile = FOpen(hTwo, "r")\nprint FGets(hFile, 20)\nFClose(hFile)\nprint Len(Dir($sDoors.Place("notes", ".")))\nRename(hTwo, $sDoors.Place("notes", "three.txt"))\nRemove($sDoors.Place("notes", "three.txt"))\nprint DirExists($sDoors.Place("notes", "."))\n',
     'true\nsecond\n2\ntrue\n', files=NOTE)
case('D11', 'a method called Place that answers a text', DISK + caught('oMap = new Map\nprint Read(oMap.Place("one.txt"))') + 'class Map\n\tiSize = 1\n\tdef Place(ptName)\n\t\treturn ptName\n\tend\nend\n', ['UNJUDGED_DOOR: Error (UNJUDGED_DOOR) : in the proof profile `Read` takes a place, and this is a text\nafter\n'], files={'one.txt': 'a'})
ANY = 'DEFINE ROOT given AS (ANYWHERE yes) RATIONALE "x"'
case('D12', 'a root that is ANYWHERE', DISK + 'load "doors.haro"\nprint "before"\nsDoors = doors\'' + ANY + '\'\n', ['ROOT_ANYWHERE: in the proof profile a root is a folder, and this declaration has one that is ANYWHERE', 'line 4 of main.haro'], 1, lacks=['before\n'])
held('D13', 'the word in a text of the declaration', DISK + 'load "doors.haro"\nsDoors = doors\'DEFINE ROOT given AS (AT "ANYWHERE yes") RATIONALE "ANYWHERE yes"\'  # ANYWHERE yes\nprint IsObject(sDoors)\n', 'true\n')
case('D14', 'a place of such a root, that another file made', DISK + 'load "lib.haro"\n' + caught('print Read(Any("one.txt"))'), ['ROOT_ANYWHERE: Error (ROOT_ANYWHERE) : in the proof profile a root is a folder, and the root `given` is ANYWHERE\nafter\n'], files={'one.txt': 'a', 'lib.haro': 'load "doors.haro"\n$sAny = doors\'' + ANY + '\'\nfunc Any(ptName) of place\n\treturn $sAny.Place("given", ptName)\nend\n'})
case('D15', 'a declaration that is put together while the program runs', DISK + 'load "doors.haro"\ntText = `' + ANY + '`\nsDoors = doors.Judge(tText)\n', ['UNJUDGED_DOOR -- in the proof profile a program writes its doors, doors\'DEFINE ROOT ...\', and judges no other text as its own; written `Judge`, line 4 of main.haro'], 1)
RUN = '$sDoors = doors\'DEFINE COMMAND me AS (ITSELF yes, TAKES [word]) RATIONALE "this haro"\'\n'
CALL = '`{}` takes an invocation of a declared command, which sDoors.Invocation(command, arguments) judges; written `{}`, line 2 of main.haro)'
case('D16', 'a command line, though it is written at the call', 'profile proof needs [process]\nSystem("echo a")\n', [JUDGE + CALL.format('System', '"echo a"')], 1)
case('D17', 'and by the other door', 'profile proof needs [process]\nprint SystemCmd("echo a")\n', [JUDGE + CALL.format('SystemCmd', '"echo a"')], 1)
held('D18', 'an invocation', 'profile proof needs [process]\nload "doors.haro"\n' + RUN + 'hCall = $sDoors.Invocation("me", ["version"])\nprint hCall.Run().iCode\nprint Len(SystemCmd(hCall)) > 1\nSystem($sDoors.Invocation("me", ["version"]))\n', '0\ntrue\n')
held('D19', 'the name of a variable of the environment, written at the call', 'profile proof needs [environment]\nprint Len(SysGet("PATH")) > 0\n', 'true\n', on='native')
case('D20', 'and in a name', 'profile proof needs [environment]\ntName = "PATH"\nprint SysGet(tName)\n', [JUDGE + '`SysGet` takes the name of a variable, written at the call; written `tName`, line 3 of main.haro)'], 1)
held('D21', 'in a file that says no profile, a text is a path as it was', 'load "lib.haro"\nprint Read("one.txt")\n', 'a\n', files={'one.txt': 'a', 'lib.haro': DISK + 'func Half(piN)\n\treturn Floor(piN / 2)\nend\n'})
held('D22', 'the file of a run that its command reads', 'profile proof needs [process]\nload "doors.haro"\n$sDoors = doors\'DEFINE ROOT notes AS (AT "notes") RATIONALE "x"\nDEFINE COMMAND me AS (ITSELF yes, TAKES [word]) RATIONALE "this haro"\'\nhCall = $sDoors.Invocation("me", ["version"])\nprint hCall.RunReading($sDoors.Place("notes", "one.txt")).iCode\n', '0\n', files=NOTE)

case('D23', 'and not that of a root that is ANYWHERE', 'profile proof needs [process]\nload "doors.haro"\nload "lib.haro"\n$sDoors = doors\'DEFINE COMMAND me AS (ITSELF yes, TAKES [word]) RATIONALE "this haro"\'\nhCall = $sDoors.Invocation("me", ["version"])\n' + caught('print hCall.RunReading(Any("one.txt")).iCode'),
     ['ROOT_ANYWHERE: Error (ROOT_ANYWHERE) : in the proof profile a root is a folder, and the root `given` is ANYWHERE\nafter\n'], files={'one.txt': 'a', 'lib.haro': 'load "doors.haro"\n$sAny = doors\'' + ANY + '\'\nfunc Any(ptName) of place\n\treturn $sAny.Place("given", ptName)\nend\n'})

# ---- S: stand-ins, and a program that takes files -----------------------------------------------------------------------------------------------------
DAY = {'day.standins': 'DEFINE CLOCK fixed AS (AT "2026-01-01 00:00:00 UTC", OFFSET 0, STEP 0) RATIONALE "a day"\n'}
STOOD = {'runs': [['--standins', 'day.standins', 'main.haro']], 'on': 'native'}
case('S01', 'a run with a stand-in', CLOCK + 'print Date()\n', ['haro --standins: main.haro is in the proof profile, where nothing stands in for a door; nothing ran'], 2, files=DAY, lacks=['01/01/2026', 'stand-in:'], **STOOD)
case('S02', 'a program that is not in it, and loads a file that is', 'load "lib.haro"\nprint Date()\nprint Today()\n', ['01/01/2026\n01/01/2026\n'], files=dict(DAY, **{'lib.haro': CLOCK + 'func Today uses [clock]\n\treturn Date()\nend\n'}), **STOOD)
case('S03', 'a program that takes files while it runs', P + 'print "a"\n', ['refused  main.haro: NOT_CLOSED -- it is in the proof profile, and a program that takes files while it runs is not closed'], runs=[['resident', 'main.haro']], on='native', lacks=['\na\n'])
case('S04', 'a file that would join one', 'print "here"\n', ['here', 'refused  then.haro: NOT_CLOSED -- it is in the proof profile, and a program that takes files while it runs is not closed', '1 admitted, 1 refused'], files={'then.haro': P + 'print "then"\n'}, runs=[['resident', 'main.haro', 'then.haro']], on='native', lacks=['\nthen\n'])

# ---- K: a kept image, a kept library ------------------------------------------------------------------------------------------------------------------
IMAGE = {'runs': [['main.haro'], ['main.haro']], 'env': {'HARO_NOIMAGE': None, 'HARO_PATH': '1'}, 'on': 'native'}
case('K01', 'a refusal, run from its kept image', CLOCK + 'print "before"\nprint ExeFolder()\n', ['path: kept image', NEED + 'main.haro needs [clock], and ExeFolder needs environment; written `ExeFolder`, line 3 of main.haro)'], 1, lacks=['before'], **IMAGE)
case('K02', 'what the run holds, from a kept image', DISK + caught('oMap = new Map\nprint Read(oMap.Place("one.txt"))') + 'class Map\n\tiSize = 1\n\tdef Place(ptName)\n\t\treturn ptName\n\tend\nend\n', ['path: kept image', 'UNJUDGED_DOOR: Error (UNJUDGED_DOOR)'], files={'one.txt': 'a'}, **IMAGE)
ON = {'runs': [['prefix', 'lib.haro'], ['main.haro']], 'env': {'HARO_PATH': '1'}, 'on': 'native'}
case('K03', 'the load after the profile finds the library that is kept', CLOCK + 'load "lib.haro"\nprint Now()\n\nfunc Now\n\treturn Stamp()\nend\n', ['path: kept library', NOT + '`Now`' + NONE + '`Stamp` needs clock: Clock, line 2 of lib.haro; written `Stamp`, line 6 of main.haro)'], 1, files={'lib.haro': STAMP}, **ON)
PROVEN = CLOCK + 'func Save(poStore)\n\tpoStore.Keep("a")\n\tprint "kept"\nend\nclass Memory\n\ttHeld = ""\n\tdef Keep(ptText)\n\t\ttHeld = ptText\n\tend\nend\n'
case('K04', 'a library in the profile is kept, and a program on it gives a method that opens a door', 'load "lib.haro"\n' + caught('Save(new Memory)') + 'class Clocked\n\tiAt = 0\n\tdef Keep(ptText)\n\t\tiAt = Clock()\n\tend\nend\n', ['path: kept library', NOT + '`Save`' + NONE + '`Keep` may be `Clocked.Keep`, which needs clock: Clock, line 11 of main.haro; written `Keep`, line 3 of lib.haro)', 'after\n'], files={'lib.haro': PROVEN}, **ON)
case('K05', 'and one that gives none', 'load "lib.haro"\nSave(new Memory)\n', ['path: kept library', 'kept\n'], files={'lib.haro': PROVEN}, lacks=CODES, **ON)
case('K06', "a kept library's own statements", 'load "lib.haro"\nprint "main"\n', ['path: kept library', NEED + 'lib.haro needs [clock], and CurrentDir needs filesystem; written `CurrentDir`, line 2 of lib.haro)'], 1, files={'lib.haro': CLOCK + 'tHere = CurrentDir()\n'}, lacks=['main\n'], **ON)
case('K07', 'the first file speaks for the statements of the library it stands on', CLOCK + 'load "lib.haro"\nprint "main"\n', ['path: kept library', NEED + 'main.haro needs [clock], and CurrentDir needs filesystem; written `CurrentDir`, line 1 of lib.haro)'], 1, files={'lib.haro': 'tHere = CurrentDir()\n'}, lacks=['main\n'], **ON)
case('K08', 'through a kept library: what only the run knows', P + 'load "lib.haro"\nGo()\n\nfunc Go\n\tStore()\nend\n', ['path: kept library', SHUT + IN + '`Store` is not closed: through `Keep`, Eval runs a text that only the run knows, line 5 of lib.haro; written `Store`, line 6 of main.haro)'], 1, files={'lib.haro': 'func Store\n\tKeep()\nend\nfunc Keep\n\tEval("print 1")\nend\n'}, **ON)

case('K09', 'a library in the profile speaks for its own statements, and not for those of the files it loads, in a program that is not in it', 'load "lib.haro"\nprint "main"\n', ['path: kept library', 'main\n'], files={'lib.haro': CLOCK + 'load "more.haro"\n$iAt = Clock()\n', 'more.haro': '$tHere = CurrentDir()\n'}, **ON)

case('K10', 'a statement of the program is refused: the statements of the library do not run either', P + 'load "lib.haro"\nprint Clock()\n', ['path: kept library', NEED + 'main.haro says no `needs`, which is none in the proof profile, and Clock needs clock; written `Clock`, line 3 of main.haro)'], 1, files={'lib.haro': 'print "library"\n'}, lacks=['library\n\n', '\nlibrary\n'], **ON)

# ---- G: what haro check says, and its facts ------------------------------------------------------------------------------------------------------------
CHECK = {'runs': [['check', 'main.haro']]}
case('G01', "the refusals, each at the run's line and in its words", CLOCK + 'print Read("one.txt")\nprint ExeFolder()\n\nfunc Go\n\tEval("print 1")\nend\nfunc Now\n\treturn Clock()\nend\n', ['2:', 'UNJUDGED_DOOR -- in the proof profile `Read` takes a place', '3:', 'DOOR_NOT_NEEDED -- main.haro needs [clock], and ExeFolder needs environment', '6:', 'NOT_CLOSED -- `Go` is in the proof profile', '9:', 'DOOR_NOT_DECLARED -- `Now` says no `uses`', 'error  haro/refused-form'], 1, **CHECK)
case('G02', 'a program that keeps to the profile', CLOCK + 'print Now() >= 0\n\nfunc Now uses [clock]\n\treturn Clock()\nend\n', ['0 error, 0 warn'], **CHECK)
case('G03', 'a door that the file names and that nothing in it needs', 'profile proof needs [clock, network]\nprint Clock()\n', ['1:', 'haro/door-unused', 'main.haro needs network, and nothing in it needs that', '0 error, 1 warn'], **CHECK)
case('G08', 'nor where a statement is not compiled: what it would open is not known', 'profile proof needs [clock, network]\nprint Clock()\nsee "a"\n', ['1 error, 0 warn'], 1, lacks=['door-unused'], **CHECK)
held('G04', 'a language that names more than the program needs', 'profile proof of doors\nload "doors.haro"\nprint "a"\n', ['0 error, 0 warn'], **CHECK)
FACTS = {'runs': [['check', '--facts', 'main.haro']]}
case('G05', 'the facts of the file and of its functions', CLOCK + 'print Now() >= 0\nprint Half(4)\n\nfunc Now uses [clock]\n\treturn Clock()\nend\nfunc Half(piN)\n\treturn Floor(piN / 2)\nend\n', ['"surface": "haro", "profile": "proof", "needs": ["clock"]', '"name": "Half"', '"uses": []', '"uses": ["clock"]', '"reaches": []'], lacks=['proved', 'total"'], **FACTS)
case('G06', 'a file that says no profile has no such fact', 'print 1\n', ['"surface": "haro"'], lacks=['"profile"', '"needs"'], **FACTS)
case('G07', 'on a kept library, the same words', CLOCK + 'load "lib.haro"\nprint Now()\n\nfunc Now\n\treturn Stamp()\nend\n', ['DOOR_NOT_DECLARED -- `Now`' + NONE + '`Stamp` needs clock: Clock, line 2 of lib.haro; written `Stamp`', '1 error'], 1, files={'lib.haro': STAMP}, **dict(ON, runs=[['prefix', 'lib.haro'], ['check', 'main.haro']]))


def main():
    ids = [c['id'] for c in cases]
    assert len(set(ids)) == len(ids), sorted(i for i in ids if ids.count(i) > 1)
    with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'format': 'haro-v113/1', 'cases': cases}, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(len(cases), 'cases')


if __name__ == '__main__':
    main()
