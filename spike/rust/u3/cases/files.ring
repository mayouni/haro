# the same doors from a .ring file, and what a text stands for there
Attempt("read none", "return read('none.txt')")
Attempt("write a number", "return write('n.txt', 12.5)")
Attempt("write a list", "return write('l.txt', [1, 2])")
Attempt("read a number", "return read(5)")
write("n.txt", "" + 12.5)
? read("n.txt")
write("lines.txt", "a" + nl + "b" + windowsnl() + "c")
? len(read("lines.txt"))
? fexists("lines.txt")
? direxists("..")
? remove("lines.txt")
? fexists("lines.txt")
aAll = dir(".")
? sort(aAll, 1)
? filename()
? prevfilename()
? isstring(exefilename())
? right(currentdir(), 10)
? system("exit 3")
func Attempt cWhat, cCode
	try
		? cWhat + ": " + eval(cCode)
	catch
		? cWhat + " raised " + cCatchError
	done
