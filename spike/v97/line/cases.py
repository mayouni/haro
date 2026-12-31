"""The programs that ask which line a refused statement is given (HF-229).

A statement is written between << and >>, which are taken out before the program is run: a refusal names a line from the statement's first
to its last. Two statements marked are the two lines a report holds, the refusal's and then the call's. The programs are made by crossing
what can fail at a statement's end with what can stand after it, and a few are written whole.
"""

# what a refused statement ends with: each is refused after its last part is read
ENDS = {
    "call": 'print "n: " + Len(vA)',
    "name": 'print "n: " + iN',
    "number": 'print "n: " + 5',
    "index": 'print "n: " + vA[1]',
    "brackets": 'print "n: " + (iN)',
    "field": 'print "n: " + oB.iSize',
    "method": 'print "n: " + oB.Size()',
    "nested": 'print "n: " + Len(Left("abc", Len(vA)))',
    "assign": 'tX = "n: " + Len(vA)',
    "write": 'vA[1] = "n: " + Len(vA)',
    "math": "iX = 5 - Upper(tN)",
    "compare": "bX = 5 < Upper(tN)",
    "logic": "bX = true and Len(vA)",
    "undefined": "iX = 1 + NoSuch(vA)",
    "alone": "NoSuch(vA)",
    "bounds": "iX = 1 + vA[9]",
    "raise": 'Raise("n: " + tN)',
    "two lines": 'print "n: " +\n  Len(vA)',
    "arguments": 'print "n: " + Len(\n  vA\n)',
}

# what stands after it: (text, whether a line's end follows the statement)
AFTER = {
    "statement": "\nprint 1\n",
    "far": "\n\n\n# a remark\n\nprint 1\n",
    "remark beside": "  # a remark\nprint 1\n",
    "line end": "\n",
    "nothing": "",
    "function": "\n\nfunc Other\n  return 1\nend\n",
}

HEAD = '''vA = [1, 2, 3]
iN = 5
tN = "abc"
oB = new Box
class Box
  iSize = 3
  def Size
    return iSize
  end
end
'''

# the statement inside a block: each names where it stands
INSIDE = {
    "if": "if iN = 5\n  <<%s>>\nend\nprint 2\n",
    "if, else": "if iN = 5\n  <<%s>>\nelse\n  print 3\nend\nprint 2\n",
    "else": "if iN = 6\n  print 3\nelse\n  <<%s>>\nend\nprint 2\n",
    "for": "for i = 1 to 2\n  <<%s>>\nend\nprint 2\n",
    "while": "while true\n  <<%s>>\nend\nprint 2\n",
    "case": "switch iN\ncase 5\n  <<%s>>\ncase 6\n  print 3\nelse\n  print 4\nend\nprint 2\n",
    "finally": "try\n  print 0\nfinally\n  <<%s>>\nend\nprint 2\n",
    "after if": "if iN = 5\n  print 3\nend\n<<%s>>\nprint 2\n",
    "after else": "if iN = 5\n  print 3\nelse\n  print 4\nend\n<<%s>>\nprint 2\n",
    "after else taken": "if iN = 6\n  print 3\nelse\n  print 4\nend\n<<%s>>\nprint 2\n",
    "after elseif": "if iN = 6\n  print 3\nelseif iN = 5\n  print 5\nelse\n  print 4\nend\n\n<<%s>>\nprint 2\n",
    "after two ifs": "if iN = 5\n  if iN = 5\n    print 3\n  else\n    print 4\n  end\nelse\n  print 5\nend\n<<%s>>\nprint 2\n",
    "after a last if": "if iN = 6\n  print 5\nelse\n  if iN = 5\n    print 3\n  else\n    print 4\n  end\nend\n<<%s>>\nprint 2\n",
    "after else, in a loop": "for i = 1 to 2\n  if i = 5\n    print 3\n  else\n    print 4\n  end\n  <<%s>>\nend\nprint 2\n",
    "after for": "for i = 1 to 2\n  print i\nend\n<<%s>>\nprint 2\n",
    "after switch": "switch iN\ncase 5\n  print 3\nelse\n  print 4\nend\n<<%s>>\nprint 2\n",
    "through finally": "try\n  <<%s>>\nfinally\n  print 0\n\n  print 1\nend\nprint 2\n",
    "through a catch's finally": "try\n  Raise(\"first\")\ncatch e\n  <<%s>>\nfinally\n  print 0\n\n  print 1\nend\nprint 2\n",
    "after try": "try\n  print 0\ncatch e\n  print 1\nend\n<<%s>>\nprint 2\n",
}

# the statement in a function or a method; a report then holds the call's line too, which is a second statement marked
FUNCS = {
    "function": "<<Go(vA, iN, tN, oB)>>\nprint 9\n\nfunc Go(pvA, piN, ptN, poB)\n  vA = pvA\n  iN = piN\n  tN = ptN\n  oB = poB\n  <<%s>>\n  print 2\nend\n",
    "function's last": "<<Go(vA, iN, tN, oB)>>\nprint 9\n\nfunc Go(pvA, piN, ptN, poB)\n  vA = pvA\n  iN = piN\n  tN = ptN\n  oB = poB\n  <<%s>>\nend\n",
    "function, call in a sum": "<<print 1 + Go(vA, iN, tN, oB)>>\nprint 9\n\nfunc Go(pvA, piN, ptN, poB)\n  vA = pvA\n  iN = piN\n  tN = ptN\n  oB = poB\n"
                               "  <<%s>>\n  return 2\nend\n",
}

# written whole
WHOLE = {
    "the site's program": 'vGuests = ["Ada", "Alan"]\n<<print "Guests: " + Len(vGuests)>>\n\nprint "done"\n',
    "return": 'print F([1])\n\nfunc F(pvA)\n  <<return "n: " + Len(pvA)>>\nend\n',
    "return, then a statement": 'print F([1])\n\nfunc F(pvA)\n  if Len(pvA) = 1\n    <<return "n: " + Len(pvA)>>\n  end\n  return 1\nend\n',
    "a condition": 'vA = [1]\n<<if "n: " + Len(vA) = "a">>\n  print 1\nend\nprint 2\n',
    "a condition, no boolean": "vA = [1]\n<<if Len(vA)>>\n  print 1\nend\nprint 2\n",
    "elseif": 'vA = [1]\nif Len(vA) = 2\n  print 1\n<<elseif Len(vA)>>\n  print 3\nend\nprint 2\n',
    "a while's condition": "vA = [1]\n<<while Len(vA)>>\n  print 1\nend\nprint 2\n",
    "a loop's end": 'tA = "a"\n<<for i = 1 to Upper(tA)>>\n  print 1\nend\nprint 2\n',
    "a switch's subject": "vA = [1]\n<<switch 1 + NoSuch(vA)>>\ncase 1\n  print 1\nend\nprint 2\n",
    "an attribute": 'vA = [1]\noB = new Box\n<<oB.tName = "n: " + Len(vA)>>\nprint 2\nclass Box\n  tName = ""\nend\n',
    "a letter": "vA = [1]\n<<tX = Len(vA)>>\nprint 2\n",
    "a letter, given": 'vA = [1]\n<<F(Len(vA))>>\nprint 2\n<<func F(ptA)>>\n  print ptA\nend\n',
    "a call over lines": 'vA = [1]\n<<print "n: " +\n  F(1,\n    2)>>\n\nprint 2\nfunc F(piA, piB)\n  return piA + piB\nend\n',
    "a chain over lines": 'oB = new Box\n<<print "n: " + oB\n  .Me()\n  .Size()>>\nprint 2\nclass Box\n  def Me\n    return this\n  end\n'
                          '  def Size\n    return 3\n  end\nend\n',
    "two on a line": 'vA = [1]\niN = 1 <<print "n: " + Len(vA)>>\nprint 2\n',
    "two on a line, the first": 'vA = [1]\n<<print "n: " + Len(vA)>> iN = 1\nprint 2\n',
    "a catch says its line": 'vA = [1]\ntry\n  <<print "n: " + Len(vA)>>\ncatch e\n  print "Line " + String(e.Span()["line"])\nend\nprint 2\n',
    "a catch, after an else": 'iN = 5\ntry\n  if iN = 5\n    print 3\n  else\n    print 4\n  end\n  <<print "n: " + iN>>\ncatch e\n'
                              '  print "Line " + String(e.Span()["line"])\nend\nprint 2\n',
    "a function given": 'xAsk = func(piN) {\n  <<return "n: " + Len([piN])>>\n}\n<<print call xAsk(1)>>\nprint 2\n',
    "a call after an else": 'iN = 5\nif iN = 5\n  print 3\nelse\n  print 4\nend\n<<F()>>\nprint 2\nfunc F\n  <<Raise("no")>>\n  print 1\nend\n',
    "in a using": 'vA = [1]\nusing oB = new Box\n  <<print "n: " + Len(vA)>>\nend\nprint 2\nclass Box\n  def Close\n    print "closed"\n  end\nend\n',
    "in a within": 'vA = [1]\n$iG = 1\nwithin $iG = 2\n  <<print "n: " + Len(vA)>>\nend\nprint 2\n',
    "an else for a maybe": 'print 1\n<<iX = F(1) else 1 + NoSuch(2)>>\nprint 2\nfunc F(piA) maybe\n  return none\nend\n',
}

# an error that a `finally` lets go on: the program is run as it is written, and with the lines that begin by ~ left empty, so without its
# `try ... finally`. Both reports must be the same bytes: where the error was raised, and every call that was open.
THROUGH = {
    "one": """~try
  print "n: " + 5
~finally
~  print 0
~end
print 2
""",
    "calls under it": """~try
  Go(3)
~finally
~  print Deep(4)
~end
print 2
func Go(piN)
  if piN = 0
    print "n: " + piN
  end
  Go(piN - 1)
  return 1
end
func Deep(piN)
  if piN = 0
    return 9
  end
  return Deep(piN - 1) + 1
end
""",
    "one in each call": """Go(3)
print 2
func Go(piN)
~  try
    if piN = 0
      print "n: " + piN
    end
    Go(piN - 1)
~  finally
~    print Deep(2 + piN)
~  end
  return 1
end
func Deep(piN)
  if piN = 0
    return 9
  end
  return Deep(piN - 1) + 1
end
""",
    "a method, a raise": """oB = new Box
~try
  oB.Open("x")
~finally
~  oB.Close()
~end
print 2
class Box
  def Open(ptName)
    Raise("no " + ptName)
  end
  def Close
    print "closed"
  end
end
""",
    "a built-in's own error": """vA = [1]
~try
  print Len(5)
~finally
~  print 0
~end
print 2
""",
    "raised again by a catch": """try
~  try
    Raise("a")
~  finally
~    print 0
~  end
catch e

  Raise(e)
end
print 2
""",
    "an Eval under it": """vA = [1]
~try
  Eval('print "n: " + 5')
~finally
~  print 0
~end
print 2
""",
    "in an Eval": """Eval('
~try
 Go()
~finally
~ print 0
~end
')
print 2
func Go
  print "n: " + 5
end
""",
}

# a text an Eval runs, in a .haro file: a refusal in it names the line of the Eval in the file
EVALS = {
    "eval": """vA = [1]\n<<Eval('print "n: " + Len(vA)')>>\nprint 3\n""",
    "eval of three lines": """<<Eval('vA = [1]\nprint "n: " + Len(vA)\nprint 2')>>\n\nprint 3\n""",
    "eval, after an else": """iN = 5\nif iN = 5\n  print 3\nelse\n  print 4\nend\n<<Eval('print "n: " + iN')>>\nprint 3\n""",
}

# a .ring file, read as its own language reads it: (the program, the first line its report names). They must not change.
RING = {
    "a call": ("aA = [1]\nx = 5 - F(aA)\n\n\nsee 1\nfunc F a\n return 'abc'\n", 5),
    "an index, then a statement": ("aL = ['a', 'b']\nx = 0 * NoVar + aL[1]\nsee 1\n", 2),
    "a sum that ends with an index": ("aL = [[1], 'b']\nx = 5 + aL[1]\n\n# a remark\nsee 1\n", 5),
    "a sum that ends with a name": ("aL = [[1], 'b']\ny = aL[1]\nx = 5 + y\n\nsee 1\n", 3),
    "after an else": ("n = 5\nif n = 5\n see 3\nelse\n see 4\nok\nx = NoVar\nsee 1\n", 4),
}


def marked(text):
    """the program without its marks, and the rows each marked statement spans"""
    out, rows, open_row = "", [], None
    i = 0
    while i < len(text):
        two = text[i:i + 2]
        if two == "<<":
            open_row = out.count("\n") + 1
            i += 2
        elif two == ">>":
            rows.append((open_row, out.count("\n") + 1))
            i += 2
        else:
            out += text[i]
            i += 1
    return out, rows


def programs():
    """(name, the program, the rows of its marked statements)"""
    for e, stmt in ENDS.items():
        for a, after in AFTER.items():
            # the class stands first, so that nothing follows the statement but what is asked
            yield (f"{e} / then {a}",) + marked(HEAD + "<<" + stmt + ">>" + after)
        for w, block in INSIDE.items():
            yield (f"{e} / in {w}",) + marked(HEAD + block % stmt)
        for w, block in FUNCS.items():
            yield (f"{e} / in {w}",) + marked(HEAD + block % stmt)
    for w, text in WHOLE.items():
        yield (f"whole / {w}",) + marked(text)
    for w, text in EVALS.items():
        yield (f"whole / {w}",) + marked(text)
