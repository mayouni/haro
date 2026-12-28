# statements the grammar cuts where Ring does not
? "a" + "b" +
  "c"
return "a" + f(1) + "b"
x = 1 + 2
+ 3
y = -a * b - c
-a * b - c
return
"dead"
see "a" + nl + "b" see "c"
o.One().
  Two().
  Three()
return func t { return t + 1 }
z = func(a, b) { return a + b }
if a return b ok
if a return "x" + b else return -b ok
bye exit 2 loop
give cName
a = b = c
a += 1 b -= 2 c *= 3 d++ e--
f(1)[2].g = 5
return a.b(1) + "x" - y ? "after"
import a.b
load "x.ring" load again "y.ring" load package "z.ring"
new from a.b { x = 1 }
call { ? "x" }
call f(1)
for i = 1 to 10 ? i + 1 next
func One a, b
	? a
end
? "after the end"
func Two(int a, string b)
	return a + b
class A
	func M { ? 1 }
	func N ? 2 end
	x = 1
class B from A
