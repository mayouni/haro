"""Haro v0.116 (D62, D81; doc/PROOF.md section 6): contracts. What a function asks for, what it gives back, and what a loop keeps, each written on a
line of its own and asked while the program runs. The fixtures, written before any code.

    func Withdraw(pdBalance, pdAmount)
        requires pdAmount > 0.00
        requires pdAmount <= pdBalance
        ensures result = pdBalance - pdAmount
        return pdBalance - pdAmount
    end

    while iLeft > 0
        invariant iLeft + iDone = piAll
        ...
    end

`requires` and `ensures` stand first in a function's body, `invariant` first in a loop's. `result` is what the function answers, and an `ensures` alone
reads it. The condition is the one that a CONSTRAINT writes: `and`, `or`, `not`, the comparisons, `contains`, `absent`, `present`, `empty`, `nonempty`,
and a quantifier, which names each item: `all nMark in pvMarks where nMark >= 0`, `some tName in pvNames where tName = ptName`. A contract only asks:
it gives no name a value, and calls nothing but a built-in that reads what it is given.

    Error (CONTRACT_REQUIRES) : `Withdraw` requires `pdAmount > 0.00` (line 2 of bank.haro), and pdAmount is -5.00
    Error (CONTRACT_ENSURES) : `Withdraw` ensures `result >= 0.00` (line 4 of bank.haro), and result is -5.00
    Error (CONTRACT_INVARIANT) : a loop of `Count` keeps `iLeft >= 0` (line 9 of bank.haro), and iLeft is -1

A clause that cannot be one is refused when compiling, and its function never begins: CONTRACT_PLACE, CONTRACT_NAMES, CONTRACT_ASKS, EMPTY_CONTRACT.

R what a function asks for, E what it gives back, I what a loop keeps, Q the conditions, F what is refused when compiling, T with `uses`, `total` and
the proof profile, K a kept image, a kept library, an Eval and a resident, G a .ring file, C what `haro check` and its facts say.

  python spike/v116/gen_fixtures.py
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []
ASK = 'Error (CONTRACT_REQUIRES) : '
GIVE = 'Error (CONTRACT_ENSURES) : '
KEEP = 'Error (CONTRACT_INVARIANT) : '
NOT = 'Haro refused this statement ('
PLACE, NAMES, ASKS, EMPTY = (NOT + k + ' -- ' for k in ('CONTRACT_PLACE', 'CONTRACT_NAMES', 'CONTRACT_ASKS', 'EMPTY_CONTRACT'))


def case(cid, what, main, has, exit_code=0, files=None, name='main.haro', **more):
    c = {'id': cid, 'what': what, 'files': dict({name: main}, **(files or {})), 'runs': more.pop('runs', None) or [[name] + more.pop('args', [])],
         'has': has if isinstance(has, list) else [has], 'exit': exit_code}
    c.update({k: v for k, v in more.items() if v is not None})
    cases.append(c)


def held(cid, what, main, has, **more):
    """every clause holds: what it prints, and nothing else"""
    case(cid, what, main, has, lacks=['CONTRACT', 'refused'], **more)


def caught(body, after='print "after"\n'):
    """statements at the top of a program, and what an error of them says"""
    return 'try\n' + ''.join('\t' + line + '\n' for line in body.rstrip('\n').split('\n')) + 'catch e\n\tprint e.Code() + ": " + e.Message()\nend\n' + after


def func(head, *lines):
    """a function or a method, its lines one tab in"""
    return head + '\n' + ''.join('\t' + line + '\n' for line in lines) + 'end\n'


# ---- R: what a function asks for ------------------------------------------------------------------------------------------------------------------
TAKE = func('func Withdraw(pdBalance, pdAmount)', 'requires pdAmount > 0.00', 'requires pdAmount <= pdBalance', 'print "inside"', 'return pdBalance - pdAmount')
held('R01', 'both clauses hold', 'print Withdraw(10.00, 4.00)\n\n' + TAKE, 'inside\n6.00\n')
case('R02', "the first does not: the clause, its line, the value, and who called", 'print "before"\nprint Withdraw(10.00, -5.00)\n\n' + TAKE,
     ['before\n', 'Line 5 ' + ASK + '`Withdraw` requires `pdAmount > 0.00` (line 5 of main.haro), and pdAmount is -5.00', 'Called from line 2'], 1, lacks=['inside'])
case('R03', 'the second does not: each value that it names', 'print Withdraw(10.00, 50.00)\n\n' + TAKE,
     [ASK + '`Withdraw` requires `pdAmount <= pdBalance` (line 5 of main.haro), and pdAmount is 50.00, pdBalance is 10.00'], 1, lacks=['inside'])
case('R04', 'an error as any other: caught, with its code, and the program goes on', caught('print Withdraw(10.00, -5.00)') + TAKE,
     'CONTRACT_REQUIRES: ' + ASK + '`Withdraw` requires `pdAmount > 0.00` (line 8 of main.haro), and pdAmount is -5.00\nafter\n', lacks=['inside'])
SHELF = 'class Shelf\n\tiStock = 3\n' + '\tdef Take(piCount)\n\t\trequires piCount > 0 and piCount <= iStock\n\t\tiStock = iStock - piCount\n\t\treturn iStock\n\tend\nend\n'
case('R05', "a method, and its object's attribute", 'oShelf = new Shelf\nprint oShelf.Take(2)\n' + caught('print oShelf.Take(2)') + SHELF,
     '1\nCONTRACT_REQUIRES: ' + ASK + '`Shelf.Take` requires `piCount > 0 and piCount <= iStock` (line 12 of main.haro), and piCount is 2, iStock is 1\nafter\n')
case('R06', 'the same, with `this`', 'oShelf = new Shelf\n' + caught('print oShelf.Take(5)') + SHELF.replace('piCount > 0 and piCount <= iStock', 'this.iStock >= piCount'),
     '`Shelf.Take` requires `this.iStock >= piCount` (line 11 of main.haro), and this.iStock is 3, piCount is 5\nafter\n')
case('R07', 'what an object is made from', caught('oAge = new Age(-4)') + 'class Age\n\tiYears = 0\n\tdef init(piYears)\n\t\trequires piYears >= 0\n\t\tiYears = piYears\n\tend\nend\n',
     '`Age.init` requires `piYears >= 0` (line 10 of main.haro), and piYears is -4\nafter\n')
case('R08', 'a default that the clause does not take', caught('print Half()') + func('func Half(piN = 3)', 'requires piN > 5', 'return piN'), 'and piN is 3\nafter\n')
case('R09', 'a global', '$iMost = 4\n' + caught('Book(5)') + func('func Book(piSeats)', 'requires piSeats <= $iMost', 'print "booked"'), 'and piSeats is 5, $iMost is 4\nafter\n', lacks=['booked'])
case('R10', 'a choice', 'choice State\n\tOpen\n\tClosed\nend\n' + caught('Go(State.Closed)') + func('func Go(pkState of State)', 'requires pkState != State.Closed', 'print "gone"'),
     ASK + '`Go` requires `pkState != State.Closed`', lacks=['gone'])
case('R11', 'built-ins that read', caught('Name("  ")') + func('func Name(ptName)', 'requires Len(Trim(ptName)) > 0', 'print "named"'), '`Name` requires `Len(Trim(ptName)) > 0` (line 8 of main.haro), and ptName is "  "\nafter\n', lacks=['named'])
case('R12', 'a clause whose own question cannot be asked: the error is that one, at its line', 'print First([])\n\n' + func('func First(pvAll)', 'requires pvAll[1] > 0', 'return pvAll[1]'), ['Line 4 Error (R2)'], 1)
case('R13', 'a clause that is no yes or no', 'print Go(3)\n\n' + func('func Go(piN)', 'requires piN', 'return piN'), ['Line 4 Error (BOOLEAN_EXPECTED) : a condition takes a boolean, and this is an integer'], 1)
held('R14', 'a function that calls itself', 'print Sum(4)\n\n' + func('func Sum(piN)', 'requires piN >= 0', 'ensures result >= piN', 'if piN = 0', '\treturn 0', 'end', 'return piN + Sum(piN - 1)'), '10\n')
case('R15', 'a comment stands among the clauses', caught('Go(1)') + 'func Go(piN)\n\t# what it asks for\n\trequires piN > 0   # a count\n\t# and no more\n\n\trequires piN > 1\n\tprint "gone"\nend\n', '`Go` requires `piN > 1` (line 12 of main.haro), and piN is 1\nafter\n', lacks=['gone'])
case('R16', 'a method of a parent', caught('oLow = new Low\noLow.Set(0)') + 'class High\n\tdef Set(piN)\n\t\trequires piN > 0\n\t\tprint "set"\n\tend\nend\nclass Low from High\n\tiOne = 1\nend\n', '`High.Set` requires `piN > 0`', lacks=['set\n'])
case('R17', 'a long text is cut, and a vector and a map say how much they hold', caught('Go("' + 'a' * 100 + '", [1, 2], ["ada": 1])') + func('func Go(ptT, pvV, pmM)', 'requires Len(ptT) + Len(pvV) + Len(pmM) < 5', 'print "gone"'),
     'and ptT is "' + 'a' * 60 + '..." (100), pvV is a vector of 2, pmM is a map of 1\nafter\n', lacks=['gone'])
case('R18', 'a float and a decimal, every digit of them', caught('Go(0.001f, 1 / 8)') + func('func Go(pfA, pdB)', 'requires pfA > 1.0f and pdB > 3', 'print "gone"'), ', and pfA is 0.001, pdB is 0.125\nafter\n')
case('R19', 'and so does the error of a list that is asked at a float', caught('vL = [1, 2]\nfA = 0.001f\nprint vL[fA]'), 'this index is the float 0.001f -- ')

# ---- E: what it gives back -------------------------------------------------------------------------------------------------------------------------
LOW = func('func Lower2(piN)', 'ensures result < piN', 'if piN > 10', '\treturn piN', 'end', 'return piN - 1')
held('E01', 'what it promises', 'print Lower2(4)\n\n' + LOW, '3\n')
case('E02', 'and what it does not: at the line of its return', 'print Lower2(40)\n\n' + LOW, ['Line 6 ' + GIVE + '`Lower2` ensures `result < piN` (line 4 of main.haro), and result is 40, piN is 40', 'Called from line 1'], 1)
case('E03', 'a function that ends with no return is asked at its end', 'oShelf = new Shelf\n' + caught('oShelf.Take(5)') + 'class Shelf\n\tiStock = 3\n\tdef Take(piCount)\n\t\tensures iStock >= 0\n\t\tiStock = iStock - piCount\n\tend\nend\n',
     GIVE + '`Shelf.Take` ensures `iStock >= 0` (line 11 of main.haro), and iStock is -2\nafter\n')
case('E04', 'the line of that end', 'oShelf = new Shelf\noShelf.Take(5)\nclass Shelf\n\tiStock = 3\n\tdef Take(piCount)\n\t\tensures iStock >= 0\n\t\tiStock = iStock - piCount\n\tend\nend\n', ['Line 8 ' + GIVE], 1)
case('E05', 'a `finally` runs first', 'oBox = new Box\n' + caught('print oBox.Go()') + 'class Box\n\tiN = 1\n\tdef Go\n\t\tensures iN = 1\n\t\ttry\n\t\t\treturn iN\n\t\tfinally\n\t\t\tiN = 2\n\t\tend\n\tend\nend\n', GIVE + '`Box.Go` ensures `iN = 1` (line 11 of main.haro), and iN is 2\nafter\n')
FIND = func('func Find2(piN) maybe', 'ensures result absent or result > 0', 'if piN > 5', '\treturn none', 'end', 'return piN')
held('E06', 'an answer that may be none', 'print Find2(9) else "none"\nprint Find2(3) else "none"\n' + FIND, 'none\n3\n')
case('E07', 'the same, when it is there and wrong', caught('print Find2(0) else 1') + FIND, '`Find2` ensures `result absent or result > 0` (line 8 of main.haro), and result is 0\nafter\n')
case('E08', 'the same, when it is none and must not be', caught('print Find2(9) else 1') + FIND.replace('result absent or result > 0', 'result present'), '`Find2` ensures `result present` (line 8 of main.haro), and result is none\nafter\n')
case('E09', 'a list that the function changes in place, as it stands at the end', caught('vAll = [1]\nFill(vAll)') + func('func Fill(pvAll)', 'ensures Len(pvAll) = 3', 'pvAll + 7'), 'and pvAll is a vector of 2\nafter\n')
held('E10', 'an error of the body is that one: nothing was given back', caught('Go(3)') + func('func Go(piN)', 'ensures result = 1', 'Raise("mine")', 'return 2'), 'mine\nafter\n')
case('E11', 'what it asks for is asked first, wherever it stands', caught('print Go(-1)') + func('func Go(piN)', 'ensures result > 5', 'requires piN > 0', 'return piN'), 'CONTRACT_REQUIRES: ', lacks=['CONTRACT_ENSURES'])
case('E12', 'a return inside a loop and a `try`', caught('print Go([4, 9])') + func('func Go(pvAll)', 'ensures result != 9', 'for iOne in pvAll', '\ttry', '\t\tif iOne = 9', '\t\t\treturn iOne', '\t\tend', '\tcatch e', '\t\tprint "here"', '\tend', 'end', 'return 0'),
     '`Go` ensures `result != 9` (line 8 of main.haro), and result is 9\nafter\n', lacks=['here'])
held('E13', 'the answer itself, a record', 'record User\n\ttName\n\tiAge\nend\nrU = Older(User("ada", 36))\nprint rU.iAge\n' + func('func Older(prUser)', 'ensures result.iAge = prUser.iAge + 1', 'return User(prUser.tName, prUser.iAge + 1)'), '37\n')
case('E14', 'two clauses, the second broken', caught('print Go(3)') + func('func Go(piN)', 'ensures result > 0', 'ensures result < 3', 'return piN'), '`Go` ensures `result < 3` (line 9 of main.haro), and result is 3\nafter\n')

# ---- I: what a loop keeps --------------------------------------------------------------------------------------------------------------------------
COUNT = 'func Count(piAll, piBy)\n\tiLeft = piAll\n\tiDone = 0\n\twhile iLeft > 0\n\t\tinvariant iLeft >= 0\n\t\tinvariant iLeft + iDone = piAll\n\t\tiLeft = iLeft - piBy\n\t\tiDone = iDone + piBy\n\tend\n\treturn iDone\nend\n'
held('I01', 'kept at every turn', 'print Count(6, 2)\n\n' + COUNT, '6\n')
case('I02', 'asked once more when the condition ends the loop', caught('print Count(5, 2)') + COUNT, KEEP + 'a loop of `Count` keeps `iLeft >= 0` (line 11 of main.haro), and iLeft is -1\nafter\n')
case('I03', 'asked before the first turn', caught('Go(0)') + func('func Go(piN)', 'while piN > 0', '\tinvariant piN > 0', '\tpiN = piN - 1', 'end'), 'a loop of `Go` keeps `piN > 0` (line 9 of main.haro), and piN is 0\nafter\n')
SUM = 'func Sum(pvAll)\n\tiSum = 0\n\tfor i = 1 to Len(pvAll)\n\t\tinvariant iSum < 10\n\t\tinvariant i <= Len(pvAll)\n\t\tiSum = iSum + pvAll[i]\n\tend\n\treturn iSum\nend\n'
held('I04', 'a `for`', 'print Sum([1, 2, 3])\n\n' + SUM, '6\n')
case('I05', 'what its last turn breaks is seen when it has ended', caught('print Sum([1, 2, 30])') + SUM, 'a loop of `Sum` keeps `iSum < 10` (line 10 of main.haro), and iSum is 33\nafter\n')
case('I06', 'a `for` over items', caught('print Top([3, 9, 4])') + 'func Top(pvAll)\n\tiTop = 0\n\tfor iOne in pvAll\n\t\tinvariant iTop < 9\n\t\tif iOne > iTop\n\t\t\tiTop = iOne\n\t\tend\n\tend\n\treturn iTop\nend\n', 'a loop of `Top` keeps `iTop < 9` (line 10 of main.haro), and iTop is 9\nafter\n')
case('I07', 'a `do`', caught('Go(3)') + 'func Go(piN)\n\tdo\n\t\tinvariant piN > 0\n\t\tpiN = piN - 2\n\tagain piN > -4\nend\n', 'a loop of `Go` keeps `piN > 0` (line 9 of main.haro), and piN is -1\nafter\n')
held('I08', '`exit` leaves at once, and asks nothing', 'print Go(3)\n\nfunc Go(piN)\n\twhile true\n\t\tinvariant piN > 0\n\t\tpiN = piN - 5\n\t\texit\n\tend\n\treturn piN\nend\n', '-2\n')
case('I09', '`loop` begins the next turn, and asks', caught('Go(3)') + 'func Go(piN)\n\twhile piN > -9\n\t\tinvariant piN > 0\n\t\tpiN = piN - 5\n\t\tif true\n\t\t\tloop\n\t\tend\n\tend\nend\n', 'and piN is -2\nafter\n')
case('I10', 'at the top of a program', 'iN = 3\nwhile iN > -3\n\tinvariant iN >= 0\n\tiN = iN - 2\nend\nprint "after"\n', ['Line 3 ' + KEEP + 'a loop of the program keeps `iN >= 0` (line 3 of main.haro), and iN is -1'], 1, lacks=['after'])
case('I11', 'a loop inside another, each its own', caught('Go()') + 'func Go\n\tiAll = 0\n\tfor i = 1 to 3\n\t\tinvariant iAll <= 4\n\t\tfor j = 1 to 3\n\t\t\tinvariant iAll <= 5\n\t\t\tiAll = iAll + 1\n\t\tend\n\tend\nend\n', '`Go` keeps `iAll <= 5` (line 12 of main.haro), and iAll is 6\nafter\n')
case('I14', 'a name that the clause did not come to has no value yet, and is not shown', 'iA = 0\nwhile iA > -3\n\tinvariant iA > 0 and iB < 5\n\tiA = iA - 1\n\tif iA < -1\n\t\tiB = 3\n\tend\nend\n', ['and iA is 0 '], 1, lacks=['R24', 'iB is'])
case('I15', 'the same in a function', caught('Go(3)') + 'func Go(piN)\n\tif piN > 5\n\t\tiB = 1\n\tend\n\twhile piN > -9\n\t\tinvariant piN > 0 and iB < 5\n\t\tpiN = piN - 2\n\tend\nend\n', 'Error (R24)')
case('I16', 'and when what is before it says no', caught('Go(0)') + 'func Go(piN)\n\tif piN > 5\n\t\tiB = 1\n\tend\n\twhile piN > -9\n\t\tinvariant piN > 0 and iB < 5\n\t\tpiN = piN - 2\n\tend\nend\n', 'and piN is 0\nafter\n', lacks=['R24', 'iB is'])
case('I12', 'a `for` that counts down by a step', caught('Go()') + 'func Go\n\tiAll = 9\n\tfor i = 9 to 1 step -4\n\t\tinvariant iAll >= i\n\t\tiAll = iAll - 5\n\tend\nend\n', 'keeps `iAll >= i` (line 10 of main.haro), and iAll is 4, i is 5\nafter\n')
held('I13', 'a loop that turns no time', 'Go()\nprint "after"\n\nfunc Go\n\tiAll = 0\n\tfor i = 1 to 0\n\t\tinvariant iAll = 0\n\t\tiAll = 5\n\tend\nend\n', 'after\n')

# ---- Q: the conditions ----------------------------------------------------------------------------------------------------------------------------
def asked(cid, what, condition, call, says, params='pvAll'):
    """one clause of `Go`, and what a call of it says: None when it holds"""
    main = caught('Go(' + call + ')') + func(f'func Go({params})', 'requires ' + condition, 'print "gone"')
    (held if says is None else case)(cid, what, main, 'gone\nafter\n' if says is None else ASK + f'`Go` requires `{condition}` (line 8 of main.haro)' + says + '\nafter\n', **({} if says is None else {'lacks': ['gone']}))


asked('Q01', 'every item', 'all nMark in pvAll where nMark >= 0', '[3, 0, 5]', None)
asked('Q02', 'every item but one, which is named', 'all nMark in pvAll where nMark >= 0', '[3, -4, 5]', ', and pvAll is a vector of 3, nMark is -4')
asked('Q03', 'one item at least', 'some tName in pvAll where tName = "ada"', '["bob", "ada"]', None)
asked('Q04', 'no item', 'some tName in pvAll where tName = "ada"', '["bob"]', ', and pvAll is a vector of 1')
asked('Q05', 'of no item, every one does', 'all nMark in pvAll where nMark > 9', '[]', None)
asked('Q06', 'of no item, none does', 'some nMark in pvAll where nMark < 9', '[]', ', and pvAll is a vector of 0')
asked('Q07', 'a range, which is empty where its end is under its start', 'all i in 1 to Len(pvAll) - 1 where pvAll[i] <= pvAll[i + 1]', '[7]', None)
asked('Q08', 'a range over the whole', 'all i in 1 to Len(pvAll) - 1 where pvAll[i] <= pvAll[i + 1]', '[1, 5, 4]', ', and pvAll is a vector of 3, i is 2')
asked('Q09', 'a quantifier inside another', 'all iA in pvAll where some iB in pvBest where iB > iA', '[1, 2, 9], [3, 5]', ', and pvAll is a vector of 3, pvBest is a vector of 2, iA is 9', 'pvAll, pvBest')
asked('Q10', 'a vector contains an item', 'pvAll contains 4', '[3, 4]', None)
asked('Q11', 'and another does not', 'pvAll contains 4', '[3, 5]', ', and pvAll is a vector of 2')
asked('Q12', 'a text contains a text', 'ptMail contains "@"', '"ada"', ', and ptMail is "ada"', 'ptMail')
asked('Q13', 'a list written there contains', '["red", "green"] contains ptColour', '"blue"', ', and ptColour is "blue"', 'ptColour')
asked('Q14', 'nothing in it', 'pvAll nonempty', '[]', ', and pvAll is a vector of 0')
asked('Q15', 'the same of a text, and of a map', 'ptT empty and pmM empty', '"", [:]', None, 'ptT, pmM')
asked('Q16', '`not` takes the whole of what follows it', 'not pvAll empty and not pvAll contains 4', '[3]', None)
asked('Q17', '`where` goes on to the end', 'all nMark in pvAll where nMark > 0 or nMark = -1', '[3, -1]', None)
asked('Q18', 'or to the parenthesis', '(some nMark in pvAll where nMark > 5) and Len(pvAll) < 2', '[9, 1]', ', and pvAll is a vector of 2')
case('Q19', "an item is asked its name's letter", caught('Go([1, "b"])') + func('func Go(pvAll)', 'requires all iOne in pvAll where iOne > 0', 'print "gone"'), 'TYPE_LETTER: Error (TYPE_LETTER) : `iOne` is lettered i, an integer, and is given a text\nafter\n', lacks=['gone'])
asked('Q20', "a map's read, resolved", '(pmAges["eve"] else 0) > 3', '["ada": 5]', ', and pmAges is a map of 1', 'pmAges')
asked('Q21', 'the keys of a map', 'HasKey(pmAges, "ada")', '["eve": 5]', ', and pmAges is a map of 1', 'pmAges')
asked('Q22', 'a sum of decimals is exact', 'pdA + pdB = 0.30', '0.10, 0.20', None, 'pdA, pdB')
case('Q24', 'two types are not compared, and the error is that one', caught('Go(1, "1")') + func('func Go(piN, ptT)', 'requires piN = ptT', 'print "gone"'), 'TYPE_MISMATCH: ', lacks=['gone', 'CONTRACT'])
case('Q25', '`contains` of a number', caught('Go(1)') + func('func Go(piN)', 'requires piN contains 1', 'print "gone"'), 'TYPE_MISMATCH: Error (TYPE_MISMATCH) : `contains` asks a vector or a text, and this is an integer\nafter\n', lacks=['gone'])
asked('Q26', 'a yes or no compared with one', '(pvAll empty) = pbNone', '[], false', ', and pvAll is a vector of 0, pbNone is false', 'pvAll, pbNone')
asked('Q27', 'an item that is a pair', 'all vPair in pvAll where vPair[2] > 0', '[["a", 1], ["b", 0]]', ', and pvAll is a vector of 2, vPair is a vector of 2')
held('Q28', 'the words are names everywhere else', 'print Contains(3)\nprint Requires(4)\nRequires(5)\n' + func('func Contains(piN)', 'return piN') + func('func Requires(piN)', 'return piN'), '3\n4\n')
held('Q29', 'an item whose name a loop of the body has too', 'print Go([1, 2])\n\n' + func('func Go(pvAll)', 'requires all iOne in pvAll where iOne > 0', 'ensures all iOne in pvAll where iOne <= result', 'iSum = 0', 'for iOne in pvAll', '\tiSum = iSum + iOne', 'end', 'return iSum'), '3\n')
asked('Q30', 'an item of an `all` that held is not the one to show', '(all nMark in pvAll where nMark > 0) and Len(pvAll) < 2', '[1, 2]', ', and pvAll is a vector of 2')
case('Q31', 'what an error says of a text that came from outside came from outside', caught('Go(Read("main.haro"))\n').replace('print e.Code() + ": " + e.Message()', 'Eval(e.Message())') + func('func Go(ptText)', 'requires Len(ptText) < 5', 'print "gone"'), ['UNJUDGED_RUN'], 1, lacks=['gone', 'after'])
asked('Q32', 'a text is cut between two characters, and a line of it is one line', 'Len(ptT) < 5', '"' + 'é' * 40 + '"', ', and ptT is "' + 'é' * 30 + '..." (80)', 'ptT')
asked('Q33', 'six values at most, and the item that broke it is one of them', '(all iK in piA to 0 where iK > 9) and (all iL in pvAll where iL > piA + piB + piC + piD)', '[9, 0], 1, 0, 0, 0', ', and piA is 1, pvAll is a vector of 2, piB is 0, piC is 0, piD is 0, iL is 0', 'pvAll, piA, piB, piC, piD')

# ---- F: what is refused when compiling --------------------------------------------------------------------------------------------------------------
def refused(cid, what, why, written, *lines, head='func Go(piN)', call='Go(3)', row=4, more=''):
    """the function that holds the clause never begins"""
    case(cid, what, f'print "before"\n{call}\n' + func(head, *lines) + more, ['before\n', f'Line {row} {why}; written `{written}`, line {row} of main.haro)'], 1, lacks=['gone'])


USER = 'record User\n\ttName\n\tiAge\nend\n'
case('Q34', 'an item that is a record', USER + caught('Go([User("ada", 36), User("bob", 7)])') + func('func Go(pvAll)', 'requires all rU in pvAll where rU.iAge > 9', 'print "a"'), ASK + '`Go` requires `all rU in pvAll where rU.iAge > 9` (line 12 of main.haro), and pvAll is a vector of 2, rU is a record\nafter\n')
case('Q35', 'a part of a record, and another that the clause did not come to', USER + caught('Go(User("ada", 7))') + func('func Go(prUser)', 'requires prUser.iAge > 9 and prUser.tName nonempty', 'print "a"'), ASK + '`Go` requires `prUser.iAge > 9 and prUser.tName nonempty` (line 12 of main.haro), and prUser.iAge is 7\nafter\n')
case('Q36', 'the same, when no part of it was come to for certain', USER + caught('Go(1, User("ada", 7))') + func('func Go(piN, prUser)', 'requires piN > 9 and prUser.tName nonempty', 'print "a"'), ASK + '`Go` requires `piN > 9 and prUser.tName nonempty` (line 12 of main.haro), and piN is 1, prUser is a record\nafter\n')


FIRST = PLACE + "`requires` and `ensures` stand first in a function's body, before its statements"
INLOOP = PLACE + "`invariant` stands first in a loop's body, before its statements"
refused('F01', 'after a statement', FIRST, 'requires', 'print "a"', 'requires piN > 0', 'print "gone"', row=5)
case('F02', 'in no function', 'print "before"\nrequires 3 > 2\nprint "gone"\n', [FIRST + '; written `requires`, line 2 of main.haro)'], 1, lacks=['gone'])
refused('F03', 'in a loop', FIRST, 'ensures', 'while piN > 0', '\tensures piN > 0', '\tprint "gone"', 'end', row=5)
refused('F04', '`invariant` in no loop', INLOOP, 'invariant', 'invariant piN > 0', 'print "gone"')
refused('F05', '`invariant` after a statement of the loop', INLOOP, 'invariant', 'while piN > 0', '\tpiN = piN - 1', '\tinvariant piN > 0', 'end', 'print "gone"', row=6)
CALLS = ASKS + "a contract runs no function of the program: it asks with a condition"
refused('F06', 'a function of the program', CALLS, 'Good', 'requires Good(piN)', 'print "gone"', more=func('func Good(piN)', 'return piN > 0'))
refused('F07', 'a method', CALLS, 'Good', 'requires pxN.Good()', 'print "gone"', head='func Go(pxN)')
READS = ASKS + 'a contract calls a built-in that reads what it is given and changes nothing'
refused('F08', 'a built-in that opens a door', READS, 'FExists', 'requires FExists("a.txt") or piN > 0', 'print "gone"')
refused('F09', 'a built-in that changes what it is given', READS, 'Add', 'requires Len(Add([1], piN)) > 0', 'print "gone"')
refused('F10', 'a value given', ASKS + 'a contract gives no name a value', 'piN += 1', 'requires piN += 1', 'print "gone"')
refused('F11', 'a count', ASKS + 'a contract gives no name a value', 'piN++', 'requires piN++ > 0', 'print "gone"')
refused('F12', 'an object made', ASKS + 'a contract makes no object', 'new Age', 'requires IsObject(new Age)', 'print "gone"', more='class Age\n\tiN = 1\nend\n')
refused('F13', '`result` before there is one', NAMES + '`result` is what a function answers, and an `ensures` alone reads it', 'result', 'requires result > 0', 'print "gone"')
READ = NAMES + 'a contract reads the parameters, the attributes and the globals, and this is none of them'
refused('F14', 'a name of the body', READ, 'iSum', 'ensures iSum > 0', 'iSum = 4', 'print "gone"')
refused('F15', 'a name of an item that is taken', NAMES + '`all` and `some` name each item with a new name, and this one is taken', 'piN', 'requires all piN in [1, 2] where piN > 0', 'print "gone"')
refused('F16', 'a parameter that an `ensures` reads and the body gives another value', NAMES + 'an `ensures` reads what the parameter was given: another value takes another name', 'piN', 'ensures result > piN', 'piN = piN + 1', 'print "gone"', 'return piN', row=5)
SAYS = EMPTY + 'this clause speaks of nothing that a call gives or the function answers'
refused('F17', 'a clause that says nothing', SAYS, 'true', 'requires true', 'print "gone"')
refused('F18', 'another', SAYS, '1 < 2', 'ensures 1 < 2', 'print "gone"', 'return 3')
refused('F19', 'one that speaks of its own items alone', SAYS, 'all i in 1 to 3 where i > 0', 'requires all i in 1 to 3 where i > 0', 'print "gone"')
refused('F20', '`result` of a function that answers nothing', NAMES + 'this function gives nothing back with a `return`, so there is no `result`', 'result', 'ensures result > 0', 'print "gone"')
refused('F21', '`absent` of what is never none', NOT + '`absent` and `present` ask a maybe, and this value is never none', 'piN', 'requires piN present', 'print "gone"')
refused('F22', 'the same of an answer that is never none', NOT + '`absent` and `present` ask a maybe, and this value is never none', 'result', 'ensures result present', 'print "gone"', 'return 3')
refused('F36', 'an answer that may be none, read as if it were there', NOT + 'a maybe is resolved where it lands -- x = E else D', 'result', 'ensures result > 0', 'print "gone"', 'return piN', head='func Go(piN) maybe')
case('F37', 'the same, with what stands in for none', caught('print Go(9) else "none"\nprint Go(0) else 1') + func('func Go(piN) maybe', 'ensures (result else 1) > 0', 'if piN > 5', '\treturn none', 'end', 'return piN'), ['none\n', GIVE + '`Go` ensures `(result else 1) > 0` (line 9 of main.haro), and result is 0\nafter\n'])
QUANT = 'a quantifier is written `all nMark in vMarks where nMark > 0`'
case('F23', 'a quantifier with no `where`', 'print "gone"\nGo([1])\n' + func('func Go(pvAll)', 'requires all nMark in pvAll', 'print "a"'), [QUANT + '; written `all`, line 4 of main.haro'], 1, lacks=['gone'])
case('F24', 'a condition is missing', 'print "gone"\nGo([1])\n' + func('func Go(pvAll)', 'requires', 'print "a"'), ['a condition stands after `requires`, on its line; written `requires`, line 4 of main.haro'], 1, lacks=['gone'])
refused('F25', 'a function written in place', ASKS + 'a contract holds no function', 'func (piM) { return piM }', 'requires IsObject(func (piM) { return piM }) or piN > 0', 'print "gone"')
WRAP = 'class Wrap\n\tiN = 3\n\tdef operator(ptSign, xWith)\n\t\tiN = 9\n\t\treturn true\n\tend\nend\n'
case('F26', "an object's own `+` is a function of the program: the run alone meets it", 'oWrap = new Wrap\n' + caught('Go(oWrap)') + 'print oWrap.iN\n' + func('func Go(poW)', 'requires (poW + 1) = 3', 'print "gone"') + WRAP,
     'CONTRACT_ASKS: Error (CONTRACT_ASKS) : a contract runs no function of the program, and `+` here would run `Wrap.operator`\nafter\n3\n', lacks=['gone'])
case('F27', 'and the same `+` outside a contract runs', 'oWrap = new Wrap\n' + caught('Go(oWrap)') + 'print oWrap + 3\nprint oWrap.iN\n' + func('func Go(poW)', 'requires (poW + 1) = 3', 'print "gone"') + WRAP, 'after\ntrue\n9\n', lacks=['gone'])
refused('F28', 'a clause of an `ensures` is refused before the function begins', READ, 'iSum', 'requires piN > 0', 'ensures iSum > 0', 'print "gone"', row=5)
refused('F29', 'a word that runs a text', READS, 'Eval', 'requires Eval("return true") or piN > 0', 'print "gone"')
# added when the code was written: what the parser meets on the rest of a clause's line, and what else would run a function or show a value
ALONE = "a contract's clause stands alone on its line"
case('F30', 'two clauses on one line', 'print "gone"\nGo(3)\n' + func('func Go(piN)', 'requires piN > 0 requires piN < 9', 'print "a"'), [ALONE + '; written `requires`, line 4 of main.haro'], 1, lacks=['gone'])
case('F31', 'a name that a clause might have been', 'Go(3)\n' + func('func Go(piN)', 'requires(piN > 0)', 'print "in"'), 'in\n')
case('F32', 'what reads an attribute for the program is a function of the program', 'oWrap = new Wrap\n' + caught('Go(oWrap)') + 'print oWrap.iN\n' + func('func Go(poW)', 'requires poW.iN > 0', 'print "gone"') + 'class Wrap\n\tiN = 3\n\tdef GetiN\n\t\tprint "read"\n\t\treturn 7\n\tend\nend\n',
     'CONTRACT_ASKS: Error (CONTRACT_ASKS) : a contract runs no function of the program, and reading an attribute here would run `Wrap.GetiN`\nafter\nread\n7\n', lacks=['gone'])
case('F33', 'in a class, before its methods', 'print "before"\noAge = new Age\nprint "gone"\nclass Age\n\tiYears = 0\n\trequires iYears >= 0\nend\n', [FIRST + '; written `requires`, line 6 of main.haro)'], 1, lacks=['gone'])
case('F34', 'a function written in place', 'print "before"\nxF = func (piN) {\n\trequires piN > 0\n\treturn piN\n}\nprint call xF(3)\nprint "gone"\n', ['a function written in place has no contract: give it a name; written `requires`, line 3 of main.haro'], 1, lacks=['gone'])
case('F35', 'an object whose operator would answer, asked what two numbers are asked, after an error of a clause', 'oWrap = new Wrap\n' + caught('Go(oWrap)') + 'print oWrap + 1\n' + func('func Go(poW)', 'requires Len(poW.iN) > 0', 'print "gone"') + WRAP, 'after\ntrue\n', lacks=['gone', 'CONTRACT'])

# ---- T: with what a header promises, and the proof profile --------------------------------------------------------------------------------------------
held('T01', 'a total function that opens no door', 'print Mean([2, 4])\n\n' + func('func Mean(pvN) uses [] total', 'requires pvN nonempty', 'requires all nOne in pvN where nOne >= 0', 'ensures some nOne in pvN where nOne >= result', 'nSum = 0', 'for nOne in pvN', '\tinvariant nSum >= 0', '\tnSum = nSum + nOne', 'end', 'return Divide(nSum, Len(pvN), 0)'), '3\n')
held('T02', 'in the proof profile', 'profile proof\nprint Half(8)\n\n' + func('func Half(piN) total', 'requires piN >= 0', 'ensures result * 2 <= piN', 'return Floor(piN / 2)'), '4\n')
held('T03', 'a clause takes no place from the names of a large function', 'print Go(3)\n\nfunc Go(piN)\n\trequires piN > 0\n\tensures result > 0\n' + ''.join(f'\ti{chr(65 + k // 26)}{chr(97 + k % 26)} = piN + {k}\n' for k in range(230)) + '\treturn iAa + iIv\nend\n', '235\n')

# ---- K: kept, loaded, run as a text --------------------------------------------------------------------------------------------------------------------
case('K01', 'run from its kept image', caught('print Withdraw(10.00, -5.00)') + TAKE, ['path: kept image', '`Withdraw` requires `pdAmount > 0.00` (line 8 of main.haro), and pdAmount is -5.00\nafter\n'], runs=[['main.haro'], ['main.haro']], env={'HARO_NOIMAGE': None, 'HARO_PATH': '1'}, on='native')
LIB = TAKE + LOW + SHELF + 'func Each(pvAll)\n\trequires all nOne in pvAll where nOne > 0\n\treturn Len(pvAll)\nend\n'
ON = {'files': {'lib.haro': LIB}, 'runs': [['prefix', 'lib.haro'], ['main.haro']], 'env': {'HARO_PATH': '1'}, 'on': 'native'}
case('K02', 'on a kept library', 'load "lib.haro"\n' + caught('print Withdraw(10.00, -5.00)') + caught('print Lower2(40)') + caught('oShelf = new Shelf\noShelf.Take(9)') + caught('print Each([4, 0])'),
     ['path: kept library', '`Withdraw` requires `pdAmount > 0.00` (line 2 of lib.haro), and pdAmount is -5.00\nafter\n', '`Lower2` ensures `result < piN` (line 8 of lib.haro), and result is 40, piN is 40\nafter\n', '`Shelf.Take` requires `piCount > 0 and piCount <= iStock`', 'and pvAll is a vector of 2, nOne is 0\nafter\n'], **ON)
case('K03', 'the text of an Eval is no function, and asks for nothing', caught('Eval("iK = 2" + nl + "requires iK > 0" + nl + "print iK")'), ['Error (E1) : ' + FIRST[len(NOT):] + '; written `requires`', 'after\n'], lacks=['2\n'])
case('K04', 'a loop that an Eval turns', caught('Eval("iK = 2" + nl + "while iK > -2" + nl + "invariant iK >= 0" + nl + "iK = iK - 1" + nl + "end")'), ['CONTRACT_INVARIANT: ', 'keeps `iK >= 0`', ', and iK is -1\nafter\n'])
case('K05', 'a resident: a file that joins it', 'print "here"\n', ['here\n', '`Ask` requires `piN > 0` (line 8 of then.haro), and piN is -4\nafter\n'], files={'then.haro': caught('print Ask(-4)') + func('func Ask(piN)', 'requires piN > 0', 'return piN')}, runs=[['resident', 'main.haro', 'then.haro']], on='native')
case('G01', 'a .ring file calls a function that asks', 'load "ask.haro"\nsee Ask(4) + nl\nsee Ask(-4)\n', ['4\n', '`Ask` requires `piN > 0` (line 2 of ask.haro), and piN is -4'], 1, name='main.ring', files={'ask.haro': func('func Ask(piN)', 'requires piN > 0', 'return piN')}, on='native')
case('G02', 'in a .ring file the words are names', 'requires = 3\nensures = 4\nsee requires + ensures\n', '7', name='main.ring', on='native')

# ---- C: what haro check says, and its facts -------------------------------------------------------------------------------------------------------------
CHECK = {'runs': [['check', 'main.haro']]}
ALL = TAKE + LOW + SHELF + FIND + COUNT + SUM + func('func Each(pvAll)', 'requires all nOne in pvAll where nOne > 0 and not pvAll empty', 'ensures some iK in 1 to Len(pvAll) where pvAll[iK] = result', 'return pvAll[1]')
held('C01', 'nothing of clauses that are as they must be', 'print Withdraw(3.00, 1.00)\n' + ALL, '0 error, 0 warn', **CHECK)
case('C02', "a clause that is refused is an error, at its line", 'Go(3)\n' + func('func Go(piN)', 'requires FExists("a.txt") or piN > 0', 'ensures iSum > 0', 'return piN'), ['3:', '4:', 'error  haro/refused-form', 'CONTRACT_ASKS -- ', 'CONTRACT_NAMES -- ', '2 error'], 1, **CHECK)
FACTS = {'runs': [['check', '--facts', 'main.haro']]}
case('C03', 'the facts: each clause, its words and its line', 'print Count(4, 2)\n' + TAKE + COUNT, ['"contracts": [{"kind": "requires", "text": "pdAmount > 0.00", "line": 3}, {"kind": "requires", "text": "pdAmount <= pdBalance", "line": 4}]', '{"kind": "invariant", "text": "iLeft >= 0", "line": 12}'], **FACTS)
case('C04', 'a function that has none says nothing of it', 'Go(3)\n' + func('func Go(piN)', 'print piN'), '"Go"', lacks=['contracts'], **FACTS)
case('C05', "a name that a clause reads and nothing gives", 'Go(3)\n' + func('func Go(piN)', 'requires piM > 0', 'print piN'), ['error', 'piM'], 1, **CHECK)
held('C06', 'the layout of a file with clauses is as it was', ALL, '', runs=[['fmt', '--check', 'main.haro']], on='native')
held('C07', 'a `within` and a `using` are no names alone on their line (HF-248)', '$iLimit = 3\nGo()\n' + func('func Go', 'within $iLimit = 7', '\tprint $iLimit', 'end', 'using oBox = new Box', '\tprint oBox.iN', 'end') + 'class Box\n\tiN = 1\n\tdef Close\n\t\tiN = 0\n\tend\nend\n', '0 error, 0 warn', **CHECK)


def main():
    ids = [c['id'] for c in cases]
    assert len(set(ids)) == len(ids), sorted(i for i in ids if ids.count(i) > 1)
    # a clause that a case quotes with its line stands on that line of that file
    for c in cases:
        for clause, line, name in [m for h in c['has'] for m in re.findall(r'`([^`]+)` \(line (\d+) of ([\w.]+)\)', h)]:
            text = c['files'][name].split('\n')[int(line) - 1]
            assert text.strip().split(' ', 1)[-1] == clause, (c['id'], clause, line, text)
    with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'format': 'haro-v116/1', 'cases': cases}, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(len(cases), 'cases')


if __name__ == '__main__':
    main()
