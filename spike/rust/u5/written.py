"""The programs and the runs of U5 written by hand: one for each rule the other programs do not reach, the closing lines of a report, the flags
given rightly and wrongly, a unit with something missing in it, and a hook's input that is not one.

A program is (its files, its steps); `S.run` is haro with its arguments, and `asks(file)` that program checked in each form."""

RULES = {
    # A5's five rules, each where it speaks and where it is silent
    'last-error': '''func Main
\ttry
\t\tprint 1
\tcatch
\t\tprint cCatchError
\tend
\tprint cCatchError
\tcCatchError = ""
end
''',
    'text-run': '''func Main
\ttCode = "print 1"
\tEval(tCode)
\tEval("print 2")
\tEval("print " + "3")
\tEval("print " + tCode)
end
func Safe(ptText)
\tIsSafe(ptText)
\tEval(ptText)
end
func IsSafe(ptText)
\treturn true
end
''',
    'text-run-at-the-top': '''tCode = "print 1"
Eval(tCode)
func Main
\tValidated(tCode)
end
func Validated(ptText)
\treturn true
end
''',
    'listener': '''func Main
\tServe("0.0.0.0", 80)
\tServe("::", 80)
\tServe("", 80)
\tServe("127.0.0.1", 80)
\tServe('0.0.0.0')
end
func Serve(ptHost, piPort)
\treturn 1
end
''',
    'restored-by-hand': '''$tMode = "a"
$iDeep = 1
func Bare
\ttOld = $tMode
\t$tMode = "b"
\t$tMode = tOld
end
func InCatch
\tiOld = $iDeep
\t$iDeep = 2
\ttry
\t\tprint 1
\tcatch
\t\t$iDeep = iOld
\tend
\t$iDeep = iOld
end
func InFinally
\tiOld = $iDeep
\ttry
\t\t$iDeep = 2
\tcatch
\t\tprint 1
\tfinally
\t\t$iDeep = iOld
\tend
end
''',
    'handle': '''$oKept = none
func Held
\toEngine = StzEngineTextCreate()
\tprint oEngine
end
func Given
\toEngine = StzEngineTextHold()
\treturn oEngine
end
func Freed
\toEngine = StzEngineTextCreate()
\ttry
\t\tprint oEngine
\tcatch
\t\tprint 1
\tfinally
\t\tStzEngineTextRelease(oEngine)
\tend
end
func StzEngineTextCreate
\treturn 1
end
func StzEngineTextHold
\treturn 1
end
func StzEngineTextRelease(px)
\treturn 1
end
''',
    # a report's words over what the text holds: letters outside ASCII, a long name, a tab before the place, a line with no end
    'letters': 'func Main\n\ttÉté = "été"\n\tprint Zoé("日本語") + "é"\n\t\tprint tÉté + 3\nend',
    'long': 'func Main\n\tprint ' + 'L' * 300 + '(1)\n\tprint "' + 'x' * 400 + '" + 3\nend\n',
    'choice': '''choice Colour
\tRed
\tGreen
\tBlue
end
func Say(pkOf of Colour)
\tswitch pkOf
\tcase Colour.Red
\t\tprint "r"
\tcase Colour.Blue
\t\tprint "b"
\tend
\tswitch pkOf
\tcase Colour.Red
\t\tprint "r"
\telse
\t\tprint "o"
\tend
end
Say(Colour.Green)
''',
    'nameless': 'func ""\n\treturn 1\nend\nprint 1\n',
    'range': 'for i in 1:4\n\tprint i\nend\nprint 2:3\n',
    'names-alone': '''func Main
\tlet vNames = ["a"]
\tvar iB = 1
\tvNames
\tMain
\tnl
\twhatever
end
class Crew
\ttWho
\tcaptain
end
''',
    'integers': '''func Main
\tprint Left("abcd", 1.0)
\tprint Left("abcd", 4 / 2)
\tprint SubStr("abcd", 2.5, 1)
\tprint Space(2.0f)
\tdHalf = 0.5
\tprint Right("abcd", dHalf)
\tprint Copy("a", Decimal(3))
end
''',
    # a map is asked by its key, and Del of one takes any key: only of a list is it a place
    'a-key-of-a-map': 'func Main\n\tmAges = ["ada": 36, 7: 40]\n\tDel(mAges, 2.5)\n\tvAges = [1, 2]\n\tDel(vAges, 1.5)\nend\n',
    'replaced': 'func Len(pvOf)\n\treturn 7\nend\nfunc Near(pf, pg)\n\treturn true\nend\nprint Len([1])\n',
    'classes': '''load "more.haro"
oA = new Absent
oB = new Known
class Known from Gone
\tdef Say
\t\tprint 1
\tend
end
''',
    'numbers': '''func Main
\tprint 1 / 3
\tprint 0.5f + 1
\tprint "n" + 1
\tprint 1.5 + "n"
\tprint true + "n"
\tiQuarter = 7 / 2
\tvAll = [1, 2]
\tprint vAll[1.0]
\tprint vAll[0.5f]
\tprint (1 + 2.5f) * 3
\tprint 10 / 4 + 0.5f
end
''',
}

RING = {
    'varptr': '''func main
\tcName = "abc"
\tmemcpy(varptr(:cName, "char *"), "x", 1)
\tmemcpy(varptr(:nosuch, "char *"), "x", 1)
\tfor i = 1 to 3
\t\tvarptr(:cName, "char *")
\tnext
\tmemcpy(cName, int2bytes(1), 4)
''',
    'loops': '''c = "abcdef"
for i = 1 to len(c)
\t? substr(c, i, 1)
\tc = left(c, i) + "x" + substr(c, i + 1)
\tringvm_genarray(c)
next
for x in c ? x next
exit
loop
for i = 1 to 2 exit 3 next
for i = 1 to 2 loop 0 next
? char(256) + char(-1) + char(0x4E2D) + char(65)
? "a\\" + "b\\"
? "say \\"hi\\""
a = [:one = 1]
? a[:two] + a["three"]
a[:four] = 4
try x() catch done
''',
    'anchors': '''#haro: cache
func pure n
\treturn n * 2

#haro: cache
func impure n
\t? n
\treturn n

#haro: default b = 3
func add a, b
\treturn a + b

#haro: default a = 3
func add2 a, b
\treturn a + b

#haro: default z = 3
func add3 a, b
\treturn a + b

#haro: default b
func add4 a, b
\treturn a + b

#haro: whatever
func add5 a
\treturn a

class Thing
\tn = 1
\t#haro: cache
\tfunc reads
\t\treturn n
? pure(1)
''',
    'packages': '''import no.such.one
? 1
new System.Text.Thing
package here.is
class Thing
''',
    'admits': '? 1\nadmitcode("func x return 1")\n? nosuch()\n',
    'loads-a-library': 'loadlib("nosuch.dll")\n? nosuch()\n? cName\n',
    'evals': 'eval("_bOk_ = (1)")\n? _bOk_\n? _bNo_\n? nosuch()\n',
    'evals-anything': 'c = "x = 1"\neval(c)\n? _bNo_\n? nosuch()\n',
    'a-library': 'func one\n\treturn nosuch()\nfunc two\n\treturn cNo\n',
    'twice': 'load "more.ring"\n? one(1)\nfunc one a, b\n\treturn 1\n',
}


def all_of_them(S, asks):
    out = {}
    for n, text in RULES.items():
        out['haro/' + n] = ({'main.haro': text, 'more.haro': 'func One(piA)\n\treturn piA\nend\n'}, asks('main.haro', census=True))
    for n, text in RING.items():
        out['ring/' + n] = ({'main.ring': text, 'more.ring': 'func one a\n\treturn a\n'}, asks('main.ring', census=True))
    run = S.run
    one = {'main.haro': 'load "sub/lib.haro"\nprint Twice(2) + "a"\nprint Lost(1)\n', 'sub/lib.haro': 'func Twice(piN)\n\tprint "a" + 1\n\treturn piN * 2\nend\n'}
    far = {'app/main.haro': 'load "../lib/lib.haro"\nprint Twice(2)\nprint "a" + 1\n', 'lib/lib.haro': 'func Twice(piN)\n\tprint "a" + 1\n\tx = 1\n\treturn piN * 2\nend\n',
           'names.txt': 'lost Found\r\n\tother\n'}
    out.update({
        # what a report covers: the named file's folder, or every file of the unit
        'scope/below': (one, asks('main.haro')),
        'scope/beside': (far, asks('app/main.haro')),
        'scope/from-inside': (far, asks('main.haro', cwd='app')),
        'scope/slashes': (one, [run('check', '.\\main.haro'), run('check', './sub/../main.haro'), run('check', 'MAIN.HARO'), run('check', 'sub\\lib.haro')]),
        'scope/the-library-alone': (far, asks('lib/lib.haro')),
        # the flags, in any order, given wrongly, and given twice
        'flags/facts-first': (one, [run('check', '--facts', 'main.haro'), run('check', '--facts'), run('check', 'main.haro', '--facts', '--all')]),
        'flags/unknown': (one, [run('check', 'main.haro', '--nosuch'), run('check', 'main.haro', 'sub/lib.haro'), run('check', '--advise', 'main.haro'), run('check', '--all')]),
        'flags/natives': (far, [run('check', 'app/main.haro', '--closed', '--natives=names.txt'), run('check', 'app/main.haro', '--natives=names.txt'),
                                run('check', 'app/main.haro', '--natives=nosuch.txt'), run('check', 'app/main.haro', '--natives=')]),
        'flags/lists': ({'main.haro': RULES['listener']}, [run('check', 'main.haro', '--listeners=Serve', '--listeners=Other'), run('check', 'main.haro', '--listeners=,serve,'),
                                                           run('check', 'main.haro', '--listeners='), run('check', 'main.haro', '--facts', '--listeners=SERVE')]),
        'flags/subst': (dict(one, **{'new.txt': 'func Twice(piN)\n\treturn piN\nend\nfunc Lost(piN)\n\treturn "b" + 2\nend\n'}),
                        [run('check', 'main.haro', '--subst=sub/lib.haro=new.txt'), run('check', 'main.haro', '--facts', '--subst=sub/lib.haro=new.txt'),
                         run('check', 'main.haro', '--subst=main.haro=new.txt'), run('check', 'main.haro', '--subst=nosuch.haro=new.txt'),
                         run('check', 'main.haro', '--subst=sub/lib.haro=nosuch.txt'), run('check', 'main.haro', '--subst=nothing')]),
        # what cannot be read or compiled
        'missing/file': ({}, [run('check', 'nosuch.haro'), run('check'), run('census', 'nosuch.haro'), run('census'), run('check', '--facts', 'nosuch.haro')]),
        'missing/load': ({'main.haro': 'load "nosuch.haro"\nprint Lost(1)\n'}, asks('main.haro', census=True)),
        'missing/load-in-ring': ({'main.ring': 'load "nosuch.ring"\n? lost(1)\n'}, asks('main.ring', census=True)),
        'missing/nothing-in-it': ({'main.haro': '', 'main.ring': ''}, asks('main.haro', census=True) + asks('main.ring', census=True)),
        'missing/a-folder': ({'d.haro/x.txt': 'a'}, [run('check', 'd.haro'), run('census', 'd.haro')]),
        'unread/haro': ({'main.haro': 'print 1\nfunc Main\n\tprint (1\nend\nprint "a" + 1\n'}, asks('main.haro', census=True)),
        'unread/loaded': ({'main.haro': 'load "bad.haro"\nprint "a" + 1\nprint Lost()\n', 'bad.haro': 'func One\n\tif\nend end\n'}, asks('main.haro', census=True)),
        'unread/ring': ({'main.ring': '? 1\nif 1 ( \n? nosuch()\n'}, asks('main.ring', census=True)),
        'unread/bytes': ({'main.haro': b'print "\xff\xfe" + 1\nprint \xff\n', 'main.ring': b'\xef\xbb\xbf? "\xff" + nosuch()\n'}, asks('main.haro', census=True) + asks('main.ring', census=True)),
        'refused/many': ({'main.haro': 'func A\n\tx = 1\nend\nfunc B\n\ty = null\n\tprint IsNull(1)\nend\nsee "a"\nprint 1:4\nx = 1 && 2\nputs(1)\n'}, asks('main.haro', census=True)),
        'refused/twice-defined': ({'main.haro': 'func A\n\treturn 1\nend\nfunc A\n\treturn 2\nend\nprint A()\n'}, asks('main.haro', census=True)),
        'mixed/ring-and-haro': ({'main.haro': 'load "old.ring"\nprint Old("a", 2)\nprint "a" + Old(1)\n', 'old.ring': 'func old a, b\n\tsee "a" + 1\n\treturn nosuch(a)\n'}, asks('main.haro', census=True)),
        'mixed/haro-from-ring': ({'main.ring': 'load "new.haro"\n? New(1) + "a"\n? "a" + 1\n', 'new.haro': 'func New(piA)\n\treturn "a" + 1\nend\n'}, asks('main.ring', census=True)),
        # a run checked after it was kept: the check reads the files, whatever is kept
        'kept/then-changed': (one, [run('main.haro'), run('check', 'main.haro'), S.write('sub/lib.haro', 'func Twice(piN)\n\treturn piN\nend\n'), run('check', 'main.haro'), run('check', 'main.haro', '--facts')]),
        'kept/library-blocked': ({'main.haro': 'load "lib.haro"\nfunc Twice(piN)\n\treturn "a" + 1\nend\nprint Twice(1)\n', 'lib.haro': 'func Twice(piN)\n\treturn piN\nend\nfunc Other\n\treturn 1\nend\n'},
                                 [run('prefix', 'lib.haro'), run('check', 'main.haro', env={'HARO_PATH': '1'}), run('check', 'main.haro', '--facts', env={'HARO_PATH': '1'})]),
        'kept/library-changed': ({'main.haro': 'load "lib.haro"\nprint Twice(1) + "a"\n', 'lib.haro': 'func Twice(piN)\n\treturn piN\nend\n'},
                                 [run('prefix', 'lib.haro'), run('check', 'main.haro', env={'HARO_PATH': '1'}), S.write('lib.haro', 'func Thrice(piN)\n\treturn piN\nend\n'),
                                  run('check', 'main.haro', env={'HARO_PATH': '1'})]),
    })
    return out


BAD = 'func Main\n\tx = 1\nend\n'
HOOKS = {
    # JSON as an assistant may write it, and as none should
    'escapes': ({'one é.haro': BAD}, '{"tool_input":{"file_path":"<case>\\\\one \\u00e9.haro"}}'),
    'pair': ({'one.haro': BAD}, '{"a":"\\ud83d\\ude00","tool_input":{"file_path":"<case>\\\\one.haro"}}'),
    'half-a-pair': ({'one.haro': BAD}, '{"a":"\\ud83d","tool_input":{"file_path":"<case>\\\\one.haro"}}'),
    'twice': ({'one.haro': BAD, 'two.haro': 'print 1\n'}, '{"tool_input":{"file_path":"<case>\\\\one.haro","file_path":"<case>\\\\two.haro"}}'),
    'after': ({'one.haro': BAD}, '{"tool_input":{"file_path":"<case>\\\\one.haro"}} x'),
    'comma': ({'one.haro': BAD}, '{"tool_input":{"file_path":"<case>\\\\one.haro"},}'),
    'numbers': ({'one.haro': BAD}, '{"n":[1,-2,3.5e10,1e999,123456789012345678901234567890],"tool_input":{"file_path":"<case>\\\\one.haro"}}'),
    'zero-first': ({'one.haro': BAD}, '{"n":01,"tool_input":{"file_path":"<case>\\\\one.haro"}}'),
    'null-input': ({'one.haro': BAD}, '{"tool_input":null}'),
    'null-path': ({'one.haro': BAD}, '{"tool_input":{"file_path":null}}'),
    'deep': ({'one.haro': BAD}, '{"d":' + '[' * 400 + ']' * 400 + ',"tool_input":{"file_path":"<case>\\\\one.haro"}}'),
    'a-tab-in-a-text': ({'one.haro': BAD}, '{"a":"x\ty","tool_input":{"file_path":"<case>\\\\one.haro"}}'),
    'spaces': ({'one.haro': BAD}, '\n\t {"tool_input" : { "file_path" : "<case>\\\\one.haro" } } \r\n'),
    'answer': ({'one.haro': 'func Main\n\tprint "é 日本 \U0001F600 \\ \t" + 1\nend\n'}, '{"tool_input":{"file_path":"<case>\\\\one.haro"}}'),
    'empty-path': ({}, '{"tool_input":{"file_path":""}}'),
    'folder': ({'d.haro/x.txt': 'a'}, '{"tool_input":{"file_path":"<case>\\\\d.haro"}}'),
}
