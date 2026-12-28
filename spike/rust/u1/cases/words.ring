/* keywords in any case, names as written */
IF True SEE "a" + NL OK
For I = 1 To 3 Step 1 See I Next
FOR x IN [1, 2, 3] ? X NEXT
Switch 2 On 1 ? "one" On 2, 3 ? "two" Other ? "more" Off
SWITCH 3 CASE 3 ? "three" ELSE ? "none" END
Do ? "do" Again False
o = New Point { X = 1 Y = 2 Show() }
o.Get() o.Put(1) o.Load("x")
? "a text with IF and 'quotes' in it"  // IF in a comment
? 'not a KEYWORD' # nor HERE
"an unclosed quote is code to Ring
aList = [ :Name = "x", :End = 2, "k" = 3, name = 4 ]
? aList[:Name] + aList["End"]
CLASS Point FROM Object
	X  Y = 0
	Func Show ? This.X + Self.Y
	FUNC Get Return This
	DEF Put v EndFunc
	Private
	func Hidden
PACKAGE a.b.c
	Class Inner : Point
