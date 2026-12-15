? Counting([:To, 3])
? Twice(4)
? Plain(1)
func Counting _nNumber_
	if isList(_nNumber_)
		_nNumber_ = _nNumber_[2]
	ok
	return _nNumber_ * 2
func Twice pnAt
	if IsList(pnAt) pnAt = pnAt[2] ok
	return pnAt + pnAt
func Plain nCount
	return nCount + 1
