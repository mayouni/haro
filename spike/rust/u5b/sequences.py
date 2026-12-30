"""The sequences of U5b written by hand: one program, given files while it runs (`haro resident`), and what it answers to each.

A sequence is (its files, its runs): each run is the arguments after `resident`, or (those arguments, the environment), or one name: a plain run of that file. The files are .haro ones, but for a
few where .ring code is read by other rules. Every refusal of vm/src/compile.zig's compileAdmit, of residentRelease and of admitHook has one here, with the
program asked again after it: a refused file changes nothing.
"""

GREET = 'func Greet(tWho)\n\treturn "hello " + tWho\nend\n'
COUNTER = '''class Counter
	iCount = 0
	tName = "counter"
	def Up
		iCount++
		return iCount
	end
	def Say(tWord)
		return tWord + " " + tName + " " + String(iCount)
	end
end
'''
# a program that asks for what is given to it, and says what a refusal said
TRIED = '''func Tried(tVerb, tName, tSource)
	try
		switch tVerb
		case "code"
			AdmitCode(tName, tSource)
		case "file"
			AdmitFile(tName)
		case "replace"
			ReplaceCode(tName, tSource)
		case "replacefile"
			ReplaceFile(tName)
		case "release"
			ReleaseCode(tName)
		case "releasefile"
			ReleaseFile(tName)
		end
		return "done " + tVerb + " " + tName
	catch e
		return "refused: " + e.Message()
	end
end
'''


PLAIN = 'class Plain\n\tdef One\n\t\treturn 1\n\tend\nend\n'


def lines(*texts):
    return '\n'.join(texts) + '\n'


def quoted(source):
    """a source given as text by a program: its lines joined by the character 10"""
    return ' + Char(10) + '.join('"%s"' % l.replace('"', "'") if "'" not in l else "'%s'" % l for l in source.rstrip('\n').split('\n'))


def admitted():
    """files taken in one after another, and what refuses one"""
    user = lines('print Greet("b")', 'func Twice(iN)', '\treturn iN * 2', 'end')
    out = {
        'two-files': ({'a.haro': GREET + 'print "a starts"\n', 'b.haro': user, 'c.haro': 'print Twice(4)\nprint Greet("c")\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'a-global-goes-on': ({'a.haro': 'iCount = 1\n$vAll = [1, 2]\n', 'b.haro': 'iCount += 1\nAdd($vAll, 3)\nprint iCount\nprint Len($vAll)\n',
                              'c.haro': 'print iCount\nprint $vAll\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'called-before-it-is-there': ({'a.haro': 'func Ask\n\treturn Later(2)\nend\n', 'b.haro': 'print Ask()\n', 'c.haro': 'func Later(iN)\n\treturn iN + 40\nend\n', 'd.haro': 'print Ask()\n'},
                                      [['a.haro', 'b.haro', 'c.haro', 'd.haro']]),
        'main-runs-once-a-file': ({'a.haro': 'print "a"\nfunc Main\n\tprint "main of a"\nend\n', 'b.haro': 'print "b"\n'}, [['a.haro', 'b.haro']]),
        'a-load': ({'a.haro': 'load "lib.haro"\nprint Greet("a")\n', 'lib.haro': GREET + 'print "lib"\n', 'b.haro': 'load "lib.haro"\nprint Greet("b")\n', 'c.haro': 'load "other.haro"\nprint Second()\n',
                    'other.haro': 'func Second\n\treturn "second"\nend\n'}, [['a.haro', 'b.haro', 'c.haro', 'lib.haro']]),
        'a-load-that-is-not-there': ({'a.haro': GREET, 'b.haro': 'load "none.haro"\nprint 1\n', 'c.haro': 'print Greet("c")\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'a-file-that-is-not-there': ({'a.haro': GREET, 'c.haro': 'print Greet("c")\n'}, [['a.haro', 'none.haro', 'c.haro'], ['none.haro'], []]),
        'the-same-file-twice': ({'a.haro': GREET + 'print "a"\n'}, [['a.haro', 'a.haro', './a.haro']]),
        'one-that-is-not-read': ({'a.haro': GREET, 'b.haro': 'print "b"\nif 1 = \n', 'c.haro': 'print Greet("c")\n'}, [['a.haro', 'b.haro', 'c.haro'], ['b.haro', 'a.haro']]),
        'a-statement-that-does-not-compile': ({'a.haro': GREET, 'b.haro': 'print "b"\nlet iX = "a text"\nfunc New2\n\treturn 1\nend\n', 'c.haro': 'print Greet("c")\nprint New2()\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'a-function-twice': ({'a.haro': GREET, 'b.haro': 'print "b"\n' + GREET.replace('hello', 'other'), 'c.haro': 'print Greet("c")\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'a-class-twice': ({'a.haro': COUNTER, 'b.haro': 'print "b"\n' + COUNTER, 'c.haro': 'oOne = new Counter()\nprint oOne.Up()\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'a-global-a-function-reads': ({'a.ring': 'func Total\n\treturn nSum\n', 'b.ring': 'nSum = 3\nsee Total() + nl\n', 'c.ring': 'try\n\tsee Total() + nl\ncatch\n\tsee cCatchError + nl\ndone\n'},
                                      [['a.ring', 'b.ring', 'c.ring']]),
        'an-error-stops-one-file': ({'a.haro': 'print "one"\nprint 1 / 0\nprint "never"\nfunc Kept\n\treturn "kept"\nend\n', 'b.haro': 'print Kept()\n'}, [['a.haro', 'b.haro']]),
        'an-error-in-a-function': ({'a.haro': 'func Half(iN)\n\treturn 1 / iN\nend\n', 'b.haro': 'print "b"\nprint Half(0)\n', 'c.haro': 'print Half(2)\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'one-that-ends-the-program': ({'a.haro': 'print "a"\nShutdown(3)\n', 'b.haro': 'print "never"\n'}, [['a.haro', 'b.haro']]),
        'classes-after-the-first': ({'a.haro': COUNTER + 'oOne = new Counter()\n', 'b.haro': 'class Louder from Counter\n\tiBy = 10\n\tdef Up\n\t\tiCount += iBy\n\t\treturn super.Up()\n\tend\nend\n',
                                     'c.haro': 'oTwo = new Louder()\nprint oTwo.Up()\nprint oOne.Up()\nprint oTwo.Say("two")\nprint ClassName(oTwo)\nprint ParentClassName(oTwo)\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        # HF-223: the Zig program took it in until 2026-12-30, and a class made on top of the two read one attribute for another
        'a-parent-that-comes-late-and-a-third': ({'a.haro': 'class First\n\tiOne = 1\nend\n', 'b.haro': 'class Louder from Counter\n\tiBy = 10\nend\n', 'c.haro': COUNTER, 'd.haro': 'class Third from Louder\n\tiThird = 3\n\tdef Everything\n\t\treturn [iBy, iThird, iCount]\n\tend\nend\n',
                                                  'e.haro': 'oOne = new Third()\nprint oOne.Everything()\n'}, [['a.haro', 'b.haro', 'c.haro', 'd.haro', 'e.haro'], ['b.haro', 'd.haro', 'c.haro']]),
        'a-parent-that-comes-late': ({'a.haro': GREET, 'b.haro': 'class Louder from Counter\n\tiBy = 10\nend\n', 'c.haro': COUNTER, 'd.haro': 'print Greet("d")\n'}, [['a.haro', 'b.haro', 'c.haro', 'd.haro']]),
        'records-and-choices': ({'a.haro': 'record User\n\ttName\n\tiAge\nend\nchoice Side\n\tLeft\n\tRight\nend\n', 'b.haro': 'rOne = User("ada", 36)\nprint rOne\nprint rOne.iAge\nkSide = Side.Right\nprint kSide\n',
                                 'c.haro': 'func Turn(pkSide of Side)\n\treturn pkSide = Side.Left\nend\nprint Turn(Side.Left)\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'maybe-and-named': ({'a.haro': 'func Find(tKey) maybe\n\tif tKey = "a"\n\t\treturn 1\n\tend\n\treturn none\nend\nfunc Move(piBy = 2, ptWay = "up")\n\treturn ptWay + String(piBy)\nend\n',
                             'b.haro': 'print Find("a") else 0\nprint Find("b") else 0\nprint Move(Way: "down")\nprint Move(5)\n'}, [['a.haro', 'b.haro']]),
        'ring-and-haro': ({'a.ring': 'func Old(x)\n\treturn x = 1\n', 'b.haro': 'bOne = Old(1)\nif bOne\n\tprint "yes"\nend\nprint 7 / 2\n', 'c.ring': 'see 7 / 2\nsee nl\nsee OLD(2)\n'}, [['a.ring', 'b.haro', 'c.ring']]),
        'eval-in-it': ({'a.haro': GREET, 'b.haro': 'Eval("print Greet(\'eval\')")\nEval("$iMade = 5")\nprint $iMade\n', 'c.haro': 'Eval("func Made(iN)" + Char(10) + "return iN" + Char(10) + "end")\nprint Made(7)\n'}, [['a.haro', 'b.haro', 'c.haro']]),
        'a-nameless-function': ({'a.haro': 'xTwice = func iN { return iN * 2 }\nprint call xTwice(4)\n', 'b.haro': 'print call xTwice(5)\n'}, [['a.haro', 'b.haro']]),
        'nothing-given': ({}, [[]]),
    }
    return out


# the counter with two attributes more
GAINED = COUNTER.replace('\tdef Up', '\tvSeen = [7]\n\tiStep = 5\n\tdef Up').replace('\t\tiCount++\n', '\t\tiCount += iStep\n\t\tvSeen = [iCount, iStep]\n')


def replaced():
    """a file that replaces what the program holds, and what refuses it"""
    use = 'print Greet("later")\n'
    make = 'oOne = new Counter()\nprint oOne.Up()\n'
    after = 'print oOne.Up()\nprint oOne.Say("old")\noNew = new Counter()\nprint oNew.Say("new")\n'

    def on(cls, more=after):
        return {'a.haro': COUNTER, 'b.haro': make, 'r.haro': cls, 'c.haro': more}, [['a.haro', 'b.haro', '--replace', 'r.haro', 'c.haro']]
    return {
        'a-function': ({'a.haro': GREET + 'func Ask\n\treturn Greet("ask")\nend\n', 'r.haro': GREET.replace('hello', 'good day'), 'c.haro': use + 'print Ask()\n'}, [['a.haro', '--replace', 'r.haro', 'c.haro']]),
        'its-own-file': ({'a.haro': GREET, 'c.haro': use}, [['a.haro', '--replace', 'a.haro', 'c.haro', '--replace', 'a.haro']]),
        'twice': ({'a.haro': GREET, 'r.haro': GREET.replace('hello', 'one'), 's.haro': GREET.replace('hello', 'two'), 'c.haro': use, 'd.haro': 'print Greet("d")\n'},
                  [['a.haro', '--replace', 'r.haro', 'c.haro', '--replace', 's.haro', 'd.haro']]),
        'and-a-new-one': ({'a.haro': GREET, 'r.haro': GREET.replace('hello', 'one') + 'func More\n\treturn Greet("more")\nend\nprint More()\n', 'c.haro': use}, [['a.haro', '--replace', 'r.haro', 'c.haro']]),
        'another-count': ({'a.haro': GREET, 'r.haro': 'func Greet(tWho, tHow)\n\treturn tHow + tWho\nend\n', 'c.haro': use}, [['a.haro', '--replace', 'r.haro', 'c.haro']]),
        'nothing': ({'a.haro': GREET, 'r.haro': 'func Second\n\treturn 1\nend\n', 'c.haro': use}, [['a.haro', '--replace', 'r.haro', 'c.haro']]),
        'another-kind-of-answer': ({'a.haro': 'func Made\n\treturn 1\nend\nfunc Used\n\txOne = Made()\n\treturn [xOne]\nend\nprint Used()\n', 'r.haro': 'func Made\n\treturn "a text"\nend\n', 'c.haro': 'print Used()\n'},
                                   [['a.haro', '--replace', 'r.haro', 'c.haro']]),
        'a-method': on(COUNTER.replace('iCount++', 'iCount += 100')),
        'a-method-more': on(COUNTER.replace('\tdef Say', '\tdef Down\n\t\tiCount--\n\t\treturn iCount\n\tend\n\tdef Say'), after + 'print oOne.Down()\n'),
        'a-method-less': on(COUNTER[:COUNTER.index('\tdef Say')] + 'end\n', 'print oOne.Up()\nprint oOne.Say("gone")\n'),
        'a-first-value': on(COUNTER.replace('"counter"', '"meter"')),
        'an-attribute-more': on(GAINED, after + 'print oOne.vSeen\nprint oNew.vSeen\n'),
        'an-attribute-more-that-runs-code': on(GAINED.replace('iStep = 5', 'iStep = Len("five")')),
        'an-attribute-more-twice': on(GAINED.replace('iStep = 5', 'iStep = 5\n\tiStep = 6')),
        'an-attribute-more-that-is-used': on(GAINED.replace('iStep = 5', 'iStep = 5\n\tprint iStep')),
        'an-attribute-less': on(COUNTER.replace('\ttName = "counter"\n', '').replace(' + tName', '')),
        'attributes-in-another-order': on(COUNTER.replace('\tiCount = 0\n\ttName = "counter"\n', '\ttName = "counter"\n\tiCount = 0\n')),
        'another-parent': on('class Base\n\tiBase = 1\nend\n' + COUNTER.replace('class Counter', 'class Counter from Base')),
        'code-at-new': on(COUNTER.replace('iCount = 0', 'iCount = Len("four")')),
        'code-in-the-class': ({'a.haro': PLAIN, 'b.haro': 'oOne = new Plain()\nprint oOne.One()\n', 'r.haro': PLAIN.replace('\tdef', '\tprint "made"\n\tdef'), 'c.haro': 'oTwo = new Plain()\nprint oTwo.One()\n'},
                              [['a.haro', 'b.haro', '--replace', 'r.haro', 'c.haro'], ['r.haro', 'b.haro', '--replace', 'a.haro', 'c.haro']]),
        'an-init-more': on(COUNTER.replace('\tdef Up', '\tdef Init(iFrom)\n\t\tiCount = iFrom\n\tend\n\tdef Up')),
        'a-method-of-another-count': on(COUNTER.replace('def Say(tWord)', 'def Say(tWord, tMore)')),
        'an-inherited-class': ({'a.haro': COUNTER + 'class Louder from Counter\n\tiBy = 10\nend\n', 'b.haro': 'oOne = new Louder()\nprint oOne.Up()\n', 'r.haro': COUNTER.replace('iCount++', 'iCount += 100'), 'c.haro': 'print oOne.Up()\n',
                                's.haro': COUNTER.replace('\tdef Up', '\tiStep = 5\n\tdef Up'), 'd.haro': 'print oOne.Up()\n'}, [['a.haro', 'b.haro', '--replace', 'r.haro', 'c.haro', '--replace', 's.haro', 'd.haro']]),
        'super-reaches-the-new-one': ({'a.haro': COUNTER, 'b.haro': 'class Louder from Counter\n\tdef Up\n\t\tsuper.Up()\n\t\treturn super.Up()\n\tend\nend\noOne = new Louder()\nprint oOne.Up()\n',
                                       'r.haro': COUNTER.replace('iCount++', 'iCount += 100'), 'c.haro': 'print oOne.Up()\n'}, [['a.haro', 'b.haro', '--replace', 'r.haro', 'c.haro']]),
    }


def released():
    """the last file taken back, and what refuses it"""
    more = 'iMore = 5\nprint "more"\nfunc More\n\treturn MoreYet()\nend\nfunc MoreYet\n\treturn 6\nend\n'
    return {
        'the-last': ({'a.haro': GREET, 'b.haro': more, 'c.haro': 'print Greet("c")\n'}, [['a.haro', 'b.haro', '--release', 'b.haro', 'c.haro', '--release', 'c.haro', '--release', 'a.haro']]),
        'then-given-again': ({'a.haro': GREET, 'b.haro': 'print "b"\nfunc Bee\n\treturn 1\nend\n', 'c.haro': 'print Bee()\n'}, [['a.haro', 'b.haro', '--release', 'b.haro', 'b.haro', 'c.haro']]),
        'then-called': ({'a.haro': 'func Ask\n\treturn Bee()\nend\n', 'b.haro': 'print "b"\nfunc Bee\n\treturn 1\nend\n', 'c.haro': 'print Ask()\n', 'd.haro': 'print Ask()\n'},
                        [['a.haro', 'b.haro', 'c.haro', '--release', 'c.haro', '--release', 'b.haro', 'd.haro']]),
        'its-global': ({'a.haro': GREET, 'b.haro': '$iOne = 41\nprint $iOne\n', 'c.haro': '$iTwo = Three()\nprint $iTwo\nfunc Three\n\treturn 3\nend\n', 'd.haro': '$iOther = 9\nprint $iOther\n'}, [['a.haro', 'b.haro', '--release', 'b.haro', 'c.haro', 'd.haro']]),
        'not-the-last': ({'a.haro': GREET, 'b.haro': more, 'c.haro': 'print 1\n'}, [['a.haro', 'b.haro', 'c.haro', '--release', 'b.haro']]),
        'nothing-given': ({'a.haro': GREET}, [['--release', 'a.haro'], ['--release', 'a.haro', 'a.haro']]),
        'a-class': ({'a.haro': GREET, 'b.haro': COUNTER, 'c.haro': 'print Greet("c")\n'}, [['a.haro', 'b.haro', '--release', 'b.haro', 'c.haro']]),
        'a-nameless-function': ({'a.haro': GREET, 'b.haro': 'xTwice = func iN { return iN * 2 }\nprint call xTwice(4)\n'}, [['a.haro', 'b.haro', '--release', 'b.haro']]),
        'a-replacement': ({'a.haro': GREET, 'r.haro': GREET.replace('hello', 'good day')}, [['a.haro', '--replace', 'r.haro', '--release', 'r.haro', '--release', 'a.haro']]),
        'a-refused-one': ({'a.haro': GREET, 'b.haro': GREET}, [['a.haro', 'b.haro', '--release', 'b.haro', '--release', 'a.haro']]),
        'what-it-gave-stays': ({'a.haro': '$vKept = []\nfunc Keep(xOne)\n\tAdd($vKept, xOne)\nend\n', 'b.haro': 'Keep("a literal of b")\nKeep([1, [2, "three"]])\n', 'c.haro': 'print $vKept\n'}, [['a.haro', 'b.haro', '--release', 'b.haro', 'c.haro']]),
        'attached-to-a-class': ({'a.haro': COUNTER, 'b.haro': 'func Down\n\treturn 0\nend\noOne = new Counter()\nAddMethod(oOne, "down", :Down)\nprint oOne.Down()\n'.replace(':Down', '"down"')}, [['a.haro', 'b.haro', '--release', 'b.haro']]),
    }


def from_inside():
    """a program that takes in code itself: what each verb answers, and what a refusal raises"""
    made = lines('func Made(iN)', 'return iN + 1', 'end')
    host = TRIED + GREET
    out = {
        'code': ({'a.haro': lines('AdmitCode("made.haro", %s)' % quoted(made), 'print Made(1)', 'func Later', '\treturn Made(41)', 'end', 'print Later()')}, [['a.haro']]),
        'file': ({'a.haro': 'print "before"\nAdmitFile("b.haro")\nprint Twice(4)\n', 'b.haro': 'print "b"\nfunc Twice(iN)\n\treturn iN * 2\nend\n'}, [['a.haro'], ['a.haro', 'b.haro']]),
        'refusals': ({'a.haro': host + lines(
            'print Tried("code", "one.haro", %s)' % quoted(made), 'print Made(1)', 'print Tried("code", "one.haro", %s)' % quoted(made), 'print Tried("code", "two.haro", %s)' % quoted(made),
            'print Tried("code", "bad.haro", "print 1 +")', 'print Tried("code", "bad2.haro", "let iX = \'a text\'")', 'print Tried("file", "none.haro", "")', 'print Tried("replace", "r.haro", %s)' % quoted(GREET.replace('hello', 'good day')),
            'print Greet("after")', 'print Tried("replace", "r2.haro", "func Second" + Char(10) + "return 1" + Char(10) + "end")', 'print Tried("replacefile", "none.haro", "")', 'print Tried("release", "one.haro", "")',
            'print Tried("releasefile", "a.haro", "")', 'print Made(2)')}, [['a.haro']]),
        'its-error-comes-back': ({'a.haro': TRIED + lines('print Tried("code", "one.haro", "print 1 / 0")', 'print Tried("code", "two.haro", "func Bad" + Char(10) + "raise(\'mine\')" + Char(10) + "end" + Char(10) + "Bad()")',
                                                         'AdmitCode("three.haro", "print 2 / 0")', 'print "never"'), 'b.haro': 'print "b"\n'}, [['a.haro', 'b.haro']]),
        'released-after-each-call': ({'a.haro': lines('for i = 1 to 5', '\tAdmitCode("job.haro", "func Job(iN)" + Char(10) + "return iN * " + String(i) + Char(10) + "end")', '\tprint RunJob(i)', '\tReleaseCode("job.haro")', 'end',
                                                       'func RunJob(iN)', '\treturn Job(iN)', 'end')}, [['a.haro']]),
        'a-frame-of-it-runs': ({'a.haro': TRIED + lines('AdmitCode("job.haro", "func Job" + Char(10) + "return Tried(\'release\', \'job.haro\', \'\')" + Char(10) + "end")', 'print Job()', 'print Tried("release", "job.haro", "")')}, [['a.haro']]),
        'replaced-while-it-runs': ({'a.haro': lines('func Step(iN)', '\tif iN = 0', '\t\tReplaceCode("step.haro", "func Step(iN)" + Char(10) + "return \'new \' + String(iN)" + Char(10) + "end")', '\t\treturn "old " + Step(1)', '\tend',
                                                     '\treturn "old body " + String(iN)', 'end', 'print Step(0)', 'print Step(0)')}, [['a.haro']]),
        'admitted-from-an-admitted-one': ({'a.haro': 'AdmitFile("b.haro")\nprint "a ends"\nprint See2()\n', 'b.haro': 'print "b"\nAdmitFile("c.haro")\nprint "b ends"\nfunc See2\n\treturn Cee()\nend\n', 'c.haro': 'print "c"\nfunc Cee\n\treturn 3\nend\n'},
                                          [['a.haro']]),
        'a-class-by-code': ({'a.haro': lines('AdmitCode("counter.haro", %s)' % quoted(COUNTER), 'AdmitCode("use.haro", "oMade = new Counter()" + Char(10) + "print oMade.Up()")', 'print oMade.Up()')}, [['a.haro']]),
        'not-in-a-plain-run': ({'a.haro': 'print AdmitState()\nAdmitCode("one.haro", "print 1")\n'}, [['a.haro'], 'a.haro']),
        'new-before-the-class': ({'a.haro': lines('func Make', '\ttry', '\t\toOne = new Counter()', '\t\treturn oOne.Up()', '\tcatch e', '\t\treturn e.Message()', '\tend', 'end', 'func MakeFrom(iN)', '\toOne = new Meter(iN)', '\treturn oOne.iFrom', 'end', 'print Make()'),
                                  'b.haro': COUNTER, 'c.haro': 'print Make()\n', 'd.haro': 'class Meter\n\tiFrom = 0\n\tdef Init(iN)\n\t\tiFrom = iN\n\tend\nend\n', 'e.haro': 'print MakeFrom(12)\n',
                                  'r.haro': COUNTER.replace('iCount = 0', 'iCount = 50'), 'f.haro': 'print Make()\n'}, [['a.haro', 'b.haro', 'c.haro', 'd.haro', 'e.haro', '--replace', 'r.haro', 'f.haro'], ['a.haro', 'e.haro']]),
        'addmethod-lives-on': ({'a.haro': COUNTER, 'b.haro': 'func Down\n\treturn 0 - 1\nend\noOne = new Counter()\nAddMethod(oOne, "down", "down")\nprint oOne.Down()\n', 'c.haro': 'class Third\n\tiX = 1\nend\n', 'd.haro': 'print oOne.Down()\nprint oOne.Up()\n'},
                               [['a.haro', 'b.haro', 'c.haro', 'd.haro']]),
        'code-is-read-by-its-name': ({'a.haro': TRIED + lines('print Tried("code", "one", "see 7 / 2 + nl")', 'print Tried("code", "one.haro", "print 7 / 2")', 'print Tried("code", "two", "print 1")', 'print Tried("code", "two.haro", "see 1")')}, [['a.haro']]),
        'many': ({'a.haro': lines('for i = 1 to 300', '\tAdmitCode("f" + String(i) + ".haro", "func F" + String(i) + "(iN)" + Char(10) + "return iN + " + String(i) + Char(10) + "end" + Char(10) + "$iLast = F" + String(i) + "(" + String(i) + ")")',
                                   'end', 'print $iLast', 'print F300(1) + F1(1) + F150(0)')}, [['a.haro'], (['a.haro'], {'HARO_RESIDENT_BLOB': '1'})]),
    }
    return out


def apps():
    """an app has names of its own, then the base's, and another app's through what it exports"""
    tally = lines('$iAll = 0', 'func Count(iN)', '$iAll += iN', 'return $iAll', 'end', 'func Hidden', 'return "tally"', 'end')
    head = lines('func Hidden', '\treturn "base"', 'end', 'func Shared', '\treturn "shared"', 'end') + lines(
        'func Said(tVerb, tApp, tSource, vNames)', '\ttry', '\t\tif tVerb = "admit"', '\t\t\tAdmitApp(tApp, tSource, vNames)', '\t\telse', '\t\t\tReplaceApp(tApp, tSource)', '\t\tend', '\t\treturn "done " + tApp', '\tcatch e', '\t\treturn "refused: " + e.Message()', '\tend', 'end')
    return {
        'an-app': ({'a.haro': head + lines('print Said("admit", "tally", %s, ["count"])' % quoted(tally), 'print Hidden()', 'AdmitCode("ask.haro", "print tally.Count(3)" + Char(10) + "print tally.Count(4)")')}, [['a.haro']]),
        'its-names-first': ({'a.haro': head + lines('print Said("admit", "one", "func Hidden" + Char(10) + "return \'one\'" + Char(10) + "end" + Char(10) + "see Hidden() + Shared() + nl", [])', 'print Hidden()')}, [['a.haro']]),
        'two-apps': ({'a.haro': head + lines('print Said("admit", "one", "func Me" + Char(10) + "return 1" + Char(10) + "end", ["me"])', 'print Said("admit", "two", "func Me" + Char(10) + "return 2 + one.Me()" + Char(10) + "end" + Char(10) + "see Me() + nl", ["me"])',
                                             'AdmitCode("ask.haro", "print one.Me() + two.Me()")')}, [['a.haro']]),
        'what-is-not-exported': ({'a.haro': head + lines('print Said("admit", "tally", %s, ["count"])' % quoted(tally), 'AdmitCode("ask.haro", "print tally.Hidden()")')}, [['a.haro']]),
        'refusals': ({'a.haro': head + lines('print Said("admit", "9no", "see 1", [])', 'print Said("admit", "", "see 1", [])', 'print Said("admit", "one", "see 1", [5])', 'print Said("admit", "one", "see 1", ["none"])',
                                             'print Said("admit", "one", "see 1 +", [])', 'print Said("replace", "one", "func Me" + Char(10) + "return 1" + Char(10) + "end", [])', 'print Said("admit", "one", "func Me" + Char(10) + "return 1" + Char(10) + "end", ["me"])',
                                             'print Said("admit", "one", "func Me" + Char(10) + "return 1" + Char(10) + "end", ["me"])', 'print Said("replace", "one", "func Me" + Char(10) + "return 5" + Char(10) + "end", [])',
                                             'AdmitCode("ask.haro", "print one.Me()")')}, [['a.haro']]),
        'a-class-of-an-app': ({'a.haro': head + lines('print Said("admit", "ledger", %s, ["entry"])' % quoted('class Entry\n\tiSum = 4\n\tdef Sum\n\t\treturn iSum\n\tend\nend\noOne = new Entry()\nsee oOne.Sum()\nsee nl\n'),
                                                      'AdmitCode("ask.haro", "oTwo = new ledger.Entry()" + Char(10) + "print oTwo.Sum()" + Char(10) + "print ClassName(oTwo)")')}, [['a.haro']]),
        'released': ({'a.haro': head + lines('print Said("admit", "one", "func Me" + Char(10) + "return 1" + Char(10) + "end", ["me"])', 'try', '\tReleaseCode("one")', 'catch e', '\tprint e.Message()', 'end')}, [['a.haro']]),
    }


def in_the_background():
    """one compile on a thread of its own: started, asked about, and put in where the program says"""
    made = quoted(lines('func Made(iN)', 'return iN + 1', 'end', 'print "made starts"'))

    def tried(*body):
        return lines('try', *['\t' + b for b in body], 'catch e', '\tprint e.Message()', 'end')
    wait = 'print AdmitState(20000)'
    return {
        'started-and-finished': ({'a.haro': lines('print AdmitState()', 'AdmitStart("admitcode", "made.haro", %s)' % made, wait, 'AdmitFinish()', 'print AdmitState()', 'print Made(1)')}, [['a.haro']]),
        'a-file': ({'a.haro': lines('AdmitStart("admitfile", "b.haro")', wait, 'AdmitFinish()', 'print Bee()'), 'b.haro': 'print "b"\nfunc Bee\n\treturn 2\nend\n'}, [['a.haro']]),
        'the-other-verbs': ({'a.haro': GREET + lines('AdmitStart("replacecode", "greet", %s)' % quoted(GREET.replace('hello', 'good day')), 'print Greet("a")', wait, 'print Greet("b")', 'AdmitFinish()', 'print Greet("c")',
                                                     'AdmitStart("replacefile", "r.haro")', 'AdmitFinish()', 'print Greet("d")', 'AdmitStart("admitapp", "one", "func Me" + Char(10) + "return 1" + Char(10) + "end", ["me"])', 'AdmitFinish()',
                                                     'AdmitCode("ask.haro", "print one.Me()")', 'AdmitStart("replaceapp", "one", "func Me" + Char(10) + "return 5" + Char(10) + "end")', 'AdmitFinish()', 'AdmitCode("ask2.haro", "print one.Me()")'),
                             'r.haro': GREET.replace('hello', 'good night')}, [['a.haro']]),
        'a-refused-one': ({'a.haro': GREET + lines('AdmitStart("admitcode", "again", %s)' % quoted(GREET), wait) + tried('AdmitFinish()') + 'print AdmitState()\nprint Greet("after")\n'}, [['a.haro']]),
        'one-at-a-time': ({'a.haro': lines('AdmitStart("admitcode", "made.haro", %s)' % made) + tried('AdmitCode("two.haro", "print 2")') + tried('AdmitStart("admitcode", "two.haro", "print 2")') + tried('ReleaseCode("two")') + tried('ReplaceCode("two", "print 2")')
                           + 'AdmitFinish()\nprint Made(1)\n'}, [['a.haro']]),
        'none-started': ({'a.haro': tried('AdmitFinish()') + tried('AdmitStart("nothing", "one")') + tried('AdmitStart("admitcode", "one")') + 'print "goes on"\n'}, [['a.haro']]),
        'never-finished': ({'a.haro': GREET + lines('AdmitStart("admitcode", "made.haro", %s)' % made, wait), 'b.haro': 'print Greet("b")\nprint Made(1)\n'}, [['a.haro', 'b.haro']]),
        'its-error': ({'a.haro': lines('AdmitStart("admitcode", "bad.haro", "print 1 / 0")') + tried('AdmitFinish()') + 'print "goes on"\n'}, [['a.haro']]),
    }


def steps():
    """A limit of steps (RADAR-STEPLIMIT-01), which only the Rust program has: `--steps N` gives each file after it N steps, and N to each code that a
    program admits itself. The answers are written by hand (fixtures.json, `differs`)."""
    return {
        'a-file-stops': ({'a.haro': 'func One\n\treturn 1\nend\nprint "a"\nwhile true\n\tiN = 1\nend\nprint "never"\n', 'b.haro': 'print One()\n'}, [['--steps', '1000', 'a.haro', 'b.haro']]),
        'nothing-catches-it': ({'a.haro': 'try\n\twhile true\n\t\tiN = 1\n\tend\ncatch e\n\tprint "caught"\nfinally\n\tprint "finally"\nend\nprint "after"\n', 'b.haro': 'print "b"\n'}, [['--steps', '50', 'a.haro', 'b.haro']]),
        'each-has-its-own': ({'a.haro': 'for i = 1 to 6\nend\nprint "a"\n', 'b.haro': 'for i = 1 to 6\nend\nprint "b"\n'}, [['--steps', '8', 'a.haro', 'b.haro'], ['--steps', '3', 'a.haro', '--steps', '8', 'b.haro'], ['a.haro', '--steps', '3', 'b.haro']]),
        'code-a-program-asks-for': ({'host.haro': 'func Asks(tName, tCode)\n\ttry\n\t\tAdmitCode(tName, tCode)\n\t\tprint "ran"\n\tcatch e\n\t\tprint e.Message()\n\tend\nend\nfor i = 1 to 200\nend\nAsks("one.haro", "func Agent" + Char(10) + "return 7" + Char(10) + "end" + Char(10) + "while true" + Char(10) + "end")\nprint Agent()\nAsks("two.haro", "print 2")\nfor i = 1 to 200\nend\nprint "host ends"\n'}, [['host.haro', '--steps', '50']]),
        'its-own-try': ({'host.haro': 'func Asks(tName, tCode)\n\ttry\n\t\tAdmitCode(tName, tCode)\n\t\tprint "ran"\n\tcatch e\n\t\tprint e.Message()\n\tend\nend\nAsks("one", "try" + Char(10) + "while true" + Char(10) + "end" + Char(10) + "catch" + Char(10) + "see 1" + Char(10) + "done" + Char(10) + "see 2")\nprint "host"\n'}, [['host.haro', '--steps', '50']]),
        'inside-an-eval': ({'a.haro': 'try\n\tEval("while true" + Char(10) + "end")\ncatch e\n\tprint "caught"\nend\nprint "after"\n', 'b.haro': 'print "b"\n'}, [['--steps', '50', 'a.haro', 'b.haro']]),
        'a-method-of-an-operator': ({'a.haro': 'class Odd\n\tdef operator(tOp, xOther)\n\t\twhile true\n\t\tend\n\tend\nend\noOdd = new Odd()\ntry\n\tprint oOdd + 1\ncatch e\n\tprint "caught"\nend\n', 'b.haro': 'print "b"\n'}, [['--steps', '50', 'a.haro', 'b.haro']]),
        'the-held-one-stays': ({'host.haro': 'func Asks(tName, tCode)\n\ttry\n\t\tAdmitCode(tName, tCode)\n\t\tprint "ran"\n\tcatch e\n\t\tprint e.Message()\n\tend\nend\nAsks("one.haro", "func Agent" + Char(10) + "return 7" + Char(10) + "end")\ntry\n\tReplaceCode("two.haro", "func Agent" + Char(10) + "return (" + Char(10) + "end")\ncatch e\n\tprint "refused"\nend\nprint Agent()\n'}, [['host.haro', '--steps', '50']]),
        'beside-the-program': ({'host.haro': 'AdmitStart("admitcode", "one", "while true" + Char(10) + "end")\nprint AdmitState(20000)\ntry\n\tAdmitFinish()\ncatch e\n\tprint e.Message()\nend\nfor i = 1 to 200\nend\nprint "host"\n'}, [['host.haro', '--steps', '50']]),
        'a-wrong-number': ({'a.haro': 'print 1\n'}, [['--steps'], ['--steps', '0', 'a.haro'], ['a.haro', '--steps', 'many']]),
    }


GROUPS = {'admitted': admitted, 'replaced': replaced, 'released': released, 'inside': from_inside, 'app': apps, 'background': in_the_background, 'steps': steps}
