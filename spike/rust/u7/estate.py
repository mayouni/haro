"""U7 of doc/RUST.md: what the switch changes for the other repositories of this machine, as `haro check` shows it. Each tracked .haro file is
checked by the haro.exe every desk runs (v0.97.6) and by the Rust program, which is v0.103; what one names and the other does not is printed, by rule.

  python -I spike/rust/u7/estate.py [repository ...]     every repository of runtime/u7/repositories.txt, when none is named

The Rust program is asked first, and the other when the first names anything. Files are read where they stand and nothing is written in any repository. A file is asked alone, one at a time, and its report counts its own
folder's files only once: of a report, the lines of the file asked are kept.
"""
import collections
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
GITHUB = os.path.dirname(ROOT)
SHARED = os.environ.get('HARO_SHARED', os.path.join(ROOT, 'vm', 'zig-out', 'bin', 'haro.exe'))
RUST = os.environ.get('HARO_RUST', os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm', 'release', 'haro.exe'))
FIND = re.compile(r'^\s+(\d+):(\d+)\s+(error|warn|perf|note)\s+(\S+)\n\s+(.*)', re.M)
ENV = {k: v for k, v in os.environ.items() if not k.upper().startswith('HARO_')}
ENV.update(HARO_HOME=os.path.join(ROOT, 'spike'), HARO_NOIMAGE='1', STZ_ENGINE_DIR=os.environ.get('STZ_ENGINE_DIR', 'C:\\haro-engine'))


def said(exe, p):
    """what the report says of the file itself"""
    try:
        r = subprocess.run([exe, 'check', os.path.basename(p)], cwd=os.path.dirname(p), env=ENV, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None
    t = r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    # a report is one part for each file, its name on a line of its own
    parts = re.split(r'^(?=\S.*\.(?:haro|ring)\s*$)', t, flags=re.M)
    mine = [x for x in parts if os.path.basename(x.split('\n', 1)[0].strip()).lower() == os.path.basename(p).lower()]
    return {(int(a), int(b), kind, rule, words[:150]) for x in mine for a, b, kind, rule, words in FIND.findall(x)}, r.returncode


def main():
    listed = os.path.join(ROOT, 'runtime', 'u7', 'repositories.txt')
    for name in sys.argv[1:] or open(listed, encoding='utf-8').read().split():
        repo = os.path.join(GITHUB, name)
        g = lambda *a: subprocess.run(['git', '-C', repo] + list(a), capture_output=True, text=True, encoding='utf-8', errors='replace').stdout.strip()
        files = [f for f in g('ls-files', '*.haro').split('\n') if f]
        t, new, gone, ends, late = time.time(), collections.Counter(), collections.Counter(), 0, []
        shown = []
        for f in files:
            p = os.path.join(repo, *f.split('/'))
            if not os.path.exists(p):
                continue
            b = said(RUST, p)
            # the shared program takes a minute to read a file that loads Softanza's library: it is asked when there is something to compare
            a = b if b and not b[0] and b[1] == 0 else said(SHARED, p)
            if a is None or b is None:
                late.append(f)
                continue
            for x in b[0] - a[0]:
                new[(x[2], x[3])] += 1
                shown.append('%s:%d  %s %s  %s' % (f, x[0], x[2], x[3], x[4]))
            for x in a[0] - b[0]:
                gone[(x[2], x[3])] += 1
            ends += a[1] == 0 and b[1] != 0
        print('%-16s %s  %d files, %.0f s; new: %s; gone: %s; files that passed and no longer do: %d%s' % (
            name, g('rev-parse', '--short', 'HEAD'), len(files), time.time() - t, dict(new) or 'nothing', dict(gone) or 'nothing', ends, '; no answer in time: %s' % late if late else ''), flush=True)
        for s in sorted(shown)[:12]:
            print('    ' + s)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    main()
