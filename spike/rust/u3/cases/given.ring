# a list of pairs becomes a map where a .haro function wants one: its keys once each, in their exact case, a text or an integer
load "given_part.haro"
told([["ada", 36], ["eve", 41], ["Ada", 7]])
told([["ada", 36], ["eve", 41], ["ada", 7]])
told([[1, "one"], [2, "two"], [1, "again"]])
told([[1, "one"], ["1", "a text"]])
told([["ada", 36], "eve"])
told([["ada", 36, "more"]])
told([[1.5, "a fraction"]])
told([[[1], "a list"]])
told([])
aMany = []
for i = 1 to 40 aMany + ["k" + i, i] next
told(aMany)
aMany + ["k7", 700]
told(aMany)
see len(aMany) + nl

func told aPairs
	try
		see Summary(aPairs) + nl
	catch
		see cCatchError + nl
	done
