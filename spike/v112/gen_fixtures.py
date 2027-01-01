"""Haro v0.112 (D56 (f) and (h), D81, D108; doc/PROOF.md section 6): what a function says it uses, and that it ends. The fixtures, written before any
code.

Two words end a header, after `of`, `maybe` and `unjudged`, in this order:

    func Keep(ptName, ptText) uses [filesystem]
    func Mean(pvNumbers) total
    func Price(piCents) uses [] total

`uses [...]` names the doors a function may open, of the nine of D51: filesystem, process, network, environment, dynamic_load, gpio, threads, clock,
inference. It is held for everything the function calls. Where the program's text shows that another door is reached, the function is refused
when compiling, and the refusal names the way there. Where the text does not show it (a method that several classes have, a function that a value
names, an Eval), the door is refused when the program runs, before it opens.

`total` says that every call of a function ends: it answers, or it raises an error. A `while` is refused, a `for` whose count is written in its
turns, a function that comes back to itself, and a call of what is not total. A run cannot find out that a function never ends, so what the text
does not show is refused when compiling too. Three things are asked when the program runs: a `for` counts with no float, a list does not grow under
its own `for`, and nothing waits for someone outside the program.

    DOOR_NOT_DECLARED -- `Save` uses [clock], and Write needs filesystem; written `Write`, line 2 of main.haro
    DOOR_NOT_DECLARED -- `Save` uses [], and `Keep` needs filesystem: Write, line 5 of main.haro; written `Keep`, line 2 of main.haro
    MAY_NOT_END -- `Sum` is total, and `Deep` is not: write `total` after its header, line 9 of main.haro; written `Deep`, line 2 of main.haro

Haro's own libraries, which judge a program's sentences and places, are outside both, but for what a declared command starts. A function that says
nothing is held to nothing, as before.

U what is refused when compiling, R when running, E what ends, L what is asked of a loop, F the forms, J Haro's own libraries, K a kept image, a
kept library and a resident, G a .ring file, C what `haro check` and its facts say.

  python spike/v112/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
NOT = 'Haro refused this statement (DOOR_NOT_DECLARED -- '
END = 'Haro refused this statement (MAY_NOT_END -- '
RAN = 'Error (DOOR_NOT_DECLARED) : '
LAST = 'Error (MAY_NOT_END) : '


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', **more):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': more.pop('runs', None) or [[name] + more.pop('args', [])],
         'has': has if isinstance(has, list) else [has], 'exit': exit_code}
    c.update({k: v for k, v in more.items() if v is not None})
    cases.append(c)


def held(cid, what, main, has, **more):
    """kept as it is written: what it prints, and no refusal"""
    case(cid, what, main, has, lacks=['DOOR_NOT_DECLARED', 'MAY_NOT_END', 'refused'], **more)


def caught(body, after='print "after"\n'):
    """statements at the top of a program, and what an error of them says"""
    return 'try\n' + ''.join('\t' + line + '\n' for line in body.rstrip('\n').split('\n')) + 'catch e\n\tprint e.Code() + ": " + e.Message()\nend\n' + after


# ---- U: a door that the text shows, refused when compiling --------------------------------------------------------------------------------------
NOTE = {'note.txt': 'the first note'}
KEEP = 'func Keep(ptText)\n\tWrite("kept.txt", ptText)\nend\n'
case('U01', 'a door that the function does not name', 'print "before"\nSave("a")\n\nfunc Save(ptText) uses [clock]\n\tprint "inside"\n\tWrite("kept.txt", ptText)\nend\n',
     ['before', 'Line 6 ' + NOT + '`Save` uses [clock], and Write needs filesystem; written `Write`, line 6 of main.haro)'], 1, lacks=['inside'], absent=['kept.txt'])
held('U02', 'a door that it names', 'Save("a")\nprint Read("kept.txt")\n\nfunc Save(ptText) uses [filesystem]\n\tWrite("kept.txt", ptText)\nend\n', 'a\n')
case('U03', 'a function that reaches no door says so, and one is found', 'print Now()\n\nfunc Now uses []\n\treturn Clock()\nend\n',
     [NOT + '`Now` uses [], and Clock needs clock; written `Clock`, line 4 of main.haro)'], 1)
case('U04', 'through another function: the way there is said', 'Save("a")\n\nfunc Save(ptText) uses []\n\tKeep(ptText)\nend\n' + KEEP,
     ['Line 4 ' + NOT + '`Save` uses [], and `Keep` needs filesystem: Write, line 7 of main.haro; written `Keep`, line 4 of main.haro)'], 1, absent=['kept.txt'])
case('U05', 'through two', 'Save("a")\n\nfunc Save(ptText) uses [clock]\n\tStore(ptText)\nend\nfunc Store(ptText)\n\tKeep(ptText)\nend\n' + KEEP,
     [NOT + '`Save` uses [clock], and `Store` needs filesystem: `Keep`, then Write, line 10 of main.haro; written `Store`, line 4 of main.haro)'], 1)
case('U06', 'a function that says what it uses answers for what it calls', 'Save("a")\n\nfunc Save(ptText) uses []\n\tKeep(ptText)\nend\n' + KEEP.replace('(ptText)\n', '(ptText) uses [filesystem]\n', 1),
     [NOT + '`Save` uses [], and `Keep` uses [filesystem]; written `Keep`, line 4 of main.haro)'], 1)
case('U07', 'a method of one class alone, called by its name', 'Save(new Store, "a")\n\nfunc Save(poStore, ptText) uses []\n\tpoStore.Keep(ptText)\nend\nclass Store\n\tiCount = 0\n\tdef Keep(ptText)\n\t\tWrite("kept.txt", ptText)\n\tend\nend\n',
     [NOT + '`Save` uses [], and `Store.Keep` needs filesystem: Write, line 9 of main.haro; written `Keep`, line 4 of main.haro)'], 1)
case('U08', 'a method says what it uses', 'oStore = new Store\noStore.Keep("a")\n\nclass Store\n\tiCount = 0\n\tdef Keep(ptText) uses [clock]\n\t\tWrite("kept.txt", ptText)\n\tend\nend\n',
     ['Line 7 ' + NOT + '`Store.Keep` uses [clock], and Write needs filesystem'], 1)
case('U09', 'the first values of a class and its init', 'oStore = Made()\n\nfunc Made uses []\n\treturn new Store("a")\nend\nclass Store\n\ttAt = Time()\n\tdef init(ptName)\n\t\ttAt = ptName\n\tend\nend\n',
     [NOT + '`Made` uses [], and `Store` needs clock: Time, line 7 of main.haro; written `Store`, line 4 of main.haro)'], 1)
DOOR_CASES = [
    ('U11', 'filesystem', 'print FExists("note.txt")', 'FExists'), ('U12', 'filesystem', 'vNames = Dir(".")', 'Dir'),
    ('U13', 'filesystem', 'hFile = FOpen("note.txt", "r")', 'FOpen'), ('U14', 'filesystem', 'Remove("note.txt")', 'Remove'),
    ('U15', 'filesystem', 'Rename("note.txt", "new.txt")', 'Rename'), ('U16', 'filesystem', 'MakeDir("new")', 'MakeDir'),
    ('U17', 'filesystem', 'print CurrentDir()', 'CurrentDir'), ('U18', 'filesystem', 'print TempName()', 'TempName'),
    ('U19', 'environment', 'print SysGet("PATH")', 'SysGet'), ('U20', 'environment', 'SysSet("HARO_CASE_V112", "1")', 'SysSet'),
    ('U21', 'process', 'System("echo a")', 'System'), ('U22', 'process', 'print SystemCmd("echo a")', 'SystemCmd'),
    ('U23', 'dynamic_load', 'hLib = LoadLib("none.dll")', 'LoadLib'), ('U24', 'dynamic_load', 'print StzEngineNone(1)', 'StzEngineNone'),
    ('U25', 'clock', 'print Date()', 'Date'), ('U26', 'clock', 'SysSleep(1)', 'SysSleep'), ('U27', 'clock', 'print Random(10)', 'Random'),
    ('U28', 'network', 'WebServe(8080)', 'WebServe'), ('U29', 'network', 'print rpp_http_path()', 'rpp_http_path'),
]
for cid, door, line, word in DOOR_CASES:
    case(cid, f'{word} is a door of {door}', f'Go()\n\nfunc Go uses []\n\t{line}\nend\n', [NOT + f'`Go` uses [], and {word} needs {door}; written `{word}`, line 4 of main.haro)'], 1,
         files=NOTE, reads=NOTE)
held('U30', 'what is no door: what a program prints, its own line of words, the number of a day, a seed', 'Go()\n\nfunc Go uses []\n\tprint "a"\n\tFWrite(stdout, "b" + nl)\n\tFWrite(stderr, "c" + nl)\n'
     '\tprint Len(sysargv) > 1\n\tprint AddDays("01/01/2027", 1)\n\tSRandom(5)\n\tprint IsWindows() or true\n\tprint Upper("d")\nend\n', ['a\nb\n', 'true\n02/01/2027\ntrue\nD\n'])
case('U31', "a file that is given open is the filesystem's", 'hFile = FOpen("note.txt", "r")\nprint First(hFile)\n\nfunc First(phFile) uses []\n\treturn FGets(phFile, 50)\nend\n',
     [NOT + '`First` uses [], and FGets needs filesystem; written `FGets`, line 5 of main.haro)'], 1, files=NOTE)
case('U32', 'a statement that is never reached counts: the text is what is promised', 'Go()\n\nfunc Go uses []\n\tif false\n\t\tRemove("note.txt")\n\tend\nend\n',
     [NOT + '`Go` uses [], and Remove needs filesystem; written `Remove`, line 5 of main.haro)'], 1, files=NOTE)
case('U33', 'two doors, one of them named', 'Go()\n\nfunc Go uses [clock]\n\tprint Len(Date())\n\tprint Read("note.txt")\nend\n', [NOT + '`Go` uses [clock], and Read needs filesystem; written `Read`, line 5 of main.haro)'], 1, files=NOTE)
held('U34', 'both named', 'Go()\n\nfunc Go uses [clock, filesystem]\n\tprint Len(Date())\n\tprint Read("note.txt")\nend\n', ['10\nthe first note\n'], files=NOTE)
held('U35', 'functions that call each other and reach no door', 'print Even(10)\n\nfunc Even(piN) uses []\n\tif piN = 0 return true end\n\treturn Odd(piN - 1)\nend\nfunc Odd(piN)\n\tif piN = 0 return false end\n\treturn Even(piN - 1)\nend\n', 'true\n')
held('U36', 'a function that says nothing is held to nothing', 'Save("a")\nprint Read("kept.txt")\n\nfunc Save(ptText)\n\tKeep(ptText)\nend\n' + KEEP, 'a\n')
case('U37', 'a method of a parent, called on a child', 'oBox = new Box\noBox.Save("a")\n\nclass Box from Store\n\tiSize = 1\n\tdef Save(ptText) uses []\n\t\tKeep(ptText)\n\tend\nend\nclass Store\n\tiCount = 0\n\tdef Keep(ptText)\n\t\tWrite("kept.txt", ptText)\n\tend\nend\n',
     [NOT + '`Box.Save` uses [], and `Store.Keep` needs filesystem: Write, line 13 of main.haro; written `Keep`, line 7 of main.haro)'], 1)
case('U38', 'super', 'oBox = new Box\noBox.Keep("a")\n\nclass Box from Store\n\tiSize = 1\n\tdef Keep(ptText) uses []\n\t\tsuper.Keep(ptText)\n\tend\nend\nclass Store\n\tiCount = 0\n\tdef Keep(ptText)\n\t\tWrite("kept.txt", ptText)\n\tend\nend\n',
     [NOT + '`Box.Keep` uses [], and `Store.Keep` needs filesystem: Write, line 13 of main.haro'], 1)
case('U39', 'in another file', 'load "lib.haro"\nSave("a")\n\nfunc Save(ptText) uses []\n\tKeep(ptText)\nend\n', [NOT + '`Save` uses [], and `Keep` needs filesystem: Write, line 2 of lib.haro; written `Keep`, line 5 of main.haro)'], 1, files={'lib.haro': KEEP})
case('U40', 'what stands before the call is not run: the function is refused where it begins', caught('Save("a")') + '\nfunc Save(ptText) uses []\n\tprint "inside"\n\tKeep(ptText)\nend\n' + KEEP, ['DOOR_NOT_DECLARED -- `Save` uses []', 'after\n'], lacks=['inside'])

# ---- R: a door that only the run shows ------------------------------------------------------------------------------------------------------------
TWO = 'class Memory\n\ttHeld = ""\n\tdef Keep(ptText)\n\t\ttHeld = ptText\n\tend\nend\nclass Disk\n\tiCount = 0\n\tdef Keep(ptText)\n\t\tWrite("kept.txt", ptText)\n\tend\nend\n'
SAVE = '\nfunc Save(poStore, ptText) uses []\n\tpoStore.Keep(ptText)\n\tprint "kept"\nend\n'
held('R01', 'a method that two classes have: the one that opens no door runs', 'Save(new Memory, "a")\n' + SAVE + TWO, 'kept\n')
case('R02', 'and the one that opens one is refused before it opens', caught('Save(new Disk, "a")') + SAVE + TWO, ['DOOR_NOT_DECLARED: ' + RAN + '`Save` uses [], and Write needs filesystem\nafter\n'], lacks=['kept\n'], absent=['kept.txt'])
case('R03', 'a function that a value names', caught('Go("Keep")') + '\nfunc Go(ptName) uses [clock]\n\tcall ptName("a")\nend\n' + KEEP, [RAN + '`Go` uses [clock], and Write needs filesystem\nafter\n'], absent=['kept.txt'])
case('R04', 'a function written in place and given', caught('xWrite = func(ptText) { Write("kept.txt", ptText) }\nGo(xWrite)') + '\nfunc Go(pxDo) uses []\n\tcall pxDo("a")\nend\n', [RAN + '`Go` uses [], and Write needs filesystem\nafter\n'], absent=['kept.txt'])
case('R05', 'an Eval', caught('Go()') + '\nfunc Go uses []\n\tEval("Write(\'kept.txt\', \'a\')")\nend\n', [RAN + '`Go` uses [], and Write needs filesystem\nafter\n'], absent=['kept.txt'])
held('R06', 'an Eval of what opens no door', 'Go()\n\nfunc Go uses []\n\tEval("print 1 + 2")\nend\n', '3\n')
case('R07', 'through functions that say nothing, from below an Eval', caught('Go()') + '\nfunc Go uses [clock]\n\tEval("Store(\'a\')")\nend\nfunc Store(ptText)\n\tKeep(ptText)\nend\n' + KEEP, [RAN + '`Go` uses [clock], and Write needs filesystem\nafter\n'], absent=['kept.txt'])
case('R08', 'the one nearest the door is named', caught('Outer()') + '\nfunc Outer uses []\n\ttName = "Inner"\n\tcall tName()\nend\nfunc Inner uses [clock]\n\tEval("Write(\'kept.txt\', \'a\')")\nend\n', [RAN + '`Inner` uses [clock], and Write needs filesystem\nafter\n'])
case('R09', 'one further up is held too: what is called may open no more than each of them says', caught('Outer()') + '\nfunc Outer uses []\n\ttName = "Inner"\n\tcall tName()\nend\nfunc Inner uses [filesystem]\n\tWrite("kept.txt", "a")\nend\n', [RAN + '`Outer` uses [], and Write needs filesystem\nafter\n'], absent=['kept.txt'])
held('R10', 'after the function has answered, the program opens what it likes', 'Go()\nWrite("kept.txt", "a")\nprint Read("kept.txt")\n\nfunc Go uses []\n\tEval("print 1")\nend\n', '1\na\n')
held('R11', 'and after an error left it', caught('Go()', 'print Read("note.txt")\n') + '\nfunc Go uses []\n\tEval("Raise(\'out\')")\nend\n', 'the first note\n', files=NOTE)
case('R12', 'a method that a program gives to an object', caught('oThing = new Thing\nAddMethod(oThing, "Late", "Keep")\nGo(oThing)') + '\nfunc Go(poThing) uses []\n\tpoThing.Late("a")\nend\nclass Thing\n\tiSize = 1\nend\n' + KEEP,
     [RAN + '`Go` uses [], and Write needs filesystem\nafter\n'], absent=['kept.txt'])
case('R13', "an object's own way to read an attribute", caught('print Go(new Thing)') + '\nfunc Go(poThing) uses []\n\treturn poThing.tName\nend\nclass Thing\n\ttName = "a"\n\tdef GetTName\n\t\treturn Read("note.txt")\n\tend\nend\n', [RAN + '`Go` uses [], and Read needs filesystem\nafter\n'], files=NOTE)
held('R14', 'the standard output in a name is no file', 'Go(new Plain, stdout)\n\nfunc Go(poOut, phOut) uses []\n\tpoOut.Say(phOut)\nend\nclass Plain\n\tiSize = 1\n\tdef Say(phOut)\n\t\tFWrite(phOut, "said" + nl)\n\tend\nend\nclass Quiet\n\tiSize = 1\n\tdef Say(phOut)\n\t\tiSize = 2\n\tend\nend\n', 'said\n')
case('R15', "a library's function, by an Eval", caught('Go()') + '\nfunc Go uses []\n\tEval("StzEngineString(`a`)")\nend\n', [RAN + '`Go` uses [], and StzEngineString needs dynamic_load\nafter\n'], engine=True, on='native',
     files={'main.haro': 'load "doors.haro"\nsEngine = doors\'DEFINE ROOT engine AS (VARIABLE "STZ_ENGINE_DIR", ALLOWS [load]) RATIONALE "the engine"\'\nLoadLib(sEngine.Place("engine", "zig-out/bin/stz_string.dll"))\niOne = StzEngineString("a")\n'
            + caught('Go()') + '\nfunc Go uses []\n\tEval("StzEngineString(`a`)")\nend\n'})

case('U42', 'what a function says counts, not what it does', 'Go()\n\nfunc Go uses [clock]\n\tStamp()\nend\nfunc Stamp uses [filesystem, clock]\n\tprint Len(Date())\nend\n', [NOT + '`Go` uses [clock], and `Stamp` uses [filesystem, clock]; written `Stamp`, line 4 of main.haro)'], 1)
held('U43', 'a method that the program gives to an object in the place of one that opens a door', 'oThing = new Thing\nAddMethod(oThing, "Save", func() { print "in its place" })\nGo(oThing)\n\nfunc Go(poThing) uses []\n\tpoThing.Save()\nend\nclass Thing\n\tiSize = 1\n\tdef Save\n\t\tWrite("kept.txt", "a")\n\tend\nend\n', 'in its place\n', absent=['kept.txt'])
MANY = ''.join('\tif piN > %d\n\t\tiV%d = piN + %d\n\t\tiSum = iSum + iV%d\n\tend\n' % (k, k, k, k) for k in range(300))
held('U44', 'beside a function that has more names than the machine has registers', 'Go()\nprint Big(3)\n\nfunc Go uses [] total\n\tprint "a"\nend\nfunc Big(piN)\n\tWrite("kept.txt", "a")\n\tiSum = 0\n' + MANY + '\treturn iSum\nend\n', 'a\n12\n')
case('U45', 'the standard output, or the file that came first', 'Go()\n\nfunc Go uses []\n\tFWrite(Given() else stdout, "a")\nend\nfunc Given maybe\n\treturn none\nend\n', [NOT + '`Go` uses [], and FWrite needs filesystem; written `FWrite`, line 4 of main.haro)'], 1)
held('U46', 'what an error answers is not a method of the program', 'Go()\n\nfunc Go uses []\n\ttry\n\t\tRaise("no")\n\tcatch e\n\t\tprint e.Message()\n\tend\nend\nclass Letter\n\tiSize = 1\n\tdef Message\n\t\treturn Read("note.txt")\n\tend\nend\n', 'no\n')
case('U47', 'a method that is refused, and called with less than it takes', 'oDisk = new Disk\noDisk.Save()\n\nclass Disk\n\tiSize = 1\n\tdef Save(ptText = "a", piTimes = 1) uses []\n\t\tWrite("kept.txt", ptText)\n\tend\nend\n', ['Line 7 ' + NOT + '`Disk.Save` uses [], and Write needs filesystem; written `Write`, line 7 of main.haro)'], 1, absent=['kept.txt'])

# ---- E: what ends ---------------------------------------------------------------------------------------------------------------------------------
held('E01', 'a count of a list', 'print Sum([1, 2, 3])\n\nfunc Sum(pvNumbers) total\n\tiSum = 0\n\tfor i = 1 to Len(pvNumbers)\n\t\tiSum = iSum + pvNumbers[i]\n\tend\n\treturn iSum\nend\n', '6\n')
held('E02', 'the items of a list, the keys of a map, the letters of a text', 'print Go([1, 2], ["ada": 36], "ab")\n\nfunc Go(pvN, pmAges, ptText) total\n\tiSum = 0\n\tfor xN in pvN\n\t\tiSum = iSum + xN\n\tend\n\tfor xK in Keys(pmAges)\n\t\tiSum = iSum + Len(xK)\n\tend\n'
     '\tfor tC in ptText\n\t\tiSum = iSum + Ascii(tC)\n\tend\n\treturn iSum\nend\n', '201\n')
case('E03', 'a while', 'print Go(3)\n\nfunc Go(piN) total\n\twhile piN > 0\n\t\tpiN = piN - 1\n\tend\n\treturn piN\nend\n', ['Line 4 ' + END + '`Go` is total, and a `while` may turn for ever -- a `for` counts its turns; written `while`, line 4 of main.haro)'], 1)
case('E04', 'a do', 'print Go(3)\n\nfunc Go(piN) total\n\tdo\n\t\tpiN = piN - 1\n\tagain piN > 0\n\treturn piN\nend\n', [END + '`Go` is total, and a `do` may turn for ever -- a `for` counts its turns; written `do`, line 4 of main.haro)'], 1)
case('E05', 'a count that is written in its own turns', 'print Go(3)\n\nfunc Go(piN) total\n\tfor iK = 1 to piN\n\t\tiK = 1\n\tend\n\treturn piN\nend\n', [END + '`Go` is total, and writes the count of its own `for`; written `iK`, line 5 of main.haro)'], 1)
for cid, what, line in [('E06', '`+=`', 'iK += 1'), ('E07', '`++`', 'iK++')]:
    case(cid, f'and by {what}', f'print Go(3)\n\nfunc Go(piN) total\n\tfor iK = 1 to piN\n\t\tif piN = 2\n\t\t\t{line}\n\t\tend\n\tend\n\treturn piN\nend\n', [END + '`Go` is total, and writes the count of its own `for`; written `iK`, line 6 of main.haro)'], 1)
held('E08', 'the same name after its loop is a name', 'print Go(3)\n\nfunc Go(piN) total\n\tfor iK = 1 to piN\n\t\tiLast = iK\n\tend\n\tiK = 7\n\treturn iLast + iK\nend\n', '10\n')
case('E09', 'a function that calls itself', 'print Fact(5)\n\nfunc Fact(piN) total\n\tif piN < 2 return 1 end\n\treturn piN * Fact(piN - 1)\nend\n', [END + '`Fact` is total, and calls itself; written `Fact`, line 5 of main.haro)'], 1)
case('E10', 'two that call each other', 'print Even(5)\n\nfunc Even(piN) total\n\tif piN = 0 return true end\n\treturn Odd(piN - 1)\nend\nfunc Odd(piN) total\n\tif piN = 0 return false end\n\treturn Even(piN - 1)\nend\n',
     [END + '`Even` is total, and comes back to itself through `Odd`; written `Odd`, line 5 of main.haro)'], 1)
case('E11', 'a call of one that is not total', 'print Sum([1])\n\nfunc Sum(pvN) total\n\treturn Deep(pvN)\nend\nfunc Deep(pvN)\n\treturn Len(pvN)\nend\n', [END + '`Sum` is total, and `Deep` is not: write `total` after its header, line 6 of main.haro; written `Deep`, line 4 of main.haro)'], 1)
held('E12', 'a call of one that is', 'print Sum([1])\n\nfunc Sum(pvN) total\n\treturn Deep(pvN)\nend\nfunc Deep(pvN) total\n\treturn Len(pvN)\nend\n', '1\n')
case('E13', 'a method that several classes have: each of them is total', 'print Size(new Box)\n\nfunc Size(poAny) total\n\treturn poAny.Area()\nend\nclass Box\n\tiSide = 2\n\tdef Area total\n\t\treturn iSide * iSide\n\tend\nend\nclass Poll\n\tiTurns = 2\n\tdef Area\n\t\treturn iTurns\n\tend\nend\n',
     [END + '`Size` is total, and `Poll.Area` is not: write `total` after its header, line 14 of main.haro; written `Area`, line 4 of main.haro)'], 1)
held('E14', 'and then it is kept', 'print Size(new Box)\n\nfunc Size(poAny) total\n\treturn poAny.Area()\nend\nclass Box\n\tiSide = 2\n\tdef Area total\n\t\treturn iSide * iSide\n\tend\nend\nclass Poll\n\tiTurns = 2\n\tdef Area total\n\t\treturn iTurns\n\tend\nend\n', '4\n')
case('E15', "a child's method takes its parent's place", 'oC = new Child\n\nclass Parent\n\tiSize = 1\n\tdef Go total\n\t\treturn Step()\n\tend\n\tdef Step total\n\t\treturn 1\n\tend\nend\nclass Child from Parent\n\tiMore = 1\n\tdef Step\n\t\treturn 2\n\tend\nend\nprint oC.Go()\n'.replace('oC', 'oKid'),
     [END + '`Parent.Go` is total, and `Child.Step` is not: write `total` after its header, line 14 of main.haro; written `Step`, line 6 of main.haro)'], 1)
held('E16', 'an object is made: its first values and its init', 'oPoint = Made(4)\nprint oPoint.iX\n\nfunc Made(piX) total\n\treturn new Point(piX)\nend\nclass Point\n\tiX = Zero()\n\tdef init(piX) total\n\t\tiX = piX\n\tend\nend\nfunc Zero total\n\treturn 0\nend\n', '4\n')
case('E17', 'an init that is not total', 'oPoint = Made(4)\n\nfunc Made(piX) total\n\treturn new Point(piX)\nend\nclass Point\n\tiX = 0\n\tdef init(piX)\n\t\tiX = piX\n\tend\nend\n', [END + '`Made` is total, and `Point.init` is not: write `total` after its header, line 8 of main.haro; written `Point`, line 4 of main.haro)'], 1)
case('E18', 'a first value that is not', 'oPoint = Made()\n\nfunc Made total\n\treturn new Point\nend\nclass Point\n\tiX = Zero()\nend\nfunc Zero\n\treturn 0\nend\n', [END + '`Made` is total, and `Zero`, which the first values of `Point` call, is not: write `total` after its header, line 9 of main.haro; written `Point`, line 4 of main.haro)'], 1)
WAITS = [('E19', 'give tName', 'give'), ('E20', 'WebWait(100)', 'WebWait'), ('E21', 'System("echo a")', 'System'), ('E22', 'iKey = TUIKey()', 'TUIKey')]
for cid, line, word in WAITS:
    case(cid, f'{word} waits for someone outside', f'Go()\n\nfunc Go total\n\t{line}\nend\n', [END + f'`Go` is total, and {word} waits for someone outside the program; written `{word}`, line 4 of main.haro)'], 1)
case('E23', 'an Eval', 'Go()\n\nfunc Go total\n\tEval("print 1")\nend\n', [END + '`Go` is total, and Eval runs a text that only the run knows; written `Eval`, line 4 of main.haro)'], 1)
case('E24', 'a function that a value names', 'Go("Say")\n\nfunc Go(ptName) total\n\tcall ptName()\nend\nfunc Say total\n\tprint "said"\nend\n', [END + '`Go` is total, and `call` runs a function that only the run knows; written `call`, line 4 of main.haro)'], 1)
case('E25', "a loaded library's function", 'Go()\n\nfunc Go total\n\tprint StzEngineNone(1)\nend\n', [END + '`Go` is total, and StzEngineNone is of a loaded library, which Haro does not read; written `StzEngineNone`, line 4 of main.haro)'], 1)
held('E26', 'try, using, a switch, a raise that ends it', caught('Go(0)') + 'print Go(2)\n\nfunc Go(piN) total\n\ttry\n\t\tif piN = 0 Raise("none") end\n\tfinally\n\t\tprint "left"\n\tend\n\tswitch piN\n\tcase 2\n\t\treturn "two"\n\telse\n\t\treturn "more"\n\tend\nend\n', ['left\n', 'none\nafter\nleft\ntwo\n'])
held('E27', 'both promises', 'print Area(3)\n\nfunc Area(piSide) uses [] total\n\treturn piSide * piSide\nend\n', '9\n')
case('E28', 'a program that gives its objects other methods as it runs', 'oBox = new Box\nAddMethod(oBox, "Area", "Other")\nprint Size(oBox)\n\nfunc Size(poBox) total\n\treturn poBox.Area()\nend\nfunc Other total\n\treturn 1\nend\nclass Box\n\tiSide = 2\n\tdef Area total\n\t\treturn iSide\n\tend\nend\n',
     [END + '`Size` is total, and AddMethod, line 2 of main.haro, may give an object another `Area`; written `Area`, line 6 of main.haro)'], 1)
case('E29', "an object's operator that is not total", caught('print Twice(new Money)') + '\nfunc Twice(poMoney) total\n\treturn poMoney + 1\nend\nclass Money\n\tiCents = 2\n\tdef operator(ptSign, pxWith)\n\t\treturn iCents + pxWith\n\tend\nend\n', [LAST + '`Twice` is total, and `Money.operator` is not\nafter\n'])
held('E30', 'and one that is', 'print Twice(new Money)\n\nfunc Twice(poMoney) total\n\treturn poMoney + 1\nend\nclass Money\n\tiCents = 2\n\tdef operator(ptSign, pxWith) total\n\t\treturn iCents + pxWith\n\tend\nend\n', '3\n')
case('E31', "an object's own way to read an attribute", caught('print Go(new Thing)') + '\nfunc Go(poThing) total\n\treturn poThing.tName\nend\nclass Thing\n\ttName = "a"\n\tdef GetTName\n\t\treturn "b"\n\tend\nend\n', [LAST + '`Go` is total, and `Thing.GetTName` is not\nafter\n'])
case('E32', 'three that come back', 'A1()\n\nfunc A1 total\n\tB1()\nend\nfunc B1 total\n\tC1()\nend\nfunc C1 total\n\tA1()\nend\n', [END + '`A1` is total, and comes back to itself through `B1`, `C1`; written `B1`, line 4 of main.haro)'], 1)
held('E33', 'one that calls a pair is no part of it', 'print Top()\n\nfunc Top total\n\treturn Low(1) + Low(2)\nend\nfunc Low(piN) total\n\treturn piN\nend\n', '3\n')
case('E34', 'a while in a function that says nothing is the program\'s own affair', 'print Go(3)\n\nfunc Go(piN)\n\twhile piN > 0\n\t\tpiN = piN - 1\n\tend\n\treturn piN\nend\n', '0\n', lacks=['MAY_NOT_END'])
case('E35', 'an operator that comes back to itself', caught('print Twice(new Money)') + '\nfunc Twice(poMoney) total\n\treturn poMoney + 1\nend\nclass Money\n\tiCents = 5\n\tdef Operator(ptSign, pxWith) total\n\t\treturn this + pxWith\n\tend\nend\n',
     [LAST + '`Money.Operator` is total, and `Money.Operator` comes back to itself\nafter\n'])
held('E36', 'an object that is made keeps its own init, whatever the program gives to others', 'oThing = new Thing(1)\nAddMethod(oThing, "Late", func() { return 2 })\nprint Make(7)\n\nfunc Make(piN) total\n\toThing = new Thing(piN)\n\treturn oThing.iSize\nend\nclass Thing\n\tiSize = 0\n\tdef init(piN) total\n\t\tiSize = piN\n\tend\nend\n', '7\n')
NODE = 'func Make total\n\treturn new Node\nend\nclass Node\n\tiSize = 1\n\toNext = new Node\nend\n'
case('E37', 'a class whose first values make another of it', 'oNode = Make()\n\n' + NODE, [END + '`Make` is total, and the first values of `Node` come back to themselves; written `Node`, line 4 of main.haro)'], 1)
case('E38', 'two classes that make each other', 'oOne = Make()\n\nfunc Make total\n\treturn new One\nend\nclass One\n\toTwo = new Two\nend\nclass Two\n\toOne = new One\nend\n', [END + '`Make` is total, and the first values of `One` come back to themselves; written `One`, line 4 of main.haro)'], 1)
case('E39', 'a child is made, whose init is its parent\'s', 'oSmall = Make()\n\nfunc Make total\n\treturn new Small(1)\nend\nclass Big\n\tiSize = 1\n\tdef init(piN)\n\t\tiSize = piN\n\tend\nend\nclass Small from Big\n\tiWidth = 2\nend\n', [END + '`Make` is total, and `Big.init` is not: write `total` after its header, line 8 of main.haro; written `Small`, line 4 of main.haro)'], 1)

# ---- L: what the run asks of a loop ------------------------------------------------------------------------------------------------------------------
COUNT = '\nfunc Count(pxFrom, pxTo) total\n\tiTurns = 0\n\tfor i = pxFrom to pxTo\n\t\tiTurns = iTurns + 1\n\tend\n\treturn iTurns\nend\n'
case('L01', 'a count with a float', caught('print Count(9007199254740990.0f, 9007199254741000.0f)') + COUNT, [LAST + '`Count` is total, and a `for` that counts with a float may never reach its end\nafter\n'])
held('L02', 'with integers, and with decimals', 'print Count(1, 3)\nprint Count(0.5, 2.5)\n' + COUNT, '3\n3\n')
case('L03', 'its end is a float', caught('print Count(1, 3.0f)') + COUNT, [LAST + '`Count` is total'])
case('L04', 'its step is a float', caught('Go(0.5f)') + '\nfunc Go(pxStep) total\n\tfor x = 1 to 2 step pxStep\n\t\tprint "turn"\n\tend\nend\n', [LAST + '`Go` is total, and a `for` that counts with a float'], lacks=['turn'])
held('L05', 'a step of nothing turns no time', 'Go(0)\n\nfunc Go(pxStep) total\n\tfor i = 1 to 2 step pxStep\n\t\tprint "turn"\n\tend\n\tprint "done"\nend\n', 'done\n')
GROW = '\nfunc Grow(pvL) total\n\tfor xX in pvL\n\t\tpvL + 9\n\tend\n\treturn Len(pvL)\nend\n'
case('L06', 'a list that grows under its own loop', caught('print Grow([1, 2])') + GROW, [LAST + '`Grow` is total, and the list of its `for` grew while it was turned over\nafter\n'])
case('L07', 'grown by what it calls', caught('print Go([1, 2])') + '\nfunc Go(pvL) total\n\tfor xX in pvL\n\t\tMore(pvL)\n\tend\n\treturn Len(pvL)\nend\nfunc More(pvL) total\n\tpvL + 1\nend\n', [LAST + '`Go` is total, and the list of its `for` grew'])
held('L08', 'a list that is made shorter, or changed where it is', 'print Go([1, 2, 3, 4])\n\nfunc Go(pvL) total\n\tiTurns = 0\n\tfor xX in pvL\n\t\tiTurns = iTurns + 1\n\t\tDel(pvL, Len(pvL))\n\tend\n\treturn iTurns\nend\n', '2\n')
held('L09', 'another list grows', 'print Len(Twice([1, 2, 3]))\n\nfunc Twice(pvL) total\n\tvNew = []\n\tfor xX in pvL\n\t\tvNew + (xX * 2)\n\tend\n\treturn vNew\nend\n', '3\n')
case('L10', 'the standard input in a name', caught('print Ask(stdin)') + '\nfunc Ask(phIn) total\n\treturn FGets(phIn, 50)\nend\n', [LAST + '`Ask` is total, and FGets waits for someone outside the program\nafter\n'], stdin='ada\n')
case('L11', 'and where it is written', 'print Ask()\n\nfunc Ask total\n\treturn FGets(stdin, 50)\nend\n', [END + '`Ask` is total, and FGets waits for someone outside the program; written `FGets`, line 4 of main.haro)'], 1, stdin='ada\n')
held('L12', 'a file is read to its end', 'print First("note.txt")\n\nfunc First(ptName) uses [filesystem] total\n\thFile = FOpen(ptName, "r")\n\ttLine = FGets(hFile, 50)\n\tFClose(hFile)\n\treturn tLine\nend\n', 'the first note\n', files=NOTE)
held('L13', 'a loop that is left, one in another, and the next turn', 'print Go(3)\n\nfunc Go(piN) total\n\tiSum = 0\n\tfor i = 1 to piN\n\t\tfor j = i to piN step 2\n\t\t\tif j = 2 loop end\n\t\t\tiSum = iSum + j\n\t\tend\n\t\tif i = 2 exit end\n\tend\n\treturn iSum\nend\n', '4\n')
held('L14', 'a float counts where nothing is promised', 'print Count(1.0f, 3.0f)\n' + COUNT.replace(' total', ''), '3\n')
TOP = 'a `for` whose count passes 64 bits may never reach its end'
case('L15', 'a count that would pass the largest integer before it stops', caught('print Count(9223372036854775806, 9223372036854775807)') + COUNT, [LAST + '`Count` is total, and ' + TOP + '\nafter\n'])
held('L16', 'one that ends a step before it', 'print Count(9223372036854775805, 9223372036854775806)\n' + COUNT, '2\n')
STEPS = '\nfunc Steps(piFrom, piTo, piStep) total\n\tiTurns = 0\n\tfor i = piFrom to piTo step piStep\n\t\tiTurns = iTurns + 1\n\tend\n\treturn iTurns\nend\n'
case('L17', 'and by a step, up or down', caught('print Steps(1, 9223372036854775807, 4611686018427387904)') + caught('print Steps(0 - 1, 0 - 9223372036854775807, 0 - 4611686018427387904)') + STEPS, [('MAY_NOT_END: ' + LAST + '`Steps` is total, and ' + TOP + '\nafter\n') * 2])
held('L18', 'steps that stop in time', 'print Steps(1, 10, 9223372036854775000)\nprint Steps(9, 1, 0 - 3)\nprint Steps(1, 9, 0 - 3)\n' + STEPS, '1\n3\n0\n')
held('L19', 'the items of a list by a step', 'print Odd([1, 2, 3, 4, 5])\n\nfunc Odd(pvL) total\n\tiSum = 0\n\tfor xX in pvL step 2\n\t\tiSum = iSum + xX\n\tend\n\treturn iSum\nend\n', '9\n')

# ---- F: the forms ------------------------------------------------------------------------------------------------------------------------------------
NINE = 'a door is filesystem, process, network, environment, dynamic_load, gpio, threads, clock or inference; written `{}`'
case('F01', 'a door that is none of the nine', 'print "a"\n\nfunc Go uses [disk]\n\tprint "b"\nend\n', ['DOOR_UNKNOWN -- ' + NINE.format('disk'), 'line 3 of main.haro'], 1, lacks=['\na\n'])
case('F02', 'a door in another case', 'func Go uses [Clock]\n\tprint "b"\nend\nGo()\n', ['DOOR_UNKNOWN -- ' + NINE.format('Clock')], 1)
case('F03', 'a door twice', 'func Go uses [clock, clock]\n\tprint "b"\nend\nGo()\n', ['a door is named once; written `clock`, line 1 of main.haro'], 1)
USES_FORM = 'what a function uses is a list of doors on its header\'s line -- uses [filesystem, clock], and uses [] for none; written `uses`'
for cid, what, head in [('F04', 'no list', 'func Go uses clock'), ('F05', 'no list at all', 'func Go uses'), ('F06', 'a comma at its end', 'func Go uses [clock,]'), ('F07', 'no comma', 'func Go uses [clock filesystem]'), ('F08', 'a list that is not closed', 'func Go uses [clock')]:
    case(cid, what, head + '\n\tprint "b"\nend\nGo()\n', [USES_FORM], 1)
ORDER = 'a header ends with `of`, `maybe`, `unjudged`, `uses [...]` and `total`, in this order; written `{}`'
case('F09', 'the order is one', 'func Go total uses [clock]\n\tprint "b"\nend\nGo()\n', [ORDER.format('uses')], 1)
case('F10', 'the order is one: maybe stands before', 'func Go uses [clock] maybe\n\tprint "b"\nend\nGo()\n', [ORDER.format('maybe')], 1)
case('F11', 'a word twice', 'func Go total total\n\tprint "b"\nend\nGo()\n', [ORDER.format('total')], 1)
held('F12', 'every word of a header', 'print Len(Go() else "")\n\nfunc Go maybe unjudged uses [filesystem] total\n\treturn Read("note.txt")\nend\n', '14\n', files=NOTE)
held('F13', 'blanks, a comment, a parameter list and a default', 'print Go(2)\n\nfunc Go(piN, piMore = 1)   uses [ filesystem,clock ]   total   # what it says\n\treturn piN + piMore\nend\n', '3\n')
held('F14', 'functions, methods and names called Uses and Total', 'print Total([1, 2])\noBag = new Bag\nprint oBag.Uses()\niTotal = 5\ntUses = "u"\nprint tUses + String(iTotal)\n\nfunc Total(pvN)\n\treturn Len(pvN)\nend\nclass Bag\n\tiTotal = 7\n\tdef Uses\n\t\treturn iTotal\n\tend\nend\n', '2\n7\nu5\n')
case('F15', 'a word that is none of them', 'func Go() pure\n\tprint "b"\nend\nGo()\n', ["a definition's body starts on the line after its header; written `Go`"], 1)
case('F16', 'the statement of a body on the header\'s line', 'func Go total print "b"\nend\nGo()\n', ["a definition's body starts on the line after its header; written `Go`"], 1)
case('F17', 'a header that holds them over two lines', 'func Go uses [clock,\n\tfilesystem]\n\tprint "b"\nend\nGo()\n', [USES_FORM], 1)
held('F18', 'a method, a name that is given by a caller\'s words, a maybe', 'oShop = new Shop\nprint oShop.Find(Name: "a") else "none"\n\nclass Shop\n\ttKey = "k"\n\tdef Find(ptName) maybe uses [] total\n\t\tif ptName = tKey return tKey end\n\tend\nend\n', 'none\n')
held('F19', 'haro fmt leaves the header as it is', 'func Go uses [clock] total\nprint "b"\nend\n', 'func Go uses [clock] total\n\tprint "b"\nend\n', runs=[['fmt', 'main.haro']])

# ---- J: Haro's own libraries --------------------------------------------------------------------------------------------------------------------------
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
LANG = {'signal.haro': SIGNAL, 'cases.json': '{"cases": []}\n'}
LAMP = 'DEFINE LAMP go AS (SHOWS green) RATIONALE "go"'
held('J01', 'a language judges a text in a function that opens no door and ends', 'load "signal.haro"\nprint Lamp(`' + LAMP + '`)\n\nfunc Lamp(ptText) uses [] total\n\tsLamp = signal.Judge(ptText)\n\treturn Len(sLamp.Text())\nend\n', str(len(LAMP)) + '\n', files=LANG, on='native')
DOORS = '''load "doors.haro"
sDoors = doors'
DEFINE ROOT notes AS (VARIABLE "HARO_NOTES_V112", ALLOWS [read, write]) RATIONALE "x"
DEFINE COMMAND me AS (ITSELF yes, TAKES [word]) RATIONALE "this haro"'
'''
AT = {'HARO_NOTES_V112': 'notes'}
held('J02', "a root's folder is the declaration's own affair; the file is the function's", DOORS + 'print First("one.txt")\n\nfunc First(ptName) uses [filesystem] total\n\treturn Read(sDoors.Place("notes", ptName))\nend\n'.replace('sDoors', '$sDoors'), 'the first note\n',
     files={'notes/one.txt': 'the first note'}, env=AT, on='native')
cases[-1]['files']['main.haro'] = cases[-1]['files']['main.haro'].replace('sDoors = doors', '$sDoors = doors')
case('J03', 'what a declared command starts is a process', DOORS.replace('sDoors', '$sDoors') + 'print Ran("version")\n\nfunc Ran(ptWord) uses []\n\thCall = $sDoors.Invocation("me", [ptWord])\n\trRun = hCall.Run()\n\treturn rRun.iCode\nend\n',
     [NOT + '`Ran` uses [], and Run needs process; written `Run`, line 9 of main.haro)'], 1, env=AT, on='native')
held('J04', 'and is declared as one', DOORS.replace('sDoors', '$sDoors') + 'print Ran("version")\n\nfunc Ran(ptWord) uses [process]\n\thCall = $sDoors.Invocation("me", [ptWord])\n\trRun = hCall.Run()\n\treturn rRun.iCode\nend\n', '0\n', env=AT, on='native')
case('J05', 'another program may never end', DOORS.replace('sDoors', '$sDoors') + 'print Ran("version")\n\nfunc Ran(ptWord) uses [process] total\n\thCall = $sDoors.Invocation("me", [ptWord])\n\trRun = hCall.Run()\n\treturn rRun.iCode\nend\n',
     [END + '`Ran` is total, and Run waits for someone outside the program; written `Run`, line 9 of main.haro)'], 1, env=AT, on='native')
case('J06', 'a place is made by an Eval, and its file is a door', caught('Go()').replace('sDoors', '$sDoors') + '\nfunc Go uses []\n\tEval("print Read($sDoors.Place(\'notes\', \'one.txt\'))")\nend\n', [RAN + '`Go` uses [], and Read needs filesystem\nafter\n'],
     files={'notes/one.txt': 'the first note'}, env=AT, on='native')
cases[-1]['files']['main.haro'] = DOORS.replace('sDoors', '$sDoors') + cases[-1]['files']['main.haro']
case('J07', 'a file called as a library of Haro is a program\'s file', 'load "judge_lib.haro"\nGo()\n\nfunc Go uses []\n\tHaroKeep("a")\nend\n', [NOT + '`Go` uses [], and `HaroKeep` needs filesystem: Write, line 2 of judge_lib.haro'], 1, files={'judge_lib.haro': KEEP.replace('Keep', 'HaroKeep'), 'place_lib.haro': 'func HaroNothing\n\treturn 0\nend\n'})

# ---- K: a kept image, a kept library, a resident -------------------------------------------------------------------------------------------------------
LIB = 'func Keep(ptText)\n\tWrite("kept.txt", ptText)\nend\nfunc Store(ptText)\n\tKeep(ptText)\nend\nfunc Stamp uses [clock]\n\treturn Date()\nend\nfunc Half(piN) total\n\treturn Floor(piN / 2)\nend\nfunc Loose(piN)\n\treturn piN\nend\nclass Disk\n\tiCount = 0\n\tdef Save(ptText)\n\t\tStore(ptText)\n\tend\nend\n'
IMAGE = caught('Go("Keep")') + 'print Mean([2, 4])\n\nfunc Go(ptName) uses [clock]\n\tcall ptName("a")\nend\nfunc Mean(pvN) total\n\tiSum = 0\n\tfor xN in pvN\n\t\tiSum = iSum + xN\n\tend\n\treturn Floor(iSum / Len(pvN))\nend\n' + KEEP
case('K01', 'run from its kept image', IMAGE, ['path: kept image', RAN + '`Go` uses [clock], and Write needs filesystem\nafter\n3\n'], runs=[['main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None, 'HARO_PATH': '1'}, on='native', absent=['kept.txt'])
case('K02', 'a refusal, run from its kept image', 'print "before"\nSave("a")\n\nfunc Save(ptText) uses [clock]\n\tKeep(ptText)\nend\n' + KEEP, ['path: kept image', NOT + '`Save` uses [clock], and `Keep` needs filesystem: Write, line 8 of main.haro; written `Keep`, line 5 of main.haro)'], 1,
     runs=[['main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None, 'HARO_PATH': '1'}, on='native')
ON = {'files': {'lib.haro': LIB}, 'runs': [['prefix', 'lib.haro'], ['main.haro']], 'env': {'HARO_PATH': '1'}, 'on': 'native'}
case('K03', 'on a kept library: the way there is said in the same words', 'load "lib.haro"\nSave("a")\n\nfunc Save(ptText) uses []\n\tStore(ptText)\nend\n', ['path: kept library', NOT + '`Save` uses [], and `Store` needs filesystem: `Keep`, then Write, line 2 of lib.haro; written `Store`, line 5 of main.haro)'], 1, **ON)
case('K04', "on a kept library: a method of it", 'load "lib.haro"\nGo(new Disk)\n\nfunc Go(poDisk) uses [clock]\n\tpoDisk.Save("a")\nend\n', ['path: kept library', NOT + '`Go` uses [clock], and `Disk.Save` needs filesystem: `Store`, then `Keep`, then Write, line 2 of lib.haro; written `Save`, line 5 of main.haro)'], 1, **ON)
case('K05', 'on a kept library: what its functions promise', 'load "lib.haro"\nprint Go(5)\n\nfunc Go(piN) total\n\treturn Half(piN)\nend\n', ['path: kept library', '2\n'], **ON)
case('K06', 'on a kept library: what they do not', 'load "lib.haro"\nprint Go(5)\n\nfunc Go(piN) total\n\treturn Loose(piN)\nend\n', ['path: kept library', END + '`Go` is total, and `Loose` is not: write `total` after its header, line 13 of lib.haro; written `Loose`, line 5 of main.haro)'], 1, **ON)
case('K07', 'on a kept library: a door of it, refused when running', 'load "lib.haro"\n' + caught('Go("Store")') + '\nfunc Go(ptName) uses []\n\tcall ptName("a")\nend\n', ['path: kept library', RAN + '`Go` uses [], and Write needs filesystem\nafter\n'], absent=['kept.txt'], **ON)
case('K08', 'a library whose own function is refused', 'load "lib.haro"\n' + caught('Save("a")'), ['path: kept library', 'DOOR_NOT_DECLARED -- `Save` uses [], and Write needs filesystem; written `Write`, line 2 of lib.haro', 'after\n'], **dict(ON, files={'lib.haro': 'func Save(ptText) uses []\n\tWrite("kept.txt", ptText)\nend\n'}))
case('K09', 'a resident: a file that joins it keeps its promises', 'print "here"\n', [RAN + '`Go` uses [clock], and Write needs filesystem\nafter\n'], files={'then.haro': caught('Go("Keep2")') + '\nfunc Go(ptName) uses [clock]\n\tcall ptName("a")\nend\n' + KEEP.replace('Keep', 'Keep2')}, runs=[['resident', 'main.haro', 'then.haro']], on='native', absent=['kept.txt'])

HALF = 'print Half(5)\n\nfunc Half(piN) total\n\treturn Floor(piN / 2)\nend\nfunc Go(piN) total\n\treturn Half(piN)\nend\nfunc Ask(poThing) total\n\treturn poThing.Size()\nend\nclass Small\n\tiSize = 1\n\tdef Size total\n\t\treturn iSize\n\tend\nend\n'
BIG = 'print Ask(new Big)\nclass Big\n\tiSize = 9\n\tdef Size\n\t\treturn iSize\n\tend\nend\n'
case('K10', 'a resident: what takes the place of a function that ends says that it ends', HALF, ['refused  then.haro: `Half` is total, and its replacement is not: write `total` after its header'], files={'then.haro': 'func Half(piN)\n\treturn piN\nend\n'}, runs=[['resident', 'main.haro', '--replace', 'then.haro']], on='native')
case('K11', 'a resident: and so does a method that one may find by its name', HALF, ['refused  then.haro: `Ask` is total and calls a method `Size`, and `Big.Size` is not: write `total` after its header'], files={'then.haro': BIG}, runs=[['resident', 'main.haro', 'then.haro']], on='native', lacks=['\n9\n'])
case('K12', 'a resident: one that says so joins', HALF, ['admitted then.haro', '\n9\n'], files={'then.haro': BIG.replace('Size\n\t\treturn', 'Size total\n\t\treturn')}, runs=[['resident', 'main.haro', 'then.haro']], on='native')
case('K13', 'a resident: a replacement that closes a ring of calls', HALF, ['1 refused', 'MAY_NOT_END -- `Half` is total, and comes back to itself through `Go`'], files={'then.haro': 'func Half(piN) total\n\treturn Go(piN)\nend\n'}, runs=[['resident', 'main.haro', '--replace', 'then.haro']], on='native')
case('K14', 'a resident: a call of a function that it holds and that is not total', 'print "here"\nfunc Loose(piN)\n\treturn piN\nend\n', ['1 refused', 'MAY_NOT_END -- `Two` is total, and `Loose` is not: write `total` after its header, line 2 of main.haro'], files={'then.haro': 'print Two(5)\nfunc Two(piN) total\n\treturn Loose(piN)\nend\n'}, runs=[['resident', 'main.haro', 'then.haro']], on='native')
case('K15', 'a resident: a library of Haro that it holds is Haro\'s', 'load "doors.haro"\n$sDoors = doors\'DEFINE ROOT notes AS (AT ".", ALLOWS [read]) RATIONALE "x"\'\n', ['2 admitted, 0 refused, 0 top level(s) stopped', 'true\n'], files={'then.haro': 'print IsObject(Where("a.txt"))\nfunc Where(ptName) uses [] total\n\thNote = $sDoors.Place("notes", ptName)\n\treturn hNote\nend\n'}, runs=[['resident', 'main.haro', 'then.haro']], on='native')
case('K16', 'on a kept library: a class whose first values turn', 'load "lib.haro"\nprint Make()\n\nfunc Make total\n\toPoint = new Point\n\treturn oPoint.iX\nend\n', ['path: kept library', END + '`Make` is total, and a `while`, which the first values of `Point` write, may turn for ever -- a `for` counts its turns; written `Point`, line 5 of main.haro)'], 1,
     **dict(ON, files={'lib.haro': 'class Point\n\tiX = 0\n\twhile iX < 3\n\t\tiX = iX + 1\n\tend\nend\n'}))
case('K17', 'on a kept library: a function of it that the program breaks, called by another of it', 'load "lib.haro"\n' + caught('print All(new Loud)') + 'class Loud\n\tiSize = 9\n\tdef Size\n\t\treturn iSize\n\tend\nend\n', ['path: kept library', END + '`Ask` is total, and `Loud.Size` is not: write `total` after its header, line 10 of main.haro; written `Size`, line 2 of lib.haro)', 'after\n'],
     **dict(ON, files={'lib.haro': 'func Ask(poThing) total\n\treturn poThing.Size()\nend\nfunc All(poThing)\n\treturn Ask(poThing)\nend\nclass Small\n\tiSize = 1\n\tdef Size total\n\t\treturn iSize\n\tend\nend\n'}))
case('K18', 'on a kept library: a function that stands before one that is refused', 'load "lib.haro"\nQuiet()\n', ['path: kept library', 'quiet\n'], **dict(ON, files={'lib.haro': 'func Quiet uses []\n\tprint "quiet"\nend\nfunc Save(ptText) uses []\n\tWrite("kept.txt", ptText)\nend\n'}))

# ---- G: a .ring file ---------------------------------------------------------------------------------------------------------------------------------
OLD = 'func OldKeep cText\n\twrite("kept.txt", cText)\n\nfunc OldPlain n\n\treturn n + 1\n\nfunc Uses(cActor, cTool)\n\treturn cActor + cTool\n'
case('G01', 'a door of a .ring file counts', 'load "old.ring"\nGo()\n\nfunc Go uses []\n\tOldKeep("a")\nend\n', [NOT + '`Go` uses [], and `OldKeep` needs filesystem: write, line 2 of old.ring; written `OldKeep`, line 5 of main.haro)'], 1, files={'old.ring': OLD}, on='native')
case('G02', 'a .ring file promises no end', 'load "old.ring"\nprint Go()\n\nfunc Go total\n\treturn OldPlain(1)\nend\n', [END + '`Go` is total, and `OldPlain` is of old.ring: a .ring file is outside this promise; written `OldPlain`, line 5 of main.haro)'], 1, files={'old.ring': OLD}, on='native')
held('G03', 'and is read as it was', 'load "old.ring"\nprint Uses("a", "b")\nprint Go()\n\nfunc Go uses []\n\treturn OldPlain(1)\nend\n', 'ab\n2\n', files={'old.ring': OLD}, on='native')
case('G04', 'a .ring file calls a function that says what it uses', 'load "old.ring"\n' + caught('OldGo()') + '\nfunc Go(ptName) uses []\n\tcall ptName("a")\nend\n' + KEEP, [RAN + '`Go` uses [], and Write needs filesystem\nafter\n'], files={'old.ring': 'func OldGo\n\tGo("Keep")\n'}, on='native', absent=['kept.txt'])

# ---- C: what haro check says, and its facts ------------------------------------------------------------------------------------------------------------
CHECK = {'runs': [['check', 'main.haro']]}
case('C01', 'a refusal is an error, at the run\'s line and in its words', 'Save("a")\n\nfunc Save(ptText) uses [clock]\n\tprint Len(Date())\n\tWrite("kept.txt", ptText)\nend\n', ['5:', 'error  haro/refused-form', 'DOOR_NOT_DECLARED -- `Save` uses [clock], and Write needs filesystem; written `Write`', '1 error'], 1, **CHECK)
case('C02', 'and so is a function that may not end', 'print Go(3)\n\nfunc Go(piN) total\n\twhile piN > 0\n\t\tpiN = piN - 1\n\tend\n\treturn piN\nend\n', ['4:', 'error  haro/refused-form', 'MAY_NOT_END -- `Go` is total', '1 error'], 1, **CHECK)
case('C03', 'a door that is named and never reached', 'Go()\n\nfunc Go uses [clock, network]\n\tprint Len(Date())\nend\n', ['3:', 'haro/door-unused', '`Go` uses network, and nothing it calls needs it', '0 error, 1 warn'], **CHECK)
case('C04', 'nothing is said where the run alone knows', 'Go("Say")\n\nfunc Go(ptName) uses [network]\n\tcall ptName()\nend\nfunc Say\n\tprint "a"\nend\n', ['0 error, 0 warn'], lacks=['door-unused'], **CHECK)
case('C05', 'nothing is said of a program that keeps its promises', 'print Mean([2, 4])\n\nfunc Mean(pvN) uses [] total\n\tiSum = 0\n\tfor xN in pvN\n\t\tiSum = iSum + xN\n\tend\n\treturn Floor(iSum / Len(pvN))\nend\n', ['0 error, 0 warn'], **CHECK)
case('C06', 'on a kept library, the same', 'load "lib.haro"\nSave("a")\n\nfunc Save(ptText) uses []\n\tStore(ptText)\nend\n', ['DOOR_NOT_DECLARED -- `Save` uses [], and `Store` needs filesystem: `Keep`, then Write, line 2 of lib.haro; written `Store`', '1 error'], 1, **dict(ON, runs=[['prefix', 'lib.haro'], ['check', 'main.haro']]))
FACTS = {'runs': [['check', '--facts', 'main.haro']]}
FACTED = 'Go("Keep")\n\nfunc Go(ptName) uses [clock, filesystem]\n\tcall ptName("a")\nend\nfunc Mean(pvN) uses [] total\n\treturn Len(pvN)\nend\nfunc Deep(ptText)\n\tKeep(ptText)\nend\n' + KEEP
case('C07', 'the facts: what a function says', FACTED, ['"name": "Go"', '"uses": ["filesystem", "clock"]', '"name": "Mean"', '"uses": [], "total": true'], **FACTS)
case('C08', 'the facts: what is known to be reached, whether or not it is said', FACTED, ['"name": "Deep"', '"reaches": ["filesystem"]', '"reaches": []'], **FACTS)
case('C09', 'the facts: what is not known has no such field, and says why', 'Go("Say")\n\nfunc Go(ptName)\n\tcall ptName()\nend\nfunc Say\n\tprint "a"\nend\n', ['"reaches_open": {"why": "`call` runs a function that only the run knows", "line": 4}', '"reaches": []'], lacks=['"total"', '"uses"'], **FACTS)
case('C10', 'the facts: a promise that is refused is no fact', 'Go()\n\nfunc Go uses [] total\n\tprint Date()\n\twhile true\n\t\tprint "a"\n\tend\nend\n', ['DOOR_NOT_DECLARED', 'MAY_NOT_END', '"reaches": ["clock"]'], lacks=['"total": true', '"uses": []'], **FACTS)
COPY = 'class Copy\n\tiSize = 1\n\tdef Write(piTo, piFrom = 1)\n\t\treturn piTo\n\tend\n\tdef Go\n\t\treturn Write(SysGet("NONE_V112"), 2)\n\tend\n\tdef Len(piOf)\n\t\treturn "a"\n\tend\n\tdef Long\n\t\treturn "b" + Len(3)\n\tend\nend\n'
case('C11', "a class has a method of a door's name: the door outside it is named, and the method in it is not", 'Write(SysGet("NONE_V112"), "x")\n' + COPY, ['1:7  error  haro/unjudged', '1 error, 0 warn'], 1, runs=[['check', 'main.haro']])
case('C12', 'a program that loads its doors: the same', 'load "doors.haro"\nWrite(SysGet("NONE_V112"), "x")\n', ['2:7  error  haro/unjudged', '1 error, 0 warn'], 1, runs=[['check', 'main.haro']], on='native')
case('C13', 'on a kept library that has such a class: the same', 'load "lib.haro"\nWrite(SysGet("NONE_V112"), "x")\n', ['path: kept library', '2:7  error  haro/unjudged', '1 error, 0 warn'], 1, **dict(ON, files={'lib.haro': COPY}, runs=[['prefix', 'lib.haro'], ['check', 'main.haro']]))
case('C14', 'a function of its name takes its place everywhere', 'Write(SysGet("NONE_V112"), "x")\n\nfunc Write(ptTo, ptWhat)\n\tprint ptWhat\nend\n', ['haro/builtin-replaced', '0 error, 1 warn'], 0, runs=[['check', 'main.haro']], lacks=['haro/unjudged'])
case('C15', "what a built-in answers is known beside a method of its name", 'print "a" + Len("b")\n' + COPY, ['1:', '1 error, 0 warn'], 1, runs=[['check', 'main.haro']])

# ---- two refusals of one function ----------------------------------------------------------------------------------------------------------------------
case('U41', 'the run says the first refusal of a function, its doors before its end', 'Go()\n\nfunc Go uses [] total\n\twhile true\n\t\tprint Date()\n\tend\nend\n', [NOT + '`Go` uses [], and Date needs clock'], 1)


def main():
    ids = [c['id'] for c in cases]
    assert len(set(ids)) == len(ids), sorted(i for i in ids if ids.count(i) > 1)
    with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'format': 'haro-v112/1', 'cases': cases}, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(len(cases), 'cases')


if __name__ == '__main__':
    main()
