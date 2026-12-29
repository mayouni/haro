a = [1, 2, 3]
b = [a, a]
b[1][1] = 10
? a[1] + b[2][1]
add(a, 4) + add(a, [5, 6])
? a
del(a, 1)
? a
insert(a, 0, "first")
insert(a, 2, "third")
? a
try insert(a, 90, 1) catch ? cCatchError done
try del(a, 90) catch ? cCatchError done
try del(a, 0) catch ? cCatchError done
? a
? find([1, "a", 2.5, "B"], 2.5) + find(["a", "b"], "B") + find(["a", "b"], "b")
? find([["a", 1], ["b", 2]], "b", 1)
? find([["a", 1], ["b", 2]], 2, 2)
aH = [:one = 1, :two = "zwei", :three = [1, 2]]
? aH[:two]
? aH["three"][2]
? isnull(aH["none"])
aH["four"] = 4
aH[:one]++
aH[:one] += 5
? aH
? aH["ONE"]
? list2str([1, 2, 3])
? list2str(["a", "b", "c"], 2)
? list2str(["a", "b", "c", "d"], 2, 3)
? str2list("a" + nl + "b")
? list(3)
? list(2, 2)
? newlist(2, 2)
aS = "text"
try aS[1] = "T" catch ? "raised " + cCatchError done
? aS
? aS[4]
try ? aS[9] catch ? cCatchError done
try aS[9] = "x" catch ? cCatchError done
try aS[1] = "long" catch ? cCatchError done
? aS
aG = []
for i = 1 to 100000 aG + i next
? len(aG) + aG[99999]
for i = 1 to 50000 del(aG, len(aG)) next
? len(aG)
c = ""
for i = 1 to 100000 c += "ab" next
? len(c)
c2 = c
c2 += "!"
? len(c) + len(c2)
aDeep = []
for i = 1 to 400 aDeep = [aDeep] next
n = 0
x = aDeep
while len(x) > 0 x = x[1] n++ end
? n
o = new Node
o.aAll + o
? len(o.aAll)
oB = new Node
oB.oNext = o
o.oNext = oB
? type(o.oNext)
? isobject(oB.oNext)
o = NULL
? changed([1, 2, 3])
? lettered("text")
aIn = [1, 2, 3]
changed(aIn)
? aIn
? [1, 2] + [3]
aM = [[1, 2], [3, 4]]
for r in aM
	r[1] = 0
	for x in r x += 1 next
next
? aM
for x in aM x = 5 next
? aM
? len("text") + len([1]) + len("")
aE = [
	:name = "deep",
	:in = [ :a = 1, :b = [ :c = "end" ] ]
]
? aE[:in][:b][:c]
aE[:in][:b][:c] = "changed"
? aE[:in][:b][:c]
? aE
func lettered cIt
	cIt[1] = "T"
	cIt[4] = "S"
	try cIt[9] = "x" catch ? cCatchError done
	try cIt[1] = "long" catch ? cCatchError done
	try cIt[1] = 5 catch ? cCatchError done
	return cIt
func changed aIt
	aIt[1] = 100
	aIt + 4
	return aIt
class Node
	aAll = []
	oNext = NULL
