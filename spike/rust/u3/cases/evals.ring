# a text run as a program, from the top, from a function and from a method
eval("x = 5 + 1")
? x
? eval("return 7 * 6")
? eval("y = 3")
Attempt("func added a, b" + nl + "return a + b")
Attempt("return added(2, 3)")
Attempt("func added2(a, b)" + nl + "return a + b" + nl + "end")
Attempt("? 1" + nl + "func added3(a) return a + 1")
Attempt("return added3(2)")
Attempt("class Later" + nl + "n = 9" + nl + "func Twice" + nl + "return n * 2")
Attempt("o = new Later return o.Twice()")
for i = 1 to 3
	eval("see i * 10 see nl")
next
? inside(4)
oP = new Holder
? oP.Ask("return nIn")
? oP.Ask("nIn = 50 return nIn")
? oP.nIn
oP.Ask("? classname(self)")
Attempt("x = 1 / 0")
Attempt("? notthere")
Attempt("nofunc()")
Attempt("x = = 2")
Attempt("return [1, 2, [3, 'four']]")
Attempt("")
Attempt("# only words")
Attempt("raise('from within')")
Attempt("eval('eval(" + '"? 1 / 0"' + ")')")
? nested(1)
Attempt("nested2(1)")
cLong = ""
for i = 1 to 40
	cLong += "v" + i + " = " + i + " * 2" + nl
next
eval(cLong + "return v1 + v40")
? v1 + v40
? eval(cLong + "return v1 + v40")
Attempt("try x = 1 / 0 catch ? 'held: ' + cCatchError done")
nAll = 0
for i = 1 to 300
	nAll += eval("return " + i)
next
? nAll
Attempt("load 'evaled_part.ring'")
Attempt("return fromPart()")
Attempt("return self")
? "end"
func inside n
	m = 10
	eval("m = m + n")
	eval("fresh = 77")
	return "" + m + " " + fresh
func nested n
	if n > 20 return n ok
	return eval("return nested(" + (n + 1) + ")")
func nested2 n
	return eval("return nested2(" + (n + 1) + ")")
func Attempt cCode
	try
		? eval(cCode)
	catch
		? "raised " + cCatchError
	done
class Holder
	nIn = 5
	func Ask cCode
		return eval(cCode)
