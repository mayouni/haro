# native libraries: found and not found, called, given what they do not take, and closed
cAt = sysget("STZ_ENGINE_DIR") + "/zig-out/bin/"
Attempt("loadlib('no_such_library.dll')")
Attempt("loadlib('kernel32.dll')")
Attempt("loadlib(5)")
h = loadlib(cAt + "stz_string.dll")
? isPointer(h)
? type(h)
p = StzEngineString("Hello Wörld")
? isPointer(p)
? type(p)
? StzEngineStringData(p)
? StzEngineStringCount(p)
? StzEngineStringCharAt(p, 8)
? StzEngineStringData(StzEngineStringToUpper(p))
? isfunction("StzEngineString")
Attempt("? StzEngineStringData(5)")
Attempt("? StzEngineStringData()")
Attempt("? StzEngineStringData('text')")
Attempt("? StzEngineStringData(NULL)")
Attempt("? StzEngineString([1, 2])")
Attempt("? StzEngineString(12)")
Attempt("? StzEngineNoSuchFunction(1)")
pOther = p
try ? ptrcmp(p, pOther) catch ? "raised " + cCatchError done
aIn = [p, 1]
? StzEngineStringData(aIn[1])
StzEngineStringFree(p)
Attempt("? StzEngineStringData(p)")
Attempt("StzEngineStringFree(p)")
Attempt("? StzEngineStringData(aIn[1])")
for i = 1 to 500
	q = StzEngineString("n" + i)
	if i % 100 = 0 ? StzEngineStringData(q) + " " + StzEngineStringCount(q) ok
	StzEngineStringFree(q)
next
hAgain = loadlib(cAt + "stz_string.dll")
? isPointer(hAgain)
? "closed"
func Attempt cCode
	try
		eval(cCode)
		? "done"
	catch
		? "raised " + cCatchError
	done
