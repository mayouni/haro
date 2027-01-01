"""Writes cases.json: a library, the programs on it, and what each says, written here by hand. `<case>` stands for the case's folder."""
import json
import os

LIB = '''print "library"
record Person
    tName
    iAge
end
class Finder
    iAt = none maybe
    def Look(iN)
        iAt = iN
        return iN
    end
    def Place maybe
        return iAt
    end
end
func FindIt(tKey) maybe
    if tKey = "here"
        return "found"
    end
    return none
end
func Share(iN)
    return 100 / iN
end
func Twice(iN)
    return iN * 2
end
'''
NOTE = 'note: a statement in the top level did not compile. It runs to\n      that statement and stops there. Nothing past it is certified\n      correct.\n'
WRONG = ') and did not compile it -- running past it would give a wrong answer \n'
CALLS = "note: the top level's own body compiled, but it calls functions\n      that did not. Running it measures how far it gets, and a\n      result it produces is NOT certified correct.\n"
APART = 'whole, the kept library does not apply '
KEEP = 'func Keep(xV)\n    xW = xV\n    return xW\nend\nfunc Four\n    return Keep(2)\nend\n'
PET = 'class Dog\n    iA = 1\n    tName = "dog"\nend\noX = new Dog\n'
ZERO = "Error (R1) : Can't divide by zero \n"


def case(id, what, program, out, err='', end=0, lib=LIB, path='kept library', more=None):
    return {'id': id, 'what': what, 'files': dict({'lib.haro': lib, 'main.haro': 'load "lib.haro"\n' + program}, **(more or {})), 'stdout': out, 'stderr': err, 'exit': end, 'path': path}


CASES = [
    case('K01', 'a record of the library is built by its name', 'rP = Person("Ada", 36)\nprint rP.tName\nprint rP.iAge\n', 'library\nAda\n36\n'),
    case('K02', 'and its fields are given by their names', 'rP = Person(Age: 3, Name: "Eve")\nprint rP.tName\n', 'library\nEve\n'),
    case('K03', 'a field it has not is refused, with the nearest one', 'rP = Person("Ada", 36)\nprint rP.tNames\n',
         'library\n\nLine 3 Haro refused this statement (`Person` has no field `tNames` -- did you mean tName; written `rP.tNames`, line 3 of main.haro' + WRONG + 'in file main.haro ', NOTE, 1),
    case('K04', 'a function of the library that may answer none is resolved with else', 'print FindIt("here") else "nothing"\nprint FindIt("gone") else "nothing"\n', 'library\nfound\nnothing\n'),
    case('K05', 'and refused without it', 'tF = FindIt("here")\nprint tF\n',
         'library\n\nLine 2 Haro refused this statement (a maybe is resolved where it lands -- x = E else D; written `FindIt`, line 2 of main.haro' + WRONG + 'in file main.haro ', NOTE, 1),
    case('K06', 'a method of the library that may answer none', 'oF = new Finder\nprint oF.Place() else "nowhere"\noF.Look(4)\nprint oF.Place() else "nowhere"\n', 'library\nnowhere\n4\n'),
    case('K07', 'an attribute of the library that may hold none, read in a class of the program',
         'class Mine from Finder\n    def Where\n        return iAt else -1\n    end\nend\noM = new Mine\nprint oM.Where()\noM.Look(5)\nprint oM.Where()\n', 'library\n-1\n5\n'),
    case('K08', 'an error in the library names the library\'s file, from the image too', 'print Share(0)\n',
         'library\n\nLine 23 ' + ZERO + 'In function share() in file <case>\\lib.haro\n\nCalled from line 2 in file main.haro ', end=1),
    case('K09', 'the note that a statement was refused is said from the image too', 'print 1\nprint Twice(Often: 3)\n',
         'library\n1\n\nLine 3 Haro refused this statement (UNKNOWN_NAMED_ARGUMENT -- `Twice` has no parameter Often -- its parameters are N; written `Twice(Often: 3)`, line 3 of main.haro' + WRONG + 'in file main.haro ', NOTE, 1),
    case('K10', 'an error at the library\'s own top is at the top of a file, in no function', 'print 2\n', 'one\n\nLine 2 ' + ZERO + 'in file <case>\\lib.haro ', end=1, lib='print "one"\nprint 1 / 0\n'),
    case('K11', 'and is where a function it calls was called from', 'print 2\n', '\nLine 3 ' + ZERO + 'In function bad() in file <case>\\lib.haro\n\nCalled from line 1 in file <case>\\lib.haro ', end=1,
         lib='print Bad(0)\nfunc Bad(iN)\n    return 1 / iN\nend\n'),
    case('K12', 'a program that cannot be read runs nothing, the library either', 'print 1\nend\n',
         '\nLine 3 Haro refused this statement (an `end` closes nothing here; written `end`, line 3 of main.haro' + WRONG + 'in file main.haro ', NOTE, 1),
    case('K13', 'a program the library does not serve is compiled whole, and an error names the library\'s file as it does', 'func Twice(iN)\n    return 1\nend\nprint Share(0)\n',
         'library\n\nLine 23 ' + ZERO + 'In function share() in file <case>\\lib.haro\n\nCalled from line 5 in file main.haro ', end=1, path='whole, the kept library does not apply (Twice)'),
    # what the library looks for and only the program declares: the program is compiled whole
    case('K14', 'the parent of a library\'s class', 'class Animal\n    tKind = "animal"\n    iLegs = 4\nend\noD = new Dog\nprint oD.Tag()\nprint oD.tKind\n', 'dog\nanimal\n', path=APART + '(Animal)',
         lib='class Dog from Animal\n    tTag = "dog"\n    def Tag\n        return tTag\n    end\nend\n'),
    case('K15', 'a class the library makes an object of', 'class Thing\n    iX = 7\nend\noT = Make()\nprint oT.iX\n', '7\n', path=APART + '(Thing)', lib='func Make\n    return new Thing\nend\n'),
    case('K16', 'a record the library builds', 'record Point\n    iX\n    iY\nend\nrP = Make()\nprint rP.iY\n', '2\n', path=APART + '(Point)', lib='func Make\n    return Point(1, 2)\nend\n'),
    case('K17', 'a choice the library names', 'choice Direction\n    Up\n    Down\nend\nprint Which()\n', 'Up\n', path=APART + '(Direction)', lib='func Which\n    return Text(Direction.Up)\nend\n'),
    case('K18', 'a method the library calls, which may answer none', 'class Spot\n    def Place maybe\n        return none\n    end\nend\nprint Ask(new Spot)\n', 'nowhere\n', path=APART + '(Place)',
         lib='func Ask(oX)\n    return oX.Place() else "nowhere"\nend\n'),
    case('K19', 'an attribute the library sets between braces', 'class Spot\n    tName = "a"\nend\noS = Fill(new Spot)\nprint oS.tName\n', 'b\n', path=APART + '(tName)',
         lib='func Fill(oX)\n    oX {\n        tName = "b"\n    }\n    return oX\nend\n'),
    case('K20', 'a built-in the library calls and the program replaces', 'func Len(xV)\n    return 99\nend\nprint Size([1, 2])\n', '99\n', path=APART + '(Len)', lib='func Size(vL)\n    return Len(vL)\nend\n'),
    case('K21', 'a method the library spells otherwise', 'class Spot\n    def Place\n        return "x"\n    end\nend\nprint Ask(new Spot)\n',
         '\nLine 2 Haro refused this statement (one spelling per name -- declared `Place` in main.haro; written `place`, line 2 of lib.haro' + WRONG + 'In function ask() in file <case>\\lib.haro\n\nCalled from line 7 in file main.haro ', CALLS, 1,
         path=APART + '(Place)', lib='func Ask(oX)\n    return oX.place()\nend\n'),
    # what the library is given
    case('K22', 'a function its library gives integers alone takes a list', 'vA = [1, "z"]\nvB = Keep(vA)\nvA[1] = 9\nprint vB[1]\nfor i = 1 to 1000\n    xC = Keep(["" + String(i), i])\nend\nprint xC[1]\nprint Keep("text")\n', '1\n1000\ntext\n', lib=KEEP),
    case('K23', 'and one it gives lists alone takes a text', 'print First(["x", "y"])\nprint First("hello")\n', 'x\nh\n', lib='func First(xA)\n    return xA[1]\nend\nfunc Four\n    return First([4, 5])\nend\n'),
    case('K24', 'through two of them', 'xA = Outer(["x", 1])\nprint xA[1]\nprint Outer("t")\n', 'x\nt\n', lib=KEEP + 'func Outer(xV)\n    return Keep(xV)\nend\nfunc Five\n    return Outer(5)\nend\n'),
    case('K25', 'a global the library gave an object holds one of another class', 'class Cat\n    tName = "cat"\nend\noX = new Cat\nprint oX.tName\n', 'dog\ncat\n', lib=PET + 'print oX.tName\n'),
    case('K26', 'and still holds the library\'s when the program gives none', 'class Cat\n    tName = "cat"\nend\nif Len("a") = 2\n    oX = new Cat\nend\nprint oX.tName\n', 'dog\n', lib=PET),
    case('K27', 'a choice of the library, declared again with other values', 'choice Side\n    Left\n    Up\nend\nprint Side.Left\n',
         '\nLine 1 Haro refused this statement (a choice of this name is declared already, with other values; written `Side`, line 1 of lib.haro' + WRONG + 'in file <case>\\lib.haro ', NOTE, 1,
         path=APART + '(Side)', lib='choice Side\n    Left\n    Right\nend\nfunc A\n    return Side.Left\nend\n'),
]

if __name__ == '__main__':
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cases.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'what': 'HARO-KEPTLIB-01 (HF-219): a program on a kept library, and from its own image, says what it says compiled whole', 'cases': CASES}, f, indent=1, ensure_ascii=False)
        f.write('\n')
