"""Writes spike/v103/fixtures.json: every answer is Python's exact arithmetic (Fraction, Decimal), never a run of haro."""
import decimal, json, math, os, random
from fractions import Fraction as F
random.seed(103)
C = []
def case(i, what, program, prints, **k): C.append(dict(id=i, what=what, program=program, prints=prints, **k, exit=0))
def tx(c, s):
    d = str(abs(c)).rjust(s + 1, '0'); return ('-' if c < 0 else '') + (d[:-s] + '.' + d[-s:] if s else d)
def ft(x):  # a float as Haro prints it: the shortest digits, no point on a whole one, never an exponent
    d = decimal.Decimal(repr(x)); t = format(d, 'f'); return t.rstrip('0').rstrip('.') if '.' in t else t
fl = lambda c, s: float(F(c, 10**s))
one = lambda i, what, t: case(i, what, f'print Float(Decimal("{t}"))\n', ft(float(F(t))) + '\n')
one('F01', 'the decimal that was reported: 17 digits, the float nearest it', '123456789.12345679')
one('F02', 'the same below zero', '-123456789.12345679')
one('F03', '15 digits, as it was', '1234567.89012345')
case('F04', 'the ordinary ones, as they were', 'print Float(0.1)\nprint Float(0.3)\nprint Float(12.50)\nprint Float(-0.005)\nprint Float(Decimal("0"))\n', '0.1\n0.3\n12.5\n-0.005\n0\n')
case('F05', 'the largest and the smallest decimals, at both ends of the scale',
     ''.join(f'print Float(Decimal("{t}"))\n' for t in ('9223372036854775807', '-9223372036854775807', '9.223372036854775807', '0.999999999999999999', '0.000000000000000001')),
     ''.join(ft(float(F(t))) + '\n' for t in ('9223372036854775807', '-9223372036854775807', '9.223372036854775807', '0.999999999999999999', '0.000000000000000001')))
ties = ['9007199254740993', '9007199254740995', '900719925474099.3', '9007199254740993.0', '18014398509481986', '18014398509481990.0']
case('F06', 'a value half way between two floats goes to the even one', ''.join(f'print Float(Decimal("{t}"))\n' for t in ties), ''.join(ft(float(F(t))) + '\n' for t in ties))
near = ['9007199254740993.001', '9007199254740992.999', '4503599627370496.501', '4503599627370497.499']
case('F07', 'a hair past half way goes up, a hair before goes down', ''.join(f'print Float(Decimal("{t}"))\n' for t in near), ''.join(ft(float(F(t))) + '\n' for t in near))
rows = []
for s in range(1, 19):
    for _ in range(12):
        c = random.randrange(2**53, 2**63) * random.choice((1, -1)); rows.append((tx(c, s), fl(c, s)))
case('F08', f'{len(rows)} decimals drawn at every scale, against the answers of another arithmetic',
     'for tLine in ["' + '",\n\t"'.join(t for t, _ in rows) + '"]\n\tprint Float(Decimal(tLine))\nend\n', ''.join(ft(v) + '\n' for _, v in rows))
case('F09', 'twenty thousand decimals drawn in the program: the float of the decimal is the float of its text',
     'iSeed = 20261228\niOff = 0\nfor i = 1 to 20000\n\tiSeed = (iSeed * 48271) % 2147483647\n\tiHigh = iSeed\n\tiSeed = (iSeed * 48271) % 2147483647\n'
     '\tiUnits = iHigh * 4294967296 + iSeed\n\ttDigits = String(iUnits)\n\tiScale = i % 17 + 1\n\twhile Len(tDigits) <= iScale\n\t\ttDigits = "0" + tDigits\n\tend\n'
     '\ttNumber = Left(tDigits, Len(tDigits) - iScale) + "." + Right(tDigits, iScale)\n\tif String(Float(Decimal(tNumber))) != String(Float(tNumber))\n\t\tiOff = iOff + 1\n\tend\nend\nprint iOff\n', '0\n')
case('F10', 'Round of a float to places answers the float nearest the rounded value',
     'print Round(416642.0916907893f, 11)\nprint Round(759101.984926225f, 11)\nprint Round(222546.10311033254f, 11)\nprint Round(10.257f, 2)\nprint Round(2.675f, 2)\n',
     '416642.0916907893\n759101.984926225\n222546.10311033254\n10.26\n2.67\n')
case('F11', 'a function of the mathematics family reads the float nearest its decimal', 'print Sqrt(77075861.399332547)\nprint Sqrt(2903085270.969586605)\nprint Sqrt(6.25)\n',
     ''.join(ft(math.sqrt(float(F(t)))) + '\n' for t in ('77075861.399332547', '2903085270.969586605', '6.25')))
fr = []
while len(fr) < 40:
    f = random.uniform(1, 1e6); t = repr(f); s = len(t.split('.')[1]); c = int(t.replace('.', ''))
    if c < 2**63 and c > 2**53: fr.append((t, f))
case('F12', 'forty computed fractions of a .ring file go through a .haro function and come back as they were',
     'load "same.haro"\nload "old.ring"\nprint Changed()\n', '0\n',
     files={'same.haro': 'func Same(xValue)\n\treturn xValue\nend\n',
            'old.ring': 'func Changed\n\tnOff = 0\n\taAll = [' + ', '.join(t for t, _ in fr) + ']\n\tfor n in aAll\n\t\tif Same(n) != n\n\t\t\tnOff++\n\t\tok\n\tnext\n\tif Same(0.1 + 0.2) != 0.1 + 0.2\n\t\tnOff++\n\tok\n\treturn nOff\n'})
fc = lambda ts: (''.join(f'print Floor({t})\nprint Ceil({t})\n' for t in ts), ''.join(f'{math.floor(F(t))}\n{math.ceil(F(t))}\n' for t in ts))
def floors(i, what, ts): p, a = fc(ts); case(i, what, p, a)
floors('G01', 'just below one and just above it: the integer below, above', ['0.999999999999999999', '1.000000000000000001', '-0.999999999999999999', '-1.000000000000000001'])
floors('G02', 'sixteen digits and a half', ['9007199254740993.5', '-9007199254740993.5', '1234567890123456.7'])
floors('G03', 'the ordinary ones, as they were', ['2.5', '-2.5', '2.0', '-2.0', '-0.5', '0.5', '0.0', '7', '-7'])
floors('G04', 'an integer is its own floor and ceiling, to 64 bits', ['9007199254740993', '-9007199254740993', '9223372036854775807'])
case('G05', 'what they answer is an integer: it counts, and it adds exactly', 'iBelow = Floor(9007199254740993.5)\nprint iBelow + 1\niAbove = Ceil(9223372036854775806.5)\nprint iAbove\n'.replace('9223372036854775806.5', '922337203685477579.5'),
     '9007199254740994\n922337203685477580\n')
case('G06', 'a float\'s floor and ceiling, as they were', 'print Floor(2.5f)\nprint Ceil(2.5f)\nprint Floor(-2.5f)\nprint Ceil(-0.5f)\n', '2\n3\n-3\n0\n')
case('G07', 'a .ring file reads floor and ceil as it did', 'load "old.ring"\nprint Old()\n', '2 3 -3 -2 7\n',
     files={'old.ring': 'func Old\n\treturn "" + floor(2.5) + " " + ceil(2.5) + " " + floor(-2.5) + " " + ceil(-2.5) + " " + floor(7)\n'})
# written after the code, 2026-12-28: F13 where only what is left over the division decides, G08 and G09 what a decimal's whole number is read from
left = ['0.009979358695931158', '0.014492085298756713', '-0.010812306913136849', '0.024655800466869356', '0.012205747348230136']
case('F13', 'small decimals of eighteen places, where the rest of the division decides', ''.join(f'print Float(Decimal("{t}"))\n' for t in left), ''.join(ft(float(F(t))) + '\n' for t in left))
case('G08', 'a .ring file reads a decimal as its own number, the float nearest it, and floors that one', 'load "two.haro"\nload "old.ring"\nprint Old()\n',
     f'{math.floor(float(F("0.999999999999999999")))} {int(float(F("9007199254740993.5"))):x} {int(float(F("9007199254740993.5"))) & 1}\n',
     files={'two.haro': 'func Near1\n\treturn 0.999999999999999999\nend\nfunc Large\n\treturn 9007199254740993.5\nend\n',
            'old.ring': 'func Old\n\treturn "" + floor(Near1()) + " " + hex(Large()) + " " + (Large() & 1)\n'})
case('G09', 'a bit operator takes the whole number the decimal holds', 'print 9007199254740993.0 & 1\nprint -9007199254740993.0 | 0\n', f'{9007199254740993 & 1}\n{-9007199254740993}\n')
C.append(dict(id='V01', what='the version is this rung\'s', program='print 1\n', args=['version'], has=['haro 0.112, built from '], exit=0))
about = ('HARO-FLOATDECIMAL-01, found by this desk on 2026-12-28 and answered by the Principal\'s "Fix it": Float(Decimal("123456789.12345679")) gave 123456789.1234568, the neighbour of '
         'the float nearest it. A decimal becomes a float by one division of its units by a power of ten, and past 2^53 units the units were rounded to a float before the division rounded again: about one such '
         'decimal in four came out one float away. A computed fraction of a .ring file has 15 to 17 digits, so about one in ten of them came back changed from a .haro function that only returned it. Floor and '
         'Ceil of a decimal went through the same float: Floor(0.999999999999999999) was 1. Every answer here is written by an exact arithmetic (Python\'s Fraction), never read off a run. Each case is written as main.haro in a '
         'folder of its own; `prints` is the whole output. On haro and on its checked build, the same bytes (D41).')
out = '{\n "rung": "v0.103",\n "rows": ["HARO-FLOATDECIMAL-01"],\n "about": ' + json.dumps(about) + ',\n "cases": [\n' + ',\n'.join('  ' + json.dumps(c) for c in C) + '\n ]\n}\n'
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures.json'), 'w', encoding='utf-8', newline='\n').write(out)
print(len(C), 'cases,', len(out), 'bytes')
