# HARO-KEYINDEX-01: a list read by key keeps an index past eight pairs, and every way a pair comes, goes or changes its key is seen
aP = pairs(12)
say("read", aP["k3"])

aP + ["plus", 99]
say("added with +", aP["plus"])
add(aP, ["add", 98])
say("added with add()", aP["add"])
aP["set"] = 97
say("added by its key", aP["set"])
insert(aP, 0, ["first", 96])
say("inserted first", aP["first"])
say("the one after it", aP["k1"])

aP[5][1] = "five"
say("its key written over", aP["five"])
say("the key it had", aP["k4"])
aP[5][1] = "k4"
say("its key written back", aP["k4"])
aP[6] = ["six", 66]
say("the pair written over", aP["six"])

for p in aP p[1] = "z" + p[1] next
say("every key written in a loop", aP["zk7"])
say("the key it had", aP["k7"])

del(aP, 1)
say("after a deletion", aP["zk12"])
say("the pair deleted", aP["zfirst"])

aP + []
say("read beside an empty item", aP["zk8"])
nLast = len(aP)
aP[nLast] + "late"
aP[nLast] + 11
say("the empty item become a pair", aP["late"])

for i = 1 to 100 aP + ["m" + i, i] next
say("a hundred added", aP["M77"])

aQ = pairs(9)
aQ + ["K2", "second"]
say("the first of two", aQ["k2"])
aQ[2][1] = "other"
say("the second alone", aQ["k2"])
aR = aQ
aR + ["mine", 1]
say("a copy's own pair", aR["mine"])
say("not in the first list", aQ["mine"])

func pairs n
	aList = []
	for i = 1 to n aList + ["k" + i, i] next
	return aList

func say cWhat, x
	see cWhat + ": [" + x + "]" + nl
