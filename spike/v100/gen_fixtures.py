"""Writes v100/fixtures.json: the cases of the rung in which a page holds a whole Haro program (D128). Written before the code.

A case names where it runs (`on`): `desk` is haro.exe and its checked build, `page` is haro.wasm held by vm/wasm/haro-web.js, the file
a web page loads, and `plain` is haro.wasm under a host that answers nothing (vm/wasm/run.mjs). Every place a case runs in must give
the same bytes, and `prints`, `pages`, `exit` where the case states them. On the desk a page is asked for and its form sent over HTTP.
`answers` is what the visitor gives, in order: a form, a line typed, or the end of the input. {PORT} is a free port on the desk.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'engine'))
import build_web  # noqa: E402
C = []


def case(id, what, files, on, **k):
    C.append(dict(id=id, what=what, files=files, on=on, **k))


def main(text):
    return {'main.haro': text}


DP = ['desk', 'page']

# ---- P: a program waits in a page
case('P01', 'a program shows a page, waits for its form, reads it and goes on; the page it ends on is shown and the program runs to its end',
     main('WebServe({PORT})\nvForm = WebWait("<form method=post><input name=who><button name=do value=greet>Greet</button></form>")\n'
          'print "hello " + vForm[1][2]\nprint vForm[2][1] + " is " + vForm[2][2]\nWebBye("<p>Hello " + vForm[1][2] + "</p>")\nprint "done"\n'),
     DP, answers=[{'form': 'who=Ada&do=greet'}],
     pages=['<form method=post><input name=who><button name=do value=greet>Greet</button></form>', '<p>Hello Ada</p>'],
     prints='hello Ada\ndo is greet\ndone\n', exit=0)
case('P02', 'what the program holds stands across each wait: an object, a loop, a local, and a try whose finally runs once a turn',
     main('class Till\n\tiTotal = 0\n\tdef Ask(ptLabel)\n\t\tvForm = WebWait("<p>" + ptLabel + ", " + String(iTotal) + "</p>")\n'
          '\t\tiTotal += Number(vForm[1][2])\n\t\treturn iTotal\n\tend\nend\n\nfunc Turns(poTill)\n\tiSum = 0\n\tfor i = 1 to 3\n\t\ttry\n'
          '\t\t\tiSum += poTill.Ask("turn " + String(i))\n\t\tfinally\n\t\t\tprint "turn " + String(i) + " is over"\n\t\tend\n\tend\n\treturn iSum\nend\n\n'
          'WebServe({PORT})\nprint Turns(new Till)\nWebDone()\n'),
     DP, answers=[{'form': 'n=5'}, {'form': 'n=7'}, {'form': 'n=1'}],
     pages=['<p>turn 1, 0</p>', '<p>turn 2, 5</p>', '<p>turn 3, 12</p>'], seen=['', 'turn 1 is over\n', 'turn 1 is over\nturn 2 is over\n'],
     prints='turn 1 is over\nturn 2 is over\nturn 3 is over\n30\n', exit=0)
case('P03', 'a form is read as a browser writes it: accents, a plus, a percent sign, an ampersand, an empty value, one name twice, in order',
     main('WebServe({PORT})\nfor vPair in WebWait("<p>form</p>")\n\tprint vPair[1] + "=[" + vPair[2] + "]"\nend\nWebDone()\n'),
     DP, answers=[{'form': 'nom=caf%C3%A9+cr%C3%A8me&a=1%2B1&b=50%25&c=x%26y&d=&a=2'}],
     pages=['<p>form</p>'], prints='nom=[café crème]\na=[1+1]\nb=[50%]\nc=[x&y]\nd=[]\na=[2]\n', exit=0)
case('P04', 'an error raised after a wait lands where it would have: in the try that stands around it, then, uncaught, at its line, and the program ends with 1',
     main('WebServe({PORT})\ntry\n\tvForm = WebWait("<p>one</p>")\n\tRaise("refused " + vForm[1][2])\ncatch eWhy\n\tprint eWhy.Message()\nend\n'
          'vForm = WebWait("<p>two</p>")\nprint vForm[9]\nprint "never"\n'),
     DP, answers=[{'form': 'n=5'}, {'form': 'n=7'}], pages=['<p>one</p>', '<p>two</p>'], has=['refused 5\n', 'Line 9 '], lacks=['never'], exit=1)
case('P05', 'three thousand waits, one after another: a wait leaves nothing behind it',
     main('iSum = 0\nWebServe({PORT})\nfor i = 1 to 3000\n\tvForm = WebWait("<p>" + String(i) + "</p>")\n\tiSum += Number(vForm[1][2])\nend\nprint iSum\n'),
     ['page'], answers=[{'form': 'n=2', 'times': 3000}], page_count=3000, prints='6000\n', exit=0)
case('P06', 'under a host that shows no page, WebWait answers an empty list at once, as before this rung',
     main('print WebServe({PORT})\nprint Len(WebWait("<p>x</p>"))\nprint "end"\n'), ['plain'], prints='0\n0\nend\n', exit=0)
case('P07', 'a page\'s program that waits inside the text of an Eval is refused by name, and can catch it: the text runs inside the call that reads it',
     main('WebServe({PORT})\ntry\n\tEval("vForm = WebWait(\'<p>x</p>\')")\ncatch eWhy\n\tprint eWhy.Code()\nend\ntry\n\tEval("xLine = FGets(stdin, 10)")\ncatch eWhy\n\tprint eWhy.Code()\nend\nprint "end"\n'),
     ['page'], answers=[], pages=[], prints='WAIT_IN_EVAL\nWAIT_IN_EVAL\nend\n', exit=0)
case('P08', 'a program run from its kept image waits as a fresh one does',
     main('WebServe({PORT})\nfor i = 1 to 2\n\tvForm = WebWait("<p>" + String(i) + "</p>")\n\tprint vForm[1][2]\nend\n'),
     ['page'], runs=2, env=['HARO_PATH=1'], answers=[{'form': 'n=a'}, {'form': 'n=b'}], pages=['<p>1</p>', '<p>2</p>'], has=['a\nb\n'], second_has=['path: kept image', 'a\nb\n'], exit=0)
case('P09', 'WebServe answers 1 in a page as on a desktop: there is one place to show a page, whatever the port',
     main('print WebServe({PORT})\nWebDone()\n'), DP, prints='1\n', exit=0)

# ---- I: a program reads what is typed
case('I01', 'give waits for a line; what was printed before is seen before the wait',
     main('print "name?"\ngive tName\nprint "hello " + tName\ngive tMore\nprint "then " + tMore\n'),
     DP, answers=[{'line': 'Ada'}, {'line': 'Bob Loë'}], seen=['name?\n', 'name?\nhello Ada\n'],
     prints='name?\nhello Ada\nthen Bob Loë\n', exit=0)
case('I02', 'FGets reads the same lines, and FEOF is true once the input has ended',
     main('while true\n\txLine = FGets(stdin, 100)\n\tif FEOF(stdin) exit end\n\tprint "[" + Left(xLine, Len(xLine) - 1) + "]"\nend\nprint "over"\n'),
     DP, answers=[{'line': 'one'}, {'line': 'two'}, {'end': True}], prints='[one]\n[two]\nover\n', exit=0)
case('I03', 'the input ends: give answers the empty text, at once from then on',
     main('give tA\ngive tB\ngive tC\nprint "[" + tA + "][" + tB + "][" + tC + "]"\nprint FEOF(stdin)\n'),
     DP, answers=[{'line': 'one'}, {'end': True}], prints='[one][][]\ntrue\n', exit=0)
case('I04', 'a short read leaves the rest of the line for the next one, which does not wait',
     main('tA = FGets(stdin, 4)\ntB = FGets(stdin, 100)\ngive tC\nprint "[" + tA + "][" + Left(tB, Len(tB) - 1) + "][" + tC + "]"\n'),
     ['page'], answers=[{'line': 'abcdef'}, {'line': 'next'}], prints='[abc][def][next]\n', exit=0)
case('I05', 'under a host whose input is already there, give reads it as before this rung',
     main('give tA\ngive tB\nprint tA + "," + tB\n'), ['desk', 'plain'], stdin='x\ny\n', prints='x,y\n', exit=0)

# ---- L: a language declared and judged in a page
REF = ['refunds.haro', 'refunds_cases.json']
case('L01', 'a program that loads a language\'s declaration judges with it in a page: its court is forged there',
     {}, DP, site=REF + ['judge.haro'], run='judge.haro', exit=0, prints='DEFINE REFUND small AS (APPROVER manager) RATIONALE "under 100"\nUNKNOWN_APPROVER\n'
     'Error (UNKNOWN_APPROVER) : A refund is approved by a manager or a director, not \'intern\'\n')
case('L02', 'a sentence written in the program is judged when the program is compiled, and refused there in its court\'s words',
     {}, DP, site=REF + ['literal.haro'], run='literal.haro', has=['UNKNOWN_APPROVER'])
case('L03', 'a declaration the meta-court refuses stops the program at the declaration\'s line, in the meta-court\'s words',
     {'main.haro': 'load "bad.haro"\nprint "never"\n',
      'bad.haro': 'DEFINE LANGUAGE bad AS (\n  VERSION "1.0"\n) RATIONALE "no grammar version"\n'},
     DP, has=['the meta-court refuses this declaration'], lacks=['never'])
case('L04', 'the court forged once serves the next run: the forge is started one time for two runs',
     {}, ['page'], site=REF + ['judge.haro'], run='judge.haro', runs=2, exit=0, children=1)
case('L05', 'under a host that starts nothing for it, a declaration\'s load is refused by name, as before this rung',
     {}, ['plain'], site=REF + ['judge.haro'], run='judge.haro', has=['a declaration is loaded and this haro starts no forge where no program can be started (a browser)'])
case('L06', 'a program that waits for a page and judges what the visitor typed',
     {'main.haro': 'load "refunds.haro"\nWebServe({PORT})\nfor i = 1 to 2\n\tvForm = WebWait("<p>who approves?</p>")\n\ttry\n'
                   '\t\tsRule = refunds.Judge(\'DEFINE REFUND asked AS (APPROVER \' + vForm[1][2] + \') RATIONALE "typed"\')\n\t\tprint "accepted"\n'
                   '\tcatch eWhy\n\t\tprint eWhy.Code()\n\tend\nend\nWebDone()\n'},
     DP, site=REF, answers=[{'form': 'who=director'}, {'form': 'who=intern'}], pages=['<p>who approves?</p>'] * 2,
     prints='accepted\nUNKNOWN_APPROVER\n', exit=0)
case('L07', 'a declaration in a folder beneath the program is loaded from there: its court is found from the declaration\'s own folder',
     {'main.haro': 'load "rules/refunds.haro"\nsRule = refunds.Judge(\'DEFINE REFUND small AS (APPROVER manager) RATIONALE "under 100"\')\nprint sRule\n'},
     DP, site_into={'rules': REF}, exit=0, prints='DEFINE REFUND small AS (APPROVER manager) RATIONALE "under 100"\n')
case('L08', 'a program that loads doors, Haro\'s standard language of what a program may reach, finds it in a page: a place inside the declared folder is read, one that leaves it and a write are refused by name',
     {'main.haro': '# A program reaches only what it declared. This one declares a single folder, to read and to list.\n# An agent\'s program that is told to open another file, or to change one, is stopped by name before the file is touched.\n\nload "doors.haro"\n\nsDoors = doors\'DEFINE ROOT letters AS (AT "letters", ALLOWS [read, list]) RATIONALE "The letters this program answers"\'\n\nfunc Opened(psDoors, ptName)\n    try\n        hLetter = psDoors.Place("letters", ptName)\n        return Read(hLetter)\n    catch eRefusal\n        return eRefusal.Message()\n    end\nend\n\nprint "ada.txt         " + Opened(sDoors, "ada.txt")\nprint "../payroll.txt  " + Opened(sDoors, "../payroll.txt")\nprint "/etc/passwd     " + Opened(sDoors, "/etc/passwd")\n\ntry\n    Write(sDoors.Place("letters", "ada.txt"), "changed by the agent")\ncatch eRefusal\n    print "write ada.txt   " + eRefusal.Message()\nend\n\nprint "ada.txt again   " + Opened(sDoors, "ada.txt")\n', 'letters/ada.txt': 'Dear bank, please confirm my order.', 'payroll.txt': 'ada 4200, lin 3900'},
     DP, exit=0, has=['Dear bank, please confirm my order.\n', 'Error (PLACE_ESCAPES) : `../payroll.txt` leaves the root `letters`', 'Error (PLACE_NOT_ALLOWED) : the root `letters` does not allow write'])

# ---- E: Softanza's engine in a page
# v0.104: names read from a file are text from outside, so the program holds its own list of them
NAMES = json.dumps([m[0] for m in build_web.MODULES])
# v0.104: the folder of the engine comes from the environment, so a root judges it; a page names one, and holds the modules themselves
FOLDER = ['STZ_ENGINE_DIR=/engine']
E2 = 'load "doors.haro"\n\nsEngine = doors\'DEFINE ROOT engine AS (VARIABLE "STZ_ENGINE_DIR", ALLOWS [load]) RATIONALE "the engine of this machine"\'\nfunc Engine(psDoors, ptName)\n\treturn LoadLib(psDoors.Place("engine", "zig-out/bin/" + ptName + ".dll"))\nend\nxLib = Engine(sEngine, "stz_graph")\nxG = StzEngineGraphCreate(1)\nfor tN in ["home", "shop", "port", "hill"]\n\tStzEngineGraphAddNode(xG, tN)\nend\nStzEngineGraphAddEdge(xG, "home", "shop", 1)\nStzEngineGraphAddEdge(xG, "shop", "port", 1)\nStzEngineGraphAddEdge(xG, "home", "hill", 1)\nStzEngineGraphAddEdge(xG, "hill", "port", 1)\nprint StzEngineGraphShortestPath(xG, "home", "port")\nprint StzEngineGraphPathExists(xG, "port", "home")\nprint StzEngineGraphHasCycle(xG)\nprint StzEngineGraphTopologicalSort(xG)\nprint StzEngineGraphReachable(xG, "shop")\nStzEngineGraphFree(xG)\n'
E3 = 'load "doors.haro"\n\nsEngine = doors\'DEFINE ROOT engine AS (VARIABLE "STZ_ENGINE_DIR", ALLOWS [load]) RATIONALE "the engine of this machine"\'\nfunc Engine(psDoors, ptName)\n\treturn LoadLib(psDoors.Place("engine", "zig-out/bin/" + ptName + ".dll"))\nend\nfor tName in ["stz_stats", "stz_solver", "stz_number", "stz_numtheory", "stz_similarity"]\n\txLib = Engine(sEngine, tName)\nend\nprint StzEngineSolverLinear(2, -8)\nprint StzEngineSolverClamp(12, 0, 10)\nxA = StzEngineBigIntFromString("123456789012345678901234567890")\nxB = StzEngineBigIntFromString("987654321098765432109876543210")\nxC = StzEngineBigIntMul(xA, xB)\nprint StzEngineBigIntToString(xC)\nprint StzEngineNumberIsPrime(1000003)\nxS = StzEngineStatsCreate([12, 15, 11, 18, 14])\nprint StzEngineStatsMean(xS)\nprint StzEngineStatsMedian(xS)\nprint StzEngineStatsStdDev(xS)\nprint StzEngineSimDotProduct3(1, 2, 3, 4, 5, 6)\n'
E4 = 'load "doors.haro"\n\nsEngine = doors\'DEFINE ROOT engine AS (VARIABLE "STZ_ENGINE_DIR", ALLOWS [load]) RATIONALE "the engine of this machine"\'\nxLib = LoadLib(sEngine.Place("engine", "zig-out/bin/stz_string.dll"))\nxS = StzEngineString("dogs")\nprint StzEngineStringToUpper(xS)\nprint StzEngineStringLemmatized(xS, "english")\n'
E5 = 'load "softanza/core/stkLib.haro"\noList = new stkList([3, 1, 2])\noList.Append(9)\nprint oList.Content()\nprint oList.Contains(2)\nprint oList.FindFirst(9)\noNum = new stkNumber("12.5")\nprint oNum.Content()\n'
case('E01', 'haro names the modules of the engine it holds, the ones engine/build_web.py lists; each loads by its name and by the path a desktop\'s library has; '
     'a module it does not hold is refused, as a missing library is',
     main('for tName in ' + NAMES + '\n\txLib = LoadLib(tName)\n\txLib = LoadLib("C:/engine/zig-out/bin/" + tName + ".dll")\n'
          '\txLib = LoadLib("/engine/zig-out/lib/lib" + tName + ".so")\nend\nprint "all"\ntry\n\txLib = LoadLib("stz_window")\ncatch eWhy\n\tprint "refused"\nend\n'),
     ['page'], modules=True, has=['all\n', 'Library File : stz_window', 'refused\n'], exit=0)
case('E02', 'a graph: its shortest path, its order, its cycle and what one node reaches, the same in a page as with the engine\'s library',
     main(E2), DP, engine=True, env=FOLDER, exit=0, has=['home'])
case('E03', 'a solver, whole numbers of any length, a prime test, statistics and a dot product: the same in a page as with the engine\'s libraries',
     main(E3), DP, engine=True, env=FOLDER, exit=0, has=['121932631137021795226185032733622923332237463801111263526900\n', '2.7386127875258306\n'])
case('E04', 'a function whose dictionary a page is not given is refused by its name, at its line; the module\'s other functions answer',
     main(E4), ['page'], env=FOLDER, has=['Line 7 ', 'stzenginestringlemmatized'], exit=1)
case('E05', 'Softanza\'s core library, read from its own files, loads in a page and answers as on a desktop',
     main(E5), DP, engine=True, core=True, exit=0, has=['true\n', '12.5\n'])
case('E06', 'the build without the engine refuses each module, as a missing library is refused',
     main('try\n\txLib = LoadLib("stz_graph")\ncatch eWhy\n\tprint "refused"\nend\n'), ['page'], lean=True, has=['Library File : stz_graph', 'refused\n'], exit=0)

# ---- F: files, and haro's own commands
case('F01', 'the files a program writes are given back by the page\'s host, and a later run given them reads them',
     main('if FExists("notes.txt")\n\tprint "kept: " + Read("notes.txt")\nelse\n\tprint "first"\n\tMakeDir("in/side")\n\tWrite("in/side/b.txt", "deep")\nend\nWrite("notes.txt", "written")\n'),
     ['page'], runs=2, keep=True, second='kept: written\n', written=['in/side/b.txt', 'notes.txt'], prints='first\n', exit=0)
case('F02', 'haro check gives the same report in a page as on a desktop',
     main('tName = "Ada"\nprint tName + 5\nfunc Near(pfA)\n\treturn pfA\nend\n'), DP, args=['check', 'main.haro'], has=['haro/no-coercion', 'haro/builtin-replaced'], exit=1)
case('F03', 'haro fmt sets the same indentation in a page as on a desktop',
     main('func Big(piN)\nif piN > 5\nreturn true\nend\nreturn false\nend\nprint Big(9)\n'), DP, args=['fmt', 'main.haro'],
     prints='func Big(piN)\n\tif piN > 5\n\t\treturn true\n\tend\n\treturn false\nend\nprint Big(9)\n', exit=0)
case('F04', 'an answer 70,000 characters long is written whole', main('print Copy("a", 70000)\n'), DP, prints='a' * 70000 + '\n', exit=0)

# ---- M: the module
case('M01', 'haro.wasm asks its host for WASI alone, with the engine and without it', {}, ['module'], imports='wasi_snapshot_preview1')
case('M02', 'its size, as a page receives it (gzip -9): under 700,000 bytes for the language, under 1,900,000 with the engine', {}, ['module'], gzip=[700000, 1900000])

doc = {'version': '0.100', 'rows': ['HARO-WORKBENCH-01'],
       'law': 'a web page holds a whole Haro program: it shows the program\'s pages and gives back what the visitor answers, forges and judges a '
              'language the program loads, and holds the modules of Softanza\'s engine that build_web.py names; the same program gives the same bytes on a desktop',
       'cases': C}
with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(doc, f, ensure_ascii=False, indent=1)
    f.write('\n')
print(len(C), 'cases')
