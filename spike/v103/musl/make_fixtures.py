"""HARO-MUSLMATH-01: the points of maths.haro, and for each the float nearest the true value, computed here with 90 digits.

  python spike/v103/musl/make_fixtures.py      writes maths.haro and fixtures.json beside this file

The expected answers come from no C library: they are worked out with Python's decimal module, by series, and rounded once. Haro's
fourteen functions are the C library's own, so an answer may stand a little away from the nearest float. `within` says how many floats
away each function may stand: one, and two for SinH, CosH and TanH, whose authors promise less.
"""
import json
import math
import os
from decimal import Decimal as D, getcontext

getcontext().prec = 90
HERE = os.path.dirname(os.path.abspath(__file__))
TINY = D(10) ** -88


def atan_small(x):
    """the series, for |x| well under 1"""
    total, term, n = D(0), x, 1
    while abs(term) > TINY * max(abs(total), D(10) ** -40) or n < 5:
        total += term / n
        term = -term * x * x
        n += 2
        if term == 0:
            break
    return total


def atan(x):
    if x < 0:
        return -atan(-x)
    halvings = 0
    while x > D('0.05'):
        x = x / (1 + (1 + x * x).sqrt())
        halvings += 1
    return atan_small(x) * 2 ** halvings


def wide(f):
    """`f` worked out with more digits, for a point a long way from zero"""
    def g(*a):
        getcontext().prec = 130
        try:
            return f(*a)
        finally:
            getcontext().prec = 90
    return g


getcontext().prec = 130
PI = 4 * (4 * atan_small(D(1) / 5) - atan_small(D(1) / 239))
getcontext().prec = 90


@wide
def sincos(x):
    x = x - (x / (2 * PI)).to_integral_value() * 2 * PI
    s, term, n = D(0), x, 1
    while abs(term) > D(10) ** -120:
        s += term
        term = -term * x * x / ((n + 1) * (n + 2))
        n += 2
    c, term, n = D(0), D(1), 0
    while abs(term) > D(10) ** -120:
        c += term
        term = -term * x * x / ((n + 1) * (n + 2))
        n += 2
    return s, c


def asin(x):
    if abs(x) == 1:
        return PI / 2 * x
    return atan(x / ((1 - x) * (1 + x)).sqrt())


def atan2(y, x):
    if x > 0:
        return atan(y / x)
    if x < 0:
        return atan(y / x) + (PI if y >= 0 else -PI)
    return PI / 2 if y > 0 else -PI / 2 if y < 0 else D(0)


def sinh(x):
    if abs(x) > 1:
        return (x.exp() - (-x).exp()) / 2
    total, term, n = D(0), x, 1
    while term != 0 and abs(term) > TINY * abs(x):
        total += term
        term = term * x * x / ((n + 1) * (n + 2))
        n += 2
    return total


def cosh(x):
    return (x.exp() + (-x).exp()) / 2


def power(x, y):
    if x < 0:
        assert y == y.to_integral_value()
        return x ** int(y)
    return D(1) if y == 0 else (y * x.ln()).exp()


ANGLES = '0 1e-9 0.1 0.5 0.785398 1 1.5707963 2 3 3.1415926 5 10 100.25 12345.678 1000000 1e15 1e22 -0.1 -1 -2.5 -100.25'
UNITS = '-1 -0.9999 -0.7 -0.5 -0.1 0 1e-9 0.1 0.3 0.5 0.7 0.9 0.9999 1'
HYPER = '0 1e-9 0.1 0.5 1 1.5 3 10 22 100 700 -0.1 -1 -3 -22'
LOGS = '1e-300 1e-9 0.1 0.5 0.99999 1 1.00001 2 2.718281828 3 10 100 1000 12345.678 1e15 1e300'
ONE = [
    ('Sin', lambda x: sincos(x)[0], ANGLES, 1), ('Cos', lambda x: sincos(x)[1], ANGLES, 1),
    ('Tan', wide(lambda x: sincos(x)[0] / sincos(x)[1]), ANGLES, 1),
    ('ASin', asin, UNITS, 1), ('ACos', lambda x: PI / 2 - asin(x), UNITS, 1),
    ('ATan', atan, '0 1e-9 0.1 0.4 0.5 1 2 10 1000000 -0.1 -0.5 -1 -10', 1),
    ('SinH', sinh, HYPER, 2), ('CosH', cosh, HYPER, 2), ('TanH', lambda x: sinh(x) / cosh(x), HYPER, 2),
    ('Log', lambda x: x.ln(), LOGS, 1), ('Log10', lambda x: x.log10(), LOGS, 1),
    ('Exp', lambda x: x.exp(), '0 1e-9 0.1 0.5 1 1.8326 2 5 10 50 100 700 -0.1 -1 -10 -100 -700', 1),
]
TWO = [
    ('ATan2', atan2, '0 1|1 1|1 0|1 -1|-1 -1|-1 0|-1 1|0.1 12.5|3 -0.25|1e-9 2', 1),
    ('Pow', power, '2 0.5|2 10|10 -3|1.0001 10000|0.5 0.5|1.5 2.5|100 0.25|1e-5 3.3|9 0.5|2 -0.5|-2 3|7.7 0|12.5 7.25|1e10 1.7|3 200', 1),
]
points = []
for name, f, xs, within in ONE:
    for x in xs.split():
        points.append((name, [x], f(D(float(x))), within))
for name, f, pairs, within in TWO:
    for p in pairs.split('|'):
        points.append((name, p.split(), f(*(D(float(x)) for x in p.split())), within))

with open(os.path.join(HERE, 'maths.haro'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('# the fourteen functions Haro takes from the C library, one answer a line; written by make_fixtures.py\n')
    f.write(''.join(f'print {n}({", ".join(a + "f" for a in args)})\n' for n, args, _, _ in points))
cases = [{'call': f'{n}({", ".join(args)})', 'nearest': repr(float(v)), 'within': w} for n, args, v, w in points]
assert all(math.isfinite(float(c['nearest'])) for c in cases)
with open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('{\n "row": "HARO-MUSLMATH-01",\n "cases": [\n' + ',\n'.join('  ' + json.dumps(c) for c in cases) + '\n ]\n}\n')
print(len(cases), 'points,', len({c['call'].split('(')[0] for c in cases}), 'functions')
