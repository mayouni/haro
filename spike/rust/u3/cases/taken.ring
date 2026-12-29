# every name that is drawn for a temporary file is taken: the program makes the hundred files, then starts itself again on the same draw
if len(sysargv) > 2
	try
		see tempname() + nl
	catch
		see cCatchError + nl
	done
else
	for i = 1 to 99 write(tempname(), "x") next
	see again()
	write(tempname(), "x")
	see again()
	for cFile in dir(".") 
		if left(cFile[1], 8) = "ringtemp" remove(cFile[1]) ok
	next
ok
func again
	return systemcmd('"' + exefilename() + '" taken.ring again')
