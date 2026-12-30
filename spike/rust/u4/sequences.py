"""The sequences of U4 written by hand: what a kept library, a kept program and each command answer, one step after another in one folder.

A sequence is (its files, its steps). A step is
  run(args...)              haro with these arguments; cwd, env and stdin may be given
  write(name, text)         a file is written, or written again
  gone(name)                a file is removed
  damage(ending, how)       every kept file of this ending is cut in half, emptied, or has a byte changed at a place or in a text
  courts()                  how many courts stand forged
  another()                 the runs after this are of a copy of haro, whose file is one byte longer each time
  put(name, size, hours)    a file of this size stands among the kept ones, last written these hours ago
  count()                   the kept files there are: how many of each ending, and by name those that were put
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def run(*args, cwd='', env=None, stdin=b''):
    return ('run', list(args), cwd, env or {}, stdin)


def write(name, text):
    return ('write', name, text.encode())


def gone(name):
    return ('gone', name)


def damage(ending, how):
    return ('damage', ending, how)


def put(name, size, hours):
    return ('put', name, size, hours)


def count():
    return ('count',)


def courts():
    return ('courts',)


def another():
    return ('another',)


SAY = {'HARO_PATH': '1'}
WHOLE = {'HARO_PATH': '1', 'HARO_NOIMAGE': '1'}
SHOWN = {'HARO_PATH': '1', 'HARO_IMAGE': '1'}

LIB = '''iMade = 0
$tGreeting = "hello"
vList = [1, 2, 3]
oShared = new Counter
print "lib starts"

choice Side
    Left
    Right
end

record Person
    tName
    iAge
end

class Counter
    iValue = 5
    def Up(iBy)
        iValue = iValue + iBy
        return iValue
    end
    def Value
        return iValue
    end
end

class Louder from Counter
    tMark = "!"
    def Shout
        return String(Value()) + tMark
    end
end

func Twice(iN)
    return iN * 2
end

func Greet(ptWho, piTimes = 1)
    tAll = ""
    for i = 1 to piTimes
        tAll = tAll + $tGreeting + " " + ptWho + ";"
    end
    return tAll
end

func Divide100(iN)
    return 100 / iN
end

func FindIt(tKey) maybe
    if tKey = "here"
        return "found"
    end
    return none
end

func Turned(pkSide of Side)
    if pkSide = Side.Left
        return Side.Right
    end
    return Side.Left
end

class Finder
    iAt = none maybe
    def Look(iN)
        if iN > 2
            iAt = iN
        end
        return iN
    end
    def Place maybe
        return iAt
    end
end

func Side2Text(pkSide of Side = Side.Right)
    return String(pkSide)
end

func Say(tText)
    print Eval("return Twice(4)")
    return tText
end

func Later(tName, iN)
    return call tName(iN)
end
'''

RING_LIB = '''nShared = 7
$total = 0
aNames = [:one = 1, :two = 2]
? "ring lib starts"
oKept = new Box

func addone n
    return n + 1

func missing_one
    return not_there(3)

func evals c
    eval("nLocal = " + c)
    return nLocal

func fails
    raise("from the library")

func lam
    return func x { return x * 3 }

class Box
    width = 3
    height = 4
    func area
        return width * height
    func getdepth
        return 9
    func setdepth n
        width = n

class Sub from Box
    extra = 1
    func more
        return area() + extra
'''

# a program on the library, each asking another part of what a kept library must remember
ON_HARO = {
    'calls': 'print Twice(21)\nprint Greet("Ada")\nprint Greet("Ada", 2)\nprint Greet("Ada", Times: 3)\n',
    'globals': 'print iMade\niMade = iMade + 4\nprint iMade\nprint $tGreeting\n$tGreeting = "bye"\nprint Greet("Ada")\nprint Len(vList)\n',
    'classes': 'oC = new Louder\nprint oC.Up(2)\nprint oC.Shout()\nprint oShared.Up(1)\nprint oShared.Value()\n',
    'child': 'class Mine from Louder\n    iMore = 1\n    def Both\n        return Shout() + String(iMore)\n    end\nend\noM = new Mine\nprint oM.Both()\nprint oM.Up(3)\n',
    'choice': 'print Turned(Side.Left)\nprint Side.Values()\nkS = Side.Named("Right") else Side.Left\nprint kS = Side.Right\n',
    'record': 'rP = Person("Ada", 36)\nprint rP.tName\nprint rP.iAge\n',
    'maybe': 'print FindIt("here") else "nothing"\nprint FindIt("gone") else "nothing"\n',
    'maybe_refused': 'tF = FindIt("here")\nprint tF\n',
    'method_maybe': 'oF = new Finder\nprint oF.Place() else "nowhere"\noF.Look(4)\nprint oF.Place() else "nowhere"\n',
    'attribute_maybe': 'class Mine from Finder\n    def Where\n        return iAt else -1\n    end\nend\noM = new Mine\nprint oM.Where()\noM.Look(5)\nprint oM.Where()\n',
    'attribute_bare': 'class Mine from Finder\n    def Where\n        return iAt + 1\n    end\nend\noM = new Mine\noM.Look(5)\nprint oM.Where()\n',
    'default_choice': 'print Side2Text()\nprint Side2Text(Side.Left)\nprint Side2Text(pkSide: Side.Left)\n',
    'default_choice_named': 'print Side2Text(Side: Side.Left)\n',
    'record_field': 'rP = Person("Ada", 36)\nprint rP.tNames\n',
    'record_named': 'rP = Person(Age: 3, Name: "Eve")\nprint rP.tName + String(rP.iAge)\n',
    'record_few': 'rP = Person("Ada")\nprint rP.tName\n',
    'record_type': 'rP = Person(3, 36)\nprint rP.tName\n',
    'record_new': 'rP = new Person\nprint "x"\n',
    'record_print': 'print Person("Ada", 36)\nprint Person("Ada", 36) = Person("Ada", 36)\n',
    'type_letter': 'print Twice("a")\n',
    'method_wrong': 'oC = new Counter\nprint oC.Down()\n',
    'function_wrong': 'print Twise(1)\n',
    'count_wrong': 'print Twice(1, 2)\n',
    'class_wrong': 'oC = new Counters\nprint 1\n',
    'evals': 'print Say("said")\nprint Eval("return Greet(\'Eve\', 2)")\n',
    'later': 'print Later("Twice", 8)\nfunc Thrice(iN)\n    return iN * 3\nend\nprint Later("Thrice", 8)\n',
    'main': 'print "top"\nfunc Main\n    print Twice(3)\nend\n',
    'fails_there': 'print Divide100(4)\nprint Divide100(0)\nprint "not reached"\n',
    'fails_here': 'print Twice(1)\nprint 1 / 0\n',
    'caught': 'try\n    print Divide100(0)\ncatch eProblem\n    print eProblem.Message()\nend\n',
    'refused': 'print Twice(1)\nlet x = 1 + "a"\nprint Twice(2)\n',
    'spelled': 'print twice(1)\n',
    'collides': 'func Twice(iN)\n    return iN * 20\nend\nprint Twice(1)\n',
    'collides_class': 'class Counter\n    iOther = 1\nend\nlet oC = new Counter\nprint oC.iOther\n',
    'named_wrong': 'print Greet("Ada", Often: 3)\n',
    'nothing': '',
    'only_comment': '# nothing runs here\n',
    'lambda': 'fF = func(iX)\n    return Twice(iX) + 1\nend\nprint call fF(4)\n',
    'attribute': 'oC = new Counter\noC.iValue = 12\nprint oC.iValue\noC {\n    iValue = 13\n}\nprint oC.Value()\n',
    'many': ''.join('func F%d(iN)\n    return iN + %d\nend\n' % (i, i) for i in range(80)) + 'print F0(1) + F63(1) + F64(1) + F79(1)\nprint Twice(F70(1))\n',
    'names': 'mAges = ["ada": 36]\nprint mAges["ada"] else 0\nprint Keys(mAges)\nprint :Counter\n',
}
ON_RING = {
    'calls': '? addone(4)\n? nShared\nnShared = 8\n? nShared\n? aNames[:two]\n? aNames["one"]\n',
    'classes': 'o = new Sub\n? o.more()\n? o.depth\no.depth = 10\n? o.area()\n? oKept.area()\n',
    'child': 'o = new Mine\n? o.more()\n? o.mine()\nclass Mine from Sub\n    width = 100\n    func mine\n        return extra + width\n',
    'missing': '? "before"\n? missing_one()\n',
    'gives_missing': '? missing_one()\nfunc not_there n\n    return n * 100\n',
    'evals': '? evals("12")\neval("? addone(nShared)")\n',
    'fails': '? "a"\nfails()\n',
    'caught': 'try\n    fails()\ncatch\n    ? cCatchError\ndone\n',
    'lambda': 'f = lam()\n? call f(5)\ng = func y { return y + addone(1) }\n? call g(3)\n',
    'main': '? "top"\nfunc main\n    ? "main " + addone(1)\n',
    'collides': '? addone(1)\nfunc addone n\n    return n + 1000\n',
    'case': '? ADDONE(1)\n? NSHARED\nO = NEW BOX\n? O.AREA()\n',
    'braces': 'new Box {\n    width = 6\n    ? area()\n}\n',
    'refused': '? addone(1)\n? 1 + + \n? addone(2)\n',
}

BIG = ''.join('func Big%d(iN)\n    return iN * %d\nend\n' % (i, i) for i in range(70)) + 'print "big"\n'
MAIN_LIB = 'print "library top"\nfunc Main\n    print "library main"\nend\n'
MISSPELT = 'func Ok(iN)\n    return iN\nend\nprint ok(1)\nprint Ok(2)\n'


def on_a_library():
    """a program run whole, then on its library kept, then kept itself"""
    out = {}
    for lib, text, roots in (('lib.haro', LIB, ON_HARO), ('lib.ring', RING_LIB, ON_RING)):
        for name, body in roots.items():
            main = 'main' + lib[3:]
            files = {lib: text, main: 'load "%s"\n%s' % (lib, body)}
            out['onto-%s-%s' % (lib[4:], name)] = (files, [
                run(main, env=WHOLE), run('prefix', lib), run(main, env=WHOLE), run(main, env=SAY), run(main, env=SAY), count()])
    extra = 'func Extra(iN)\n    return Twice(iN) + 1\nend\nprint "extra runs"\n'
    more = {
        'two-files': ({'lib.haro': LIB, 'extra.haro': extra, 'main.haro': 'load "lib.haro"\nload "extra.haro"\nprint Extra(3)\n'}, 'lib.haro', 'main.haro'),
        'extra-loads-it-too': ({'lib.haro': LIB, 'extra.haro': 'load "lib.haro"\n' + extra, 'main.haro': 'load "lib.haro"\nload "extra.haro"\nprint Extra(3)\n'}, 'lib.haro', 'main.haro'),
        'not-first': ({'lib.haro': LIB, 'extra.haro': 'print "extra"\n', 'main.haro': 'load "extra.haro"\nload "lib.haro"\nprint Twice(3)\n'}, 'lib.haro', 'main.haro'),
        'after-a-statement': ({'lib.haro': LIB, 'main.haro': 'print "before"\nload "lib.haro"\nprint Twice(3)\n'}, 'lib.haro', 'main.haro'),
        'after-a-comment': ({'lib.haro': LIB, 'main.haro': '# a word first\n\nload "lib.haro"\nprint Twice(3)\n'}, 'lib.haro', 'main.haro'),
        'twice': ({'lib.haro': LIB, 'main.haro': 'load "lib.haro"\nload "lib.haro"\nprint Twice(3)\n'}, 'lib.haro', 'main.haro'),
        'inside-a-block': ({'lib.haro': LIB, 'main.haro': 'if true\n    load "lib.haro"\nend\nprint Twice(3)\n'}, 'lib.haro', 'main.haro'),
        'a-folder': ({'libs/lib.haro': 'load "part.haro"\n' + LIB, 'libs/part.haro': 'print "part"\nfunc Part\n    return Later("Twice", 1)\nend\n', 'main.haro': 'load "libs/lib.haro"\nprint Part()\nprint Divide100(0)\n'}, 'libs/lib.haro', 'main.haro'),
        'extra-fails': ({'lib.haro': LIB, 'extra.haro': 'func Extra(iN)\n    return 100 / iN\nend\n', 'main.haro': 'load "lib.haro"\nload "extra.haro"\nprint Extra(4)\nprint Extra(0)\n'}, 'lib.haro', 'main.haro'),
        'collides-and-fails': ({'lib.haro': LIB, 'main.haro': 'load "lib.haro"\nfunc Twice(iN)\n    return 1\nend\nprint Divide100(0)\n'}, 'lib.haro', 'main.haro'),
        'library-top-fails': ({'lib.haro': 'print "one"\nprint 1 / 0\n', 'main.haro': 'load "lib.haro"\nprint "main"\n'}, 'lib.haro', 'main.haro'),
        'library-top-calls': ({'lib.haro': 'print "one"\nprint Bad(0)\nfunc Bad(iN)\n    return 1 / iN\nend\n', 'main.haro': 'load "lib.haro"\nprint "main"\n'}, 'lib.haro', 'main.haro'),
        'two-parts': ({'lib.haro': 'load "part.haro"\n' + LIB, 'part.haro': 'print "part"\nfunc Part\n    return Later("Twice", 1)\nend\n', 'main.haro': 'load "lib.haro"\nprint Part()\nprint Divide100(0)\n'}, 'lib.haro', 'main.haro'),
        'a-ring-program': ({'lib.haro': LIB, 'main.ring': 'load "lib.haro"\n? twice(4)\no = new louder\n? o.shout()\n? greet("Ada")\neval("? Twice(5)")\n'}, 'lib.haro', 'main.ring'),
        'a-ring-library': ({'lib.ring': RING_LIB, 'main.haro': 'load "lib.ring"\nprint AddOne(4)\noB = new Box\nprint oB.Area()\nprint Evals("3")\n'}, 'lib.ring', 'main.haro'),
        'a-large-library': ({'lib.haro': BIG, 'main.haro': 'load "lib.haro"\nprint Big3(2) + Big69(1)\nfunc Own(iN)\n    return Big64(iN)\nend\nprint Own(2)\n'}, 'lib.haro', 'main.haro'),
        'its-main': ({'lib.haro': MAIN_LIB, 'main.haro': 'load "lib.haro"\nprint "program top"\n'}, 'lib.haro', 'main.haro'),
        'both-main': ({'lib.haro': MAIN_LIB, 'main.haro': 'load "lib.haro"\nprint "program top"\nfunc Main\n    print "program main"\nend\n'}, 'lib.haro', 'main.haro'),
        'a-refused-statement': ({'lib.haro': 'print "one"\nfunc Good\n    return 1\nend\nfunc Bad\n    return 1 + "a"\nend\n', 'main.haro': 'load "lib.haro"\nprint Good()\nprint Bad()\n'}, 'lib.haro', 'main.haro'),
        'a-refused-top': ({'lib.haro': 'print "one"\nlet x = 1 + "a"\nprint "two"\n', 'main.haro': 'load "lib.haro"\nprint "main"\n'}, 'lib.haro', 'main.haro'),
        'definitions-alone': ({'lib.haro': 'func Good\n    return 1\nend\n', 'main.haro': 'load "lib.haro"\nprint Good()\n'}, 'lib.haro', 'main.haro'),
        'main-alone': ({'lib.haro': 'func Good\n    return 1\nend\n', 'main.haro': 'load "lib.haro"\nfunc Main\n    print Good()\nend\n'}, 'lib.haro', 'main.haro'),
        'nothing-to-run': ({'lib.haro': 'func Good\n    return 1\nend\n', 'main.haro': 'load "lib.haro"\nfunc Better\n    return 2\nend\n'}, 'lib.haro', 'main.haro'),
        'a-longer-name': ({'lib.haro': LIB, 'main.haro': 'load "./lib.haro"\nprint Twice(3)\n'}, 'lib.haro', 'main.haro'),
        'another-case': ({'lib.haro': LIB, 'main.haro': 'load "LIB.haro"\nprint Twice(3)\n'}, 'lib.haro', 'main.haro'),
        'crlf': ({'lib.haro': LIB.replace('\n', '\r\n'), 'main.haro': 'load "lib.haro"\r\nprint Greet("a\r\nb")\r\n'}, 'lib.haro', 'main.haro'),
    }
    for name, (files, lib, main) in more.items():
        out['onto-' + name] = (files, [run(main, env=WHOLE), run('prefix', lib), run(main, env=WHOLE), run(main, env=SAY), run(main, env=SAY), count()])
    # the programs of the court of what a kept library forgets (HF-219), compared as the others are
    for c in json.load(open(os.path.join(HERE, '..', '..', 'v103', 'kept', 'cases.json'), encoding='utf-8'))['cases']:
        out['onto-court-' + c['id']] = (c['files'], [run('main.haro', env=WHOLE), run('prefix', 'lib.haro'), run('main.haro', env=WHOLE), run('main.haro', env=SAY), run('main.haro', env=SAY), count()])
    return out


LIGHTS = '''DEFINE LANGUAGE lights AS (
  VERSION "1.0", GRAMMAR "1.0",
  COURT "fixtures.json",
  EXTENSION ".lights"
) RATIONALE "What a lamp may show"

DEFINE MENU colours AS (
  WORDS [red, amber, green],
  MESSAGE "A lamp shows a colour of the menu",
  CODE "UNKNOWN_COLOUR"
) RATIONALE "The colours a lamp may show"

DEFINE DECLARATION lamp AS (
  VERB "LAMP",
  SEATS [shows: colours]
) RATIONALE "A lamp and the colour it shows"
'''


def kept_and_changed():
    """what is kept is used while every file stands as it was, and from any folder"""
    base = {'lib.haro': LIB, 'main.haro': 'load "lib.haro"\nprint Twice(3)\n'}
    alone = {'main.haro': 'print "one"\nprint SysArgv[3]\n'}
    out = {
        'image-args': (alone, [run('main.haro', 'a', env=SAY), run('main.haro', 'b', env=SAY), run('exec', 'main.haro', 'c', env=SAY), count()]),
        'image-root-changed': (alone, [run('main.haro', 'a', env=SHOWN), write('main.haro', 'print "two"\n'), run('main.haro', 'a', env=SHOWN), run('main.haro', env=SHOWN), count()]),
        'image-changed-back': (alone, [run('main.haro', 'a', env=SAY), write('main.haro', 'print "two"\n'), run('main.haro', env=SAY), write('main.haro', 'print "one"\nprint SysArgv[3]\n'), run('main.haro', 'z', env=SAY)]),
        'image-same-length': ({'main.haro': 'print "one"\n'}, [run('main.haro', env=SAY), write('main.haro', 'print "two"\n'), run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'image-loaded-changed': (base, [run('main.haro', env=SHOWN), run('main.haro', env=SHOWN), write('lib.haro', LIB.replace('* 2', '* 5')), run('main.haro', env=SHOWN), run('main.haro', env=SHOWN)]),
        'image-loaded-gone': (base, [run('main.haro', env=SAY), gone('lib.haro'), run('main.haro', env=SAY), write('lib.haro', LIB), run('main.haro', env=SAY)]),
        'image-other-folder': ({'a/lib.haro': LIB, 'a/main.haro': 'load "lib.haro"\nprint Twice(3)\nprint 1 / 0\n', 'b/x.txt': ''}, [
            run('main.haro', cwd='a', env=SAY), run('main.haro', cwd='a', env=SAY), run('../a/main.haro', cwd='b', env=SAY), run('a/main.haro', env=SAY), run('a\\main.haro', env=SAY), run('./a/../a/main.haro', env=SAY), count()]),
        'image-error-names': ({'main.haro': 'func F\n    return 1 / 0\nend\nprint "x"\nprint F()\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY), run('.\\main.haro', env=SAY), run('./main.haro', env=SAY)]),
        'image-main': ({'main.haro': 'func Main\n    print "main"\nend\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'image-nothing': ({'main.haro': 'func F\n    return 1\nend\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY), count()]),
        'image-empty': ({'main.haro': ''}, [run('main.haro', env=SAY), run('main.haro', env=SAY), count()]),
        'image-refused': ({'main.haro': 'print "a"\nlet x = 1 + "a"\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'image-refused-call': ({'main.haro': 'func F\n    return 1 + "a"\nend\nprint "a"\nprint F()\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'image-refused-file': ({'main.haro': 'print "a"\nif true\n    print "b"\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY), count()]),
        'image-eval-haro': ({'main.haro': 'iX = 4\nprint Eval("return iX + 1")\nEval("see 3")\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'image-eval-ring': ({'main.ring': 'x = 4\neval("see x + 1")\neval("y = 5")\n? y\n'}, [run('main.ring', env=SAY), run('main.ring', env=SAY)]),
        'image-values': ({'main.haro': 'print 12.50\nprint 0.5f\nprint 9007199254740993\nprint true\nprint :Sym\nprint "é"\nprint [1, [2, "x"]]\nprint 1e300f\nprint -3\nprint ""\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'image-choice': ({'main.haro': 'choice Side\n    Left\n    Right\nend\nprint Side.Left\nprint Side.Values()\nprint Text(Side.Right) = "Right"\n'}, [run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'image-damaged-half': (alone, [run('main.haro', 'a', env=SAY), damage('.haroi', 'half'), run('main.haro', 'a', env=SAY), run('main.haro', 'a', env=SAY)]),
        'image-damaged-empty': (alone, [run('main.haro', 'a', env=SAY), damage('.haroi', 'empty'), run('main.haro', 'a', env=SAY), run('main.haro', 'a', env=SAY)]),
        'image-damaged-start': (alone, [run('main.haro', 'a', env=SAY), damage('.haroi', 0), run('main.haro', 'a', env=SAY), run('main.haro', 'a', env=SAY)]),
        'image-damaged-build': (alone, [run('main.haro', 'a', env=SAY), damage('.haroi', 16), run('main.haro', 'a', env=SAY), run('main.haro', 'a', env=SAY)]),
        'image-damaged-hash': (alone, [run('main.haro', 'a', env=SAY), damage('.haroi', 73), run('main.haro', 'a', env=SAY), run('main.haro', 'a', env=SAY)]),
        'image-no-cache': (alone, [run('main.haro', 'a', env=dict(SAY, HARO_NOCACHE='1')), count(), run('main.haro', 'a', env=dict(SAY, HARO_NOCACHE='0')), run('main.haro', 'a', env=dict(SAY, HARO_NOCACHE='1')), count()]),
        'image-no-image': (alone, [run('main.haro', 'a', env=WHOLE), count(), run('main.haro', 'a', env=SAY), run('main.haro', 'a', env=WHOLE), run('main.haro', 'a', env=dict(SAY, HARO_NOIMAGE='0')), count()]),
        'image-silent': (alone, [run('main.haro', 'a'), run('main.haro', 'a'), run('main.haro', 'a', env={'HARO_PATH': '0'}), run('main.haro', 'a', env={'HARO_PATH': ''})]),
        'image-unbounded': (dict(alone, **{'n%d.haro' % i: 'print %d\n' % i for i in range(3)}), [run('n%d.haro' % i, env=dict(SAY, HARO_CACHE_MB='0')) for i in range(3)] + [count()]),
        'image-pruned': (alone, [put('old%d.haroi' % i, 300000, 10 - i) for i in range(4)] + [put('left.tmp', 10, 2), put('new.tmp', 10, 0), put('lib.harop', 900000, 20), run('main.haro', 'a', env=dict(SAY, HARO_CACHE_MB='1')), count(), run('main.haro', 'a', env=SAY)]),
        'image-pruned-not': (alone, [put('old%d.haroi' % i, 250000, 10 - i) for i in range(4)] + [run('main.haro', 'a', env=dict(SAY, HARO_CACHE_MB=' 1 ')), count(), put('more.haroi', 250000, 1), run('main.haro', 'a', env=dict(SAY, HARO_CACHE_MB='1')), count(), write('main.haro', 'print 2'), run('main.haro', env=dict(SAY, HARO_CACHE_MB='x')), count(), write('main.haro', 'print 3'), run('main.haro', env=dict(SAY, HARO_CACHE_MB='0')), count()]),
        'image-implicit': (dict(alone, **{'x.txt': ''}), [run('main.haro', 'a', env=SAY), write('ringsyntax.ring', ''), run('main.haro', 'a', env=SAY), gone('ringsyntax.ring'), write('startup.ring', ''), run('main.haro', 'a', env=SAY)]),
        'library-changed': (base, [run('prefix', 'lib.haro'), run('main.haro', env=WHOLE), write('lib.haro', LIB.replace('* 2', '* 5')), run('main.haro', env=WHOLE), run('prefix', 'lib.haro'), run('main.haro', env=WHOLE), count()]),
        'library-gone': (base, [run('prefix', 'lib.haro'), gone('lib.haro'), run('main.haro', env=WHOLE)]),
        'court-forged-again': ({'lights.haro': LIGHTS, 'fixtures.json': '{}', 'main.haro': 'load "lights.haro"\nprint lights.Judge(\'DEFINE LAMP north AS (SHOWS green) RATIONALE "open"\')\n'}, [
            run('main.haro'), courts(), run('main.haro'), courts(), write('lights.haro', LIGHTS.replace('green', 'white')), run('main.haro'), courts(), write('lights.haro', LIGHTS), run('main.haro'), courts(),
            another(), run('main.haro'), courts(), another(), run('main.haro'), courts()]),
        'image-damaged-text': ({'main.haro': 'print "kept words"\n'}, [run('main.haro', env=SAY), damage('.haroi', b'kept words'), run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'library-damaged-text': ({'lib.haro': 'func Kept\n    return "kept words"\nend\n', 'main.haro': 'load "lib.haro"\nprint Kept()\n'}, [run('prefix', 'lib.haro'), damage('.harop', b'kept words'), run('main.haro', env=WHOLE), run('main.haro', env=WHOLE)]),
        'library-damaged': (base, [run('prefix', 'lib.haro'), damage('.harop', 'half'), run('main.haro', env=WHOLE), run('prefix', 'lib.haro'), run('main.haro', env=WHOLE), damage('.harop', 'empty'), run('main.haro', env=WHOLE)]),
        'library-shown': (base, [run('prefix', 'lib.haro', env=SHOWN), run('main.haro', env=SHOWN), run('main.haro', env=SHOWN)]),
        'library-other-folder': ({'a/lib.haro': LIB, 'a/main.haro': 'load "lib.haro"\nprint Twice(3)\nprint Divide100(0)\n', 'b/x.txt': ''}, [run('prefix', '../a/lib.haro', cwd='b'), run('main.haro', cwd='a', env=WHOLE), run('../a/main.haro', cwd='b', env=WHOLE), run('a/main.haro', env=WHOLE), count()]),
        'library-no-cache': (base, [run('prefix', 'lib.haro'), run('main.haro', env=dict(SAY, HARO_NOCACHE='1')), run('main.haro', env=WHOLE)]),
        'library-program-changed': (base, [run('prefix', 'lib.haro'), run('main.haro', env=SAY), write('main.haro', 'load "lib.haro"\nprint Twice(4)\n'), run('main.haro', env=SAY), run('main.haro', env=SAY)]),
        'library-then-blocked': (base, [run('prefix', 'lib.haro'), write('main.haro', 'load "lib.haro"\nfunc Twice(iN)\n    return 1\nend\nprint Twice(4)\n'), run('main.haro', env=SAY), run('main.haro', env=SAY)]),
    }
    for name, files, args in (
            ('missing-load', {'lib.haro': 'load "none.haro"\nprint 1\n'}, ['lib.haro']),
            ('no-file', {'x.txt': ''}, ['lib.haro']),
            ('misspelt', {'lib.haro': MISSPELT}, ['lib.haro']),
            ('not-read', {'lib.haro': 'if true\n    print 1\n'}, ['lib.haro']),
            ('part-not-read', {'lib.haro': 'load "part.haro"\nprint 1\n', 'part.haro': 'print 1\nfunc F(\n'}, ['lib.haro']),
            ('not-closed', {'lib.ring': '? "a\n? 2\n'}, ['lib.ring']),
            ('comment-not-closed', {'lib.ring': '? 1\n/* never\n'}, ['lib.ring']),
            ('implicit', {'lib.ring': '? 1\n', 'ringsyntax.ring': ''}, ['lib.ring']),
            ('ring-not-read', {'lib.ring': '? 1\n? (\n'}, ['lib.ring']),
            ('empty', {'lib.haro': ''}, ['lib.haro']),
            ('two-words', {'lib.haro': LIB}, ['lib.haro', 'more']),
            ('a-refused-statement', {'lib.haro': 'func F\n    return 1 + "a"\nend\n'}, ['lib.haro'])):
        out['prefix-' + name] = (files, [run('prefix', *args), count()])
    return out


FORGED = '''DEFINE LANGUAGE lamp AS (
    ENTRY signal,
    VERSION "1.0"
) RATIONALE "a lamp's colour."
'''


def commands():
    """each command on a file, on none, and on what it cannot read"""
    prog = 'print "hi"\nfunc Twice(iN)\n    return iN * 2\nend\nfunc Two(iA, iB)\n    return iA - iB\nend\nclass K from L\n    iA = 1\n    def Go\n        return Twice(iA)\n    end\nend\nclass L\n    def Other\n        return Go()\n    end\nend\nlet oK = new K\nprint oK.Go()\nprint call "Twice"(4)\nEval("print 5")\n'
    odd = 'if   true\nprint 1\n  else\n print 2\nend\n'
    out = {}
    for name, args in {
            'none': [], 'version': ['version'], 'version-dashes': ['--version'], 'engine': ['engine'], 'fmt': ['fmt'], 'prefix': ['prefix'],
            'graph': ['graph'], 'call': ['call'], 'dis': ['dis'], 'dump': ['dump'], 'exec': ['exec']}.items():
        out['said-' + name] = ({'x.txt': ''}, [run(*args)])
    for verb in ('graph', 'dis', 'dump', 'exec', 'fmt'):
        out['no-file-' + verb] = ({'x.txt': ''}, [run(verb, 'none.haro')])
    out['no-file'] = ({'x.txt': ''}, [run('none.haro'), run('none.ring'), run('none.haro', 'a')])
    out['folder'] = ({'d.haro/x.txt': ''}, [run('d.haro'), run('graph', 'd.haro')])
    out['exec'] = ({'p.haro': prog, 'version.haro': 'print SysArgv\n'}, [run('exec', 'p.haro', 'a'), run('version.haro', 'exec'), run('exec', 'version.haro', 'version')])
    out['graph'] = ({'p.haro': prog, 'q.haro': 'load "p.haro"\nprint Twice(1)\nfunc Bad\n    return 1 + "a"\nend\nprint :x\n'}, [run('graph', 'p.haro'), run('graph', 'q.haro'), run('graph', 'q.haro', 'more')])
    out['graph-ring'] = ({'p.ring': RING_LIB + '\nfunc lates c\n    f = c\n    call f()\n    eval(c)\n    o = new Box { area() }\n    o.area()\n    super.x()\n'}, [run('graph', 'p.ring')])
    out['graph-missing'] = ({'p.haro': 'load "none.haro"\nprint F(1)\nfunc G\n    return F(2)\nend\n'}, [run('graph', 'p.haro')])
    out['call'] = ({'p.haro': prog}, [run('call', 'p.haro', 'Twice', '21'), run('call', 'p.haro', 'twice', '21'), run('call', 'p.haro', 'Two', '5', '3'), run('call', 'p.haro', 'None', '1'),
                                      run('call', 'p.haro', 'Twice', 'x'), run('call', 'p.haro', 'Twice', '-4'), run('call', 'p.haro'), run('call', 'p.haro', 'Twice', '1', '2', '3'), run('call', 'p.haro', 'Main')])
    out['call-answers'] = ({'p.haro': 'iG = 4\nfunc T\n    return "text"\nend\nfunc D\n    return 1.5\nend\nfunc F\n    return 0.5f\nend\nfunc W\n    return 4.0f\nend\nfunc B\n    return true\nend\nfunc V\n    return [1, 2, 3]\nend\nfunc N\n    return iG\nend\nfunc Z\n    x = 1\nend\nfunc M\n    return ["a": 1]\nend\nfunc O\n    return new K\nend\nclass K\n    iA = 1\nend\nfunc S\n    return :sym\nend\nfunc Bad\n    return 1 + "a"\nend\nfunc UsesBad\n    return Bad()\nend\n'},
                          [run('call', 'p.haro', n) for n in 'T V N Z M S'.split()])
    out['call-ring'] = ({'p.ring': 'g = 5\nfunc f n\n    return n / 2\nfunc h\n    return g + 1\nfunc s\n    return "a" + 1\nfunc l\n    return [1,2]\nfunc z\n    ? "z"\n'}, [run('call', 'p.ring', n, '7') for n in 'f F h s l'.split()])
    # what the Zig program loses here, and the Rust one says (fixtures.json, `differs`)
    says = 'func T\n    return true\nend\nfunc F\n    return 0.5f\nend\nfunc K\n    return new Kind\nend\nclass Kind\n    iA = 1\nend\nfunc Halves(iN)\n    print iN\n    return iN / 2\nend\nfunc Over(iN)\n    return 1 / iN\nend\nfunc Two(iA, iB)\n    return iA - iB\nend\nfunc Mixed(iN)\n    return Joined(iN)\nend\nfunc Joined(iN)\n    return iN + "a"\nend\n'
    out['call-prints'] = ({'p.haro': says, 'p.ring': 'func z\n    ? "z"\n'}, [run('call', 'p.haro', 'Halves', '8'), run('call', 'p.haro', 'Halves', '9'), run('call', 'p.haro', 'T'), run('call', 'p.haro', 'F'), run('call', 'p.haro', 'K'), run('call', 'p.ring', 'z')])
    # a limit of steps, which only the Rust program has (RADAR-STEPLIMIT-01): a turn of a loop is a step, and a call is one
    five = 'for i = 1 to 5\n    iLast = i\nend\nprint iLast\n'
    out['steps-loop'] = ({'p.haro': 'print "go"\nwhile true\n    iN = 1\nend\nprint "never"\n'}, [run('--steps', '1000', 'p.haro')])
    out['steps-calls'] = ({'p.haro': 'func Deep(iN)\n    return Deep(iN + 1)\nend\nprint Deep(1)\n'}, [run('--steps', '3', 'p.haro')])
    out['steps-caught'] = ({'p.haro': 'try\n    while true\n        iN = 1\n    end\ncatch e\n    print "caught"\nfinally\n    print "finally"\nend\nprint "after"\n'}, [run('--steps', '50', 'p.haro')])
    out['steps-counted'] = ({'p.haro': five}, [run('--steps', '4', 'p.haro'), run('--steps', '5', 'p.haro'), run('p.haro')])
    out['steps-kept'] = ({'p.haro': five}, [run('p.haro', env=SAY), run('--steps', '4', 'p.haro', env=SAY), run('--steps', '9', 'p.haro', env=SAY)])
    out['steps-late'] = ({'p.haro': 'Eval("while true" + nl + "iN = 1" + nl + "end")\n'}, [run('--steps', '50', 'p.haro')])
    out['steps-given'] = ({'p.haro': 'print Len(SysArgv)\nprint SysArgv[4]\n'}, [run('--steps', '9', 'p.haro', 'a', '--steps')])
    out['steps-wrong'] = ({'p.haro': five}, [run('--steps'), run('--steps', '9'), run('--steps', '0', 'p.haro'), run('--steps', 'many', 'p.haro'), run('--steps', '9', 'version')])
    # the list that a call holds to write into, when an error leaves the call and an Eval (HF-228): the Zig program asked here gives it back
    lent = ('oHeld = new Holder()\nfor i = 1 to 300\n    try\n        Eval("oHeld.Lay([1, [2, [3, [4, [5, 6]]]]], 9)")\n    catch e\n        tSaid = e.Message()\n    end\n'
            '    vOther = [[7], [8], [9], [10]]\nend\nprint oHeld.Says() + " " + String(Len(vOther)) + " " + tSaid\n'
            'class Holder\n    vItems = [[1], [2], [3]]\n    def Lay(xNew, iAt)\n        vItems[iAt][1] = xNew\n    end\n    def Says\n        return String(Len(vItems)) + String(vItems[3][1])\n    end\nend\n')
    out['lent-in-an-eval'] = ({'p.haro': lent}, [run('p.haro')])
    out['call-fails'] = ({'p.haro': says}, [run('call', 'p.haro', 'Over', '0'), run('call', 'p.haro', 'Two', '5'), run('call', 'p.haro', 'Mixed', '5')])
    out['call-top-refused'] = ({'p.haro': 'print "top"\nlet x = 1 + "a"\nfunc F\n    return 3\nend\n'}, [run('call', 'p.haro', 'F')])
    out['fmt'] = ({'p.haro': odd, 'q.haro': odd.replace('  else', 'else'), 'r.ring': 'if x\n? 1\nok\n', 'bad.haro': 'if true\n'}, [
        run('fmt', 'p.haro'), run('fmt', '--check', 'p.haro'), run('fmt', '--check', 'p.haro', 'q.haro', 'r.ring'), run('fmt', 'p.haro', 'q.haro'), run('fmt', '--write', '--check', 'p.haro'),
        run('fmt', 'bad.haro'), run('fmt', '--check', 'bad.haro'), run('fmt', '--write', 'bad.haro', 'p.haro'), run('fmt', '--check', 'p.haro'), run('fmt', '--write', 'p.haro'), run('fmt', 'r.ring'), run('fmt', '--write', 'r.ring', 'none.haro'),
        run('fmt', '--check'), run('fmt', '--write')])
    out['fmt-crlf'] = ({'p.haro': odd.replace('\n', '\r\n'), 'b.haro': '\ufeff' + odd}, [run('fmt', '--write', 'p.haro', 'b.haro'), run('fmt', '--check', 'p.haro', 'b.haro')])
    out['dump'] = ({'p.haro': odd, 'r.ring': '? "a" + 1 # word\nIF X ? 2 OK\n', 'long.haro': 'print "%s"\n' % ('x' * 60), 'bad.haro': 'if true\n'}, [
        run('dump', 'p.haro'), run('dump', '--json', 'p.haro'), run('dump', 'p.haro', '--json'), run('dump', 'r.ring'), run('dump', '--json', 'r.ring'), run('dump', 'long.haro'), run('dump', 'bad.haro'), run('dump', '--json', 'none.haro')])
    out['dis'] = ({'p.haro': prog, 'r.ring': RING_LIB}, [run('dis', 'p.haro'), run('dis', 'r.ring')])
    out['names'] = ({'a b.haro': 'print SysArgv\n', 'UP.HARO': 'print 1\n', 'no-ending': 'print 2\n', 'é.haro': 'print "é"\n', 'txt.txt': 'print 3\n'}, [run('a b.haro', 'c d', ''), run('UP.HARO'), run('exec', 'no-ending'), run('é.haro', 'à'), run('exec', 'txt.txt')])
    out['stdin'] = ({'p.haro': 'tL = FGets(stdin, 100)\nprint "read " + tL\n'}, [run('p.haro', stdin=b'one\ntwo\n'), run('p.haro', stdin=b'three\n'), run('p.haro')])
    out['declaration-itself'] = ({'lamp.haro': FORGED}, [run('lamp.haro')])
    return out


def all_of_them():
    return {**{'kept/' + n: s for n, s in {**on_a_library(), **kept_and_changed()}.items()}, **{'command/' + n: s for n, s in commands().items()}}
