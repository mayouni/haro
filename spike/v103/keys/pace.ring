# HARO-KEYINDEX-01: a value written by its place changes no key, so the index stays; made again at each read, this takes many seconds
nMany = 40000
aP = []
for i = 1 to nMany aP + ["k" + i, 0] next
nSum = 0
for i = 1 to nMany
	aP[i][2] = i
	nSum = nSum + aP["k" + i]
next
see nSum + nl
