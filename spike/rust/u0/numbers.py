"""U0 of doc/RUST.md: Haro's numbers, the Zig program against the Rust one, every answer compared byte for byte.

  python -I spike/rust/u0/numbers.py            the Rust build and its checked build
  python -I spike/rust/u0/numbers.py --zig      the Zig program alone: does it answer every case
  python -I spike/rust/u0/numbers.py --plant    the comparison's own plant: a digit of one answer changed, so it must fail

HARO_ZIG names the Zig program (runtime/v103/inst-fast); HARO_RUST and HARO_RUST_SAFE the Rust ones (vm/rust, examples/u0.rs).
"""
import os
import random
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WORK = os.path.join(ROOT, 'runtime', 'rust', 'u0')
ZIG = os.environ.get('HARO_ZIG', os.path.join(ROOT, 'runtime', 'v103', 'inst-fast', 'bin', 'haro.exe'))
OUT = os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm')
RUST = [os.environ.get('HARO_RUST', os.path.join(OUT, 'release', 'examples', 'u0.exe')),
        os.environ.get('HARO_RUST_SAFE', os.path.join(OUT, 'checked', 'examples', 'u0.exe'))]
R = random.Random(20261228)


def digits(n):
    return str(R.randrange(10 ** (n - 1), 10 ** n)) if n > 1 else str(R.randrange(10))


def dec():
    """a decimal as it is written: 1 to 19 digits, 0 to 18 of them after the point; small and round ones often"""
    k = R.random()
    if k < 0.12:
        return R.choice(['0', '1', '-1', '2', '5', '10', '0.1', '0.10', '-0.5', '0.25', '100', '0.001', '3', '7', '9223372036854775807',
                         '-9223372036854775807', '0.000000000000000001', '9.223372036854775807', '0.5', '1.5', '2.5', '-2.5', '1000000'])
    n = R.randrange(1, 20 if k < 0.6 else 8)
    s = R.randrange(0, 19 if k < 0.6 else 5)
    d = digits(n).rjust(s + 1, '0')
    t = d[:len(d) - s] + ('.' + d[len(d) - s:] if s else '')
    return ('-' if R.random() < 0.4 else '') + t


def flt():
    k = R.random()
    if k < 0.45:
        while True:
            f = struct.unpack('<d', struct.pack('<Q', R.getrandbits(64)))[0]
            if f == f and abs(f) != float('inf'):
                return f
    if k < 0.60:
        return float(dec())
    if k < 0.72:
        return R.choice([-1, 1]) * 2.0 ** R.randrange(-1074, 1024)
    if k < 0.80:
        return float('%se%d' % (R.choice(['1', '5', '2.5', '9.5']), R.randrange(-323, 308)))
    if k < 0.90:
        return R.randrange(-10 ** 7, 10 ** 7) / R.choice([2, 4, 8, 16, 100, 1000, 3, 7])
    f = float(R.randrange(2 ** 52, 2 ** 53)) * 2.0 ** R.randrange(-60, 14)
    return f


def cases():
    out = []
    for t in ['', '-', '+', '.', '1.', '.5', '1.2.3', 'abc', '1e3', ' 12 ', '+7', '00012', '9223372036854775808', '-9223372036854775808',
              '0.0000000000000000001', '1.0000000000000000000', '--1', '1_000', '0x10', '-0', '-0.0', '92233720368547758070']:
        out.append(('text', t, '', 0))
    for t in ['1e5', '1E-5', 'inf', '-inf', 'nan', '0x10', '1_000', '.5', '5.', '1e', '1e400', '-1e400', '1e-400', '', ' 2.5 ', '+3', '-0', '1.7976931348623157e308',
              '1.7976931348623159e308', '4.9e-324', '2.4e-324', '2.5e-324', '2.2250738585072014e-308', '2.2250738585072011e-308', '9007199254740993', '0x1p-3',
              '0.' + '3' * 60, '1' * 60, '1' * 330, '123456789012345678901234567890.5e-10']:
        out.append(('ftext', t, '', 0))
    for i in range(25000):
        out.append((R.choice(['add', 'sub', 'mul', 'div', 'rem', 'compare']), dec(), dec(), 0))
    for i in range(8000):
        out.append(('divide', dec(), dec(), R.randrange(0, 19)))
    for i in range(8000):
        out.append((R.choice(['tofloat', 'floor', 'ceil', 'whole', 'text']), dec(), '', 0))
    for i in range(5000):
        out.append(('round', dec(), '', R.randrange(0, 19)))
    for i in range(12000):
        out.append(('ftext', repr(flt()), '', 0))
    for i in range(9000):
        out.append((R.choice(['fplaces', 'fdecimal', 'fround']), repr(flt()), '', R.randrange(0, 19)))
    return out


def literals():
    out = ['0x0', '0xD800', '0x1_F', '00x1F', '0xffffffffffffffff', '0x7fffffffffffffff', '1e3', '1.5e3', '1e-3', '2E3', '1.5e-3', '1e3f', '6.62607015e-34f',
           '1e300f', '0.5f', '3f', '1e18', '1e19', '1e-18', '1e-19', '12.50', '0.0', '000', '007', '1_000', '1_0.5_0', '9007199254740993', '9223372036854775807', '1.25E+2']
    for i in range(3000):
        k = R.randrange(6)
        if k == 0:
            out.append('0x%x' % R.getrandbits(R.randrange(1, 64)))
        elif k == 1:
            out.append(dec().lstrip('-'))
        elif k == 2:
            out.append(repr(abs(float(dec()))).replace('e', 'e') + 'f')
        elif k == 3:
            out.append('%s.%se%d' % (digits(R.randrange(1, 4)), digits(R.randrange(1, 6)), R.randrange(-8, 9)))
        elif k == 4:
            out.append('%s.%se%df' % (digits(R.randrange(1, 4)), digits(R.randrange(1, 12)), R.randrange(-300, 300)))
        else:
            out.append(digits(R.randrange(1, 19)))
    return out


def held(t):
    """whether a literal is one Haro holds: an integer of 64 bits, a decimal of 64 bits of digits and 18 places, any float"""
    if '_' in t and '.' in t and t[-1] not in 'fF' and 'e' not in t.lower():
        return False
    t = t.replace('_', '')
    if t.lower().startswith('0x'):
        return int(t, 16) < 2 ** 63
    if t[-1] in 'fF':
        return True
    m, _, e = t.lower().partition('e')
    e = int(e or 0)
    whole, _, part = m.partition('.')
    n, places = int(whole + part), len(part) - e
    if '.' not in m and e >= 0:
        return n * 10 ** e < 2 ** 63
    if places < 1:
        n, places = n * 10 ** (1 - places), 1
    return n < 2 ** 63 and places <= 18


def ask(cmd):
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, env=dict(os.environ, HARO_NOIMAGE='1'), timeout=600)
    return r.returncode, r.stdout.replace(b'\r\n', b'\n').decode('utf-8', 'replace').split('\n'), r.stderr.decode('utf-8', 'replace')


def compare(what, asked, want, got):
    bad = [(a, w, g) for a, w, g in zip(asked, want, got) if w != g]
    if len(want) != len(got):
        print(f'  {what}: {len(want)} lines and {len(got)}')
    for a, w, g in bad[:12]:
        print(f'  {what}: {a}: Zig {w[:120]!r}, Rust {g[:120]!r}')
    return len(bad) + abs(len(want) - len(got))


def main():
    os.makedirs(WORK, exist_ok=True)
    cs, every = cases(), literals()
    ls = [t for t in every if held(t)]
    past = [t for t in every if not held(t)][:40]
    f = os.path.join(WORK, 'numbers.txt')
    with open(f, 'w', encoding='utf-8', newline='\n') as h:
        h.write('\n'.join('%s\n%s\n%s\n%d' % c for c in cs) + '\n')
    p = os.path.join(WORK, 'literals.haro')
    with open(p, 'w', encoding='utf-8', newline='\n') as h:
        h.write(''.join('print %s\n' % t for t in ls))
    lf = os.path.join(WORK, 'literals.txt')
    with open(lf, 'w', encoding='utf-8', newline='\n') as h:
        h.write('\n'.join(ls) + '\n')
    off = 0
    wpast = []
    for t in past:
        with open(p + '.past.haro', 'w', encoding='utf-8', newline='\n') as h:
            h.write('print %s\n' % t)
        said = '\n'.join(ask([ZIG, p + '.past.haro'])[1])
        wpast.append('refused' if 'refused this statement' in said else said)
    if past and set(wpast) != {'refused'}:
        sys.exit('a literal past what Haro holds was not refused: %r' % [z for z in zip(past, wpast) if z[1] != 'refused'][:3])
    ls, lwant_past = ls + past, wpast
    with open(lf, 'w', encoding='utf-8', newline='\n') as h:
        h.write('\n'.join(ls) + '\n')
    rc, want, err = ask([ZIG, os.path.join(HERE, 'numbers.haro'), f])
    rl, lwant, lerr = ask([ZIG, p])
    lwant = lwant[:-1] + lwant_past + ['']
    if rc or rl or len(want) != len(cs) + 1 or len(lwant) != len(ls) + 1:
        sys.exit(f'the Zig program answered {len(want) - 1} of {len(cs)} cases (ending {rc}) and {len(lwant) - 1} of {len(ls)} literals (ending {rl}): {(err + lerr)[-300:]} {lwant[-3:]}')
    if '?' in want:
        sys.exit(f'{want.count("?")} cases asked a question numbers.haro does not know, the first: {cs[want.index("?")]}')
    print(f'the Zig program: {len(cs)} numbers and {len(ls)} literals answered, {sum(w[:1] == "!" for w in want)} and {len(past)} of them refused')
    if '--zig' in sys.argv:
        return
    if '--plant' in sys.argv:
        k = next(i for i, w in enumerate(want) if w[-1:].isdigit() and i > 1000)
        want[k] = want[k][:-1] + str((int(want[k][-1]) + 1) % 10)
    for exe, name in zip(RUST, ('the build', 'the checked build')):
        rc, got, err = ask([exe, 'numbers', f])
        rl, lgot, lerr = ask([exe, 'literals', lf])
        n = compare('numbers', cs, want, got) + compare('literals', ls, lwant, lgot)
        print(f'{name}: {len(cs)} numbers and {len(ls)} literals, {n} answered another way' + (f'; ended with {rc} and {rl}: {(err + lerr)[-300:]}' if rc or rl else ''))
        off += n + (rc != 0) + (rl != 0)
    print('U0 numbers: ' + ('the same' if off == 0 else f'{off} differences'))
    sys.exit(1 if off else 0)


main()
