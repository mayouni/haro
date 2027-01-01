"""Haro v0.104 (D55 (h), D87, D88; doc/DOORS.md rung 4): text from outside carries a mark. The fixtures, written before any code.

A text that came into the program through a door -- a file, the command line, the environment, a person, a child's output, a folder's names, a
web request, or the answer of a function declared `unjudged` -- is marked with where it came from. The mark goes where the text goes: through a
join, a letter, a built-in, a list, an attribute, a call, an engine's function and the thing that function keeps. A text never loses it. What
ends it is becoming something else: a place, a sentence, a choice, a number, or one of the program's own texts chosen by it.

In a .haro file such a text is not run as code, and is no argument of a door:

    Error (UNJUDGED_RUN) : Eval is given text that came from a file, and code is the program's own -- a language judges such text: lang.Judge(text)
    Error (UNJUDGED_DOOR) : Read's path came from the command line, and no root judged it -- sDoors.Place(root, text) judges it

S where the mark comes from, T how it travels, N what has none, D each door, P what a door takes instead, R what runs text, G a .ring file,
H the word `unjudged` on a header, L the two new ways a root stands, C what `haro check` names from the file alone.

A case may carry `args` (what follows the file on the command line), `stdin`, `env`, `engine` (it loads one of Softanza's libraries: not run
where STZ_ENGINE_DIR names none), `lines` (the rows where `haro check` says haro/unjudged, and no other), `runs`, `reads`, `absent` and `on` ("native": a door the browser build has not).

  python spike/v104/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
FROM = {'file': 'a file', 'line': 'the command line', 'env': 'the environment', 'in': 'the standard input', 'child': 'a program that was run',
        'dir': 'a folder', 'web': 'a web request', 'func': 'a function declared unjudged'}
PLACE = ', and no root judged it -- sDoors.Place(root, text) judges it'
OWN = ' -- the program writes the names of its variables itself'
SIGNAL = '''DEFINE LANGUAGE signal AS (
  VERSION "1.2", GRAMMAR "1.0", COURT "cases.json", EXTENSION ".signal"
) RATIONALE "What a lamp may show"

DEFINE MENU colours AS (
  WORDS [red, amber, green], MESSAGE "A lamp shows red, amber or green", CODE "UNKNOWN_COLOUR"
) RATIONALE "The three colours"

DEFINE DECLARATION lamp AS (
  VERB "LAMP", SEATS [shows: colours]
) RATIONALE "A lamp and the colour it shows"
'''
NOTE = {'note.txt': 'notes/one.txt\n', 'notes/one.txt': 'the first note\n'}


def door(native, arg, src):
    return f"Error (UNJUDGED_DOOR) : {native}'s {arg} came from {FROM[src]}{OWN if native.startswith('Sys') else PLACE}"


def run_(src, native='Eval'):
    return f'Error (UNJUDGED_RUN) : {native} is given text that came from {FROM[src]}, and code is the program\'s own -- a language judges such text: lang.Judge(text)'


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', **more):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': more.pop('runs', None) or [[name] + more.pop('args', [])],
         'has': has if isinstance(has, list) else [has], 'exit': exit_code}
    c.update({k: v for k, v in more.items() if v is not None})
    cases.append(c)


def caught(call, before='', after=''):
    """what the refused call says, and its code"""
    return before + f'try\n\t{call}\ncatch e\n\tprint e.Message()\n\tprint e.Code()\nend\n' + after


def asked(src, before, text='tX', cid=None, what=None, files=None, says=None, **more):
    """whether a text is marked: a door refuses it, and says where it came from"""
    case(cid, what, caught(f'print Len(Read({text}))', before), [says or door('Read', 'path', src), 'UNJUDGED_DOOR'], files=files, **more)


def free(cid, what, before, text='tX', says='code R35', files=None, **more):
    """a text with no mark: the door looks for the file, and there is none"""
    case(cid, what, before + f'try\n\tprint Read({text})\ncatch e\n\tprint "code " + e.Code()\nend\n', [says], files=files, lacks=['UNJUDGED'], **more)


# ---- S: where the mark comes from --------------------------------------------------------------------------------------------------------
asked('file', 'tX = Read("note.txt")\n', cid='S01', what="a file's text", files=NOTE)
OPEN = 'hF = FOpen("note.txt", "r")\n'
asked('file', OPEN + 'tX = FRead(hF, 5)\nFClose(hF)\n', cid='S02', what='what FRead read', files=NOTE)
asked('file', OPEN + 'tX = FGets(hF, 50)\nFClose(hF)\n', cid='S03', what='what FGets read', files=NOTE)
asked('file', OPEN + 'tX = FGetC(hF)\nFClose(hF)\n', cid='S04', what='what FGetC read', files=NOTE)
asked('line', 'tX = sysargv[3]\n', cid='S05', what='what a person wrote after the program on the command line', args=['notes/one.txt'], files=NOTE)
asked('env', 'tX = SysGet("HARO_CASE_V104")\n', cid='S06', what='a variable of the environment', env={'HARO_CASE_V104': 'x.txt'})
asked('in', 'give tX\n', cid='S07', what='the line a person gives', stdin='x.txt\n')
asked('in', 'tX = FGets(stdin, 50)\n', cid='S08', what='a line read from the standard input', stdin='x.txt\n')
DOORS = "load \"doors.haro\"\nsDoors = doors'DEFINE COMMAND me AS (ITSELF yes, TAKES [word]) RATIONALE \"this haro\"'\n"
asked('child', DOORS + 'hCall = sDoors.Invocation("me", ["version"])\ntX = SystemCmd(hCall)\n', cid='S09', what="what SystemCmd's child wrote", on='native')
asked('child', DOORS + 'hCall = sDoors.Invocation("me", ["version"])\nrRun = hCall.Run()\ntX = rRun.tOutput\n', cid='S10', what="what an invocation's run wrote", on='native')
asked('dir', 'vD = Dir("notes")\ntX = vD[1][1]\n', cid='S11', what='the names a folder holds: whoever made the file wrote them', files=NOTE)
asked('func', 'tX = Asked()\n\nfunc Asked unjudged\n\treturn "x.txt"\nend\n', cid='S12', what='the answer of a function declared unjudged')

# ---- N: what has no mark ----------------------------------------------------------------------------------------------------------------
free('N01', "the program's own text", 'tX = "none" + ".txt"\n')
free('N02', 'where the program is and stands: Haro answers it, as it answers a path that is not rooted', 'tX = CurrentDir() + "/none/" + "x.txt"\n')
case('N03', 'the program itself, by sysargv[2] and by FileName', 'print Len(Read(sysargv[2])) > 0\nprint Len(Read(FileName())) > 0\n', ['true\ntrue'], lacks=['UNJUDGED'])
free('N04', 'a name made by TempName, and the date', 'tX = TempName() + SubStr(Date(), "/", "-")\n', on='native')
free('N05', 'a number read from outside: it is a number', 'tX = String(Integer(sysargv[3])) + ".txt"\n', args=['12'])
free('N06', 'a number of letters, or where a text stands in another', 'tX = String(Len(sysargv[3])) + String(SubStr(sysargv[3], "b"))\n', args=['abc'])
free('N07', "one of the program's own texts, chosen by what came from outside", 'vKnown = ["one.txt", "two.txt"]\ntX = vKnown[Find(vKnown, sysargv[3])]\n', args=['two.txt'])
free('N08', "a choice's value named by it is the program's", 'kD = Direction.Named(sysargv[3]) else Direction.Up\ntX = Text(kD)\n\nchoice Direction\n\tUp\n\tDown\nend\n', args=['Down'])
free('N09', "a letter of the program's own text, after the same letter of a text from outside was read", 'tY = sysargv[3]\ntA = tY[1]\ntX = "abc"\ntX = tX[1]\n', args=['abc'])
free('N10', 'a constant that a function declared unjudged answers is unmarked where the program writes it again',
     'tY = Asked()\ntX = "x.txt"\n\nfunc Asked unjudged\n\treturn "x.txt"\nend\n')
case('N11', 'what is written into a file is no argument that directs the door', 'Write("out.txt", sysargv[3])\nprint Read("out.txt")\n', ['kept'], args=['kept'], lacks=['UNJUDGED'])
free('N12', 'a letter made from a number: the mark is kept by texts, and a number has none', 'tX = Char(Ascii(sysargv[3]))\n', args=['z'])

# ---- T: how it travels ------------------------------------------------------------------------------------------------------------------
GIVEN = 'tG = sysargv[3]\n'
L = {'args': ['ab cd']}
for cid, what, before in [
        ('T01', 'joined after', 'tX = "x/" + tG\n'),
        ('T02', 'joined before', 'tX = tG + ".txt"\n'),
        ('T03', 'added to a text that grows where it is', 'tX = "x"\ntX = tX + "/"\ntX = tX + tG\n'),
        ('T04', '`+=`', 'tX = "x/"\ntX += tG\n'),
        ('T05', 'one letter', 'tX = tG[1]\n'),
        ('T06', 'the letters of a loop, joined again', 'tX = ""\nfor t in tG\n\ttX = tX + t\nend\n'),
        ('T07', 'the letters of a counted loop, joined again', 'tX = ""\nfor i = 1 to Len(tG)\n\ttX = tX + tG[i]\nend\n'),
        ('T08', 'Left', 'tX = Left(tG, 2)\n'), ('T09', 'Right', 'tX = Right(tG, 2)\n'),
        ('T10', 'SubStr with a start and a count', 'tX = SubStr(tG, 2, 2)\n'), ('T11', 'SubStr from a place on', 'tX = SubStr(tG, 2)\n'),
        ('T12', 'SubStr that puts a part in place of another', 'tX = SubStr("x-y", "-", tG)\n'),
        ('T13', 'Upper, Lower and Trim', 'tX = Trim(Lower(Upper(tG)))\n'), ('T14', 'Copy', 'tX = Copy(tG, 2)\n'),
        ('T15', 'the lines of a text', 'vX = Str2List(tG + Char(10) + "b")\ntX = vX[2]\n'),
        ('T16', 'a list made one text', 'tX = List2Str(["a", tG])\n'), ('T17', 'Reverse', 'tX = Reverse(tG)\n'),
        ('T18', 'String of a text', 'tX = String(tG)\n'),
        ('T20', 'an item of a list, and the list sorted', 'vX = ["b", tG]\nvX = Sort(vX)\ntX = vX[1]\n'),
        ('T21', 'a value of a map, and a key', 'mX = ["k": tG]\ntX = mX["k"] else ""\nmY = [tG: 1]\nvK = Keys(mY)\ntX = vK[1]\n'),
        ('T22', 'an attribute of an object', 'oX = new Box(tG)\ntX = oX.Held()\n\nclass Box\n\ttHeld = ""\n\tdef init(ptHeld)\n\t\ttHeld = ptHeld\n\tend\n\tdef Held\n\t\treturn tHeld\n\tend\nend\n'),
        ('T23', 'a field of a record', 'rX = Row(tG)\ntX = rX.tName\n\nrecord Row\n\ttName\nend\n'),
        ('T24', 'through a function and back', 'tX = Same(tG)\n\nfunc Same(ptText)\n\treturn ptText\nend\n'),
        ('T25', 'an error raised with it', 'tX = ""\ntry\n\tRaise(tG)\ncatch e\n\ttX = e.Message()\nend\n')]:
    asked('line', GIVEN + before, cid=cid, what=what, **L)
asked('line', 'load "signal.haro"\n' + GIVEN + 'sS = signal.Judge(tG)\ntX = sS.Text()\n', cid='T26', what="the text of a sentence: its court judged it for its language, not for a door",
      args=['DEFINE LAMP go AS (SHOWS green) RATIONALE "go"'], files={'signal.haro': SIGNAL, 'cases.json': '{"cases": []}\n'})
asked('line', GIVEN + 'tX = Hex2Str(tG)\n', cid='T19', what='Hex2Str', args=['6162'])
asked('file', 'tX = Read("note.txt") + sysargv[3]\n', cid='T27', what='two marks joined: the first is the one that is said', files=NOTE, args=['b'])
asked('line', 'load "old.ring"\n' + GIVEN + 'tX = Passed(tG)\n', cid='T28', what='through a function of a .ring file', files={'old.ring': 'func Passed cT\n\treturn "x" + cT\n'}, args=['b'])
STR = ("load \"doors.haro\"\nsEngine = doors'DEFINE ROOT engine AS (VARIABLE \"STZ_ENGINE_DIR\", ALLOWS [load]) RATIONALE \"the engine\"'\n"
       'LoadLib(sEngine.Place("engine", "zig-out/bin/stz_string.dll"))\n')
asked('line', STR + GIVEN + 'nH = StzEngineString(tG)\ntX = StzEngineStringData(nH)\nStzEngineStringFree(nH)\n', cid='T29', engine=True, on='native', args=['b'],
      what="what an engine keeps of it, asked back: the handle carries the mark")
free('T30', "what an engine keeps of the program's own text", STR + GIVEN + 'nO = StzEngineString(tG)\nnH = StzEngineString("own")\ntX = StzEngineStringData(nH)\n', engine=True, on='native', args=['b'])
asked('line', STR + GIVEN + 'nH = StzEngineString("own")\nStzEngineStringAppend(nH, tG)\ntX = StzEngineStringData(nH)\n', cid='T31', engine=True, on='native', args=['b'],
      what="a thing of the engine that is given it later")

# ---- D: each door -----------------------------------------------------------------------------------------------------------------------
for k, (native, arg, call) in enumerate([
        ('Read', 'path', 'Read(tG)'), ('FOpen', 'path', 'FOpen(tG, "r")'), ('FReopen', 'path', 'FReopen(tG, "r", stdin)'), ('Write', 'path', 'Write(tG, "x")'),
        ('FExists', 'path', 'print FExists(tG)'), ('DirExists', 'path', 'print DirExists(tG)'), ('Dir', 'path', 'print Len(Dir(tG))'), ('Remove', 'path', 'Remove(tG)'),
        ('Rename', 'path', 'Rename(tG, "b.txt")'), ('Rename', 'new path', 'Rename("note.txt", tG)'), ('MakeDir', 'path', 'MakeDir(tG)'), ('ChDir', 'path', 'ChDir(tG)'),
        ('GetPathType', 'path', 'print GetPathType(tG)'), ('LoadLib', 'library', 'LoadLib(tG)'), ('SysGet', 'name', 'print SysGet(tG)'),
        ('SysSet', 'name', 'SysSet(tG, "1")'), ('SysUnset', 'name', 'SysUnset(tG)')], 1):
    made = {'D04': ['made.txt'], 'D11': ['made.txt']}.get(f'D{k:02d}')
    kept = {'note.txt': {'is': NOTE['note.txt']}} if native in ('Remove', 'Rename') else None
    case(f'D{k:02d}', f"{native}: its {arg}", GIVEN + caught(call), [door(native, arg, 'line'), 'UNJUDGED_DOOR'], files=NOTE,
         args=['note.txt' if native in ('Remove', 'Read', 'FOpen', 'FExists') else 'made.txt'], absent=made, reads=kept, on='native' if native in ('FReopen', 'LoadLib') else None)
case('D18', 'a door that is refused and not caught ends the program', 'print Read(sysargv[3])\nprint "after"\n', ['Line 1 ' + door('Read', 'path', 'line')], 1, files=NOTE, args=['note.txt'], lacks=['after'])

# ---- P: what a door takes instead -------------------------------------------------------------------------------------------------------
NOTES = "load \"doors.haro\"\nsDoors = doors'DEFINE ROOT notes AS (AT \"notes\", ALLOWS [read, write, list, remove]) RATIONALE \"the notes\"'\n"
case('P01', 'a place judged from it is read', NOTES + 'hNote = sDoors.Place("notes", sysargv[3])\nprint Read(hNote)\n', ['the first note'], args=['one.txt'], files=NOTE, lacks=['UNJUDGED'])
case('P02', 'a place is opened: FOpen reads and writes what its root allows', NOTES + 'hF = FOpen(sDoors.Place("notes", sysargv[3]), "r")\nprint FGets(hF, 50)\nFClose(hF)\n'
     'hF = FOpen(sDoors.Place("notes", "two.txt"), "w")\nFWrite(hF, "second")\nFClose(hF)\n', ['the first note'], args=['one.txt'], files=NOTE, reads={'notes/two.txt': {'is': 'second'}})
case('P03', 'a place under a root that only reads is not opened to be written', "load \"doors.haro\"\nsDoors = doors'DEFINE ROOT notes AS (AT \"notes\", ALLOWS [read]) RATIONALE \"the notes\"'\n" +
     caught('hF = FOpen(sDoors.Place("notes", sysargv[3]), "w")'), ['PLACE_NOT_ALLOWED'], args=['one.txt'], files=NOTE, reads={'notes/one.txt': {'is': NOTE['notes/one.txt']}})
case('P04', 'a place renamed to another place', NOTES + 'Rename(sDoors.Place("notes", sysargv[3]), sDoors.Place("notes", "moved.txt"))\n', [], args=['one.txt'], files=NOTE,
     reads={'notes/moved.txt': {'is': NOTE['notes/one.txt']}}, absent=['notes/one.txt'])
case('P05', "what a place is, asked of it: GetPathType", NOTES + 'print GetPathType(sDoors.Place("notes", sysargv[3]))\n', ['1'], args=['one.txt'], files=NOTE, lacks=['UNJUDGED'])
asked('line', NOTES + 'hNote = sDoors.Place("notes", sysargv[3])\ntX = hNote.Path()\n', cid='P06', what="a place's path as a text is still from outside: the door takes the place", args=['one.txt'], files=NOTE)
case('P07', 'the names of a folder, each judged beneath it', NOTES + 'for v in Dir("notes")\n\tprint Read(sDoors.Place("notes", v[1]))\nend\n', ['the first note'], files=NOTE, lacks=['UNJUDGED'])
case('P08', 'a library is loaded from a place whose root allows load', STR + 'nH = StzEngineString("own")\nprint StzEngineStringData(nH)\n', ['own'], engine=True, on='native')
case('P09', 'and from no other', STR.replace('ALLOWS [load]', 'ALLOWS [read]').replace('LoadLib(', 'try\nLoadLib(') + 'catch e\n\tprint e.Code()\nend\n', ['PLACE_NOT_ALLOWED'], engine=True, on='native')

# ---- R: what runs text ------------------------------------------------------------------------------------------------------------------
case('R01', 'Eval is given it', caught('Eval(sysargv[3])'), [run_('line'), 'UNJUDGED_RUN'], args=['print "ran"'], lacks=['\nran'])
case('R02', 'Eval is given code the program made with it', caught('Eval("print " + tX)', 'tX = Read("note.txt")\n'), [run_('file'), 'UNJUDGED_RUN'], files=NOTE)
case('R03', "Eval of the program's own text", 'tX = "print 1 " + "+ 2"\nEval(tX)\n', ['3'], lacks=['UNJUDGED'])
case('R04', 'a function called by a name that came from outside', caught('call tF()', 'tF = sysargv[3]\n', '\nfunc Hidden\n\tprint "ran"\nend\n'),
     ["Error (UNJUDGED_RUN) : the function to call is named by text that came from the command line -- the program names its functions itself", 'UNJUDGED_RUN'], args=['Hidden'], lacks=['\nran'])
case('R05', "a function called by a name of the program's own", 'tF = "Shown"\ncall tF()\n\nfunc Shown\n\tprint "ran"\nend\n', ['ran'], lacks=['UNJUDGED'])
case('R06', 'an Eval that is refused and not caught ends the program', 'Eval(sysargv[3])\nprint "after"\n', ['Line 1 ' + run_('line')], 1, args=['print 1'], lacks=['after'])
case('R07', 'code that is admitted is judged by the compiler: AdmitCode takes it', 'print AdmitCode(sysargv[3], "given.haro")\n', [], None, args=['print "ran"'], lacks=['UNJUDGED'])

# ---- G: a .ring file reads as it did ----------------------------------------------------------------------------------------------------
case('G01', 'a door of a .ring file', '? read(sysargv[3])\n', ['the first note'], name='main.ring', args=['notes/one.txt'], files=NOTE, lacks=['UNJUDGED'])
case('G02', 'an eval of a .ring file', 'eval(sysargv[3])\n', ['ran'], name='main.ring', args=["see 'ran'"], lacks=['UNJUDGED'])
case('G03', "a .ring function of a .haro program", 'load "old.ring"\nprint Given(sysargv[3])\n', ['the first note'], files=dict(NOTE, **{'old.ring': 'func Given cPath\n\treturn read(cPath)\n'}),
     args=['notes/one.txt'], lacks=['UNJUDGED'])
asked('file', 'load "old.ring"\ntX = Given()\n', cid='G04', what='what a .ring file read is from outside in a .haro file', files=dict(NOTE, **{'old.ring': 'func Given\n\treturn read("note.txt")\n'}))

# ---- H: `unjudged` on a header -----------------------------------------------------------------------------------------------------------
asked('func', 'oX = new Line()\ntX = oX.Told()\n\nclass Line\n\tdef Told unjudged\n\t\treturn "x.txt"\n\tend\nend\n', cid='H01', what='a method')
asked('func', 'vX = Lines()\ntX = vX[2][1]\n\nfunc Lines unjudged\n\treturn ["a", ["b", "c"]]\nend\n', cid='H02', what='a list: each of its texts, however deep')
asked('func', 'tX = Found(1) else ""\n\nfunc Found(iN) maybe unjudged\n\tif iN = 0 return none end\n\treturn "x.txt"\nend\n', cid='H03', what='beside maybe')
case('H04', 'a number it answers is a number', 'print Count() + 1\n\nfunc Count unjudged\n\treturn 2\nend\n', ['3'], lacks=['UNJUDGED'])
asked('file', 'tX = Asked()\n\nfunc Asked unjudged\n\treturn Read("note.txt")\nend\n', cid='H05', what='a text marked already keeps what is said of it', files=NOTE)
case('H06', '`unjudged` is a name everywhere else', 'tUnjudged = "3"\nprint tUnjudged\nprint Unjudged()\n\nfunc Unjudged\n\treturn 4\nend\n', ['3\n4'])
free('H07', 'a list the program keeps is not marked by a function that answers it',
     'tY = Asked()\ntX = $vKept[1]\n\nfunc Asked unjudged\n\treturn $vKept\nend\n', files=None)
cases[-1]['files']['main.haro'] = '$vKept = ["x.txt"]\nvY = Asked()\ntX = $vKept[1]\ntry\n\tprint Read(tX)\ncatch e\n\tprint "code " + e.Code()\nend\n\nfunc Asked unjudged\n\treturn $vKept\nend\n'

# ---- L: the two new ways a root stands --------------------------------------------------------------------------------------------------
VAR = "load \"doors.haro\"\nsDoors = doors'DEFINE ROOT data AS (VARIABLE \"HARO_CASE_V104\", ALLOWS [read, write]) RATIONALE \"where the person keeps them\"'\n"
ARG = "load \"doors.haro\"\nsDoors = doors'DEFINE ROOT out AS (ARGUMENT 1, ALLOWS [read, write]) RATIONALE \"the folder the person names first\"'\n"
case('L01', 'a root stands where a variable says', VAR + 'print Read(sDoors.Place("data", "one.txt"))\n', ['the first note'], files=NOTE, env={'HARO_CASE_V104': 'notes'})
case('L02', 'a variable that is not set names no folder', VAR + caught('print Read(sDoors.Place("data", "one.txt"))'),
     ['Error (ROOT_UNSET) : the root `data` stands where the variable HARO_CASE_V104 says, and it is not set', 'ROOT_UNSET'], files=NOTE)
case('L03', 'a root stands where an argument of the command line says', ARG + 'Write(sDoors.Place("out", "two.txt"), "second")\n', [], files=NOTE, args=['notes'], reads={'notes/two.txt': {'is': 'second'}})
case('L04', 'an argument that is not given names no folder', ARG + caught('print Read(sDoors.Place("out", "one.txt"))'),
     ['Error (ROOT_UNSET) : the root `out` stands where the argument 1 of the command line says, and it is not given', 'ROOT_UNSET'], files=NOTE)
case('L05', 'it is a root as another: what leaves it is refused', ARG + caught('print Read(sDoors.Place("out", "../note.txt"))'), ['PLACE_ESCAPES'], files=NOTE, args=['notes'])
for k, (text, code) in enumerate([("DEFINE ROOT a AS (AT \"x\", VARIABLE \"X\", ALLOWS [read])", 'ROOT_TWICE'), ("DEFINE ROOT a AS (VARIABLE \"X\", ARGUMENT 1, ALLOWS [read])", 'ROOT_TWICE'),
                                  ("DEFINE ROOT a AS (ANYWHERE yes, ARGUMENT 1)", 'ROOT_TWICE'), ("DEFINE ROOT a AS (ALLOWS [read])", 'ROOT_NOWHERE'),
                                  ("DEFINE ROOT a AS (ARGUMENT 0, ALLOWS [read])", 'ROOT_ARGUMENT')], 6):
    case(f'L{k:02d}', f'the court of doors: {code}, {text[14:60]}', f"load \"doors.haro\"\nsDoors = doors'{text} RATIONALE \"x\"'\nprint \"ran\"\n", [code], 1, lacks=['\nran'])

# ---- C: what `haro check` names ---------------------------------------------------------------------------------------------------------
CHECK = [
    ('C01', 'a door given it at the call', 'print Read(sysargv[3])\n', [door('Read', 'path', 'line')], 1),
    ('C02', 'a door given a name that holds it', 'tP = sysargv[3]\nprint Read("x/" + tP)\n', [door('Read', 'path', 'line')], 1),
    ('C03', 'Eval', 'tC = Read("note.txt")\nEval(tC)\n', [run_('file')], 1),
    ('C04', 'through built-ins and a loop', 'tA = Trim(Lower(SysGet("X")))\nfor i = 1 to 2\n\tRemove(tA)\nend\n', [door('Remove', 'path', 'env')], 1),
    ('C05', 'a name given another value is free again', 'tP = sysargv[3]\nprint tP\ntP = "note.txt"\nprint Read(tP)\n', [], 0),
    ('C06', 'a number made from it', 'iN = Integer(sysargv[3])\nprint Read(String(iN))\n', [], 0),
    ('C07', 'a place judged from it', NOTES + 'print Read(sDoors.Place("notes", sysargv[3]))\n', [], 0),
    ('C08', 'a name given it on one path only is not said, since the run may not meet it', 'tP = "a"\nif Len(sysargv) > 2 tP = sysargv[3] end\nprint Read(tP)\n', [], 0),
    ('C09', 'the same program in a .ring file', None, [], 0),
    ('C10', 'the answer of a function declared unjudged', 'print Read(Asked())\n\nfunc Asked unjudged\n\treturn "x"\nend\n', [door('Read', 'path', 'func')], 1)]
for cid, what, text, has, rc in CHECK:
    name = 'main.haro' if text else 'main.ring'
    case(cid, 'check: ' + what, text or '? read(sysargv[3])\n', [h.replace('Error (', '').split(') : ')[1] for h in has] + (['haro/unjudged'] if has else ['0 error']), rc, files=NOTE,
         name=name, runs=[['check', name]], lacks=None if has else ['haro/unjudged'])

# ---- written after the code, while its protections were switched off in turn -------------------------------------------------------------
OWN_FILE = "a file is named here and no root judged it: declare a ROOT, and sDoors.Place(root, text) is the place"
for k, (what, line, has) in enumerate([
        ("called", 'print Read(HaroNamed(sysargv[3], ["read"]))', [OWN_FILE]),
        ("called in an Eval's text", "tX = sysargv[3]\nEval('print Read(HaroNamed(tX, [\"read\"]))')", [OWN_FILE]),
        ("called by its name", 'tF = "HaroNamed"\nhX = call tF(sysargv[3], ["read"])\nprint Read(hX)', ["Error (HARO_OWN_PLACE) : " + OWN_FILE])], 10):
    case(f'P{k}', "HaroNamed, which makes a place for Haro's own courts from a file a person names, is theirs alone: " + what, NOTES + line + '\n', has, 1, files=NOTE,
         args=['note.txt'], lacks=['notes/one.txt'])
case('R08', 'the name of a function, in a .ring file', 'cF = sysargv[3]\ncall cF()\nfunc Shown\n\t? "ran"\n', ['ran'], name='main.ring', args=['Shown'], lacks=['UNJUDGED'])
case('L11', 'the court of doors: ROOT_TWICE, AS (AT "x", ARGUMENT 1)', "load \"doors.haro\"\nsDoors = doors'DEFINE ROOT a AS (AT \"x\", ARGUMENT 1, ALLOWS [read]) RATIONALE \"x\"'\nprint \"ran\"\n",
     ['ROOT_TWICE'], 1, lacks=['\nran'])
case('L12', 'the court of doors: ROOT_TWICE, AS (ANYWHERE yes, VARIABLE "X")', "load \"doors.haro\"\nsDoors = doors'DEFINE ROOT a AS (ANYWHERE yes, VARIABLE \"X\") RATIONALE \"x\"'\nprint \"ran\"\n",
     ['ROOT_TWICE'], 1, lacks=['\nran'])
CRLF = chr(13) + chr(10)
asked('web', "iOn = rpp_http_listen(Integer(sysargv[3]))\niGot = rpp_http_next(20000)\ntX = rpp_http_path()\nprint tX\n", cid='S13', what='what a web request asks for', args=['{port}'], on='native')
cases[-1]['request'] = 'GET /note.txt HTTP/1.1' + CRLF + 'Host: x' + CRLF + CRLF
cases[-1]['has'].insert(0, '/note.txt')
asked('line', NOTES + "try\n\tMakeDir(sDoors.Place(\"notes\", sysargv[3]))\ncatch e\n\ttX = e.Message()\nend\n", cid='T32', what="what a built-in's refusal repeats of it", args=['one.txt/x'], files=NOTE)
asked('file', 'load "old.ring"\ntX = Mixed("abc.txt", Read("note.txt"))\n', cid='G05', what='a letter of it that a .ring file writes into a text', files=dict(NOTE, **{'old.ring': 'func Mixed cText, cFrom\n\tcText[1] = cFrom[1]\n\treturn cText\n'}))
INNER = """DEFINE LANGUAGE inner AS (VERSION "1.0", GRAMMAR "1.0", COURT "note.txt", EXTENSION ".inner") RATIONALE "x"
DEFINE DECLARATION thing AS (VERB "THING", SEATS [kind: name]) RATIONALE "x"
"""
OUTER = """DEFINE LANGUAGE outer AS (VERSION "1.0", GRAMMAR "1.0", COURT "note.txt", EXTENSION ".outer") RATIONALE "x"
DEFINE SENTENCE inner_file AS (OF "inner.haro", MESSAGE "MEMBER {name} names {value}, which cannot be read", REFUSED "MEMBER {name} is refused: {why}") RATIONALE "x"
DEFINE DECLARATION member AS (VERB "MEMBER", SEATS [declaration: inner_file]) RATIONALE "x"
"""
MEMBER = {'note.txt': 'DEFINE MEMBER one AS (DECLARATION "one.inner") RATIONALE "x"\n', 'one.inner': 'DEFINE THING a AS (KIND lamp) RATIONALE "x"\n', 'inner.haro': INNER, 'outer.haro': OUTER}
case('P13', "a sentence from outside that names another file: the court a program loaded reads none it names", 'load "outer.haro"\n' +
     caught('sOne = outer.Judge(Read("note.txt"))\nprint "judged"'), ["came from a file, and no root judged it", 'UNJUDGED_DOOR'], files=MEMBER, lacks=['judged\n'])
case('P14', "and reads the one that the program's own sentence names", 'load "outer.haro"\nsOne = outer.Judge(\'' + MEMBER['note.txt'].strip() + '\')\nprint "judged"\n', ['judged'], files=MEMBER)
case('P15', "a program that holds Haro's libraries twice, its own copies and Haro's: a place of either is a place", 'load "judge_lib.haro"\nload "place_lib.haro"\n' + NOTES +
     'print Read(HaroNamed(sysargv[3], ["read"]))\nprint Len(Read(sDoors.Place("notes", "one.txt")))\n', ['the first note', '\n15'], args=['notes/one.txt'], files=NOTE,
     copies=['judge_lib.haro', 'place_lib.haro'], lacks=['UNJUDGED', 'Bad parameter'], on='native')
LINES = open(os.path.join(HERE, 'lines.haro'), encoding='utf-8').read()
case('C11', 'check: a file of every shape (lines.haro), each line that ends with `# yes` and no other', LINES, ['haro/unjudged'], 1, runs=[['check', 'main.haro']],
     lines=[i for i, t in enumerate(LINES.split('\n'), 1) if t.endswith('# yes')])

for c in cases:
    # a declaration's load asks for a second program, the forge: the browser build has a page for it, and the shim of these cases has none
    if 'load "doors' in str(c['files']) .replace("\\'", "'") or 'signal.haro' in c['files'] or 'outer.haro' in c['files']:
        c['on'] = 'native'
    # and it holds no reader of .ring files (D116)
    if any(f.endswith('.ring') for f in c['files']):
        c['on'] = 'native'
ids = [c['id'] for c in cases]
assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]
json.dump({'version': '0.104', 'task': 'HARO-UNJUDGED-01', 'law': 'D55 (h), D87, D88 (a); doc/DOORS.md 3.7', 'cases': cases},
          open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(len(cases), 'cases')
