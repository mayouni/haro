"""S0 of doc/SYMBOLS.md (D111): every use of `:` in the .haro files of every repository of this machine that tracks them, counted from
the PARSE TREE (`haro twin --old <file>`), by the job its place in the tree gives it.

Each repository is read at one stated commit (origin/main where there is one, else HEAD): its .haro files are written, byte for byte,
under runtime/s0/<repository>/ and parsed from there, one process per file, one file at a time (a corpus sweep is a heavy job: run it
alone). A declaration (first word DEFINE) is not code and is counted apart; so is a file whose tree holds an ERROR node or whose
parse printed none, by name.

  python -I study/symbols/count_tree.py HARO.exe OUT.txt [repository ...]

The empty map `[:]` is counted from the text (comments and texts blanked): the tree prints its two brackets and no colon.

The jobs of a symbol, by its parent node:
  KEY_READ     v[:name]                    the index of a subscript
  PAIR_KEY     [:id, 7]                    the first of exactly two items, the second not a symbol
  PAIR_OR_SET  [:kind, :slow]              the first or second of exactly two items, both symbols: a pair or a set, the tree cannot say
  LIST_ITEM    [:a, :b, :c]                any other item of a list
  MAP_KEY      [:id: 7]                    a key in a map literal
  CASE         case :slow
  NAMED_TEST   pxIn[1] = :In               compared with the first item of a parameter, or with Item(1)
  COMPARED     tMode = :slow               any other = or !=
  ASSIGNED     tMode = :slow               the value of an assignment
  ARGUMENT     F(:Upper)                   an argument of a call
  RETURNED     return :none
  PAIR_FORM    :key = value                the pair form, which a .haro file refuses
  OTHER        anything else, by its parent's name

And the size of rung S1's work: NAMED_GIVEN is a two-item list opening with a symbol and given straight to a call (`F([:With, "b"])`);
a HELPER is a function whose own name holds NamedParam (StzIsWithOrByNamedParamList); a function ACCEPTS a named parameter when it is
no helper and it calls one, or holds a NAMED_TEST itself.
"""
import collections
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import count_symbols as text_count

LINE = re.compile(r"^( *)(?:([a-z_]+): )?(\"(?:[^\"]|\"(?= \d))*\"|[A-Za-z_]+) (\d+)\.\.(\d+)(?: '(.*)')?$")
JOBS = ['KEY_READ', 'PAIR_KEY', 'PAIR_OR_SET', 'LIST_ITEM', 'MAP_KEY', 'CASE', 'NAMED_TEST', 'COMPARED', 'ASSIGNED', 'ARGUMENT',
        'RETURNED', 'PAIR_FORM', 'OTHER']


class Node:
    __slots__ = ('depth', 'field', 'kind', 'text', 'kids', 'up')

    def __init__(self, depth, field, kind, text, up):
        self.depth, self.field, self.kind, self.text, self.up, self.kids = depth, field, kind, text, up, []


def read_tree(out):
    top = Node(-1, None, 'top', None, None)
    last = top
    n = 0
    for line in out.split('\n'):
        m = LINE.match(line)
        if not m:
            continue
        n += 1
        d = len(m.group(1))
        while last.depth >= d:
            last = last.up
        node = Node(d, m.group(2), m.group(3), m.group(6), last)
        last.kids.append(node)
        last = node
    return top, n


def walk(node):
    stack = [node]
    while stack:
        x = stack.pop()
        yield x
        stack.extend(reversed(x.kids))


def leaf(node):
    """the text of a node that is one name or one number, else ''"""
    while node.text is None and len(node.kids) == 1:
        node = node.kids[0]
    return node.text or ''


def first_item(node):
    """pxIn[1], or a call of Item(1) on any receiver"""
    if node.kind == 'subscript_expression':
        named = [k for k in node.kids if not k.kind.startswith('"')]
        return len(named) == 2 and leaf(named[0]).lower().lstrip('_').startswith('p') and leaf(named[1]) == '1'
    if 'call' in node.kind:
        args = [k for k in walk(node) if k.kind == 'arguments']
        words = [k.text.lower() for k in walk(node) if k.kind == 'identifier' and k.text]
        return bool(args) and 'item' in words and [leaf(k) for k in args[-1].kids] == ['1']
    return False


def items_of(lst):
    """the items of a list literal, each with the separator after it"""
    items, seps = [], []
    for k in lst.kids:
        if k.kind in ('"["', '"]"') or k.kind == 'comment':
            continue
        if k.text in (',', ':') and k.kind.startswith('"'):
            seps.append(k.text)
        else:
            items.append(k)
    return items, seps


def job(sym):
    up = sym.up
    if up.kind == 'subscript_expression':
        return 'KEY_READ' if up.kids[0] is not sym else 'OTHER'
    if up.kind == 'list_literal':
        items, seps = items_of(up)
        at = next(i for i, k in enumerate(items) if k is sym)
        if ':' in seps:
            return 'MAP_KEY' if at % 2 == 0 else 'LIST_ITEM'
        if len(items) == 2:
            if items[0].kind == items[1].kind == 'symbol':
                return 'PAIR_OR_SET'
            return 'PAIR_KEY' if at == 0 else 'LIST_ITEM'
        return 'LIST_ITEM'
    if up.kind in ('case_values', 'case_clause'):
        return 'CASE'
    if up.kind == 'arguments':
        return 'ARGUMENT'
    if up.kind == 'return_statement':
        return 'RETURNED'
    if up.kind == 'assignment_expression':
        return 'ASSIGNED' if up.kids[0] is not sym else 'PAIR_FORM'
    if up.kind == 'binary_expression':
        ops = [k.text for k in up.kids if k.kind.startswith('"')]
        if any(o in ('=', '!=', '==') for o in ops):
            other = [k for k in up.kids if k is not sym and not k.kind.startswith('"')]
            return 'NAMED_TEST' if other and first_item(other[0]) else 'COMPARED'
    if 'pair' in up.kind:
        return 'PAIR_FORM'
    return 'OTHER'


def inside(node):
    """the function or method a node stands in"""
    while node is not None and node.kind != 'function_definition':
        node = node.up
    return node


HELPER = re.compile(r'NamedParam', re.I)


def name_of(fn):
    return next((leaf(q) for q in fn.kids if q.field == 'name'), '?') if fn else '(top)'


def callee(args):
    up = args.up
    names = []
    for k in up.kids:
        if k is args:
            break
        names += [x.text for x in walk(k) if x.kind == 'identifier' and x.text]
    return names[-1] if names else '(none)'


def files_at(name, dst):
    repo = f'{text_count.ROOT}/{name}'
    ref, _ = text_count.ref_of(repo)
    sha = subprocess.run(['git', '-C', repo, 'rev-parse', '--short', ref], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(['git', '-C', repo, 'ls-tree', '-r', '-z', '--name-only', sha], capture_output=True)
    names = [p for p in r.stdout.decode('utf-8').split('\0') if p.endswith('.haro')]
    r = subprocess.run(['git', '-C', repo, 'cat-file', '--batch'], capture_output=True,
                       input=''.join(f'{sha}:{p}\n' for p in names).encode('utf-8'))
    got, at = [], 0
    for p in names:
        end = r.stdout.index(b'\n', at)
        size = int(r.stdout[at:end].split()[-1])
        body = r.stdout[end + 1:end + 1 + size]
        at = end + 1 + size + 1
        f = os.path.join(dst, name, p.replace('/', os.sep))
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, 'wb') as h:
            h.write(body)
        got.append((p, f, body.decode('utf-8', 'replace')))
    return ref, sha, got


def main():
    exe, out_path = os.path.abspath(sys.argv[1]), sys.argv[2]
    repos = sys.argv[3:] or text_count.REPOS
    dst = os.path.join(ROOT, 'runtime', 's0')
    out = open(out_path, 'w', encoding='utf-8', newline='\n')

    def say(s=''):
        out.write(s + '\n')
        out.flush()

    total, colon = collections.Counter(), collections.Counter()
    others, callees, words = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    tested, declared, unread, differ = collections.Counter(), [], [], []
    given, helper_calls, accepts, helpers = 0, 0, collections.Counter(), set()
    say('S0, doc/SYMBOLS.md (D111): every `:` of a .haro file, from the parse tree (haro twin --old)')
    say()
    for name in repos:
        ref, sha, got = files_at(name, dst)
        c, k, code = collections.Counter(), collections.Counter(), 0
        for p, f, body in got:
            if re.match(r'\s*(?:(?:#|//|--)[^\n]*\n\s*)*DEFINE\b', body):
                declared.append(f'{name}:{p}')
                continue
            try:
                r = subprocess.run([exe, 'twin', '--old', f], capture_output=True, timeout=300, cwd=os.path.dirname(f))
                top, n = read_tree(r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n'))
            except subprocess.TimeoutExpired:
                n = 0
            if n == 0:
                unread.append(f'{name}:{p}')
                continue
            code += 1
            here = 0
            for x in walk(top):
                if x.kind == 'ERROR':
                    unread.append(f'{name}:{p} (an ERROR node; what the tree holds is counted)')
                    break
            for x in walk(top):
                if x.kind == 'symbol':
                    here += 1
                    j = job(x)
                    c[j] += 1
                    word = leaf(x.kids[-1]).lower() if x.kids else ''
                    words[j][word] += 1
                    if j in ('PAIR_KEY', 'PAIR_OR_SET') and x.up.up.kind == 'arguments' and items_of(x.up)[0][0] is x:
                        given += 1
                    if j == 'OTHER':
                        others[x.up.kind] += 1
                    elif j == 'ARGUMENT':
                        callees[callee(x.up)] += 1
                    elif j == 'NAMED_TEST':
                        fn = inside(x)
                        nm = name_of(fn)
                        tested[(name, p, nm)] += 1
                        if HELPER.search(nm):
                            helpers.add(nm.lower())
                        else:
                            accepts[(name, p, id(fn))] += 1
                elif x.kind == 'identifier' and x.text and HELPER.search(x.text) and x.field != 'name':
                    fn = inside(x)
                    if not HELPER.search(name_of(fn)):
                        helper_calls += 1
                        accepts[(name, p, id(fn))] += 1
                elif x.kind == 'binary_expression' and any(q.text == ':' and q.kind == '":"' for q in x.kids):
                    k['range in a for' if x.up.kind == 'for_statement' else 'range elsewhere'] += 1
                elif x.kind == 'class_parent':
                    k['parent ' + (x.kids[0].text or '?')] += 1
                elif x.kind == 'list_literal' and ':' in items_of(x)[1]:
                    k['map literal'] += 1
            k['empty map [:]'] += sum(len(re.findall(r'\[\s*:\s*\]', text_count.blank(ln))) for ln in body.split('\n'))
            seen = sum(len(text_count.SYM.findall(text_count.blank(ln))) for ln in body.split('\n'))
            if seen != here:
                differ.append((abs(seen - here), f'{name}:{p} tree {here}, text {seen}'))
        total += c
        colon += k
        say(f'{name} at {ref} {sha}: {len(got)} .haro files, {code} parsed')
        say('  symbols ' + str(sum(c.values())) + ': ' + ', '.join(f'{j} {c[j]}' for j in JOBS if c[j]))
        say('  other colons: ' + (', '.join(f'{a} {b}' for a, b in sorted(k.items())) or 'none'))
    say()
    say(f'ALL symbols {sum(total.values())}')
    for j in JOBS:
        top5 = ', '.join(f'{w} {n}' for w, n in words[j].most_common(8))
        say(f'  {j:12} {total[j]:>6}   {len(words[j])} distinct words; {top5}')
    say('ALL other colons: ' + ', '.join(f'{a} {b}' for a, b in sorted(colon.items())))
    say('OTHER, by parent node: ' + ', '.join(f'{a} {b}' for a, b in others.most_common()))
    say('ARGUMENT, by the function called: ' + ', '.join(f'{a} {b}' for a, b in callees.most_common(25)))
    say(f'NAMED_TEST stands in {len(tested)} functions of {len({(a, b) for a, b, _ in tested})} files; '
        f'most: ' + ', '.join(f'{fn} {n}' for (_, _, fn), n in tested.most_common(8)))
    say(f'S1: {len(helpers)} helper functions hold a NAMED_TEST; {helper_calls} calls of a helper; {len(accepts)} functions of '
        f'{len({(a, b) for a, b, _ in accepts})} files accept a named parameter; {given} pairs opening with a symbol given to a call')
    files = collections.Counter((a, b) for a, b, _ in accepts)
    say('  most: ' + ', '.join(f'{b.rsplit("/", 1)[-1]} {n}' for (_, b), n in files.most_common(12)))
    say()
    say(f'declarations, not code, counted apart: {len(declared)}')
    say(f'files not read whole: {len(unread)}')
    for u in unread:
        say('  ' + u)
    say(f'files where the text count and the tree count differ: {len(differ)}, by {sum(d for d, _ in differ)} symbols; the largest:')
    for _, s in sorted(differ, reverse=True)[:15]:
        say('  ' + s)
    out.close()


if __name__ == '__main__':
    main()
