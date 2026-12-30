"""HF-228 (HARO-EVALFAULT-01, asked by stzlib-haroport): a list that a call holds only to write into it, when an error leaves that call and an `Eval`.

`vItems[iAt][1] = xNew` holds the list of `vItems` without counting it, for as long as it looks for the place. When the place is not there, and the call
stands in the text of an `Eval`, the registers of that text were given back, the held list among them: its memory was freed while the object still named
it, and the program ended later with a memory fault, or said another thing. Both programs did it.

The answers are written by hand. Each program does its error 300 times, and after each it makes other lists, which take the freed memory.

  python -I spike/v103/lent/court.py                 haro and the checked build, as paths.py finds them
  python -I spike/v103/lent/court.py <haro.exe>...   these builds
  --plant                                            one answer doctored, so the court must fail
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
import paths

HOLDER = '''class Holder
	vItems = [[1], [2], [3]]
	def Lay(xNew, iAt)
		vItems[iAt][1] = xNew
	end
	def LayDeep(xNew, iAt)
		vItems[2][Fails(iAt)] = xNew
	end
	def Fails(iAt)
		raise("no place " + String(iAt))
	end
	def Says
		return String(Len(vItems)) + String(vItems[3][1])
	end
end
'''
AFTER = '\tvOther = [[7], [8], [9], [10]]\n\tvMore = [vOther, vOther, [vOther]]\n'
SAYS = 'print oHeld.Says() + " " + String(Len(vMore)) + " " + String(iCaught)\n'


def program(asked, before='', says=SAYS):
    """the error 300 times, then what the object holds"""
    return (before + 'oHeld = new Holder()\niCaught = 0\nfor i = 1 to 300\n\ttry\n\t\t' + asked + '\n\tcatch e\n\t\tiCaught++\n\tend\n' + AFTER + 'end\n' + says
            + HOLDER)


LONG = '[1, [2, [3, [4, [5, 6]]]]]'
DOWN = 'func Down(oOn, iLeft)\n\tvHere = [iLeft, iLeft]\n\tif iLeft = 0\n\t\toOn.Lay(vHere, 9)\n\tend\n\tDown(oOn, iLeft - 1)\n\treturn vHere\nend\nfunc Fill(iLeft)\n' \
       '\tvA = [iLeft]\n\tvB = [vA, vA]\n\tvC = [vB, vA]\n\tif iLeft > 0\n\t\tFill(iLeft - 1)\n\tend\n\treturn vC\nend\n'
RING = '''o = new Holder
nCaught = 0
for i = 1 to 300
 try
  eval("o.Lay(%s, 9)")
 catch
  nCaught++
 done
 aOther = [[7], [8], [9], [10]]
next
see "" + o.Says() + " " + len(aOther) + " " + nCaught + nl
class Holder
 aItems = [[1], [2], [3]]
 func Lay x, n
  aItems[n][1] = x
 func Says
  return "" + len(aItems) + aItems[3][1]
''' % LONG
CASES = {
    'a-method-in-an-eval.haro': (program('Eval("oHeld.Lay(%s, 9)")' % LONG), '33 3 300\n'),
    'a-call-inside-the-place.haro': (program('Eval("oHeld.LayDeep(%s, 9)")' % LONG), '33 3 300\n'),
    'an-eval-in-an-eval.haro': (program('Eval("Eval(\'oHeld.Lay(%s, 9)\')")' % LONG), '33 3 300\n'),
    'calls-that-reach-further.haro': (program('Eval("Down(oHeld, 6)")', DOWN, 'Fill(9)\n' + SAYS), '33 3 300\n'),
    'the-text-holds-the-place.haro': (program('Eval("$vAll[2][oHeld.Fails(9)] = %s")' % LONG, '$vAll = [[1], [2], [3]]\n', 'print Len($vAll)\n' + SAYS), '3\n33 3 300\n'),
    'without-an-eval.haro': (program('oHeld.Lay(%s, 9)' % LONG), '33 3 300\n'),
    'a-ring-file.ring': (RING, '33 4 300\n'),
}
if '--plant' in sys.argv:
    CASES['a-method-in-an-eval.haro'] = (CASES['a-method-in-an-eval.haro'][0], 'planted\n')
exes = [a for a in sys.argv[1:] if not a.startswith('--')] or [paths.HARO_VM, paths.TWIN]
d = os.path.join(ROOT, 'runtime', 'v103', 'lent')
shutil.rmtree(d, ignore_errors=True)
os.makedirs(d)
for name, (text, _) in CASES.items():
    with open(os.path.join(d, name), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
bad = 0
for exe in exes:
    for name, (_, says) in CASES.items():
        try:
            r = subprocess.run([os.path.abspath(exe), name], cwd=d, stdin=subprocess.DEVNULL, capture_output=True, timeout=20, env=dict(os.environ, HARO_NOIMAGE='1'))
            got = (r.stdout.decode('utf-8', 'replace').replace('\r', ''), r.returncode)
        except subprocess.TimeoutExpired:
            got = ('it never ends', None)
        if got != (says, 0):
            bad += 1
            print(f'  FAIL {name}, on {exe}: it says {got[0][-160:]!r} and ends with {got[1]}, not {says!r} and 0')
n = len(CASES) * len(exes)
print(f'v0.103 lent: {n - bad} of {n} programs keep the list that a call held to write into')
sys.exit(1 if bad else 0)
