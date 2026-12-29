see StzPair(3, 4)
o = new Pair
see o.Both(1, 2, 3, 4)

func StzPair(a, b)
	_bOk_ = isNumber(a) and isNumber(b)
	if not _bOk_ return 0 ok
	return 1

class Pair
	aLast = []

	def Both(a, b, c, d)
		_bOk_ = isNumber(a) and isNumber(b) and
		        isNumber(c) and isNumber(d)
		if not _bOk_ raise("four numbers are wanted") ok
		aLast[1] = isNumber(a) and isNumber(b)
		return [a, b]

	def One(x) bOne = isNumber(x) and isString(x) return bOne

	def Last()
		return aLast
