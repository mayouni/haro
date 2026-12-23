"""Haro v0.90 (HARO-FMT-HARO-01, D113): `haro fmt` on a .haro file sets its layout and touches nothing else. The fixtures, written before any
code.

Changed after the court spoke, said so: F14 held a stray `end`, which the token pass refuses first; it now holds what only the parser refuses.

  python spike/v90/gen_fixtures.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cases = []


def case(cid, what, text, out=None, exit_code=0, args=None, has=None, after=None, name='main.haro'):
    """`out`: the exact standard output (none asked when null); `after`: what the file holds once the command has run (as it was when absent)"""
    cases.append({'id': cid, 'what': what, 'file': name, 'text': text, 'args': args or ['fmt', name], 'out': out, 'exit': exit_code,
                  'has': has or [], 'after': text if after is None else after})


MESSY = ('class K from P\n  def M(piA, ptB = "z") maybe\n\tif piA = 1\n\treturn none\n\tend\n\t\tprint ptB   # say\n\tmA = ["a": 1]\n'
         '\treturn mA["a"] else 3\n  end\nend\n\nfunc F(ptX, piB = 1)\nreturn ptX\nend\niX = F("x", B: 5)\n')
CLEAN = ('class K from P\n\tdef M(piA, ptB = "z") maybe\n\t\tif piA = 1\n\t\t\treturn none\n\t\tend\n\t\tprint ptB   # say\n\t\tmA = ["a": 1]\n'
         '\t\treturn mA["a"] else 3\n\tend\nend\n\nfunc F(ptX, piB = 1)\n\treturn ptX\nend\niX = F("x", B: 5)\n')
case('F01', 'every definition keeps its `end`, and a tab a level is the only change (on v0.89: the parser\'s error, or a file without its ends)', MESSY, CLEAN)
case('F02', 'what is laid out already is given back as it is', CLEAN, CLEAN)
case('F03', '`--write` writes it', MESSY, '', args=['fmt', '--write', 'main.haro'], after=CLEAN)
case('F04', '`--check` ends with 1 on a file laid out otherwise, 0 on one laid out', MESSY, None, 1, ['fmt', '--check', 'main.haro'], ['not canonical'])
case('F05', 'and leaves a clean one', CLEAN, '', 0, ['fmt', '--check', 'main.haro'])
case('F06', 'a text over several lines, and a comment over several, keep every byte they hold',
     'if true\ntA = "one\n   two  \n\tthree"   \n/* a\n     b  \n*/\nprint tA\nend\n',
     'if true\n\ttA = "one\n   two  \n\tthree"\n\t/* a\n     b  \n*/\n\tprint tA\nend\n')
case('F07', 'the words that stand at their block\'s level: elseif, else, case, catch, finally',
     'if iA = 1\nprint 1\nelseif iA = 2\nprint 2\nelse\nprint 3\nend\nswitch iA\n\tcase 1\n\t\tprint 1\n\telse\n\t\tprint 2\nend\n'
     'try\nRaise("x")\ncatch e\nprint e\nfinally\nprint 1\nend\n',
     'if iA = 1\n\tprint 1\nelseif iA = 2\n\tprint 2\nelse\n\tprint 3\nend\nswitch iA\ncase 1\n\tprint 1\nelse\n\tprint 2\nend\n'
     'try\n\tRaise("x")\ncatch e\n\tprint e\nfinally\n\tprint 1\nend\n')
case('F08', 'a line inside brackets is one level in, the closing bracket at its opening line\'s level',
     'vA = [\n1,\n   [2,\n3],\n4\n]\nprint F(\n"x",\n      B: 5\n)\n', 'vA = [\n\t1,\n\t[2,\n\t\t3],\n\t4\n]\nprint F(\n\t"x",\n\tB: 5\n)\n')
case('F09', 'a statement that goes on to the next line -- an operator at the end, a dot at the start -- is one level in',
     'if true\niA = 1 +\n2 +\n   3\noX.A()\n.B()\n        .C()\nbY = iA = 6 and\niA > 2\niA++\nprint iA\nend\n',
     'if true\n\tiA = 1 +\n\t\t2 +\n\t\t3\n\toX.A()\n\t\t.B()\n\t\t.C()\n\tbY = iA = 6 and\n\t\tiA > 2\n\tiA++\n\tprint iA\nend\n')
case('F10', 'blocks of every kind: record, while, for, within, a block on one line, a function written in place',
     'record User\ntName\nend\nwhile iA < 3\niA += 1\nif iA = 2 loop end\nend\nfor xI in vA\nwithin $nG = 1\nprint xI\nend\nend\n'
     'oX.Each(func(xV) {\nif xV = 1\nprint xV\nend\n})\n',
     'record User\n\ttName\nend\nwhile iA < 3\n\tiA += 1\n\tif iA = 2 loop end\nend\nfor xI in vA\n\twithin $nG = 1\n\t\tprint xI\n\tend\nend\n'
     'oX.Each(func(xV) {\n\tif xV = 1\n\t\tprint xV\n\tend\n})\n')
case('F11', 'blanks at a line\'s end go, empty lines stay, and the file ends with one line end', 'print 1  \t\n\n   \n\nprint 2\n\n\n', 'print 1\n\n\n\nprint 2\n')
case('F12', 'a file of CRLF lines keeps them', 'if true\r\nprint 1 \r\nend\r\n', 'if true\r\n\tprint 1\r\nend\r\n')
case('F13', 'a definition without its `end`: nothing is printed, nothing is written, and the words name it',
     'func F(iA)\nreturn iA\nprint F(1)\n', '', 1, ['fmt', '--write', 'main.haro'], ['a definition ends with `end`', '`F`'])
case('F14', 'a file the parser reads with an error is left as it is', 'print 1\nprint (1 + ] 2\n', '', 1, ['fmt', '--write', 'main.haro'], ['the parser reports an error'])
case('F15', 'a declaration is no code, and is left as it is, by name', 'DEFINE LANGUAGE lamp AS (\nKIND x\n)\n', '', 1, ['fmt', '--write', 'main.haro'], ['a declaration'])
case('F16', 'comments stand at the level of the code they are in', '# top\nif true\n# in\nprint 1 # end of line\n  // too\nend\n#last', '# top\nif true\n\t# in\n\tprint 1 # end of line\n\t// too\nend\n#last\n')
case('F17', 'an empty file is an empty file', '', '')
case('F18', 'a block closed with the word it had before v0.55 is refused by name, not rewritten', 'if true\nprint 1\nok\n', '', 1, ['fmt', '--write', 'main.haro'], ['`ok`'])
case('K01', 'a .ring file is printed as it was: one spelling for each construct', 'IF x = 1\nSEE "a"\nENDIF\n', None, 0, name='main.ring', has=['if x = 1\n\tsee "a"\nok\n'])

fx = {
    'rung': 'v0.90',
    'rows': ['HARO-FMT-HARO-01'],
    'about': ('D113 (HARO-FMT-HARO-01, found writing v0.89): `haro fmt` printed a .haro file without its definitions\' `end`, with the closers '
              'v0.55 refuses, and refused a file that writes a map, `maybe` or a resolving `else`. It now sets the blanks at the two ends of each line and nothing '
              'else. Each case writes `text` as `file` into a folder of its own and runs `haro` with `args` there, on haro and on its checked '
              'build; it passes when the exit code is `exit`, the standard output is `out` byte for byte (when it is given), every `has` is in '
              'what was printed, the file then holds `after`, and the two builds print the same bytes (D41).'),
    'cases': cases,
}
open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(fx, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
