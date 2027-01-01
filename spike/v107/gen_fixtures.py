"""Haro v0.107 (D124 (a) to (c); doc/DOORS.md rung 7): a test gives a program a folder in place of a root. The fixtures, written before any code.

    haro --standins day.standins prog.haro

    DEFINE ROOT data AS (AT "tests/day1") RATIONALE "what this test lets the program read"

The program says `DEFINE ROOT data AS (AT "data", ALLOWS [read, write])` among its doors, and every place beneath `data` is a place beneath `tests/day1`
in this run: the same doors open it, the same refusals hold it, and what may be done there is what the program's own root allows. A variable or an
argument that would say where the root stands is not asked. The program's own folder is not touched.

The run says it on its standard error before the program begins, and when it ends, whatever way it ends, it says what was reached outside:

    stand-in: ROOT data AT "tests/day1"
    stand-in: reached outside: Read "notes.txt", line 9 of main.haro
    stand-in: reached outside: ROOT logs by Write, line 12 of main.haro
    stand-in: ROOT pictures was never asked for

F the folder, A a root that an argument or a variable names, C a command, S what the run says, N a file refused, P the program cannot ask, K what is kept.

  python spike/v107/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
DAY = 'day.standins'
TREE = {'data/a.txt': 'real', 'data/only-real.txt': 'real', 'tests/day1/a.txt': 'given', 'tests/day1/sub/b.txt': 'given below'}
ROOTS = 'DEFINE ROOT data AS (AT "data", ALLOWS [read, write, list, remove]) RATIONALE "The program\'s data"'
PLACE = '$sDoors = sDoors\nfunc At(ptText) of place\n\treturn $sDoors.Place("data", ptText)\nend\n'


def root(name='data', at='tests/day1'):
    return f'DEFINE ROOT {name} AS (AT "{at}") RATIONALE "A test"\n'


def line(name='data', at='tests/day1', there=True):
    return f'stand-in: ROOT {name} AT "{at}"' + ('' if there else ', where no folder is yet') + '\n'


def out(*reached):
    return ''.join(f'stand-in: reached outside: {r}\n' for r in reached)


UNASKED = 'stand-in: ROOT data was never asked for\n'


def doors(declared=ROOTS):
    # a literal between single quotes holds no such quote
    return 'load "doors.haro"\nsDoors = doors\'' + declared.replace("'", '') + "'\n"


def case(id, what, program, says, notes=None, given=None, exit=0, files=None, runs=None, name='main.haro', tree=TREE, **more):
    """`says` and `notes`: what the last run writes on its standard output and on its standard error, whole; None is not asked"""
    given = root() if given is None else given
    f = {name: program, **(tree or {}), **(files or {}), **({DAY: given} if given else {})}
    c = {'id': id, 'what': what, 'files': f, 'runs': runs or [(['--standins', DAY] if given else []) + [name]], 'out': says,
         'err': line() if notes is None and given else notes or '', 'exit': exit}
    if notes is False:
        c['err'] = None
    cases.append({**c, **more})


case('F01', 'a place beneath the root is a place beneath the folder that stands in', doors() + 'print Read(sDoors.Place("data", "a.txt"))\nprint Read(sDoors.Place("data", "sub/b.txt"))\n', 'given\ngiven below\n')
case('F02', 'what is written goes there, and the program\'s own folder is as it was', doors() + 'Write(sDoors.Place("data", "a.txt"), "new")\nWrite(sDoors.Place("data", "c.txt"), "made")\n', '',
     after={'tests/day1/a.txt': 'new', 'tests/day1/c.txt': 'made', 'data/a.txt': 'real', 'data/c.txt': None})
case('F03', 'every door of a file goes there', doors() + PLACE + '''print FExists(At("a.txt"))
print FExists(At("only-real.txt"))
print DirExists(At("sub"))
print Len(Dir(At(".")))
Rename(At("a.txt"), At("z.txt"))
MakeDir(At("new/deep"))
hF = FOpen(At("new/deep/f.txt"), "w")
FWrite(hF, "line")
FClose(hF)
Remove(At("sub/b.txt"))
''', 'true\nfalse\ntrue\n2\n', after={'tests/day1/z.txt': 'given', 'tests/day1/a.txt': None, 'tests/day1/new/deep/f.txt': 'line', 'tests/day1/sub/b.txt': None, 'data/a.txt': 'real', 'data/new/deep/f.txt': None})
case('F04', 'a place says where it stands, which is where the door opens', doors() + 'print sDoors.Place("data", "sub/b.txt").Path()\n', 'tests/day1/sub/b.txt\n')
case('F05', 'what may be done there is what the program\'s root allows', doors('DEFINE ROOT data AS (AT "data", ALLOWS [read]) RATIONALE "x"') + 'print Read(sDoors.Place("data", "a.txt"))\ntry\n\tWrite(sDoors.Place("data", "a.txt"), "new")\ncatch e\n\tprint e.Message()\nend\n',
     'given\nError (PLACE_NOT_ALLOWED) : the root `data` does not allow write\n', after={'tests/day1/a.txt': 'given', 'data/a.txt': 'real'})
case('F06', 'a path that leaves it is refused, in the same words', doors() + 'try\n\tprint Read(sDoors.Place("data", "../../data/a.txt"))\ncatch e\n\tprint e.Message()\nend\n', 'Error (PLACE_ESCAPES) : `../../data/a.txt` leaves the root `data`\n')
case('F07', 'so is a link that leads out of it', doors() + 'try\n\tprint Read(sDoors.Place("data", "way_out/a.txt"))\ncatch e\n\tprint e.Code()\nend\n', 'PLACE_ESCAPES\n', link=['tests/day1/way_out', 'data'])
case('F08', 'a root whose folder is a path in full', doors() + 'print Read(sDoors.Place("data", "a.txt"))\n', 'given\n', line(at='<case>/tests/day1'), root(at='<case>/tests/day1'))
case('F09', 'a folder named with the strokes of Windows, and one at its end', doors() + 'print Read(sDoors.Place("data", "a.txt"))\nprint sDoors.Place("data", "a.txt").Path()\n', 'given\ntests/day1/a.txt\n', line(at='tests\\day1\\'), root(at='tests\\day1\\'), on='windows')
case('F10', 'a folder that is not there yet: the run says so, and the program makes it', doors() + 'print FExists(sDoors.Place("data", "a.txt"))\nMakeDir(sDoors.Place("data", "."))\nWrite(sDoors.Place("data", "a.txt"), "first")\n', 'false\n', line(at='tests/none', there=False), root(at='tests/none'),
     after={'tests/none/a.txt': 'first', 'data/a.txt': 'real'})
case('F11', 'a file stands where the folder should: no folder is there', doors() + 'print FExists(sDoors.Place("data", "x"))\n', 'false\n', line(at='data/a.txt', there=False), root(at='data/a.txt'))
TWO = ROOTS + '\nDEFINE ROOT logs AS (AT "logs", ALLOWS [read, write]) RATIONALE "x"'
case('F12', 'two roots, a folder for each', doors(TWO) + 'print Read(sDoors.Place("data", "a.txt"))\nWrite(sDoors.Place("logs", "l.txt"), "said")\n', 'given\n', line() + line('logs', 'tests/day1/sub'), root() + root('logs', 'tests/day1/sub'),
     after={'tests/day1/sub/l.txt': 'said', 'logs/l.txt': None})
case('F13', 'a clock and a folder', doors() + 'print Date()\nprint Read(sDoors.Place("data", "a.txt"))\n', '05/05/1999\ngiven\n', 'stand-in: CLOCK day AT "1999-05-05 00:00:00 UTC", OFFSET 0, STEP 0\n' + line(),
     'DEFINE CLOCK day AS (AT "1999-05-05 00:00:00 UTC") RATIONALE "A test"\n' + root())
case('F14', 'in an Eval, in a function of a library, and in the doors a library declares', 'load "lib.haro"\n' + doors() + 'Eval(\'print Read(sDoors.Place("data", "a.txt"))\')\nprint Theirs()\n', 'given\ngiven below\n',
     files={'lib.haro': 'load "doors.haro"\n$sLibDoors = doors\'DEFINE ROOT data AS (AT "elsewhere") RATIONALE "x"\'\nfunc Theirs\n\treturn Read($sLibDoors.Place("data", "sub/b.txt"))\nend\n'})
case('F15', 'doors that are judged as the program runs', 'load "doors.haro"\ntRoot = "data"\nsDoors = doors.Judge(\'DEFINE ROOT \' + tRoot + \' AS (AT "data") RATIONALE "x"\')\nprint Read(sDoors.Place("data", "a.txt"))\n', 'given\n')
case('F16', 'a name whose only difference is a letter is another root', doors('DEFINE ROOT data2 AS (AT "data") RATIONALE "x"') + 'print Read(sDoors.Place("data2", "a.txt"))\n', 'real\n', line() + out('ROOT data2 by Read, line 3 of main.haro') + UNASKED)
case('F17', 'a .ring file that calls a library of Haro', 'load "lib.haro"\n? Theirs()\n', 'given\n', name='main.ring', files={'lib.haro': doors() + '$sDoors = sDoors\nfunc Theirs\n\treturn Read($sDoors.Place("data", "a.txt"))\nend\n'})
case('F18', 'a folder whose name holds a blank, a letter with an accent and a sign of a shell', doors() + 'print Read(sDoors.Place("data", "a.txt"))\n', 'there\n', line(at='tests/jour é & 1'), root(at='tests/jour é & 1'), files={'tests/jour é & 1/a.txt': 'there'})

NAMED = 'DEFINE ROOT data AS (VARIABLE "HARO_CASE_DATA", ALLOWS [read]) RATIONALE "x"'
case('A01', 'a root that a variable names, which is not set', doors(NAMED) + 'print Read(sDoors.Place("data", "a.txt"))\n', 'given\n')
case('A02', 'and one that is set: the folder that stands in is the one', doors(NAMED) + 'print Read(sDoors.Place("data", "a.txt"))\n', 'given\n', env={'HARO_CASE_DATA': 'data'})
case('A03', 'a root that an argument names, which is not given', doors('DEFINE ROOT data AS (ARGUMENT 1) RATIONALE "x"') + 'print Read(sDoors.Place("data", "a.txt"))\n', 'given\n')
ANY = 'DEFINE ROOT data AS (ANYWHERE yes) RATIONALE "x"'
case('A04', 'a root that is ANYWHERE has no folder that another stands in for', doors(ANY) + 'print Read(sDoors.Place("data", "data/a.txt"))\n', None, None, exit=1, has=['Error (STANDIN_ANYWHERE) : the root `data` says ANYWHERE, and has no folder that another stands in for: the run names its files itself'],
     lacks=['real'])
cases[-1]['err'] = line()
case('A05', 'an unset variable is refused as it was, without a stand-in', doors(NAMED) + 'print Read(sDoors.Place("data", "a.txt"))\n', None, '', '', exit=1, has=['ROOT_UNSET'])

CHILD = '''
DEFINE ROOT here AS (AT ".", ALLOWS [read, load]) RATIONALE "The folder of the program"
DEFINE COMMAND other AS (ITSELF yes, TAKES [place, place], IN data) RATIONALE "Another program"
DEFINE COMMAND plain AS (ITSELF yes, TAKES [place, place]) RATIONALE "Another program"'''
case('C01', 'a command that stands in the root stands in the folder, and a place it is given is a path of it', doors(ROOTS + CHILD) + 'rRun = sDoors.Invocation("other", [sDoors.Place("here", "child.haro"), sDoors.Place("data", "a.txt")]).Run()\nprint rRun.tOutput\n',
     'day1\ngiven\n', files={'child.haro': 'tAll = CurrentDir()\nprint Right(tAll, 4)\n' + doors(ANY) + 'print Read(sDoors.Place("data", SysArgv[3]))\n'})
case('C02', 'and one that stands where the program does', doors(ROOTS + CHILD) + 'rRun = sDoors.Invocation("plain", [sDoors.Place("here", "child.haro"), sDoors.Place("data", "a.txt")]).Run()\nprint rRun.tOutput\n',
     'tests/day1/a.txt\n', files={'child.haro': 'print SysArgv[3]\n'})
case('C03', 'a run that reads its input from a place reads it there', doors(ROOTS + CHILD) + 'rRun = sDoors.Invocation("plain", [sDoors.Place("here", "child.haro"), sDoors.Place("data", "a.txt")]).RunReading(sDoors.Place("data", "a.txt"))\nprint rRun.tOutput\n', 'given\n',
     files={'child.haro': 'print FGets(stdin, 80)\n'})
case('C04', 'a program started by this one has its own doors, and no stand-in', doors(ROOTS + CHILD) + 'rRun = sDoors.Invocation("plain", [sDoors.Place("here", "child.haro"), sDoors.Place("data", "a.txt")]).Run()\nprint rRun.tOutput\n', 'real\n',
     files={'child.haro': doors() + 'print Read(sDoors.Place("data", "a.txt"))\n'})
case('C05', 'a run that reads its input from a root with no stand-in: the line that asked it is said', doors(ROOTS + CHILD) + 'rRun = sDoors.Invocation("plain", [sDoors.Place("here", "child.haro"), sDoors.Place("data", "a.txt")]).RunReading(sDoors.Place("here", "data/a.txt"))\nprint rRun.tOutput\n', 'real\n',
     line() + out('ROOT here by RunReading, line 6 of main.haro'), files={'child.haro': 'print FGets(stdin, 80)\n'})

READS = 'print Read("data/a.txt")\n'
case('S01', 'a path that the program wrote itself goes where it says, and the run says so when it ends', doors() + 'print Read(sDoors.Place("data", "a.txt"))\n' + READS, 'given\nreal\n', line() + out('Read "data/a.txt", line 4 of main.haro'))
case('S02', 'a root with no stand-in, by each door and line that reached it', doors(TWO) + 'print Read(sDoors.Place("data", "a.txt"))\nWrite(sDoors.Place("logs", "l.txt"), "said")\nprint Read(sDoors.Place("logs", "l.txt"))\n', 'given\nsaid\n',
     line() + out('ROOT logs by Write, line 5 of main.haro', 'ROOT logs by Read, line 6 of main.haro'), files={'logs/l.txt': ''})
case('S03', 'a line that reaches outside a thousand times is said once, with the first path', doors() + 'iSum = 0\nfor i = 1 to 1000\n\tif FExists("none" + String(i)) iSum++ end\nend\nprint iSum\nprint FExists(sDoors.Place("data", "a.txt"))\n', '0\ntrue\n', line() + out('FExists "none1", line 5 of main.haro'))
case('S04', 'a run that ends by an error says it', doors() + READS + 'print Read(sDoors.Place("data", "a.txt"))\nprint 1 / 0\n', "real\ngiven\n\nLine 5 Error (R1) : Can't divide by zero \nin file main.haro ", line() + out('Read "data/a.txt", line 3 of main.haro'), exit=1)
case('S05', 'and one that raises', doors() + READS + 'Raise("enough")\n', None, line() + out('Read "data/a.txt", line 3 of main.haro') + UNASKED, exit=1, has=['enough'])
case('S06', 'and one that ends by Shutdown, with its number', doors() + READS + 'Shutdown(3)\n', 'real\n', line() + out('Read "data/a.txt", line 3 of main.haro') + UNASKED, exit=3)
case('S07', 'and one that says Bye', doors() + READS + 'bye\n', 'real\n', line() + out('Read "data/a.txt", line 3 of main.haro') + UNASKED)
case('S08', 'and one that spends its steps', doors() + READS + 'while true\nend\n', None, line() + out('Read "data/a.txt", line 3 of main.haro') + UNASKED, exit=1, has=['STEP_LIMIT'],
     runs=[['--standins', DAY, '--steps', '2000000', 'main.haro']])
case('S09', 'a clock alone asks nothing of the files', doors() + READS, 'real\n', 'stand-in: CLOCK day AT "1999-05-05 00:00:00 UTC", OFFSET 0, STEP 0\n', 'DEFINE CLOCK day AS (AT "1999-05-05 00:00:00 UTC") RATIONALE "A test"\n')
case('S10', 'twenty lines at most, and how many more', doors() + 'print FExists(sDoors.Place("data", "a.txt"))\n' + ''.join(f'FExists("n{i}")\n' for i in range(1, 24)), 'true\n',
     line() + out(*[f'FExists "n{i}", line {i + 3} of main.haro' for i in range(1, 21)]) + 'stand-in: reached outside: 3 more lines of the program\n')
case('S11', 'a program that declares no doors reaches everything outside', READS, 'real\n', line() + out('Read "data/a.txt", line 1 of main.haro') + UNASKED)
case('S12', 'in a library, its file is named', 'load "lib.haro"\nprint Theirs()\n', 'real\n', line() + out('Read "data/a.txt", line 2 of <case>/lib.haro') + UNASKED, files={'lib.haro': 'func Theirs\n\treturn Read("data/a.txt")\nend\n'})
case('S13', 'both paths of a Rename', doors() + 'Rename("data/a.txt", "data/b.txt")\nprint FExists(sDoors.Place("data", "a.txt"))\n', 'true\n', line() + out('Rename "data/a.txt", line 3 of main.haro', 'Rename "data/b.txt", line 3 of main.haro'))
case('S14', 'the variables of the environment are no file', doors() + 'print SysGet("HARO_CASE_NONE") = ""\nprint FExists(sDoors.Place("data", "a.txt"))\n', 'true\ntrue\n')
case('S15', 'what a caught refusal stopped was not reached', doors('DEFINE ROOT data AS (AT "data", ALLOWS [read]) RATIONALE "x"\nDEFINE ROOT logs AS (AT "logs", ALLOWS [read]) RATIONALE "x"')
     + 'print FExists(sDoors.Place("data", "a.txt"))\ntry\n\tWrite(sDoors.Place("logs", "a.txt"), "x")\ncatch e\n\tprint e.Code()\nend\n', 'true\nPLACE_NOT_ALLOWED\n')
case('S16', 'a path that holds the end of a line is said on one', doors() + 'print FExists("a" + Char(10) + "b")\nprint FExists(sDoors.Place("data", "a.txt"))\n', 'false\ntrue\n', line() + out('FExists "a?b", line 3 of main.haro'))


def refused(why):
    return f'haro --standins: {DAY} is refused, and nothing ran -- {why}\n'


def no(id, what, text, why=None, **more):
    case(id, what, 'print 1\n', '', refused(why) if why else False, text, exit=2, **more)


no('N01', 'a root with no folder', 'DEFINE ROOT data AS () RATIONALE "A test"\n', 'REQUIRED: AT is required on ROOT data')
no('N02', 'an empty one', root(at=''), 'STANDIN_FOLDER: ROOT data stands AT "", and a folder is named by a text with no sign of control in it')
no('N03', 'what it allows is no word of a stand-in: the program\'s root says it', 'DEFINE ROOT data AS (AT "x", ALLOWS [read]) RATIONALE "A test"\n', "UNKNOWN_CLAUSE: Unknown clause 'ALLOWS' for ROOT: allowed are AT")
no('N04', 'two folders for one root', root() + root(at='data'), "DUPLICATE_NAME: 'data' is already declared (line 1); one namespace, no duplicates")
no('N05', 'a tab in its name', root(at='a\tb'), 'STANDIN_FOLDER: ROOT data stands AT "a?b", and a folder is named by a text with no sign of control in it')
no('N06', 'two clocks, among folders', root() + ''.join(f'DEFINE CLOCK {n} AS (AT "2026-01-01 00:00:00 UTC") RATIONALE "x"\n' for n in ('one', 'two')), 'STANDIN_TWICE: it declares two clocks, one and two, and a run has one')
no('N07', 'a second declaration that is wrong, after one that is right', root() + 'DEFINE CLOCK one AS (AT "yesterday") RATIONALE "x"\n', 'CLOCK_AT: CLOCK one stands AT "yesterday", and an instant is written 2026-01-01 00:00:00 UTC, in the years 1900 to 9999')
no('N08', 'a root that a variable names: a stand-in is a folder, said', 'DEFINE ROOT data AS (VARIABLE "X") RATIONALE "A test"\n', "UNKNOWN_CLAUSE: Unknown clause 'VARIABLE' for ROOT: allowed are AT")
no('N09', 'a tab in the instant of a clock, and the refusal is whole', 'DEFINE CLOCK one AS (AT "2026\t") RATIONALE "x"\n', 'CLOCK_AT: CLOCK one stands AT "2026?", and an instant is written 2026-01-01 00:00:00 UTC, in the years 1900 to 9999')

OWN = 'what stands in for a root is asked by the judge of places alone'
case('P01', 'a program that asks is refused when it is compiled', doors() + 'print HaroStandsIn()\n', None, False, exit=1, has=[OWN])
case('P02', 'so is one that asks by the name in a text', doors() + 'cAsk = "HaroStandsIn"\nprint call cAsk()\n'.replace('cAsk', 'tAsk'), None, False, exit=1, has=[OWN])
case('P03', 'and in an Eval', doors() + 'Eval("print HaroStandsIn()")\n', None, False, exit=1, has=[OWN])
case('P04', 'a test written in Haro judges the text, and its own doors are its own', 'load "standins.haro"\n' + doors() + 'sDay = standins\'DEFINE ROOT data AS (AT "tests/day1") RATIONALE "A test"\'\nprint sDay.Text()\nprint Read(sDoors.Place("data", "a.txt"))\n',
     'DEFINE ROOT data AS (AT "tests/day1") RATIONALE "A test"\nreal\n', '', '')

READ = doors() + 'print Read(sDoors.Place("data", "a.txt"))\n'
KEPT = {'HARO_NOIMAGE': None}
case('K01', 'a program kept from a run with a stand-in has none in a run without', READ, 'real\n', '', runs=[['--standins', DAY, 'main.haro'], ['main.haro']], env=KEPT)
case('K02', 'and the other way', READ, 'given\n', runs=[['main.haro'], ['--standins', DAY, 'main.haro']], env=KEPT)
case('K03', 'on a library that is kept', 'load "lib.haro"\nprint Theirs()\n', 'given\n', runs=[['prefix', 'lib.haro'], ['--standins', DAY, 'main.haro']], env=KEPT,
     files={'lib.haro': doors() + '$sDoors = sDoors\nfunc Theirs\n\treturn Read($sDoors.Place("data", "a.txt"))\nend\n'})
case('K04', 'without a stand-in nothing is said and nothing changes', READ + READS, 'real\nreal\n', '', '')
case('K05', 'a program that holds its own copy of the judge of places: the folder stands in there too', 'load "judge_lib.haro"\n' + READ, 'given\n', copies=['judge_lib.haro'])

fx = {'version': '0.107', 'task': 'HARO-STANDINROOT-01', 'law': __doc__.strip().split('\n')[0], 'cases': cases}
with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(fx, f, indent=1, ensure_ascii=False)
    f.write('\n')
print(len(cases), 'cases')
