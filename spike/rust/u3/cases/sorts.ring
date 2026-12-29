# many lists sorted: every length around the ones where the way of sorting changes, many equal items, and items equal by their column alone
n = 11
for nLen in [0, 1, 2, 3, 5, 8, 12, 13, 19, 20, 21, 24, 25, 49, 50, 51, 64, 99, 128, 200, 501, 1000]
	for nKinds in [2, 7, 1000000]
		aN = [] aT = [] aM = [] aRows = []
		for i = 1 to nLen
			n = (n * 1103 + 12345) % 1048576
			k = n % nKinds
			aN + k
			aT + ("t" + k)
			if i % 3 = 0 aM + ("" + k) else aM + k ok
			aRows + [k, "r" + i, k / 4]
		next
		? "" + nLen + " " + nKinds + " " + sum(sort(aN)) + " " + sum(sort(aT)) + " " + sum(sort(aM))
		? sum(cols(sort(aRows, 1)))
		? sum(cols(sort(aRows, 3)))
		? sum(cols(reverse(sort(aRows, 2))))
		? sum(sort(reverse(sort(aN))))
	next
next
for nLen in [30, 60, 120, 700]
	aUp = [] aDown = [] aPipe = [] aSaw = []
	for i = 1 to nLen
		aUp + [i, i % 5] aDown + [nLen - i, i % 5]
		if i < nLen / 2 aPipe + [i, 1] else aPipe + [nLen - i, 2] ok
		aSaw + [i % 9, i]
	next
	? sum(cols(sort(aUp, 1))) + sum(cols(sort(aDown, 1)))
	? sum(cols(sort(aPipe, 1)))
	? sum(cols(sort(aSaw, 1)))
	? sum(cols(sort(aUp, 2)))
next
aT = []
for i = 1 to 60
	aT + ("" + (i * 7919 % 100) + char(65 + i % 40))
next
see sort(aT)
? binarysearch(sort(aT), "19A")
aN = 1:50
? binarysearch(aN, 33)
? find(aN, 33)
func cols a
	aOut = []
	for r in a
		aOut + ("" + r[1] + ":" + r[2])
	next
	return aOut
func sum a
	# the order of a list as one text of its items, or its fold when it is long
	c = ""
	h = 5381
	for x in a
		c += "" + x + ","
	next
	if len(c) < 400 return c ok
	for i = 1 to len(c)
		h = (h * 33 + ascii(c[i])) % 4294967296
	next
	return "" + len(c) + "/" + h + " " + left(c, 60)
