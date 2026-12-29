# dates counted, and what is asked of a clock that no two runs answer alike
for c in ["01/01/2000", "28/02/2023", "28/02/2024", "29/02/2024", "31/12/1999", "01/03/1900", "15/10/1582", "31/01/2024", "1/1/2024", "99/99/9999", "abc", "", "2024/01/05", "05-06-2024"]
	for n in [0, 1, -1, 30, 365, -400, 36524]
		try
			see " " + adddays(c, n)
		catch
			see " raised " + cCatchError
		done
	next
	see nl
	try
		see "" + diffdays(c, "01/01/2000") + " " + diffdays("01/01/2000", c) + nl
	catch
		see cCatchError + nl
	done
next
aNow = timelist()
? len(aNow)
? len(date()) + len(time())
? aNow[5] = time()
? diffdays(date(), date())
? diffdays(adddays(date(), 45), date())
? aNow[6] + 0 = 0 + left(date(), 2)
? right(date(), 4) + 0 > 2020
? clockspersecond()
n = clock()
syssleep(30)
? clock() - n >= 25
? clock() - n < 2000
? uptimes() > 0
func uptimes
	return clock() + 1
