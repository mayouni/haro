# texts: every form of substr, bytes, cases, and what is not ASCII
c = "The quick brown fox jumps over the lazy dog, The End"
? substr(c, "quick")
? substr(c, "QUICK")
? substr(c, 5)
? substr(c, 5, 5)
? substr(c, "The", "A")
? substr(c, "the", "A", true)
? substr(c, "none", "A")
? substr(c, 0, 3)
? substr(c, -3)
? substr(c, 50, 20)
? substr("", "x")
? substr(c, "")
? substr("aaa", "a", "aa")
? left(c, 3) + right(c, 3) + left(c, 100)
? upper("aéz") + lower("AÉZ")
? trim("  a b  ") + "|"
? trim("" + tab + nl + "x" + nl) + "|"
? copy("ab", 3)
? copy("ab", 0) + "|"
? strcmp("a", "b") + strcmp("b", "a") + strcmp("a", "a")
? strcmp("abc", "ab")
? hex(255) + hex(-1) + hex(4294967296)
? dec("ff") + dec("FF")
? str2hexes("aé" + char(0) + char(255))
? hex2str("616263")
? ascii("a") + ascii("")
? char(65) + char(321)
? isalpha("abc") + isalpha("ab1") + isalpha("")
? isdigit("12") + isalnum("a1") + isupper("AB") + islower("ab") + isspace(" ") + ispunct("!") + iscntrl(char(7)) + isgraph("a") + isprint("a b") + isxdigit("fF9")
? int2bytes(258)[1] = char(2)
? bytes2int(int2bytes(-5))
? bytes2float(float2bytes(1.5))
? bytes2double(double2bytes(1/3))
? len(double2bytes(1)) + len(float2bytes(1)) + len(int2bytes(1))
? "a" + 5
? "a" + 5.25
? "5" + 5
? 5 + "5"
? "7" * "6"
try ? "a" * 2 catch ? cCatchError done
? "a" + nl + "b"
? "it's " + 'a "quoted" text' + ` and a back one`
? "" = NULL
? isnull("") + isnull("NULL") + isnull(0) + isnull([])
? string(5) + number("5") + string(5.5)
see "no end" see " of line" + nl
put "put" + nl
? 5 see 6 ? 7
? "line one
line two"
? c[1] + c[len(c)]
for x in "abc" ? x next
? reverse("héllo")
? reverse([1, 2, 3])
? assert(1 = 1)
try assert(1 = 2) catch ? cCatchError done
? random(5) <= 5
switch "b" on "a" ? 1 on "b" ? 2 other ? 3 off
switch 9 on 1 ? 1 other ? "other" off
i = 0
while true
	i++
	if i = 2 loop ok
	if i > 4 exit ok
	see i
end
see nl
do i-- see i again i > 0
see nl
for i = 1 to 3
	for j = 1 to 3
		if j = 2 exit 2 ok
		see "" + i + j + " "
	next
next
see nl
if i > 100 ? "big" but i > 0 ? "small" else ? "none" ok
func str2hexes cIt
	cOut = ""
	for i = 1 to len(cIt)
		cOut += hex(ascii(cIt[i]))
	next
	return cOut
