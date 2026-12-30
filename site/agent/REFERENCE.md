# The whole language, on one page

Every form of Haro, every built-in function with an example and its answer, the parts of a declaration, and each refusal with what to write instead.

## The shape of a program

A Haro program is a text file whose name ends with `.haro`. It holds statements, functions, classes, records and choices, in any order: a function may stand after the line that calls it.

```haro
# A comment begins with # and ends with its line.
print Greeting("Ada")

func Greeting(ptName)
    return "Hello, " + ptName
end
```

prints:

```
Hello, Ada
```

- **One statement a line.** A statement goes on to the next line after an operator such as `+`, or inside open brackets. Two statements on one line are parted by `;`.
- **A block ends with `end`.** That holds for `if`, `switch`, `for`, `while`, `try`, `func`, `def`, `class`, `record` and `choice`.
- **A header stands alone on its line**: `func Greeting(ptName)`, `class Account`, `record Order`.
- **Another file** of the program is loaded with `load "tools.haro"`. Its functions, classes, records and choices are then known everywhere in the program.

The words of the language are written in lowercase: `and`, `again`, `call`, `case`, `catch`, `choice`, `class`, `def`, `do`, `else`, `elseif`, `end`, `exit`, `false`, `finally`, `for`, `from`, `func`, `give`, `if`, `in`, `load`, `loop`, `maybe`, `new`, `none`, `not`, `of`, `or`, `print`, `private`, `record`, `return`, `step`, `super`, `switch`, `this`, `to`, `true`, `try`, `using`, `while`, `within`.

## Names and types

A name begins with the letter of what it holds, then a capital. Haro checks the letter: when the program is compiled where the file shows the value, and when the value is given everywhere else.

| Letter | Holds | Written \| |
|---|---|---|
| `t` | a text | `tName = "Ada"` \| |
| `i` | an integer, exact to 64 bits | `iCount = 3` \| |
| `d` | an exact decimal | `dPrice = 12.50` \| |
| `f` | a float | `fRatio = 0.5f` \| |
| `n` | any number | `nValue = 3` \| |
| `b` | a boolean | `bOpen = true` \| |
| `v` | a vector | `vNames = ["ada", "lin"]` \| |
| `m` | a map | `mAges = ["ada": 36]` \| |
| `r` | a record | `rOrder = Order("ada", 3)` \| |
| `o` | an object of a class | `oAccount = new Account` \| |
| `k` | a value of a choice | `kState = State.Paid` \| |
| `s` | a sentence that a court accepted | `sRule = refunds.Judge(tText)` \| |
| `h` | a handle: an open file, a place, an endpoint, an invocation | `hFile = FOpen("a.txt", "r")` \| |
| `e` | an error, in a `catch` | `catch eRefusal` \| |
| `x` | any value | `xAnswer` \| |

- **A parameter begins with `p`**, then its letter: `ptName`, `piCount`, `pvOrders`.
- **A vector may name its elements' letter**: `viPlaces` holds integers, and Haro checks the elements of a vector that is given to it.
- **A function, a class, a record and a choice** begin with a capital: `Total`, `Account`, `Order`, `State`.
- **A name has one spelling.** Once `tName` is declared, `tname` is refused.
- **A single letter** names the counter of a `for` or the error of a `catch`: `for i = 1 to 3`, `catch e`.
- **A global name** begins with `$`, then its letter: `$tMode`. A function reads a global by that name, and every other name of a function is its own.

## Values

- **Text** stands between `"`, between `'` or between backquotes, and may hold the other two marks and several lines. A text is a row of bytes, in UTF-8.
- **An integer** is written `42`, `1_000` or `0xFF`.
- **A decimal** is written with a point, `12.50`, or with an exponent, `1.5e-3`. It is exact.
- **A float** ends with `f`: `0.5f`.
- **A boolean** is `true` or `false`.
- **A vector** is `[5, 3, 9]`, and `[]` when it is empty. Its first place is 1. A range `1 to 5` is a vector too.
- **A map** is `["ada": 36, "lin": 41]`, and `[:]` when it is empty. A key is a text or an integer. A map keeps its keys in the order they came.
- **`none`** is the answer of a function that found nothing. It stands only where a function says `maybe`.

A vector, a map, a record and an object are copied when they are given to another name. A function that receives one as a parameter works on the caller's own.

```haro
vFirst = [1, 2]
vSecond = vFirst
Add(vSecond, 3)
print "copied:  " + String(Len(vFirst))

func Grow(pvAny)
    Add(pvAny, 9)
end
Grow(vFirst)
print "given:   " + String(Len(vFirst))
```

prints:

```
copied:  2
given:   3
```

## Operators

From the one that binds first to the one that binds last. Operators on one line of the table bind from left to right.

| Operators | On | Note \| |
|---|---|---|
| `*` `/` `%` | numbers | `7 / 2` is `3.5`; `%` is the remainder \| |
| `+` `-` | numbers | `+` also joins two texts \| |
| `<<` `>>` | integers | the bits moved left or right \| |
| `&` | integers | the bits both hold \| |
| `^` and `\|` | integers | the bits one of them holds, and the bits either holds \| |
| `<` `<=` `>` `>=` | numbers, or two texts | texts are compared byte by byte \| |
| `=` `!=` | two values of one type | two floats are compared with `Near` \| |
| `not` | a boolean | `not iCount = 0` reads as `not (iCount = 0)` \| |
| `and` | booleans | the right side is read only when the left is true \| |
| `or` | booleans | the right side is read only when the left is false \| |
| `else` | a value that may be absent | `mAges["eve"] else 0` \| |

An assignment is `=`, and `+=`, `-=`, `*=` and `/=` change a name by a value. `iCount++` and `iCount--` add and take 1.

## Statements

### Decide

```haro
iAge = 17
if iAge >= 18
    print "adult"
elseif iAge >= 13
    print "teenager"
else
    print "child"
end

switch iAge
case 16, 17
    print "nearly there"
else
    print "another age"
end
```

prints:

```
teenager
nearly there
```

A condition is a boolean, and nothing else. A `switch` compares its value with each `case`, takes the first that is equal, and leaves.

### Repeat

```haro
for iStep = 1 to 10 step 4
    print "step " + String(iStep)
end
for tName in ["ada", "lin"]
    print tName
end
iLeft = 3
while iLeft > 0
    iLeft--
    if iLeft = 1
        loop
    end
    print "left " + String(iLeft)
end
```

prints:

```
step 1
step 5
step 9
ada
lin
left 2
left 0
```

- `exit` leaves the loop, and `exit 2` leaves two loops. `loop` goes to the next turn.
- `do ... again iLeft > 0` runs its block once before it asks.
- The counter of a `for` belongs to its loop.

### Print, and read a line

`print x` writes `x` and ends the line. A vector is written one element a line. `give tLine` reads one line that a person types, or one line of the standard input. `FWrite(stdout, tText)` writes a text and leaves the line open.

### Catch, and finish

```haro
func Half(piNumber)
    if piNumber % 2 != 0
        Raise("an odd number: " + String(piNumber))
    end
    return piNumber / 2
end

try
    print Half(8)
    print Half(7)
catch eRefusal
    print eRefusal.Message()
finally
    print "done"
end
```

prints:

```
4
an odd number: 7
done
```

- An error answers `Message()`, its words; `Code()`, the code of a refusal of Haro's own or of a court; `Span()`, its file and line; and, when it was raised in a `finally`, `Cause()`, the error that the `finally` was holding.
- `finally` runs on every way out of the `try`: its end, a `return`, an `exit`, a `loop` or an error.

### Hold for a while

`within $tMode = "test" ... end` gives a global a value for the length of a block and gives its former value back after it. `using oFile = new Log ... end` calls the object's `Release`, `Destroy` or `Close` when the block ends, on every way out.

```haro
$tMode = "live"
within $tMode = "test"
    Tell()
end
Tell()

func Tell
    print "mode: " + $tMode
end
```

prints:

```
mode: test
mode: live
```

## Definitions

### Functions

```haro
func Remind(ptWho, piDays = 7, pbPolite = true)
    tLine = ptWho + ", in " + String(piDays) + " days"
    if pbPolite
        tLine = "Dear " + tLine
    end
    return tLine
end

print Remind("Ada")
print Remind("Lin", Polite: false)
print Remind(Days: 2, Who: "Eve")
```

prints:

```
Dear Ada, in 7 days
Lin, in 7 days
Dear Eve, in 2 days
```

- **A default** is a literal: `piDays = 7`.
- **A named argument** is the parameter's name without `p` and its letter: `ptWho` is `Who:`. Arguments given by their place stand first.
- **`maybe`** after the header says that the function may find nothing. It then answers `return none`, and each caller says what stands in its place with `else`.
- **`of`** after a parameter's name says which language or choice its value belongs to: `func Show(psRule of refunds)`, `func Move(pkState of State)`.
- **A function as a value** is written `func(piX) { return piX + 1 }`, and a parameter that holds one is called with `call`: `call pxDo(4)`.

```haro
func Place(pvNames, ptWho) maybe
    for iAt = 1 to Len(pvNames)
        if pvNames[iAt] = ptWho
            return iAt
        end
    end
    return none
end

print Place(["ada", "lin"], "lin") else 0
print Place(["ada", "lin"], "eve") else 0
```

prints:

```
2
0
```

### Records

```haro
record Order
    tClient
    iQuantity
    dPrice
end

rOrder = Order("ada", 3, 12.50)
rOrder.iQuantity = 4
print rOrder.tClient + " " +
    String(rOrder.iQuantity * rOrder.dPrice)
```

prints:

```
ada 50.00
```

A record is built by its name, with its fields in their order. Each field carries its letter, and Haro checks what it is given. A field the record does not have is refused by name.

### Choices

```haro
choice State
    Paid
    Waiting
end

func Say(pkState of State)
    if pkState = State.Paid
        return "thank you"
    end
    return "a reminder leaves today"
end

print Say(State.Waiting)
print Text(State.Paid)
print Text(State.Named("Waiting") else State.Paid)
```

prints:

```
a reminder leaves today
Paid
Waiting
```

`State.Values()` is the vector of its values, `Text(kState)` is a value's name, and `State.Named(tText)` reads a value from a text and may find nothing.

### Classes

```haro
class Account
    tOwner = ""
    dBalance = 0.00

    def Init(ptOwner)
        tOwner = ptOwner
    end

    def Deposit(pdAmount)
        dBalance += pdAmount
        return this
    end
end

class Savings from Account
    def Yearly(pdRate)
        return Round(dBalance * pdRate, 2)
    end
end

oSavings = new Savings("ada")
oSavings.Deposit(100.00).Deposit(20.00)
print oSavings.tOwner + " " + String(oSavings.dBalance)
print oSavings.Yearly(0.03)
```

prints:

```
ada 120.00
3.60
```

- A class holds its attributes with their first values, then its methods, each written with `def`.
- `Init` receives the values given to `new`. `this` is the object inside a method.
- `from` names the parent, and `super.Yearly(0.03)` calls the parent's method.
- An attribute the class does not have is refused by name.

## Built-in functions: numbers

- `Abs(n)` -> the number's own type: The number without its sign. `Abs(-3.5)` gives `3.5`
- `Sign(n)` -> an integer: -1, 0 or 1. `Sign(-3)` gives `-1`
- `Min(n, n)` -> a number: The smaller of two. `Min(3, 9)` gives `3`
- `Max(n, n)` -> a number: The greater of two. `Max(3, 9)` gives `9`
- `Clamp(n, nLow, nHigh)` -> a number: The number, held between two bounds. `Clamp(12, 0, 10)` gives `10`
- `Floor(n)` -> an integer: The whole number at or below. `Floor(-3.5)` gives `-4`
- `Ceil(n)` -> an integer: The whole number at or above. `Ceil(3.2)` gives `4`
- `Round(n, iPlaces)` -> the number's own type: Rounded to that many places; a half goes to the even neighbour. `Round(3.14159, 2)` gives `3.14`
- `Divide(n, n, iPlaces)` -> a decimal: A quotient to that many places, for a division with no exact answer. `Divide(10, 3, 2)` gives `3.33`
- `IntegerPart(n)` -> an integer: What stands before the point. `IntegerPart(3.9)` gives `3`
- `DecimalPart(d)` -> a decimal: What stands after the point. `DecimalPart(3.25)` gives `0.25`
- `Digits(n)` -> a vector: The digits of a number, in order. `Digits(3.25)` gives `[3, 2, 5]`
- `Decimals(d)` -> a vector: The digits after the point. `Decimals(3.25)` gives `[2, 5]`
- `Near(f, f, fTolerance)` -> a boolean: Whether two floats are within a tolerance. `Near(0.1f + 0.2f, 0.3f, 0.0001f)` gives `true`
- `Random(iTop)` -> an integer: A number from 0 to iTop. `SRandom(5); iOne = Random(100); SRandom(5); iOne = Random(100)` gives `true`
- `SRandom(iSeed)` -> nothing: Sets where the row of random numbers begins, so a run can be repeated |

### Mathematics

These answer a float, whatever number they are given. `Pow` of two integers answers the exact integer.

- `Sqrt(n)` -> a float: The square root. `Sqrt(2)` gives `1.4142135623730951`
- `Pow(n, n)` -> an integer or a float: A number raised to a power. `Pow(2, 10)` gives `1024`
- `Exp(n)` -> a float: e raised to a power. `Exp(1)` gives `2.7182818284590455`
- `Log(n)` -> a float: The natural logarithm. `Log(100)` gives `4.605170185988092`
- `Log10(n)` -> a float: The logarithm in base 10. `Log10(1000)` gives `3`
- `Sin(n)` -> a float: The sine of an angle in radians. `Sin(1)` gives `0.8414709848078965`
- `Cos(n)` -> a float: The cosine. `Cos(0)` gives `1`
- `Tan(n)` -> a float: The tangent. `Tan(1)` gives `1.5574077246549023`
- `ASin(n)` -> a float: The angle whose sine is n. `ASin(1)` gives `1.5707963267948966`
- `ACos(n)` -> a float: The angle whose cosine is n. `ACos(1)` gives `0`
- `ATan(n)` -> a float: The angle whose tangent is n. `ATan(1)` gives `0.7853981633974483`
- `ATan2(nY, nX)` -> a float: The angle of a point. `ATan2(1, 1)` gives `0.7853981633974483`
- `SinH(n)` -> a float: The hyperbolic sine. `SinH(1)` gives `1.1752011936438014`
- `CosH(n)` -> a float: The hyperbolic cosine. `CosH(0)` gives `1`
- `TanH(n)` -> a float: The hyperbolic tangent. `TanH(1)` gives `0.7615941559557649`

## Built-in functions: from one type to another

A value changes type only through one of these.

- `String(x)` -> a text: A number or a boolean, written as Haro writes it. `String(12.50)` gives `"12.50"`
- `Text(n, iPlaces)` -> a text: A number with exactly that many places. `Text(3.5, 2)` gives `"3.50"`
- `Text(kValue)` -> a text: The name of a choice's value. `Text(State.Paid)`
- `Integer(x)` -> an integer: Reads an integer from a text, or from a number that is whole. `Integer("42") + 1` gives `43`
- `Decimal(x)` -> a decimal: Reads a decimal from a text, or from a number. `Decimal("3.5") + 1` gives `4.5`
- `Float(n)` -> a float: A number as a float. `Float(3) + 0.5f` gives `3.5`
- `Number(tText)` -> a number: Reads a number from a text: an integer when it is whole, else a float. `Number("3") + 1` gives `4`
- `Char(iCode)` -> a text: The character of a code. `Char(65)` gives `"A"`
- `Ascii(tCharacter)` -> an integer: The code of a character. `Ascii("A")` gives `65`
- `Hex(iNumber)` -> a text: An integer in base 16. `Hex(255)` gives `"ff"`
- `FromHex(tDigits)` -> an integer: Reads an integer written in base 16. `FromHex("ff")` gives `255`
- `Hex2Str(tDigits)` -> a text: The bytes a row of hexadecimal digits names. `Hex2Str("4142")` gives `"AB"`
- `List2Str(v)` -> a text: A vector's elements, one a line. `print List2Str([1, 2])` gives `1 / 2`
- `Str2List(tText)` -> a vector: The lines of a text. `Str2List("one" + nl + "two")` gives `["one", "two"]`

## Built-in functions: text

- `Len(tText)` -> an integer: How many bytes the text holds. `Len("haro")` gives `4`
- `Upper(tText)` -> a text: The letters a to z as capitals. `Upper("ada")` gives `"ADA"`
- `Lower(tText)` -> a text: The letters A to Z in lowercase. `Lower("ADA")` gives `"ada"`
- `Trim(tText)` -> a text: Without the spaces at its two ends. `Trim("  a  ")` gives `"a"`
- `Left(tText, iCount)` -> a text: Its first bytes. `Left("haro", 2)` gives `"ha"`
- `Right(tText, iCount)` -> a text: Its last bytes. `Right("haro", 2)` gives `"ro"`
- `SubStr(tText, iStart)` -> a text: From a place to the end. `SubStr("haro lang", 6)` gives `"lang"`
- `SubStr(tText, iStart, iCount)` -> a text: A part, from a place. `SubStr("haro lang", 6, 2)` gives `"la"`
- `SubStr(tText, tPart)` -> an integer: The place of a part, and 0 when the text does not hold it. `SubStr("haro lang", "lang")` gives `6`
- `SubStr(tText, tOld, tNew)` -> a text: One part changed for another, everywhere. `SubStr("a-b-c", "-", "+")` gives `"a+b+c"`
- `Copy(tText, iTimes)` -> a text: The text, repeated. `Copy("ab", 3)` gives `"ababab"`
- `Reverse(tText)` -> a text: The text from its end to its start. `Reverse("abc")` gives `"cba"`
- `StrCmp(tText, tText)` -> an integer: -1, 0 or 1: how two texts are ordered. `StrCmp("a", "b")` gives `-1`
- `IsAlpha(tText)` -> a boolean: Letters only. `IsAlpha("abc")` gives `true`
- `IsDigit(tText)` -> a boolean: Digits only. `IsDigit("12a")` gives `false`
- `IsAlnum(tText)` -> a boolean: Letters and digits only. `IsAlnum("a1")` gives `true`
- `IsUpper(tText)` -> a boolean: Capitals only. `IsUpper("AB")` gives `true`
- `IsLower(tText)` -> a boolean: Lowercase letters only. `IsLower("aB")` gives `false`
- `IsSpace(tText)` -> a boolean: Blanks only. `IsSpace("  ")` gives `true`
- `IsPunct(tText)` -> a boolean: Punctuation only. `IsPunct("!?")` gives `true`
- `IsXDigit(tText)` -> a boolean: Hexadecimal digits only. `IsXDigit("fa9")` gives `true`

`nl` is the end of a line and `tab` is a tabulation. For text in any script, Softanza's engine counts characters, folds case and finds words in Unicode.

## Built-in functions: vectors and maps

- `Len(v)` -> an integer: How many elements a vector or a map holds. `Len([5, 3, 9])` gives `3`
- `Add(v, x)` -> nothing: Puts a value at the end. `vN = [1, 2]; Add(vN, 3); vN` gives `[1, 2, 3]`
- `Insert(v, iAfter, x)` -> nothing: Puts a value after a place; 0 is before the first. `vN = [1, 2]; Insert(vN, 0, 9); vN` gives `[9, 1, 2]`
- `Del(v, iPlace)` -> nothing: Takes out the element at a place. `vN = [5, 3, 9]; Del(vN, 1); vN` gives `[3, 9]`
- `Sort(v)` -> a vector: A sorted copy. `Sort([5, 3, 9])` gives `[3, 5, 9]`
- `Sort(v, iColumn)` -> a vector: Rows, sorted by one column. `Sort([["lin", 41], ["ada", 36]], 2)` gives `[["ada", 36], ["lin", 41]]`
- `Find(v, x)` -> an integer: The place of a value, and 0 when the vector does not hold it. `Find(["ada", "lin"], "lin")` gives `2`
- `Find(v, x, iColumn)` -> an integer: The row whose column holds a value. `Find([["ada", 36], ["lin", 41]], 41, 2)` gives `2`
- `Reverse(v)` -> a vector: From its end to its start. `Reverse([1, 2, 3])` gives `[3, 2, 1]`
- `NewList(iRows, iColumns)` -> a vector: Rows of zeros. `NewList(2, 3)` gives `[[0, 0, 0], [0, 0, 0]]`
- `Keys(m)` -> a vector: A map's keys, in the order they came. `Keys(["ada": 36, "lin": 41])` gives `["ada", "lin"]`
- `Values(m)` -> a vector: A map's values, in the same order. `Values(["ada": 36, "lin": 41])` gives `[36, 41]`
- `HasKey(m, xKey)` -> a boolean: Whether a map holds a key. `HasKey(["ada": 36], "eve")` gives `false`
- `Del(m, xKey)` -> nothing: Takes a key out of a map. `mAges = ["ada": 36]; Del(mAges, "ada"); Len(mAges)` gives `0`

A place is read and written as `vNames[2]`. A key is written as `mAges["eve"] = 29` and read as `mAges["eve"] else 0`.

## Built-in functions: questions about a value

- `Type(x)` -> a text: The kind of a value: STRING, NUMBER, DECIMAL, BOOLEAN, LIST or OBJECT. `Type(12.50)` gives `"DECIMAL"`
- `IsEmpty(tText)` -> a boolean: Whether a text is empty. `IsEmpty("")` gives `true`
- `IsNumber(x)` -> a boolean: A number of any kind. `IsNumber(3)` gives `true`
- `IsString(x)` -> a boolean: A text. `IsString("a")` gives `true`
- `IsList(x)` -> a boolean: A vector or a map. `IsList([1])` gives `true`
- `IsObject(x)` -> a boolean: An object or a record. `IsObject(3)` gives `false`

## Built-in functions: files and folders

`Read`, `Write`, `FExists`, `DirExists`, `Dir`, `MakeDir` and `Remove` take a text, or a place that a declaration of [doors](#doors) judged. The others take a text.

- `Read(tPath)` -> a text: The whole of a file. `Write("a.txt", "kept"); Read("a.txt")` gives `"kept"`
- `Write(tPath, tText)` -> nothing: Writes a file, whole. `Write("a.txt", "one"); Write("a.txt", "two"); Read("a.txt")` gives `"two"`
- `FExists(tPath)` -> a boolean: Whether a file stands there. `FExists("absent.txt")` gives `false`
- `DirExists(tPath)` -> a boolean: Whether a folder stands there. `DirExists(".")` gives `true`
- `Dir(tPath)` -> a vector: What a folder holds: each name, with 1 for a folder and 0 for a file. `MakeDir("notes"); Write("notes/a.txt", "x"); Dir("notes")` gives `[["a.txt", 0]]`
- `MakeDir(tPath)` -> nothing: Makes a folder and the folders above it. `MakeDir("a/b"); DirExists("a/b")` gives `true`
- `Rename(tOld, tNew)` -> nothing: Gives a file another name. `Write("a.txt", "x"); Rename("a.txt", "b.txt"); FExists("b.txt")` gives `true`
- `Remove(tPath)` -> nothing: Removes a file. `Write("a.txt", "x"); Remove("a.txt"); FExists("a.txt")` gives `false`
- `CurrentDir()` -> a text: The folder the program works in. `IsEmpty(CurrentDir())` gives `false`
- `ChDir(tPath)` -> nothing: Goes to another folder. `MakeDir("b"); ChDir("b"); Right(CurrentDir(), 1)` gives `"b"`
- `TempName()` -> a text: A name for a new file in the system's temporary folder. `FExists(TempName())` gives `false`

### A file, piece by piece

- `FOpen(tPath, tMode)` -> a handle: Opens a file: `r` to read, `w` to write, `a` to add at the end. `hFile = FOpen("a.txt", "r")`
- `FGets(hFile, iMost)` -> a text: The next line, with its end. `Write("a.txt", "one" + nl + "two"); hFile = FOpen("a.txt", "r"); tLine = FGets(hFile, 100); FClose(hFile); Trim(Str2List(tLine)[1])` gives `"one"`
- `FRead(hFile, iCount)` -> a text: The next bytes. `Write("a.txt", "abcdef"); hFile = FOpen("a.txt", "r"); tPart = FRead(hFile, 3); FClose(hFile); tPart` gives `"abc"`
- `FGetC(hFile)` -> a text: The next byte. `Write("a.txt", "xy"); hFile = FOpen("a.txt", "r"); tOne = FGetC(hFile); FClose(hFile); tOne` gives `"x"`
- `FWrite(hFile, tText)` -> an integer: Writes a text where the file stands. `hFile = FOpen("a.txt", "w"); FWrite(hFile, "abc"); FClose(hFile); Read("a.txt")` gives `"abc"`
- `FSeek(hFile, iOffset, iFrom)` -> an integer: Goes to a place: from the start (0), from here (1) or from the end (2). `Write("a.txt", "abcdef"); hFile = FOpen("a.txt", "r"); FSeek(hFile, 4, 0); tPart = FRead(hFile, 2); FClose(hFile); tPart` gives `"ef"`
- `FTell(hFile)` -> an integer: Where the file stands. `Write("a.txt", "abcdef"); hFile = FOpen("a.txt", "r"); tPart = FRead(hFile, 3); iAt = FTell(hFile); FClose(hFile); iAt` gives `3`
- `Rewind(hFile)` -> nothing: Goes back to the start |
- `FEOF(hFile)` -> a boolean: Whether the file has been read to its end. `while not FEOF(stdin)`
- `FFlush(hFile)` -> an integer: Sends what was written on its way. `FFlush(stdout)`
- `FClose(hFile)` -> an integer: Closes the file. `FClose(hFile)`

`stdin`, `stdout` and `stderr` are open from the start.

## Built-in functions: dates and time

- `Date()` -> a text: Today, as day/month/year. `Len(Date())` gives `10`
- `Time()` -> a text: The hour, as hours:minutes:seconds. `Len(Time())` gives `8`
- `AddDays(tDate, iDays)` -> a text: A date, some days later. `AddDays("28/02/2028", 2)` gives `"01/03/2028"`
- `DiffDays(tDate, tDate)` -> an integer: The days between two dates. `DiffDays("31/12/2026", "01/01/2026")` gives `364`
- `Clock()` -> an integer: The time this program has run, in the clock's own unit. `Clock() >= 0` gives `true`
- `ClocksPerSecond()` -> an integer: How many of that unit make a second. `ClocksPerSecond() > 0` gives `true`
- `SysSleep(iMilliseconds)` -> nothing: Waits. `SysSleep(200)`

## Built-in functions: the system and the program

- `SysArgv` -> a vector: The program's arguments: haro, the file, then what was typed after it. `Len(SysArgv)` gives `2`
- `Shutdown(iCode)` -> nothing: Ends the program with a code, which a script or a pipeline reads. `Shutdown(1)`
- `SysGet(tName)` -> a text: A variable of the environment, and the empty text when it has none. `SysSet("HARO_DEMO", "yes"); SysGet("HARO_DEMO")` gives `"yes"`
- `SysSet(tName, tValue)` -> nothing: Sets a variable for this program and the ones it starts |
- `SysUnset(tName)` -> nothing: Takes a variable out. `SysSet("HARO_DEMO", "yes"); SysUnset("HARO_DEMO"); IsEmpty(SysGet("HARO_DEMO"))` gives `true`
- `System(x)` -> an integer: Runs a command written at the call, or a judged invocation, with its output shown. `System("git status")`
- `SystemCmd(x)` -> a text: The same, and answers what the command printed. `SystemCmd("git status")`
- `IsWindows()` -> a boolean: Whether the program runs on Windows. `IsWindows() or IsLinux() or IsMacOSX()` gives `true`
- `IsLinux()` -> a boolean: Whether it runs on Linux. `IsLinux()`
- `IsMacOSX()` -> a boolean: Whether it runs on macOS. `IsMacOSX()`
- `Raise(tWords)` -> nothing: Raises an error with these words. `try; Raise("no such client"); catch e; print e.Message(); end` gives `no such client`
- `Eval(tProgram)` -> a value: Runs a text as Haro, by the rules of a `.haro` file. `Eval("iThree = 1 + 2"); print iThree` gives `3`
- `LoadLib(tLibrary)` -> a handle: Opens a library of native functions, such as a module of Softanza's engine. `LoadLib("stz_stats")`

### The program, seen by itself

- `ClassName(o)` -> a text: The name of an object's class, in lowercase. `class Account; tOwner = "ada"; end; print ClassName(new Account)` gives `account`
- `ParentClassName(o)` -> a text: The name of its parent. `class Account; tOwner = ""; end; class Savings from Account; end; print ParentClassName(new Savings)` gives `account`
- `Attributes(o)` -> a vector: The names of an object's attributes. `class Account; tOwner = "ada"; end; print Attributes(new Account)` gives `towner`
- `Methods(o)` -> a vector: The names of its methods. `class Account; tOwner = ""; def Close; end; end; print Methods(new Account)` gives `close`
- `GetAttribute(o, tName)` -> a value: An attribute, by its name in a text. `class Account; tOwner = "ada"; end; print GetAttribute(new Account, "tOwner")` gives `ada`
- `SetAttribute(o, tName, x)` -> nothing: Gives an attribute a value, by its name in a text. `class Account; tOwner = ""; end; oOne = new Account; SetAttribute(oOne, "tOwner", "lin"); print oOne.tOwner` gives `lin`
- `IsFunction(tName)` -> a boolean: Whether the program has a function of that name. `print IsFunction("absent")` gives `false`
- `Functions()` -> a vector: The names of the program's functions. `print Functions(); func Tax; return 1; end` gives `tax`
- `Classes()` -> a vector: The names of its classes. `print Classes(); class Account; tOwner = ""; end` gives `account`

## Built-in functions: a web page of the program

A program may serve a page and wait for what its visitor sends. In a browser the page is shown in the page that holds Haro.

- `WebServe(iPort)` -> an integer: Opens the program's page at a port of this machine; in a browser, in the page that holds Haro. `WebServe(8080)`
- `WebWait(tPage)` -> a vector: Shows a page, waits for its form, and answers it as rows of a name and a value. The vector is empty when the visitor has left. `vForm = WebWait(tPage)`
- `WebBye(tPage)` -> nothing: Shows a last page and closes. `WebBye("<h1>Goodbye</h1>")`

The [workbench](https://mayouni.github.io/haro/workbench.html) holds two applications written this way.

## A language of your own

A declaration is a `.haro` file whose first word is `DEFINE`. A program loads it with `load "refunds.haro"`, and Haro makes the court of that language. [Declare a language](https://mayouni.github.io/haro/languages.html) walks through one.

- `refunds.Judge(tText)` answers a sentence, held by an `s` name, or raises the refusal that the declaration wrote.
- `refunds'DEFINE REFUND small AS (APPROVER manager) RATIONALE "under 100"'` is a sentence written in the program. It is judged when the program is compiled.
- Each part is written `DEFINE KIND name AS ( SEAT value, SEAT value ) RATIONALE "why"`. The reason is part of every declaration.

These are the kinds of part, with their seats as Haro's own court reads them.

- `DEFINE LANGUAGE`: Names the language, its version, the extension of its files and the file of its cases. Needs: VERSION (a text), GRAMMAR (a text), COURT (a text), EXTENSION (a text). May have: NEEDS ([word, word])
- `DEFINE MENU`: The words allowed in one place, and the refusal of any other word. Needs: WORDS ([word, word]). May have: CITES ([rule:name]), CODE (a text), MESSAGE (a text)
- `DEFINE RANGE`: A number between two bounds. Needs: MIN (a number), MAX (a number). May have: CITES ([rule:name]), CODE (a text), MESSAGE (a text)
- `DEFINE FORMAT`: A text of a known shape: `absolute_path`, `domain`, `cidr`, `duration`, `ipv4`, `mac`, `hex`. Needs: SHAPE (a word). May have: CITES ([rule:name]), CODE (a text), FOLD (a word), MESSAGE (a text)
- `DEFINE UNION`: A value of one of several types. Needs: OF ([type, type]). May have: CITES ([rule:name]), CODE (a text), MESSAGE (a text)
- `DEFINE FORM`: A group of seats that several sentences share. Needs: SEATS ([seat: type]). May have: none
- `DEFINE DECLARATION`: One kind of sentence: its verb, and its seats with their types. A `?` after a type makes the seat optional. Needs: VERB (a text), SEATS ([seat: type]). May have: CODES ([word: "text"]), INCLUDES ([word, word]), MESSAGES ([word: "text"]), NAMES (a word), OPENS (a word), SEVERITIES ([word: word])
- `DEFINE REFUSAL`: The words of a refusal the court gives by itself, such as a verb the language does not have. Needs: MESSAGE (a text). May have: CITES ([rule:name]), CODE (a text), CODES ([word: "text"]), NAMED ([word: "text"]), SEVERITIES ([word: word])
- `DEFINE CONSTRAINT`: A rule across the seats of a sentence: when this holds, that must hold. Needs: ON (a word), WHEN (a text), MESSAGE (a text). May have: CITES ([rule:name]), CODE (a text), EXCEPT ([word, word]), SEVERITY (a word), THEN (a text)
- `DEFINE PATTERN`: A rule that is matched over a part of a sentence, and may keep what it matched. Needs: OVER (a path of names), MATCH (a pattern), MESSAGE (a text). May have: CITES ([rule:name]), CODE (a text), SETS ([point: value]), SEVERITY (a word)
- `DEFINE WORLD`: What a whole text of the language holds: which declaration comes first, which comes once, what is published. Needs: none. May have: ENTRY ([word, word]), FIRST (a word), ONE ([word, word]), PUBLISH ([word: word])
- `DEFINE REFINE`: The points of the language that a refinement may change, and the trust each one asks for. Needs: POINTS ([point: value]). May have: FLOOR ([point: value])
- `DEFINE EXPRESSION`: The formulas of the language: its operators and what they may read. Needs: OPERATORS ([word, word]), OPERANDS ([word, word]). May have: ABSENT (a word), AGGREGATES ([word, word]), CONTEXTS ([place: words]), DIVISION (a word), EQUALITY (a word), VARIABLES ([word, word])
- `DEFINE SENTENCE`: A seat that holds a whole text of another language, judged by that language's own court. Needs: OF (a text). May have: MESSAGE (a text), REFUSED (a text)
- `DEFINE VIEW`: A name for one declaration found from another. Needs: ONE (a text). May have: NAMED (a text), ON (a word), WHERE (a text)
- `DEFINE WALK`: How a record goes through the steps of a flow, and what is computed on its way. Needs: OF (a word), STEPS (a word), THROUGH (a word), ORDER (a word). May have: COMPUTE (a word), FAIL (a word), FORMULA (a word), GUARDS ([path, path])
- `DEFINE ASK`: The questions that may be asked of the records. Needs: FROM ([word, word]). May have: CLAUSES ([word, word]), FIELDS (a path of names), WHERE (a word)
- `DEFINE RUN`: An algorithm of the language that Haro makes runnable. Needs: OF ([word, word]). May have: BRANCH ([word, word]), COLLECT ([word, word]), COMPUTE ([word, word]), GROUP ([word, word]), ITERATE ([word, word])
- `DEFINE SYMBOL`: A name that stands for something declared elsewhere, which the world says exists. Needs: KIND (a text). May have: CITES ([rule:name]), CODE (a text), MESSAGE (a text), REF (a text)
- `DEFINE FORMS`: How the names of a family are built from a base and its parameters. Needs: PARAMS ([word: "text"]). May have: FAMILY ([word, word]), FLUENT (a text), PASSIVE (a text), STATEMENT (a text)
- `DEFINE NARRATE`: How a declared world is told back in plain words. Needs: none. May have: ENDS (a text), OPENS (a text), REFUSES (a text), SAYS ([word: "text"]), TELLS ([word: "text"])
- `DEFINE UNDERSTAND`: Which declarations play the parts of a human language over that world. Needs: TONGUE ([word, word]), MEANING ([word, word]), ALIAS ([word, word]), SURFACE ([word, word]), STEP ([word, word]), FRAME ([word, word]), EXAMPLE ([word, word]), COUNTEREXAMPLE ([word, word]). May have: none
- `DEFINE CONSTITUTION`: The articles, the safeguards and the zone the language stands under. Needs: ARTICLES ([word, word]). May have: MOVEMENT (a word), PERSONAL ([path, path]), REGIME (a word), SAFEGUARDS ([word: word]), SOVEREIGN (a word), WEAVES ([word: word]), ZONE (a word)

## The doors of a program

The language `doors` comes with Haro, in the file `doors.haro`. In a web page a program loads it by that name; on a desk, by its path in a copy of the repository, `load "haro/spike/doors.haro"`. A program declares in it the folders, the network peers and the commands it uses. A text that arrives from outside is judged against that sentence, and becomes a place, an endpoint or an invocation.

| Written | Answers | What it does \| |
|---|---|---|
| `DEFINE ROOT letters AS (AT "letters", ALLOWS [read, list]) RATIONALE "..."` | \| A folder, and what may be done beneath it: `read`, `write`, `list`, `remove` \| |
| `DEFINE PEER github AS (HOST "api.github.com", SCHEMES [https]) RATIONALE "..."` | \| A host and how it is reached, or a network with `NET "10.9.0.0/16"` \| |
| `DEFINE COMMAND check AS (RUNS "haro", TAKES [word, place]) RATIONALE "..."` | \| A program, and the shape of each argument: `word`, `option`, `number`, `place`, `text`, `words` \| |
| `sDoors.Place("letters", tGiven)` | a place, `h` | Judges a path. `Read`, `Write`, `Dir`, `FExists`, `DirExists`, `Remove` and `MakeDir` take it \| |
| `sDoors.Endpoint("github", tGiven)` | an endpoint, `h` | Judges an address. It answers `Url()`, `Host()` and `Port()` \| |
| `sDoors.Invocation("check", vArguments)` | an invocation, `h` | Judges a list of arguments. `System` and `SystemCmd` take it \| |
| `hCall.Run()` | a record | Starts the program with no shell in between, and answers `iCode`, `tOutput` and `tErrors` \| |
| `hCall.RunReading(hPlace)` | a record | The same, with a file as the program's standard input \| |

## A refinement

A refinement is one proposed change to a declared text, written as a sentence. The court of the text's language judges it in five stages before it lands. [Refinement in Haro](https://mayouni.github.io/haro/refinement.html) shows one refused and one accepted.

| Seat | What it says \| |
|---|---|
| `TARGET` | the declared point that changes \| |
| `FROM` | the value the proposal expects to find \| |
| `TO` | the value it asks for \| |
| `BY` | the author of the proposal \| |
| `POSTURE` | the author's trust: `llm`, `sandboxed`, `external` or `trusted` \| |
| `RATIONALE` | why \| |

## The refusals

A refusal has a code in capitals, or a letter and a number for an error the machine finds. `eRefusal.Code()` answers it. `haro check` names the ones a file shows, before the program runs.

### Types and names

- `NO_COERCION`: Two types meet in one operation. For example `print "count: " + 3`. Write: Ask for the change: `"count: " + String(3)`
- `NUMBER_MIX`: A float meets another kind of number. For example `print 0.5f + 1`. Write: Convert one: `0.5f + Float(1)`
- `TYPE_LETTER`: A name is given a value of another type. For example `func Half(piCount); return piCount / 2; end; print Half("3")`. Write: Give the type the letter says, or change the letter
- `TYPE_MISMATCH`: Two values of different types are compared. For example `print 1 = "1"`. Write: Compare values of one type
- `BOOLEAN_EXPECTED`: A condition is not a boolean. For example `iCount = 3; if iCount; print "some"; end`. Write: Say what is meant: `if iCount != 0`
- `FLOAT_EQUALITY`: Two floats are compared with `=`. For example `print 0.1f + 0.2f = 0.3f`. Write: `Near(fOne, fOther, 0.0001f)`
- `NO_FIELD`: A record has no such field. For example `record Order; tClient; end; rOrder = Order("ada"); rOrder.tClint = "lin"`. Write: The field's own name; the refusal proposes the nearest
- `CHOICE_OF_ANOTHER`: Values of two choices are compared. For example `choice State; Paid; end; choice Door; Open; end; print State.Paid = Door.Open`. Write: Compare values of one choice
- `CHOICE_EXPECTED`: A parameter of a choice is given something else. For example `choice State; Paid; end; func Say(pkState of State); end; Say("Paid")`. Write: `State.Paid`, or `State.Named(tText) else State.Paid`

### Numbers

- `INTEGER_OVERFLOW`: An integer passes 64 bits. For example `print 9000000000000000000 + 9000000000000000000`. Write: A decimal or a float, or Softanza's long numbers
- `DECIMAL_INEXACT`: A quotient has no exact decimal. For example `print 10 / 3`. Write: `Divide(10, 3, 2)`, with the places you want
- `NOT_WHOLE`: `Integer` is given a number with a fraction. For example `print Integer(3.5)`. Write: `Floor`, `Ceil` or `Round` first
- `INDEX_NOT_INTEGER`: A place in a vector is a decimal. For example `vNames = ["ada", "lin"]; dPlace = 1.5; print vNames[dPlace]`. Write: `vNames[Floor(dPlace)]`
- `INTEGER_EXPECTED`: A count or a place is given a decimal or a float. For example `print Left("Haro", 2.5)`. Write: An integer: `Left("Haro", Floor(2.5))`
- `R1`: A division by zero. For example `iPeople = 0; print 10 / iPeople`. Write: Test the divisor first
- `R41`: A text holds no number. For example `print Integer("three")`. Write: Test the text, or catch the refusal

### Vectors and maps

- `R2`: A place outside the vector. For example `vNames = ["ada"]; print vNames[2]`. Write: Read from 1 to `Len(vNames)`
- `DUPLICATE_KEY`: A map is written with a key twice. For example `mAges = ["ada": 36, "ada": 37]`. Write: Write each key once
- `KEY_TYPE`: A key is neither a text nor an integer. For example `mAges = [1.5: "x"]`. Write: `String(dKey)`
- `TEXT_IN_PLACE`: A text is written into. For example `tName = "ada"; tName[1] = "A"`. Write: Build a new one: `"A" + SubStr(tName, 2)`

### Calls

- `UNKNOWN_NAMED_ARGUMENT`: A named argument the function does not have. For example `func Say(ptWho); end; Say(Whom: "ada")`. Write: The parameter's name without `p` and its letter
- `ARGUMENT_TWICE`: An argument is given twice. For example `func Say(ptWho, piDays); end; Say("ada", Who: "lin")`. Write: Give it once
- `POSITIONAL_AFTER_NAMED`: An argument by its place follows a named one. For example `func Say(ptWho, piDays); end; Say(Who: "ada", 3)`. Write: Place first, names after
- `R19`: Fewer arguments than the function takes. For example `func Say(ptWho); end; Say()`. Write: Give each one, or give the parameter a default
- `R20`: More arguments than the function takes. For example `func Say(ptWho); end; Say("ada", "lin")`. Write: Give what the header names
- `R3`: A function the program does not have. For example `Tell("ada")`. Write: Define it, load its file, or correct its name
- `R12`: A class has no such attribute. For example `class Account; tOwner = ""; end; oOne = new Account; oOne.tOwnr = "ada"`. Write: The attribute's own name
- `R24`: A name that holds nothing yet. For example `print tNobody`. Write: Give it a value first

### Doors

- `PLACE_ESCAPES`: A path leaves its folder. For example `sDoors.Place("letters", "../payroll.txt")`. Write: A path beneath the root
- `PLACE_NOT_ALLOWED`: The root does not allow this. For example `Write(hLetter, "changed")`. Write: Add `write` to `ALLOWS`, if the program needs it
- `ROOT_UNKNOWN`: The declaration has no such root. For example `sDoors.Place("payroll", "a.txt")`. Write: A root the declaration names
- `ENDPOINT_HOST`: An address leads to another host. For example `sDoors.Endpoint("github", "https://example.com/")`. Write: An address of the declared peer
- `INVOCATION_SHAPE`: An argument is not of its declared shape. For example `sDoors.Invocation("check", ["; rm"])`. Write: An argument of the shape `TAKES` names
- `COMMAND_LINE_BUILT`: A command line was joined from pieces. For example `System(tLine)`. Write: Declare a `COMMAND` and pass the arguments as a vector
- `FOLDER_NOT_MADE`: A folder could not be made. For example `MakeDir("a.txt/b")`. Write: A path whose folders can stand

### Sentences

- `SENTENCE_EXPECTED`: A sentence is wanted and a text is given. For example `Show("DEFINE REFUND ...")`. Write: `refunds.Judge(tText)`
- `SENTENCE_OF_ANOTHER`: A sentence of another language. For example `Show(sOfPayments)`. Write: A sentence of the language the header names

A court gives the codes its declaration wrote, such as `UNKNOWN_APPROVER`, with the words the declaration chose.

## What haro check names

`haro check` names what the run would refuse as an error, and what is worth a second look as a warning. Each finding carries the name of its rule.

| Rule | It names \| |
|---|---|
| `haro/refused-form` | a statement that Haro refuses to compile, in the run's own words: a misspelled name, `==`, a block with no `end` \| |
| `haro/no-coercion` | a text joined to a number or to a boolean \| |
| `haro/number-mix` | a float beside another kind of number \| |
| `haro/type-letter` | a quotient given to a name lettered `i` \| |
| `haro/decimal-inexact` | a quotient of two integers that has no exact decimal \| |
| `haro/integer-expected` | a decimal or a float where a count or a place is wanted \| |
| `haro/index-not-integer` | a place in a vector that is no integer \| |
| `haro/bare-name` | a name alone on its line: a word such as `let`, or a function without its parentheses \| |
| `haro/undefined-function` | a call of a function that no file of the program defines \| |
| `haro/unknown-class` | a class that no file of the program defines \| |
| `haro/uninitialized-variable` | a name that is read in a function and holds nothing there \| |
| `haro/exit-outside-loop` | an `exit` with no loop to leave \| |
| `haro/builtin-replaced` | a function of the program that takes the name of a built-in, for every file of the program \| |
| `haro/empty-catch` | a `catch` that names no error and does nothing \| |
| `haro/old-range` | a range written `1:4`, where the form is `1 to 4` \| |

# Haro in a terminal

One program runs yours, checks it before it runs, sets its layout, and describes it as data for your tools and your AI assistant.

## One program, a few words

Haro is one program, `haro`. You give it a file, or a command and a file. This page shows each command at work: every session below was run by this site's build.

| Command | What it does \| |
|---|---|
| `haro prog.haro` | runs a program \| |
| `haro check prog.haro` | reads a program without running it, and names what the run would refuse \| |
| `haro check prog.haro --facts` | gives a record of each function, as JSON \| |
| `haro check --hook` | the check after each edit of an AI assistant \| |
| `haro fmt prog.haro` | sets the indentation of each line by its place in the program \| |
| `haro graph prog.haro` | lists the functions, the classes and who calls whom \| |
| `haro call prog.haro Name 21` | runs one function, with integers as its arguments \| |
| `haro prefix library.haro` | compiles a library once and keeps it, for the programs that load it first \| |
| `haro dis prog.haro` | prints the instructions the compiler wrote \| |
| `haro version` | says which Haro this is, and the commit it was built from \| |

## Run a program

`greet.haro`:

```haro
if Len(SysArgv) < 3
    print "give me a name"
    Shutdown(2)
end
print "Hello, " + SysArgv[3]
```

What you type after the file reaches the program in `SysArgv`, after `haro` and the file. A program ends with the code it gives to `Shutdown`, and with 0 when it reaches its end.

```text
$ haro greet.haro Ada
Hello, Ada
$ haro greet.haro
give me a name
$ echo $?
2
```

A refusal that nothing catches stops the program at its line, and the program ends with 1.

`share.haro`:

```haro
print "sharing"
iPeople = 0
print 100 / iPeople
print "shared"
```

```text
$ haro share.haro
sharing

Line 3 Error (R1) : Can't divide by zero
in file share.haro
$ echo $?
1
```

### A program in a pipeline

A program reads its standard input as a file that is open from the start, `stdin`. It takes its place between other tools.

`longest.haro`:

```haro
tLongest = ""
for tName in Str2List(FRead(stdin, 100000))
    if Len(tName) > Len(tLongest)
        tLongest = tName
    end
end
print tLongest
```

`names.txt`:

```haro
ada
lovelace
lin
```

```text
$ haro longest.haro < names.txt
lovelace
```

## Check before you run

`haro check` reads the file you name, the files it loads, and says what the run would refuse. Each finding gives its line and column, the name of its rule and what to write.

`total.haro`:

```haro
vPrices = [12.50, 7.25]
print "total: " + String(Total(vPrices))

func Total(pvPrices)
    dSum = 0.00
    for dPrice in pvPrices
        dSum += dprice
    end
    return dSum
end
```

```text
$ haro check total.haro
total.haro
  7:17  error  haro/refused-form
          one spelling per name -- declared `dPrice` at line 6; written `dprice`
          The compiler refuses this form and does not compile the statement: a run
          stops at this line, or raises when the function that holds it is called.
          The run gives the same line and the same words.

  1 error, 0 warn, 0 perf, 0 note   in 1 file(s)
  1 place(s) where a measured idiom is faster -- add --advise to see them
$ echo $?
1
```

- **It ends with 1 when it counts an error**, and with 0 when it counts none. A warning leaves the 0. So a script, a pipeline or an assistant reads the verdict without reading the words.
- **It reports the files of the folder** of the file you name. Add `--all` after the file for every file the program loads.
- **`--advise`** after the file adds places where another form is faster.

### The facts, as JSON

`--facts` prints one record of each function: its lines, the functions it calls, its first effect outside the program, and what the check found in it. A tool or an assistant reads it in place of a long source.

```text
$ haro check total.haro --facts
{
"format": "haro-check-facts/1",
"checker": {"name": "haro", "commit": "..."},
"files": [
  {"path": "total.haro", "sha256": "36690fd4da9088c9e35c12884dcb3b4a3b3d4647769b07ea5b7b552c567845de", "surface": "haro", "top_findings": []}
],
"not_checked": [
  {"rules": ["haro/listener-binds-all"], "why": "no listening native named (--listeners=), so no call was looked at"}
],
"impurity": "direct only: a function that writes a $global, prints with see, or calls random, clock, date, time, epochtime, read, write, fopen, fwrite, fread, remove, system, eval, loadlib, loadlibfile or input, in its own lines; calls are not followed",
"functions": [
  {"file": 0, "name": "Total", "class": null, "line": 4, "end_line": 10, "findings": [{"rule": "haro/advise-forin", "severity": "adv", "line": 6, "col": 5, "message": "for-in loop — an indexed for is ~2x faster"}, {"rule": "haro/refused-form", "severity": "error", "line": 7, "col": 17, "message": "one spelling per name -- declared `dPrice` at line 6; written `dprice`"}], "calls_static": [], "calls_dynamic": [], "calls_late": [], "compiled": false, "refused": {"why": "one spelling per name -- declared `dPrice` at line 6; written", "line": 7}, "reaches_uncompiled": false}
]
}
```

### After each edit of an assistant

`haro check --hook` is the form an AI assistant's hook runs. It reads the hook's input from the standard input, checks the `.haro` file that was edited, and answers only when the file holds an error, in the JSON the assistant gives to its model. [With your AI assistant](https://mayouni.github.io/haro/agents.html#adopt) shows where to write it.

## One layout

`haro fmt` prints the program with one tab for each block a line stands in. It changes nothing else, so two programmers and an assistant write the same file. `--write` puts the result in the file, and `--check` ends with 1 when the file is laid out otherwise.

`loose.haro`:

```haro
if true
print "in"
  end
```

```text
$ haro fmt --check loose.haro
haro fmt: loose.haro is not canonical
$ haro fmt --write loose.haro
$ haro fmt --check loose.haro
$ echo $?
0
```

## Read a program as data

`haro graph` prints one line for each function, class and call, with fields parted by `|`. A diagram, a review tool or an assistant reads it as it stands.

`tax.haro`:

```haro
func Tax(pdSum)
    return Round(pdSum * 0.18, 2)
end

func Keep(pdSum)
    Write("tax.txt", String(Tax(pdSum)))
end
```

```text
$ haro graph tax.haro
FILE|tax.haro
FUNC|Tax|1
FUNC|Keep|5
CALL|Keep|Tax|static
graph: 1 file(s), 0 class(es), 0 method(s), 2 function(s); 1 static and 0 dynamic call edge(s); 0 function(s) the compiler could not finish
```

`haro call` runs one function alone, with integers as its arguments: a quick question to a program.

`twice.haro`:

```haro
func Twice(piNumber)
    return piNumber * 2
end
```

```text
$ haro call twice.haro Twice 21
CHECK Twice 42
```

## Keep what is compiled

Haro keeps the compiled form of a program, so its second run starts at once. For a large library, `haro prefix` compiles it once and keeps it, and each program whose first statement loads it is compiled on top. With `HARO_PATH=1` a run says which way it took.

`bill.haro`:

```haro
load "tax.haro"
print Tax(250.00)
```

```text
$ haro prefix tax.haro
prefix: 1 file(s), 2 function(s), 0 class(es), 0.0 MB
   ...\cache\lib5c5f26c241a21643.harop
$ HARO_PATH=1 haro bill.haro
path: kept library
45.00
$ HARO_PATH=1 haro bill.haro
path: kept image
45.00
```

A kept form is used while its files are the same, byte for byte, and is made again when one changes.

## In a pipeline of checks

A project's own checks run Haro as they run any tool. This step of GitHub Actions downloads Haro, checks the program and runs its tests.

```text
- name: Check and test with Haro
  run: |
    F=haro-v0.103-47d896e-linux-x86_64.tar.gz
    U={{repo}}/releases/download
    curl -LO $U/v0.103-47d896e/$F
    tar xzf $F
    export PATH="$PWD/haro-v0.103-47d896e-linux-x86_64:$PATH"
    haro check main.haro
    haro tests.haro
```

| Ending | It says \| |
|---|---|
| `0` | the program reached its end, or the check counted no error \| |
| `1` | a refusal stopped the program, or the check counted an error \| |
| the code of `Shutdown` | what the program itself decided \| |

## The variables haro reads

| Variable | What it does \| |
|---|---|
| `HARO_HOME` | the folder of Haro's forge, for a program that loads a declaration \| |
| `HARO_CACHE` | the folder where compiled programs are kept \| |
| `HARO_NOIMAGE` | set to `1`, no compiled program is kept or used \| |
| `HARO_PATH` | set to `1`, a run says whether it used a kept program, a kept library, or compiled the whole \| |
