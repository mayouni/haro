"""HARO-PARSER-01, rung P2 (doc/PARSER.md): the fixtures of Haro's own parser's refusals, written before the parser gave one.

R cases: a program the parser cannot read. `line`, `why`, `word` are the refusal's; the program's first line prints BEFORE, which no
refused program may print (nothing runs when the parser cannot read the file). `haro check` gives the same line and words, one error,
and no other finding. K cases: a program beside a refused form, which runs and prints `out`.

  python spike/p2/gen_fixtures.py        writes fixtures.json beside this file
"""
import json
import os

VALUE = 'a value is missing after this; written'
CLOSED = 'this bracket is never closed; written'
COMMA = 'a comma is missing before this; written'
SECOND = 'parentheses hold one value, and this is a second; written'
INDEX = 'an index is one value, and this is a second; written'
STRAY = 'this bracket closes nothing; written'
BLOCK = 'a block ends with `end`, and this one has none; written'
AGAIN = 'a `do` ends with `again` and its condition, and this one does not; written'
TRY = 'a `try` has a `catch` or a `finally`, and this one has neither; written'
FOR = 'a `for` is written `for iN = 1 to 10` or `for xItem in vItems`; written'
CLAUSE = 'this word belongs to a block, and none it belongs to is open here; written'
KEYWORD = 'this word is a keyword and no value; written'
STMT = 'no statement begins with this; written'
LOAD = '`load` takes the name of a file, in quotes; written'
GIVE = '`give` takes the name that receives the line; written'
NAME = 'a name is missing after this; written'
PARAM = 'a parameter is a name; written'
PLACE = 'a function written in place has its body in braces; written'
SWITCH = 'a `switch` holds its cases, and this stands before the first; written'
TEXT = 'a text is never closed; written'
COMMENT = 'a comment is never closed; written'
DEEP = 'this nests deeper than 1,000 levels; written'
NOEND = 'a definition ends with `end`, and this one has none; written'

R = [
    # a value missing
    ('R01', 'x = 1 +\nprint 3\n', 2, VALUE, '+', 'an operator at the end of a line, a statement on the next'),
    ('R02', 'if\n\tprint 1\nend\n', 2, VALUE, 'if', 'an `if` without its condition'),
    ('R03', 'while\n\tprint 1\nend\n', 2, VALUE, 'while', 'a `while` without its condition'),
    ('R04', 'xA = \n', 2, VALUE, '=', 'nothing given'),
    ('R05', 'print\n', 2, VALUE, 'print', 'a print of nothing'),
    ('R06', 'print Len("a",)\n', 2, VALUE, ',', 'a call ends at a comma'),
    ('R07', 'vA = [1, 2]\nprint vA[]\n', 3, VALUE, '[', 'an index without its value'),
    ('R08', 'xA = 1 * / 2\n', 2, VALUE, '*', 'two operators'),
    ('R09', 'bA = not\nprint bA\n', 2, VALUE, 'not', 'a `not` of nothing'),
    ('R10', 'bA = true and\nif bA\n\tprint 1\nend\n', 2, VALUE, 'and', 'an `and` at the end of a line, a block after it'),
    # brackets
    ('R11', 'print (1 + 2\nprint 3\n', 2, CLOSED, '(1 + 2', 'ran and printed 3 on the old pipeline'),
    ('R12', 'vA = [1, 2\nprint vA\n', 2, CLOSED, '[1, 2', 'a list'),
    ('R13', 'print Len("abc"\nprint 3\n', 2, CLOSED, '("abc"', 'a call'),
    ('R14', 'vA = [1, 2]\nprint vA[1\nprint 3\n', 3, CLOSED, '[1', 'an index'),
    ('R15', 'fSq = func(iA) { return iA * iA\nprint 3\n', 2, CLOSED, '{ return iA * iA', 'a function written in place'),
    ('R16', 'vA = [1 2]\n', 2, COMMA, '2', 'a list'),
    ('R17', 'print SubStr("abc" 2)\n', 2, COMMA, '2', 'a call'),
    ('R18', 'vA = [1,\n\t2\n\t3]\n', 4, COMMA, '3', 'a list over lines: the line that lacks it'),
    ('R19', 'print (1 2)\n', 2, SECOND, '2', 'parentheses round two values'),
    ('R20', 'print 1\n)\n', 3, STRAY, ')', ''),
    ('R21', 'print 1\n]\n', 3, STRAY, ']', ''),
    ('R22', 'print 1\n}\n', 3, STRAY, '}', ''),
    ('R23', 'print (1 + 2))\n', 2, STRAY, ')', 'one more than was opened'),
    # blocks
    ('R24', 'if true\n\tprint 1\n', 2, BLOCK, 'if true', ''),
    ('R25', 'while true  # for ever\n\tprint 1\n', 2, BLOCK, 'while true', 'the comment is not part of what is written'),
    ('R26', 'for iN = 1 to 3\n\tprint iN\n', 2, BLOCK, 'for iN = 1 to 3', ''),
    ('R27', 'switch 1\ncase 1\n\tprint 1\n', 2, BLOCK, 'switch 1', ''),
    ('R28', 'try\n\tprint 1\ncatch e\n\tprint 2\n', 2, BLOCK, 'try', ''),
    ('R29', 'if true\n\tif false\n\t\tprint 1\nend\nprint 2\n', 2, BLOCK, 'if true', 'the outer block is the one left open'),
    ('R30', 'do\n\tprint 1\nend\n', 2, AGAIN, 'do', ''),
    ('R31', 'try\n\tprint 1\nend\n', 2, TRY, 'try', ''),
    ('R32', '$iA = 1\nwithin $iA = 2\n\tprint 1\n', 3, BLOCK, 'within $iA = 2', ''),
    # words out of their block
    ('R33', 'print 1\nelse\nprint 2\n', 3, CLAUSE, 'else', ''),
    ('R34', 'elseif true\n', 2, CLAUSE, 'elseif', ''),
    ('R35', 'case 1\n', 2, CLAUSE, 'case', ''),
    ('R36', 'catch e\n', 2, CLAUSE, 'catch', ''),
    ('R37', 'finally\n', 2, CLAUSE, 'finally', ''),
    ('R38', 'again true\n', 2, CLAUSE, 'again', ''),
    ('R39', 'if true\n\tprint 1\nelse\n\tprint 2\nelseif false\n\tprint 3\nend\n', 6, CLAUSE, 'elseif', 'after the else'),
    ('R40', 'switch 1\n\tprint 1\ncase 1\n\tprint 2\nend\n', 3, SWITCH, 'print 1', ''),
    ('R41', 'xA = if\n', 2, KEYWORD, 'if', ''),
    ('R42', 'print Len(while)\n', 2, KEYWORD, 'while', ''),
    # statements
    ('R43', 'for iA = 1\n\tprint iA\nend\n', 2, FOR, 'for iA = 1', ''),
    ('R44', 'for\n\tprint 1\nend\n', 2, FOR, 'for', ''),
    ('R45', 'for iA from 1 to 3\n\tprint iA\nend\n', 2, FOR, 'for iA from 1 to 3', ''),
    ('R46', 'if true\nend\n* 2\n', 4, STMT, '*', 'after a block: after a value the line would go on'),
    ('R47', 'if true\nend\n= 3\n', 4, STMT, '=', ''),
    ('R48', 'xA = 1, , 2\n', 2, STMT, ',', 'a statement may end with one comma'),
    ('R49', 'load other.haro\n', 2, LOAD, 'load other.haro', ''),
    ('R50', 'give 5\n', 2, GIVE, 'give 5', ''),
    ('R51', 'class\nend\n', 2, NAME, 'class', ''),
    ('R52', 'oA = new\n', 2, NAME, 'new', ''),
    ('R53', 'tA = "a"\nprint tA.\n', 3, NAME, '.', 'a member without its name'),
    ('R54', 'fA = func(1) { return 1 }\n', 2, PARAM, '1', ''),
    ('R55', 'fA = func(iA)\n\treturn iA\n', 2, PLACE, 'func(iA)', ''),
    # texts and comments
    ('R56', 'tA = "abc\nprint tA\n', 2, TEXT, '"abc', ''),
    ('R57', 'print 1\n/* a note\nprint 2\n', 3, COMMENT, '/* a note', ''),
    ('R58', "func F\n\tprint 'it\nend\n", 3, TEXT, "'it", 'inside a definition'),
    # inside a definition, and the token pass's own words, which stand
    ('R59', 'func F\n\treturn (1\nend\nF()\n', 3, CLOSED, '(1', 'inside a definition'),
    ('R60', 'func F\n\tif true\n\t\tprint 1\nend\n', 2, NOEND, 'F', 'v0.56: the definition whose `end` closed the block'),
    # depth: the court writes the text, `n` brackets
    ('R62', 'fA = func(iA) { if true  print 1 }\n', 2, BLOCK, 'if true  print 1 }', 'the brace is the function\'s, not the block\'s'),
    ('R63', 'vA = [1, 2]\nprint vA[1 2]\n', 3, INDEX, '2', ''),
    ('R64', {'chain': 50000}, 2, DEEP, None, 'a sum of fifty thousand terms'),
    ('R61', {'deep': 50000}, 2, DEEP, None, 'a program no person wrote ends in words, not in a crash'),
]

K = [
    ('K01', 'vA = [1,\n\t2,\n\t3,\n]\nprint Len(vA)\n', '3\n', 'a list over lines, a comma at its end'),
    ('K02', 'iA = 1 +\n\t2\nprint iA\n', '3\n', 'an operator at the end of a line, its value on the next'),
    ('K03', 'print Len(\n\t"abc"\n)\n', '3\n', 'a call over lines'),
    ('K04', 'if true  print 1  end\n', '1\n', 'a block on one line'),
    ('K05', 'do\n\tprint 1\nagain false\n', '1\n', ''),
    ('K06', 'try\n\tRaise("no")\ncatch e\n\tprint 2\nfinally\n\tprint 3\nend\n', '2\n3\n', ''),
    ('K07', 'fSq = func(iA) { return iA * iA }\nprint Call(fSq, 3)\n', None, 'judged by the two parsers: the same run'),
    ('K08', 'iA = 3\niB = -iA\nprint iB\nprint (iA)\n', '-3\n3\n', ''),
    ('K09', 'tA = "a ) ] } end"\nprint tA  # ( [ {\n', 'a ) ] } end\n', 'brackets in texts and comments'),
    ('K10', 'print 1\niA = 1\nif iA == 1\n\tprint 2\nend\n', None,
     '`==` keeps its own refusal of the one statement (v0.46): the same run as the old pipeline'),
    ('K11', 'print 1\niA = 1\niA == 1\nprint 2\n', None, '`==` as a statement'),
    ('K12', 'print 1  print 2\niA = 3, iB = 4\nprint iA + iB\n', '1\n2\n7\n', 'two statements on a line'),
]


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = {'refusals': [], 'keeps': []}
    for i, text, line, why, word, note in R:
        c = {'id': i, 'line': line, 'why': why, 'word': word, 'note': note}
        if isinstance(text, dict):
            c.update(text)
        else:
            c['text'] = 'print "BEFORE"\n' + text
        out['refusals'].append(c)
    for i, text, want, note in K:
        out['keeps'].append({'id': i, 'text': text, 'out': want, 'note': note})
    with open(os.path.join(here, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write('\n')
    print('%d refusals, %d keeps' % (len(R), len(K)))


if __name__ == '__main__':
    main()
