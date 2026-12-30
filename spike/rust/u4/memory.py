"""A haro that is given no more memory says so and ends with 1, or does all it was asked (HF-221): each program below, under every limit from 16
to 240 MB, on the Rust program's build and on its checked one. An end without a word, or a word with an end of 0, fails.

  python -I spike/rust/u4/memory.py [--build fast|checked] [--exe X.exe]

The limit is a Windows job's, of committed memory (v78/under_limit.py). What a program printed before the refusal must be out.
"""
import collections
import concurrent.futures
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(os.path.dirname(HERE))
ROOT = os.path.dirname(SPIKE)
AT = os.path.join(ROOT, 'runtime', 'rust', 'u4', 'memory')
TARGET = os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm')
LIMITS = [*range(16, 88, 8), *range(88, 241, 24)]


def big(functions):
    lines = []
    for i in range(functions):
        lines += [f'func F{i}(iA, iB)', f'\tiC = iA * {i} + iB', f'\tif iC > {i}', f'\t\treturn iC - {i}', '\tend', '\treturn iC', 'end', '']
    return '\n'.join(lines + ['print F1(2, 3)', ''])


GROWS = 'print "before"\n%s\nfor i = 1 to 22\n\t%s\nend\nprint "after"\n'
PROGRAMS = {
    'compile.haro': (big(6000), '4\n', 'compile failed: OutOfMemory'),
    'text.haro': (GROWS % ('tGiven = "abcdefgh"', 'tGiven += tGiven'), 'before\nafter\n', 'out of memory: '),
    'list.haro': (GROWS % ('vGiven = [1, 2, 3]', 'for j = 1 to 200000\n\t\tvGiven + j\n\tend'), 'before\nafter\n', 'out of memory: '),
}


def ask(exe, name, mb):
    text, whole, words = PROGRAMS[name]
    env = {k: v for k, v in os.environ.items() if not k.startswith('HARO_')}
    env.update(HARO_HOME=SPIKE, HARO_NOCACHE='1')
    r = subprocess.run([sys.executable, os.path.join(SPIKE, 'v78', 'under_limit.py'), str(mb), exe, name], cwd=AT, env=env, capture_output=True, timeout=300)
    out, err = (x.decode('utf-8', 'replace').replace('\r\n', '\n') for x in (r.stdout, r.stderr))
    ends = 0 if 'under_limit: exit 0\n' in err else 1 if 'under_limit: exit 1\n' in err else err[err.rfind('under_limit:'):].strip()
    if ends == 0 and out == whole:
        return 'whole', ''
    if ends == 1 and words in err and (not whole.startswith('before') or out == 'before\n'):
        return 'says it', ''
    return 'WRONG', f'{name} under {mb} MB: ends with {ends}, printed {out[:60]!r}, said {err[:200]!r}'


def main():
    os.makedirs(AT, exist_ok=True)
    for name, (text, _, _) in PROGRAMS.items():
        open(os.path.join(AT, name), 'w', encoding='utf-8', newline='\n').write(text)
    only = sys.argv[sys.argv.index('--build') + 1] if '--build' in sys.argv else None
    builds = {'fast': os.path.join(TARGET, 'release', 'haro.exe'), 'checked': os.path.join(TARGET, 'checked', 'haro.exe')}
    if '--exe' in sys.argv:
        builds = {'given': os.path.abspath(sys.argv[sys.argv.index('--exe') + 1])}
    bad = 0
    for tag, exe in builds.items():
        if only and tag != only:
            continue
        for name in PROGRAMS:
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                said = list(pool.map(lambda mb: ask(exe, name, mb), LIMITS))
            n = collections.Counter(s for s, _ in said)
            wrong = [w for _, w in said if w]
            # both ends of the ladder are met, or the program was asked nothing
            if not n['whole'] or not n['says it']:
                wrong.append(f'{name}: {dict(n)} -- one of the two answers is never given')
            bad += len(wrong)
            print(f'{tag:8} {name:14} {n["whole"]:3} whole, {n["says it"]:3} say that no memory is left, of {len(LIMITS)}' + ''.join('\n   ' + w for w in wrong))
    print('MEMORY PASS' if not bad else f'MEMORY FAIL ({bad})')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
