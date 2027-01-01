"""U5b of doc/RUST.md: one program that is given files while it runs, `haro resident`, asked of haro v0.103 (Zig) and of the Rust program: what each file
answers when it is admitted, refused, put in the place of what stands there, or taken back, and what a program that gives itself code is told.

  python -I spike/rust/u5b/residing.py --zig        what the Zig program answers, asked twice, kept once for its build
  python -I spike/rust/u5b/residing.py              the Rust program on both builds against those answers
        --kind admitted,app,...     these kinds alone (sequences.py GROUPS, and `harder`, harder.py)
        --name <words>              the sequences whose name matches, with the first place where the two part
        --build fast | checked      one build alone
        --plant                     one answer of each kind is changed: each kind must fail
        --with <name>               a build with plants, and the protection it switches off
        --seen                      each thing the resident mode can say, and how many answers of the Zig program hold it

It is u4/commanding.py with other sequences. The milliseconds of an admission are not compared.
"""
import collections
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def beside(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


AS_REPAIRED = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), 'runtime', 'v103x')
os.environ.setdefault('HARO_ZIG', os.path.join(AS_REPAIRED, 'inst-fast', 'bin', 'haro.exe'))
os.environ.setdefault('HARO_ZIG_CHECKED', os.path.join(AS_REPAIRED, 'inst-safe', 'bin', 'haro.exe'))
u4 = beside('commanding', os.path.join(os.path.dirname(HERE), 'u4', 'commanding.py'))
given = beside('given', os.path.join(HERE, 'sequences.py'))
harder = beside('harder', os.path.join(HERE, 'harder.py'))
given.GROUPS['harder'] = lambda: {n: (files, [(run, {'HARO_RESIDENT_CHECK': '1'})]) for n, (files, run) in harder.CASES.items()}
u3, S, Sequence, ROOT = u4.u3, u4.S, u4.Sequence, u4.ROOT
u4.FIX = FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
u4.WORK = u3.WORK = os.path.join(ROOT, 'runtime', 'rust', 'u5b')
u4.AT = AT = os.path.join(u4.WORK, 'at')


def group(kind):
    def of():
        out = []
        for name, (files, runs) in given.GROUPS[kind]().items():
            steps = [S.run(r) if isinstance(r, str) else S.run('resident', *r[0], env=r[1]) if isinstance(r, tuple) else S.run('resident', *r) for r in runs]
            out.append(Sequence(kind, name, {f: t.encode('utf-8') for f, t in files.items()}, steps, 3 if kind == 'steps' else 30))
        return out
    return of


u4.KINDS = KINDS = {k: group(k) for k in given.GROUPS}
MS = re.compile(rb'(?m)(statement\(s\), )\d+( ms)')
before = u4.same
u4.same = lambda b, exe: MS.sub(rb'\1N\2', before(b, exe))
COUNT = re.compile(rb'\d+( instruction\(s\))')
agrees = u4.agrees


def less(answer):
    return ([(COUNT.sub(rb'N\1', r[0]), COUNT.sub(rb'N\1', r[1]), r[2]) for r in answer[0]],) + tuple(answer[1:])


u4.agrees = lambda s, a, b: agrees(s, less(a), less(b)) if s.name in FIX['counts']['in'] else agrees(s, a, b)


def seen():
    n, kept = collections.Counter(), u3.Kept()
    for kind in KINDS:
        for name, (_, a, how) in kept.of(kind).items():
            text = b'\n'.join(r[0] + r[1] for r in a[0])
            n.update(w for w in FIX['said'] if w.encode('utf-8') in text)
    for w in FIX['said']:
        print('%6d  %s' % (n[w], w))
    silent = [w for w in FIX['said'] if not n[w] and w not in FIX['not_reached']]
    print('everything it can say is in an answer' if not silent else 'IN NO ANSWER: ' + '; '.join(silent))
    return 1 if silent else 0


def main():
    if '--seen' in sys.argv:
        return seen()
    os.makedirs(AT, exist_ok=True)
    return u4.main()


if __name__ == '__main__':
    sys.exit(main())
