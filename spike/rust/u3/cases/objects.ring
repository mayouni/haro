# objects of a .ring file: attributes, inheritance, braces, setters, operators, what is added while running
o = new Cat("Tom")
? o.cName + " " + o.nLegs + " " + o.Speak()
o { cName = "Tim" ? Speak() nLegs = 3 }
? o
o2 = o
o2.cName = "Copy"
? o.cName + " " + o2.cName
aO = [o, new Dog]
aO[2].cName = "Rex"
? aO[2].Speak()
for x in aO x.nLegs = 9 next
? aO[1].nLegs + aO[2].nLegs + o.nLegs
? classname(o) + " " + parentclassname(o)
? attributes(o)
? sort(methods(o))
? ismethod(o, "speak") + ismethod(o, "none")
? isattribute(o, "cname") + isattribute(o, "none")
? getattribute(o, "cname")
setattribute(o, "cname", "Set")
? o.cName
addattribute(o, "nextra")
? isnull(o.nextra)
o.nextra = 12
? o.nextra
? attributes(o)
try addattribute(o, ["nseven", 7]) catch ? "raised " + cCatchError done
try ? o.nseven catch ? "raised " + cCatchError done
addmethod(o, "Hop", func { return "hop " + cName })
try ? o.Hop() catch ? "raised " + cCatchError done
addmethod(o, "Leap", "leapfn")
try ? o.Leap() catch ? "raised " + cCatchError done
v = new Vec(1, 2) + new Vec(3, 4)
try ? v.x + " " + v.y catch ? "raised " + cCatchError done
? v = new Vec(4, 6)
? v[2]
? (v * 3).x
? (v - 1).x
? v < 5
? -5 + 1
v += new Vec(1, 1)
? v.x
Attempt("? v / 2")
? len(v)
g = new Guarded
g.nLevel = 5
? g.nLevel
Attempt("g.nLevel = -1")
? g.nLevel
Attempt("? g.nHidden")
Attempt("g.Secret()")
? g.Open()
Attempt("? o.nNoSuch")
Attempt("o.nNoSuch = 1")
Attempt("o.NoSuch()")
Attempt("x = new NoSuch")
Attempt("x = new Cat")
Attempt("x = new Cat(1, 2, 3)")
b = new Braced { say = 1 "a text" 5 + 5 }
? b.cSeen
oAt = new Cat("At") { cName += "!" }
? oAt.cName
? ref(o).cName
aShared = [1, 2]
aRef = ref(aShared)
aRef + 3
try ? len(aShared) + " " + len(aRef) catch ? "raised " + cCatchError done
? refcount(aShared)
aSelf = [1]
aCopy = aSelf
aCopy + 2
? len(aSelf)
try ? objectid(o) = objectid(o) catch ? "raised " + cCatchError done
p = object2pointer(o)
? isPointer(p)
pointer2object(p).cName = "through"
? o.cName
? ptrcmp(p, p) + pointercompare(p, object2pointer(o))
? isobject(o) + isobject(5)
with_ = new Counter
with_.Bump().Bump().Bump()
? with_.nIs
? counted(with_)
? with_.nIs
? new Counter().Bump().nIs
? sort(classes())[1]
? isfunction("counted") + isfunction("none")
? packages()
func counted oIt
	oIt.nIs = 100
	return oIt.nIs
func leapfn
	return "leap " + cName
func Attempt cCode
	try
		eval(cCode)
	catch
		? "raised " + cCatchError
	done
class Animal
	cName = "none"
	nLegs = 4
	func init c
		cName = c
	func Speak
		return cName + " speaks"
	func Legs
		return nLegs
class Cat from Animal
	bTail = true
	func Speak
		return super.Speak() + " and purrs on " + Legs()
class Dog from Animal
	func init
		super.init("dog")
	func Speak
		return self.cName + " barks " + this.nLegs
class Vec
	x y
	func init a, b
		x = a y = b
	func operator cOp, v
		switch cOp
		on "+" return new Vec(x + v.x, y + v.y)
		on "=" return x = v.x and y = v.y
		on "[]" if v = 1 return x ok return y
		on "*" return new Vec(x * v, y * v)
		on "-" return new Vec(x - v, y - v)
		on "<" return x < v
		on "len" return 2
		off
class Guarded
	nLevel = 1
	func setNLevel n
		if n < 0 raise("no level under 0") ok
		nLevel = n
	func getNLevel
		return "level " + nLevel
	func Open
		return Secret() + nHidden
	private
		nHidden = 42
		func Secret
			return 8
class Braced
	cSeen = ""
	say = 0
	func braceStart
		cSeen += "{"
	func braceEnd
		cSeen += "}"
	func braceExprEval x
		cSeen += "<" + x + ">"
class Counter
	nIs = 0
	func Bump
		nIs++
		return self
