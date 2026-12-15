oC = new C
? oC.Counting([:To, 3])
? oC.Counting(2)
func Handle pnAt
	if isList(pnAt) pnAt = pnAt[2] ok
	return pnAt * 2
class C
	func Counting _nNumber_
		return this.Outer(_nNumber_)
	func Outer nN
		return Handle(nN)
