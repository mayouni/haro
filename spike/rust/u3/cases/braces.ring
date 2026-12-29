# braces round an object whose class the compiler does not know, and what a class's first values read
$gKnown = "known"
within_it(new Box)
within_it(new Other)
o = new Reader
see o.a + nl
see attributes(o)
try see o.pair(1) catch see cCatchError + nl done
try see o.pair(1, 2, 3) catch see cCatchError + nl done
try see dec("xyz") catch see cCatchError + nl done
see letters("hello") + nl
func within_it o
	o {
		see twice(4) + nl
		see outside(3) + nl
		see len("abcd") + nl
		see upper("abc") + nl
		aL = [1]
		add(aL, 2)
		see len(aL) + nl
		try see nowhere(4) + nl catch see cCatchError + nl done
	}
func outside n return n + 1
func letters cText
	s = "abc" + cText
	c = s[2]
	return c + s[4]
class Box
	func twice n return n * 2
	func upper c return "my " + c
	func len c return "own length"
class Other
	func twice n return n * 3
	func add aL, x see "adds nothing" + nl
	func nowhere n return "here " + n
class Reader
	a = $gKnown
	b = $gNever
	func pair a, b return a + b
