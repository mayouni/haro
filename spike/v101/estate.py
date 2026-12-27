"""HARO-CHECK-CALLTYPE-01 counted on this machine: what `haro check` newly says of the .haro files its repositories track, the new build
against the one before it.

EACH FILE IS CHECKED ALONE, a copy with its `load` lines blanked (runtime/v101/alone/), and not in its program: the types this row reads
are shown by the file itself, and what the loaded files could add is a name the program defines, which only takes a finding away. So the
count holds every new finding and perhaps some more. In their programs the 839 files of stzlib that hold a form of this row load the
library each, 1.7 GB a check: three at a time took the machine to 4.5 GB free, and that count was stopped.

  python -I spike/v101/estate.py <old haro.exe> <new haro.exe>
"""
import concurrent.futures
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME = os.path.dirname(ROOT)
OLD, NEW = map(os.path.abspath, sys.argv[1:3])
ALONE = os.path.join(ROOT, 'runtime', 'v101', 'alone')
LOAD = re.compile(r'(?im)^([ \t]*)load\b[^\n]*$')
RULES = ('haro/no-coercion', 'haro/number-mix', 'haro/index-not-integer', 'haro/integer-expected')
FINDING = re.compile(r'^  (\d+):(\d+)\s+(\w+)\s+(haro/[\w-]+)$')


def files():
    """Each repository of this machine once, and stzlib's origin/main once: the folders named _* are worktrees of stzlib's branches, the
    same library many times over, and their desks count their own before they land."""
    seen = []
    for name in sorted(os.listdir(HOME)):
        repo = os.path.join(HOME, name)
        if name.startswith('_') or name == 'stzlib' or not os.path.exists(os.path.join(repo, '.git')):
            continue
        r = subprocess.run(['git', '-C', repo, 'ls-files', '-z', '--', '*.haro'], capture_output=True)
        for rel in r.stdout.decode('utf-8', 'replace').split('\0'):
            p = os.path.join(repo, *rel.split('/')) if rel else ''
            if p and os.path.isfile(p):
                seen.append((name, p))
    sys.path.insert(0, ROOT)
    argv, sys.argv = sys.argv, sys.argv[:1]
    import paths
    main_copy, said = paths.stzlib_main()
    sys.argv = argv
    if not main_copy:
        sys.exit(said)
    print(f'stzlib origin/main at {said}', flush=True)
    for d, _, names in os.walk(main_copy):
        seen += [('stzlib main', os.path.join(d, n)) for n in names if n.endswith('.haro')]
    return seen


def found(exe, folder, name):
    """The findings of this row's rules that `haro check` gives of one file, and None when it did not end in time."""
    try:
        r = subprocess.run([exe, 'check', name], stdin=subprocess.DEVNULL, capture_output=True, cwd=folder, env=dict(os.environ, HARO_NOIMAGE='1'), timeout=20)
    except subprocess.TimeoutExpired:
        return None
    out = set()
    lines = r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n').split('\n')
    for i, line in enumerate(lines):
        m = FINDING.match(line)
        if m and m.group(4) in RULES:
            out.add((int(m.group(1)), int(m.group(2)), m.group(3), m.group(4), lines[i + 1].strip()[:110]))
    return out


def one(item):
    k, (repo, path) = item
    text = open(path, encoding='utf-8', errors='surrogateescape', newline='').read()
    folder = os.path.join(ALONE, str(k % 64))
    name = f'f{k}.haro'
    open(os.path.join(folder, name), 'w', encoding='utf-8', errors='surrogateescape', newline='').write(LOAD.sub(r'\1', text))
    return repo, path, text, found(OLD, folder, name), found(NEW, folder, name)


def main():
    t0 = time.time()
    every = files()
    for k in range(64):
        os.makedirs(os.path.join(ALONE, str(k)), exist_ok=True)
    print(f'{len(every)} tracked .haro files in {len({r for r, _ in every})} repositories', flush=True)
    late, count = [], {}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for repo, path, text, a, b in pool.map(one, enumerate(every)):
            if a is None or b is None:
                late.append(path)
                continue
            for word, held in (('new', b - a), ('gone', a - b)):
                for row, col, sev, rule, said in sorted(held):
                    count[word] = count.get(word, 0) + 1
                    print(f'{word} {repo} {os.path.relpath(path, HOME)}:{row}:{col} {sev} {rule} | {said} | {text.split(chr(10))[row - 1].strip()[:120]}', flush=True)
    print(f'new: {count.get("new", 0)}; gone: {count.get("gone", 0)}; not ended within 20 s: {len(late)} {late[:5]}; {time.time() - t0:.0f} s')


main()
