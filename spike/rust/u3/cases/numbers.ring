# how a number is written, with every setting of places, and how a text is read as one
aN = [0, 1, -1, 0.1, 1/3, 2/3, -2.5, 0.5, 1.5, 2.675, 1.005, 100, 123456789, 123456789.123, 99999.999, 999999999999999, 1000000000000000, 9007199254740992,
	9007199254740993, 123456789012345678, 0.000001, 0.0000001, 5 / 1000000000, 1000000 * 1000000 * 1000000 * 1000000, sqrt(2), 3.14159265358979, -0.004, 0.05, 4.35 * 100, 1.1 + 2.2]
for d in [0, 1, 2, 3, 5, 10, 14, 15, 20]
	decimals(d)
	see "" + d + ":"
	for n in aN see " " + n next
	see nl
next
decimals(2)
for c in ["12", " 12 ", "12.5", "-3", "+4", "1e5", "1e-3", "0x10", "0b101", ".5", "5.", "", " ", "abc", "12abc", "1_000", "١٢", "--5", "1 2", "1.2.3", "9007199254740993", "1e400", "nan", "inf"]
	try
		? "[" + c + "] " + number(c) + " " + (0 + c)
	catch
		? "[" + c + "] raised " + cCatchError
	done
next
for n in aN
	see "" + floor(n) + " " + ceil(n) + " " + fabs(n) + " " + (n % 7) + " " + max(n, 2) + " " + min(n, 2) + nl
next
decimals(20)
for n in [0.1, 0.5, 1, 2, 10, 1/3]
	see "" + sin(n) + " " + cos(n) + " " + tan(n) + " " + atan(n) + " " + sinh(n) + " " + cosh(n) + " " + tanh(n) + " " + exp(n) + " " + log(n) + " " + log10(n) + " " + sqrt(n) + " " + pow(n, 2.5) + " " + atan2(n, 3) + nl
next
for n in [-1, -0.5, 0, 0.5, 1] see "" + asin(n) + " " + acos(n) + nl next
decimals(3)
nBig = 1
for i = 1 to 70 nBig = nBig * 2 next
? nBig
? nBig + 1
? 5 & 3
? 5 | 3
? 5 ^ 3
? 1 << 40
? -1 >> 1
? ~5
? 2.9 & 7
? 7.9 % 3.9
? -7 % 3
? 5 / 2 * 2
? unsigned(5, 3, "-")
try ? unsigned(-1, 3, "+") catch ? "raised " + cCatchError done
? 5 = "5"
? "5" = 5
? 0.1 + 0.2 = 0.3
? "abc" < "abd"
? "10" < "9"
? 10 < "9"
? [1, 2] = [1, 2]
? true + true
? NULL = ""
? 0 = ""
? !0
? not "x"
x = 5
x += 2 x *= 3 x -= 1 x /= 4 x %= 3
? x
x = "a"
x += 5
? x
x = [1]
try x += 2 catch ? "raised " + cCatchError done
? x
x + 2
? x
x = 7
? x++
? x
? x--
? -x
? 1:5
? "a":"e"
? 5:1
? 1.5:4
