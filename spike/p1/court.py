"""HARO-PARSER-01, rung P1 (doc/PARSER.md): Haro's own parser for .haro files, judged by the twin.

  fixtures   each program of spike/p1/fixtures and spike/p1/sugar/cases: `haro twin --own` prints its .tree byte for byte (the tree
             the current pipeline gave, written before the parser), and `haro twin` finds the two parsers the same. A fixture holding
             a cut the compiler mends (f13) is judged by the twin alone: there the own tree has one statement where the .tree has
             the pieces
  corpus     `haro twin` over every .haro file of this machine: Haro's tracked files, Softanza's library at its origin/main (a copy,
             paths.stzlib_main()), and the tracked .haro files of every other repository under the folder that holds this one. A
             worktree (a folder whose name begins with `_`) is a branch of a repository already read, and is named and skipped
  D41        the two builds print the same bytes (the timings on the summary line set aside)

Each file is counted once: same, differs (with its first difference), read with an error by the grammar or refused by the lift's
token pass (both counted apart: the old pipeline gives the compiler no tree to compare there), or unread. The first difference of
each kind -- the path to the node, the two node descriptions -- is printed with its file and line.

  python spike/p1/court.py                 haro and the checked build, as paths.py finds them (HARO_VM, HARO_TWIN)
  python spike/p1/court.py --vm X.exe      one build only
  python spike/p1/court.py --fixtures      the fixtures alone (seconds)
  python spike/p1/court.py --strict        fail on any difference in the corpus, not only in the fixtures
"""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
sys.path.insert(0, ROOT)
ARGS = sys.argv[1:]
VM = os.path.abspath(ARGS[ARGS.index('--vm') + 1]) if '--vm' in ARGS else None
ONLY_FIXTURES = '--fixtures' in ARGS
STRICT = '--strict' in ARGS
sys.argv = [sys.argv[0]]
import paths

WORK = os.path.join(ROOT, 'runtime', 'p1', 'court')
TIMING = re.compile(r'; parse \d+ ms old, \d+ ms own')


def twin(exe, args, cwd):
    env = dict(os.environ)
    env['HARO_NOIMAGE'] = '1'
    env.setdefault('HARO_HOME', SPIKE)   # the forge's folder: a build outside vm/ finds it so
    r = subprocess.run([exe, 'twin'] + args, capture_output=True, cwd=cwd, env=env, timeout=3600)
    return r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')


def fixtures(exe):
    """-> list of failures, each a line."""
    bad = []
    cases = []
    for folder in (os.path.join(HERE, 'fixtures'), os.path.join(HERE, 'sugar', 'cases')):
        for name in sorted(os.listdir(folder)):
            tree = os.path.join(folder, name[:-5] + '.tree')
            if name.endswith('.haro') and os.path.exists(tree):
                cases.append((folder, name, tree))
    for folder, name, tree in cases:
        want = open(tree, encoding='utf-8', newline='').read().replace('\r\n', '\n')
        if os.environ.get('HARO_P1_PLANT') == 'tree' and name == 'f01_tokens.haro':
            want = want.replace('identifier', 'identifer', 1)   # the court's own plant (plants.py): a doctored fixture
        code, cmp = twin(exe, [name], folder)
        mends = re.search(r'unread; (\d+) returns and (\d+) tails', cmp)
        mended = bool(mends and (int(mends.group(1)) or int(mends.group(2))))
        code, got = twin(exe, ['--own', name], folder)
        # a fixture holding a cut the compiler mends prints the own parser's one statement where its .tree has the pieces: the twin
        # judges it (below), node for node where the shapes allow, and the bytes are not asked
        if got != want and not mended:
            gl, wl = got.split('\n'), want.split('\n')
            at = next((i for i in range(min(len(gl), len(wl))) if gl[i] != wl[i]), min(len(gl), len(wl)))
            bad.append('%s: --own differs from its .tree at line %d: got %r, want %r' % (
                name, at + 1, gl[at] if at < len(gl) else '', wl[at] if at < len(wl) else ''))
        code, got = twin(exe, [name], folder)
        if code != 0 or not got.startswith('same '):
            bad.append('%s: the twin does not find the two parsers the same: %s' % (name, got.split('\n')[0]))
    return bad, len(cases)


def corpus_lists():
    """-> [(label, cwd, [relative paths])], and the folders skipped with why."""
    out, skipped = [], []
    tracked = subprocess.run(['git', '-C', ROOT, 'ls-files', '*.haro'], capture_output=True, text=True).stdout.split()
    out.append(('haro', ROOT, tracked))
    lib, sha = paths.stzlib_main()
    if lib is None:
        skipped.append(('stzlib', sha))
    else:
        files = []
        for d, _, names in os.walk(lib):
            files += [os.path.relpath(os.path.join(d, n), lib).replace(os.sep, '/') for n in names if n.endswith('.haro')]
        out.append(('stzlib@' + sha, lib, sorted(files)))
    home = os.path.dirname(ROOT)
    for name in sorted(os.listdir(home)):
        repo = os.path.join(home, name)
        if name in ('haro', 'stzlib') or not os.path.exists(os.path.join(repo, '.git')):
            continue
        if name.startswith('_'):
            skipped.append((name, 'a worktree of a repository already read'))
            continue
        r = subprocess.run(['git', '-C', repo, 'ls-files', '*.haro'], capture_output=True, text=True)
        files = [f for f in r.stdout.split() if os.path.isfile(os.path.join(repo, f))]
        if files:
            out.append((name, repo, files))
    return out, skipped


SUMMARY = re.compile(r'^twin: (\d+) files -- (\d+) same, (\d+) differ, (\d+) the grammar read with an error, (\d+) refused by the token '
                     r'pass, (\d+) unread; (\d+) returns and (\d+) tails the compiler mends')


PART = 150    # files a part: a repository is read in parts, four at a time (P2: one process over the corpus took minutes)


def corpus(exe, tag, lists):
    parts = [(label + '#%d' % i, cwd, files[i:i + PART]) for label, cwd, files in lists for i in range(0, len(files), PART)]
    with ThreadPoolExecutor(4) as ex:
        got = {}
        for r in ex.map(lambda x: corpus_part(exe, tag, [x]), parts):
            got.update(r)
    res = {}
    for label, _, files in lists:
        mine = [got[label + '#%d' % i] for i in range(0, len(files), PART)]
        nums = None if any(m[0] is None for m in mine) else tuple(sum(c) for c in zip(*[m[0] for m in mine]))
        stopped = [m[2] for m in mine if m[0] is None]
        res[label] = (nums, [d for m in mine for d in m[1]], stopped[0] if stopped else ''.join(m[2] for m in mine),
                      sum(m[3] for m in mine), [u for m in mine for u in m[4]])
    return res


def corpus_part(exe, tag, lists):
    """-> {label: (summary numbers, differences [(file:line, at, old, own)], raw output)}."""
    res = {}
    d = os.path.join(WORK, tag)
    os.makedirs(d, exist_ok=True)
    for label, cwd, files in lists:
        lst = os.path.join(d, re.sub(r'[^A-Za-z0-9_.-]', '_', label) + '.list')
        open(lst, 'w', encoding='utf-8', newline='\n').write('\n'.join(files) + '\n')
        t0 = time.time()
        code, out = twin(exe, ['--quiet', '--list', lst], cwd)
        open(lst[:-5] + '.out', 'w', encoding='utf-8', newline='\n').write(out)
        lines = out.split('\n')
        diffs = []
        for i, ln in enumerate(lines):
            if ln.startswith('differs '):
                at = lines[i + 1].strip()[len('at   '):] if i + 1 < len(lines) else ''
                old = lines[i + 2].strip()[len('old  '):] if i + 2 < len(lines) else ''
                own = lines[i + 3].strip()[len('own  '):] if i + 3 < len(lines) else ''
                diffs.append((ln[len('differs '):], at, old, own))
        m = next((SUMMARY.match(ln) for ln in lines if SUMMARY.match(ln)), None)
        nums = tuple(int(x) for x in m.groups()) if m else None
        res[label] = (nums, diffs, out, time.time() - t0, [ln for ln in lines if ln.startswith('unread ')])
    return res


def kind_of(d):
    """A difference's kind: the node the paths part at, and the two kinds there."""
    at, old, own = d[1], d[2], d[3]
    last = at.split(' > ')[-1]
    ko = old.split(' ')[0] if not old.split(' ')[0].endswith(':') else old.split(' ')[1]
    kw = own.split(' ')[0] if not own.split(' ')[0].endswith(':') else own.split(' ')[1]
    same_kind = ko == kw
    shape = 'children' if same_kind and re.search(r'\[(\d+) children\]', old).group(1) != re.search(r'\[(\d+) children\]', own).group(1) \
        else ('span' if same_kind else 'kind')
    return '%s: %s (%s vs %s)' % (shape, last, ko, kw)


def main():
    exes = [('fast', VM)] if VM else [('fast', paths.HARO_VM), ('safe', paths.TWIN)]
    for tag, exe in exes:
        if not os.path.isfile(exe):
            sys.exit('no build at %s' % exe)
        print('%s: %s' % (tag, paths.build_of(exe)))
    failed = False
    fx = {}
    for tag, exe in exes:
        bad, n = fixtures(exe)
        fx[tag] = bad
        print('fixtures on %s: %d of %d programs' % (tag, n - len({b.split(':')[0] for b in bad}), n))
        for b in bad:
            print('  FAIL ' + b)
        failed |= bool(bad)
    if ONLY_FIXTURES:
        print('corpus: SKIPPED (--fixtures)')
        print('FAIL' if failed else 'PASS')
        return 1 if failed else 0
    lists, skipped = corpus_lists()
    for name, why in skipped:
        print('skipped %s: %s' % (name, why))
    runs = {}
    for tag, exe in exes:
        runs[tag] = corpus(exe, tag, lists)
    first = runs[exes[0][0]]
    tot = [0] * 8
    kinds = {}
    for label, cwd, files in lists:
        nums, diffs, out, secs, unread = first[label]
        if nums is None:
            print('%s: no summary line -- the twin stopped: %s' % (label, out.strip().split('\n')[-1][:200]))
            failed = True
            continue
        tot = [a + b for a, b in zip(tot, nums)]
        print('%-22s %5d files: %5d same, %4d differ, %4d grammar error, %3d token pass, %3d unread; mended %d returns, %d tails (%.1f s)' % (
            (label,) + nums + (secs,)))
        for u in unread:
            print('  ' + u)
        for d in diffs:
            k = kind_of(d)
            kinds.setdefault(k, []).append((label, d))
    print('%-22s %5d files: %5d same, %4d differ, %4d grammar error, %3d token pass, %3d unread; mended %d returns, %d tails' % (
        ('all',) + tuple(tot)))
    print('differences by kind (%d kinds), the first of each:' % len(kinds))
    for k, items in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
        label, d = items[0]
        print('  %4d  %s' % (len(items), k))
        print('        first: %s %s' % (label, d[0]))
        print('        at:    %s' % d[1])
        print('        old:   %s' % d[2])
        print('        own:   %s' % d[3])
    if tot[5]:
        failed = True
    if len(exes) == 2:
        a, b = runs['fast'], runs['safe']
        same = all(TIMING.sub('', a[l][2]) == TIMING.sub('', b[l][2]) for l, _, _ in lists)
        print('D41: the two builds print %s' % ('the same bytes' if same else 'DIFFERENT bytes'))
        failed |= not same
    if STRICT and tot[2]:
        failed = True
    print('FAIL' if failed else ('PASS' if not tot[2] else 'PASS on the fixtures; the corpus differs in %d files' % tot[2]))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
