# What the printer of a .ring file writes otherwise than the tree has it.
# An operand that would read as another program stands in parentheses:
x = 1 + not a
y = - not b
z = 2 * not c = d
w = not (a and b)
v = - -a
u = [1, 2][1]
-a * b - c
+a - b
? (new K).f()

class First {
	n = 1
	func one
		return 1
	private
	func two
		return 2
}
# a statement after the class runs in the last function it holds
q = 3
see q

class Second from First
	func three
		return
		1 + 2
	private
		m = 4
		func four return 4
end
see "after the second"

func five
	return func t { return t + 1 }
