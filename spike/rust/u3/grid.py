"""The programs U3's comparison writes itself (doc/RUST.md, U3): each built-in called with values of every type at each argument, each
operator between every two values, reads and writes by index, loops, and the errors nothing catches -- in a `.haro` file and in a `.ring` one.

A program prints, before each call, which values it is about to take, and flushes: when the Zig program dies on a call, the last line says
which, and the comparison leaves that call out by name (running.py, `--gather`)."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))

# ---- the values, one of each kind that a built-in or an operator tells apart. `few` are those a call of three arguments takes
VALUES = [  # (.haro, .ring, few)
    ('0', '0', 1), ('1', '1', 2), ('-1', '-1', 0), ('3', '3', 1), ('65', '65', 0), ('4294967296', '4294967296', 0),
    ('9007199254740993', '9007199254740993', 0), ('2.5', '2.5', 1), ('-0.5', '-0.5', 0), ('3.0', '3.0', 0), ('2.5f', '2.25', 1),
    ('2.0f', '1/3', 0), ('1e300f', '12345678901.5', 0), ('""', '""', 0), ('"a"', '"a"', 2), ('"abc"', '"abc"', 2), ('"12"', '"12"', 1),
    ('"0x1F"', '"0x1F"', 0), ('" 7.50 "', '" 7.50 "', 0), ('"Hello World, hello"', '"Hello World, hello"', 1),
    ('"15/03/2024"', '"15/03/2024"', 0), ('true', 'true', 1), ('false', 'false', 0), ('[]', '[]', 0), ('[1, 2, 3]', '[1, 2, 3]', 2),
    ('["b", "a", 2, "b"]', '["b", "a", 2, "b"]', 0), ('[["k", 1], ["a", "x"]]', '[["k", 1], ["a", "x"]]', 1),
    ('["k": 1, "a": "x"]', '[:k = 1, :a = "x"]', 1), ('new Point', 'new Point', 1), ('Pair("p", 2)', 'new Other', 0), ('func(pxOne) { return [pxOne, 7] }', '"twice"', 0),
    ('stdout', 'stdout', 0), ('Char(200) + "z" + Char(0)', 'NULL', 1), ('[[1, [2.5, "x"]], [], "y"]', '[[1, [2.5, "x"]], [], "y"]', 0),
    ('"one" + Char(10) + "two" + Char(13) + Char(10) + "three"', '"one" + char(10) + "two" + char(13) + char(10) + "three"', 0),
    ('Way.Up', ':up', 1), ('Caught()', 'Caught()', 0), ('"3"', '"3"', 0), ('"01"', '"01"', 0),
]
N = len(VALUES)
FEW = [i + 1 for i, v in enumerate(VALUES) if v[2]]
FEWEST = [i + 1 for i, v in enumerate(VALUES) if v[2] == 2]

HARO_HEAD = '''func Show(xIt)
	if IsPointer(xIt)
		print "a handle"
		return
	end
	print Type(xIt)
	print xIt
end
func Say(tWhat)
	FWrite(stdout, tWhat + " ")
	FFlush(stdout)
end
class Thing
	nZ = 7
	def Name
		return "a thing"
	end
end
class Point from Thing
	nX = 1
	tName = "pt"
	def Show
		print "x is " + String(nX)
	end
	def Plus(nMore)
		nX = nX + nMore
		return nX
	end
end
record Pair
	tLeft
	iRight
end
choice Way
	Up
	Down
end
func Twice(xIt)
	return [xIt, xIt]
end
func Perhaps(xIt) maybe
	if IsNumber(xIt)
		return none
	end
	return xIt
end
func Caught
	try
		Raise("an error of ours")
	catch eIt
		return eIt
	end
end
'''
RING_HEAD = '''func Show x
	if isPointer(x)
		? "a handle"
		return
	ok
	? type(x)
	? x
func Say cWhat
	fwrite(stdout, cWhat + " ")
	fflush(stdout)
class Thing
	nZ = 7
	func Name
		return "a thing"
class Point from Thing
	nX = 1
	tName = "pt"
	func Show
		? "x is " + nX
	func Plus nMore
		nX += nMore
		return nX
class Other
	aIn = [1, "x"]
	func operator cOp, v
		? "op " + cOp
		return 5
'''
RING_FUNCS = '''func Twice x
	return [x, x]
func Caught
	try
		raise("an error of ours")
	catch
		return cCatchError
	done
'''


def table():
    """(name in a .haro file, name in a .ring file, how many arguments, whether a .haro file alone has it) of every built-in"""
    t = open(os.path.join(ROOT, 'vm', 'rust', 'src', 'builtin.rs'), encoding='utf-8').read()
    called = re.findall(r'\("(\w+)", B::(\w+), (\d)\)', t)
    spelled = dict(re.findall(r'\("(\w+)", "(\w+)"\)', t[t.index('pub const SPELLED'):]))
    names = re.findall(r'"(\w+)"', t[t.index('pub const NAMES'):t.index('/// How a `.haro` file spells')])
    out = {}
    for low, _, n in called:
        out[(low.lower(), int(n))] = 1
    of_haro = {low.lower() for low, _, _ in called}
    for low in names:
        if low not in of_haro:
            for n in ((1, 2, 3) if low in MADE else (0,)):
                out.setdefault((low, n), 1)
    return [(spelled.get(low, low), low, n) for low, n in sorted(out)]


# the names the compiler makes an instruction of; any other that is no built-in of haro's is a name it answers by saying so
MADE = ['add', 'classname', 'del', 'insert', 'isglobal', 'len', 'parentclassname', 'raise', 'substr']
# what ends the program, waits for someone, starts another program, or answers something else each time: asked by programs written by hand
APART = set('''bye shutdown system syssleep give input getchar clock clockspersecond date time timelist random randomize srandom tempname tempfile
uptime tui_init tui_key tui_size tui_done web_serve web_wait web_done web_bye chdir dir currentdir exefilename exefolder filename fopen freopen
sysset sysunset sysget objectid murmur3hash nofprocessors callgc callgarbagecollector cfunctions ringvm_cfunctionslist ringvm_memorylist varptr
variablepointer ring_give ringvm_give prevfilename loadlib nullpointer nullptr getpathtype rename remove write makedir read lines
admitfile admitcode replacefile replacecode releasefile releasecode admitapp replaceapp admitstart admitstate admitfinish eval perror'''.split())


def has(low):
    """whether haro has a built-in of this name"""
    if not HAS:
        t = open(os.path.join(ROOT, 'vm', 'rust', 'src', 'builtin.rs'), encoding='utf-8').read()
        HAS.update(x.lower() for x in re.findall(r'\("(\w+)", B::', t))
    return low in HAS


HAS = set()


def values(haro):
    if haro:
        rows = ''.join('\tcase %d\n\t\treturn %s\n' % (i + 1, v[0]) for i, v in enumerate(VALUES))
        return 'func Val(iWhich)\n\tswitch iWhich\n' + rows + '\tend\n\treturn 0\nend\n'
    rows = ''.join('\ton %d\n\t\treturn %s\n' % (i + 1, v[1]) for i, v in enumerate(VALUES))
    return 'func Val nWhich\n\tswitch nWhich\n' + rows + '\toff\n'


def program(haro, arity, body, skips=(), shown=True, only=None):
    """`body`: the lines asked, with {A} {B} {C} {D} where the values stand and xIt the answer to show; `only`: one call and no other"""
    pick = [[v] for v in only] if only else {0: [], 1: [range(1, N + 1)], 2: [range(1, N + 1)] * 2, 3: [FEW] * 3, 4: [FEWEST] * 4}[arity]
    names = 'ABCD'[:arity]
    out, tab = [], ''
    lists = {n: p for n, p in zip(names, pick)}
    cond = lambda s: ' and '.join('i%s = %d' % (n, v) for n, v in zip(names, s))
    eq = {'open': '', 'end': 'end' if haro else 'next', 'fi': 'end' if haro else 'ok'}
    for n, p in lists.items():
        if only:
            out.append('i%s = %d' % (n, p[0]))
            continue
        if isinstance(p, range):
            out.append(tab + 'for i%s = 1 to %d' % (n, N))
        else:
            out.append(tab + 'for k%s = 1 to %d' % (n, len(p)) if not haro else tab + 'for i%sAt = 1 to %d' % (n, len(p)))
            out.append(tab + '\ti%s = %s[%s]' % (n, 'vFew' if arity == 3 else 'vFewest', 'i%sAt' % n if haro else 'k%s' % n))
        tab += '\t'
    for s in skips:
        out.append(tab + 'if ' + cond(s))
        out.append(tab + '\tloop' + '')
        out.append(tab + eq['fi'])
    ids = ' + " " + '.join('String(i%s)' % n if haro else 'i%s' % n for n in names) or '"."'
    out.append(tab + 'Say(%s)' % (ids if haro else '"" + ' + ids))
    out.append(tab + 'Ask(%s)' % ', '.join('i' + n for n in names))
    for i in range(0 if only else arity):
        tab = tab[:-1]
        out.append(tab + eq['end'])
    params = ', '.join('i' + n for n in names)
    lines = [l.format(**{n: 'Val(i%s)' % n for n in names}, **{'lb': '{', 'rb': '}'}) for l in body]
    if haro:
        ask = ['func Ask(%s)' % params if params else 'func Ask', '\ttry'] + ['\t\t' + l for l in lines] + (['\t\tShow(xIt)'] if shown else []) \
            + ['\tcatch eIt', '\t\tprint eIt.Message()', '\tend', 'end']
        top = ['vFew = [%s]' % ', '.join(map(str, FEW))] * (arity == 3) + ['vFewest = [%s]' % ', '.join(map(str, FEWEST))] * (arity == 4)
        return '\n'.join(top + out + ask) + '\n' + values(True) + HARO_HEAD
    ask = ['func Ask %s' % params, '\ttry'] + ['\t\t' + l for l in lines] + (['\t\tShow(xIt)'] if shown else []) + ['\tcatch', '\t\t? cCatchError', '\tdone']
    top = ['vFew = [%s]' % ', '.join(map(str, FEW))] * (arity == 3) + ['vFewest = [%s]' % ', '.join(map(str, FEWEST))] * (arity == 4)
    return '\n'.join(top + out + ask) + '\n' + values(False) + RING_FUNCS + RING_HEAD


def asked():
    """name -> (.haro?, arity, the lines asked, whether xIt is shown)"""
    out = {}
    absent = [(spelled, low) for spelled, low, n in table() if n == 0 and low not in APART and low not in MADE and not has(low)]
    for ext, haro in (('.haro', True), ('.ring', False)):
        out['absent' + ext] = (haro, 0, sum((['try', '\tprint %s(1)' % s, 'catch eIt', '\tprint eIt.Message()', 'end'] if haro else
                                             ['try', '\t? %s(1)' % low, 'catch', '\t? cCatchError', 'done'] for s, low in absent), []) + ['xIt = 0'], True)
    for spelled, low, n in table():
        if low in APART or n == 0 and not has(low):
            continue
        args = ', '.join('{%s}' % c for c in 'ABCD'[:n])
        # a list, a map or an object that a built-in writes into is held by a name, and shown after
        body = lambda name: ['xHeld = {A}', 'xIt = %s(%s)' % (name, args.replace('{A}', 'xHeld')), 'Show(xHeld)'] if n else ['xIt = %s()' % name]
        out['b-%s-%d.haro' % (low, n)] = (True, n, body(spelled), True)
        out['b-%s-%d.ring' % (low, n)] = (False, n, body(low), True)
    for n in (2, 3):  # a statement of its own, whose answer nobody reads: the compiler writes another instruction
        for spelled, low in (('Add', 'add'), ('Del', 'del'), ('Insert', 'insert'), ('SetAttribute', 'setattribute'), ('AddAttribute', 'addattribute')):
            args = ', '.join(['xHeld', '{B}', '{C}'][:n])
            out['s-%s-%d.haro' % (low, n)] = (True, n, ['xHeld = {A}', '%s(%s)' % (spelled, args), 'Show(xHeld)'], False)
            out['s-%s-%d.ring' % (low, n)] = (False, n, ['xHeld = {A}', '%s(%s)' % (low, args), 'Show(xHeld)'], False)
    ops = {'add': '+', 'sub': '-', 'mul': '*', 'div': '/', 'mod': '%', 'band': '&', 'bor': '|', 'bxor': '^', 'shl': '<<', 'shr': '>>', 'eq': '=', 'ne': '!=',
           'lt': '<', 'le': '<=', 'gt': '>', 'ge': '>=', 'and': 'and', 'or': 'or'}
    for k, op in ops.items():
        for ext, haro in (('.haro', True), ('.ring', False)):
            end = 'end' if haro else 'ok'
            tell = lambda t: ('print "%s"' if haro else '? "%s"') % t
            out['o-%s%s' % (k, ext)] = (haro, 2, ['xA = {A}', 'xB = {B}', 'xIt = xA %s xB' % op], True)
            out['v-%s%s' % (k, ext)] = (haro, 2, ['xIt = [{A} %s {B}, 1]' % op], True)
            if op in ('=', '!=', '<', '<=', '>', '>=', 'and', 'or'):
                neg = 'not ' if haro else 'not '
                out['j-%s%s' % (k, ext)] = (haro, 2, ['xA = {A}', 'xB = {B}', 'if xA %s xB' % op, '\t' + tell('yes'), 'else', '\t' + tell('no'), end,
                                                    'if %s(xA %s xB)' % (neg, op), '\t' + tell('yes'), 'else', '\t' + tell('no'), end], False)
            elif op in ('+', '-', '*', '/', '%'):
                out['w-%s%s' % (k, ext)] = (haro, 2, ['xA = {A}', 'xA %s= {B}' % op, 'xIt = xA'], True)
                for j, c in enumerate(('1', '3', '0', '2.5', '"t"')):
                    out['c-%s-%d%s' % (k, j, ext)] = (haro, 1, ['xA = {A}', 'xIt = xA %s %s' % (op, c)], True)
                    out['k-%s-%d%s' % (k, j, ext)] = (haro, 1, ['xIt = %s %s {A}' % (c, op)], True)
    for ext, haro in (('.haro', True), ('.ring', False)):
        end, nxt = ('end', 'end') if haro else ('ok', 'next')
        P = 'print ' if haro else '? '
        S = 'String(%s)' if haro else '%s'
        one = {
            'neg': ['xIt = -{A}'], 'not': ['xIt = not {A}'], 'inc': ['xA = {A}', 'xA++', 'xIt = xA'], 'dec': ['xA = {A}', 'xA--', 'xIt = xA'],
            'say': [P + '{A}', 'xIt = 0'], 'len': ['xIt = Len({A})' if haro else 'xIt = len({A})'], 'copy': ['xA = {A}', 'xIt = xA', 'xA = 0'],
            'each': ['nOf = 0', 'for xOne in {A}', '\tShow(xOne)', '\tnOf++', '\tif nOf > 4', '\t\texit', '\t' + end, nxt, 'xIt = nOf'],
            'while': ['nOf = 0', 'while {A}', '\tnOf++', '\tif nOf > 2', '\t\texit', '\t' + end, 'end', 'xIt = nOf'],
            'method': ['xA = {A}', 'xIt = xA.Name()'], 'show': ['xA = {A}', 'xA.Show()', 'xIt = 0'], 'plus': ['xA = {A}', 'xIt = xA.Plus(2)'],
            'attr': ['xA = {A}', 'xIt = xA.nX'], 'attrset': ['xA = {A}', 'xA.nX = 9', 'xIt = xA'], 'noattr': ['xA = {A}', 'xIt = xA.nNone'],
            'nomethod': ['xA = {A}', 'xIt = xA.Nothing()'], 'raise': ['raise({A})' if not haro else 'Raise({A})', 'xIt = 0'],
            'classname': ['xA = {A}', 'xIt = ClassName(xA)' if haro else 'xIt = classname(xA)'],
            'parent': ['xA = {A}', 'xIt = ParentClassName(xA)' if haro else 'xIt = parentclassname(xA)'],
            'call': ['xA = {A}', 'xIt = call xA(5)' if not haro else 'xIt = call xA(5)'], 'switch': ['xIt = 0', 'switch {A}'] + sum(
                ([('case ' if haro else 'on ') + v, '\txIt = "%s"' % n] for n, v in (('one', '1'), ('a', '"a"'), ('twelve', '"12"'), ('half', '2.5'))), []) + ['end' if haro else 'off'],
        }
        if haro:
            one.update({'else': ['xIt = Perhaps({A}) else 5'], 'letter-i': ['iA = {A}', 'xIt = iA'], 'letter-n': ['nA = {A}', 'xIt = nA'], 'letter-t': ['tA = {A}', 'xIt = tA'],
                        'letter-v': ['vA = {A}', 'xIt = vA'], 'letter-m': ['mA = {A}', 'xIt = mA'], 'letter-b': ['bA = {A}', 'xIt = bA'], 'letter-d': ['dA = {A}', 'xIt = dA'],
                        'letter-f': ['fA = {A}', 'xIt = fA'], 'letter-o': ['oA = {A}', 'xIt = oA'], 'letter-r': ['rA = {A}', 'xIt = rA'], 'letter-h': ['hA = {A}', 'xIt = 0'],
                        'letter-e': ['eA = {A}', 'xIt = eA'], 'letter-s': ['sA = {A}', 'xIt = sA'], 'letter-k': ['kA = {A}', 'xIt = kA'], 'letter-vi': ['viA = {A}', 'xIt = viA'],
                        'letter-vt': ['vtA = {A}', 'xIt = vtA'], 'field': ['xA = {A}', 'xIt = xA.tLeft'], 'fieldset': ['xA = {A}', 'xA.iRight = 5', 'xIt = xA'],
                        'message': ['xA = {A}', 'xIt = [xA.Message(), xA.Code()]'], 'using': ['using oA = {A}', '\tprint "in"', 'end', 'xIt = 0'],
                        'named': ['xIt = Way.Named({A}) else "no way"'], 'textof': ['xIt = Text({A})']})
        else:
            one.update({'braces': ['xA = {A}', 'xA {lb} nX = 5 {rb}', 'xIt = xA'], 'null': ['xA = {A}', 'if xA = NULL', '\t? "null"', 'ok', 'xIt = 0'],
                        'string': ['xIt = "" + {A}'], 'from': ['xIt = 5 + {A}']})
        for k, body in one.items():
            out['e-%s%s' % (k, ext)] = (haro, 1, body, True)
        two = {
            'get': ['xA = {A}', 'xIt = xA[{B}]'], 'getval': ['xIt = Val(iA)[{B}]'], 'to': ['nOf = 0', 'for nAt = {A} to {B}', '\tShow(nAt)', '\tnOf++', '\tif nOf > 3', '\t\texit', '\t' + end, nxt, 'xIt = nOf'],
            'step': ['nOf = 0', 'for nAt = 5 to {A} step {B}', '\tShow(nAt)', '\tnOf++', '\tif nOf > 3', '\t\texit', '\t' + end, nxt, 'xIt = nOf'],
            'push': ['xA = {A}', 'xA + {B}', 'xIt = xA'] if not haro else ['xA = {A}', 'xA += {B}', 'xIt = xA'], 'plusval': ['xA = {A}', 'xIt = xA.Plus({B})'],
            'append': ['xA = {A}', 'for iAt = 1 to 3', '\txA = xA + {B}', nxt, 'xIt = xA'], 'attrval': ['xA = {A}', 'xA.nX = {B}', 'xIt = xA'],
        }
        if not haro:
            two['range'] = ['nA = {A}', 'nB = {B}', 'if isNumber(nA) and isNumber(nB) and fabs(nB - nA) > 1000', '\txIt = "long"', 'else', '\txIt = nA : nB', 'ok']
            two['in'] = ['xIt = find({B}, {A})']
        for k, body in two.items():
            out['e-%s%s' % (k, ext)] = (haro, 2, body, True)
        out['e-set' + ext] = (haro, 3, ['xA = {A}', 'xA[{B}] = {C}', 'xIt = xA'], True)
        out['e-setin' + ext] = (haro, 3, ['xA = [1, {A}, "z"]', 'xA[2][{B}] = {C}', 'xIt = xA'], True)
        out['e-setop' + ext] = (haro, 3, ['xA = {A}', 'xA[{B}] += {C}', 'xIt = xA'], True)
        out['e-getin' + ext] = (haro, 3, ['xA = [{A}, 5]', 'xIt = xA[1][{B}][{C}]'], True)
    return out


MAP = 1 + [v[0] for v in VALUES].index('["k": 1, "a": "x"]')


def broken(name, arity):
    """An item put into a map as into a list: haro v0.103 writes it where a name and its value stand, and the map answers what lies in memory
    or stops the program (HF-216). And an object raised as an error in a .ring file is let go twice, so what comes after it stops. Such a call
    is left out of the comparison whatever it answers, and asked by cases of its own."""
    if re.fullmatch(r'(b-raise-1|e-raise)\.ring', name):
        return [(i + 1,) for i, v in enumerate(VALUES) if v[1].startswith('new ')]
    if not re.fullmatch(r'(b|s|c|o|v|w|k|e)-(add|insert|append|push)(-\d)?\.haro', name):
        return []
    rest = {1: [()], 2: [(b,) for b in range(1, N + 1)], 3: [(b, c) for b in FEW for c in FEW]}[arity]
    return [(MAP,) + r for r in rest]


# ---- an error nothing catches: what the program prints, and how it ends
RAISING = {
    'zero': 'xR = 1 / nNil', 'unset': 'xR = nNowhere + 1', 'index': 'xR = vOne[9]', 'type': 'xR = Left(5, 2)', 'nofunc': 'xR = NoSuch(1)', 'nomethod': 'oP.NoSuch()',
    'noattr': 'xR = oP.nNoSuch', 'noclass': 'xR = new NoSuch', 'raised': 'Raise("said here")', 'few': 'xR = Take()', 'many': 'xR = Take(1, 2)', 'deep': 'xR = Deep(1)',
    'sort': 'xR = Sort(5)', 'number': 'xR = Number("abc")', 'mixed': 'xR = [] - 1', 'negative': 'xR = Sqrt(-1)', 'method': 'oP.Bad()', 'eval': 'Eval("xQ = 1 / 0")',
    'evalsyntax': 'Eval("xQ = = 1")', 'evalfunc': 'Eval("xQ = Deep(1)")', 'del': 'Del(vOne, 9)', 'insert': 'Insert(vOne, 9, 1)', 'sub': 'xR = SubStr("abc", [])',
}


def uncaught():
    """where: at the top, in a function two calls down, in a method, in a file the program loads"""
    out = {}
    for ext, haro in (('.haro', True), ('.ring', False)):
        for k, line in RAISING.items():
            fn = (lambda n, p, b: 'func %s%s\n%s\nend\n' % (n, '(%s)' % p if p else '', b)) if haro else (lambda n, p, b: 'func %s %s\n%s\n' % (n, p, b))
            set_ = '\tnNil = 0\n\tvOne = [1, 2]\n\toP = new Bad\n'
            cls = 'class Bad\n\tnIn = 1\n\t%s Bad\n\t\txR = 1 / (nIn - 1)\n%s' % ('def' if haro else 'func', '\tend\nend\n' if haro else '')
            rest = fn('Take', 'xIt', '\treturn xIt') + fn('Deep', 'iN', '\treturn Deep(iN + 1) + 1')
            p = 'print' if haro else '?'
            out['u-top-%s%s' % (k, ext)] = {'main' + ext: '%s "before"\n' % p + set_.replace('\t', '') + line + '\n%s "after"\n' % p + rest + cls}
            out['u-func-%s%s' % (k, ext)] = {'main' + ext: '%s "before"\nOne()\n%s "after"\n' % (p, p) + fn('One', '', '\tTwo(5)') + fn('Two', 'iN', set_ + '\t' + line) + rest + cls}
            meth = 'class Asked\n\t%s Run\n%s\t\t%s\n%s' % ('def' if haro else 'func', set_.replace('\t', '\t\t'), line, '\tend\nend\n' if haro else '')
            out['u-method-%s%s' % (k, ext)] = {'main' + ext: 'load "part%s"\n%s "before"\noA = new Asked\noA.Run()\n%s "after"\n' % (ext, p, p), 'part' + ext: rest + cls + meth}
            top = '%s "before"\n' % p + set_.replace('\t', '') + 'try\n\ttry\n\t\t' + line + '\n\tcatch%s\n\t\tRaise%s\n\t%s\ncatch%s\n\t%s %s\n%s\n' % (
                (' eIn', '("again")', 'end', ' eOut', p, 'eOut.Message()', 'end') if haro else ('', '("again")', 'done', '', p, 'cCatchError', 'done'))
            out['u-again-%s%s' % (k, ext)] = {'main' + ext: top + line + '\n' + rest + cls}
    return out


if __name__ == '__main__':
    a = asked()
    print(len(a), 'programs asked,', len(uncaught()), 'uncaught;', N, 'values,', len(FEW), 'in a call of three,', len(FEWEST), 'in one of four')
