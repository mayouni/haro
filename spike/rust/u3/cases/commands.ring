cWhat = "echo from a name"
? system(cWhat)
? "[" + systemcmd(cWhat) + "]"
c = "echo " + 5
? systemcmd(c)
try
	system([1])
catch
	? cCatchError
done
see "no line end"
shutdown(3)
