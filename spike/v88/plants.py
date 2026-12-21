"""The protection of v0.88 switched off: the court must fail, for the fixtures that protection exists for. A plant is a text substitution
in vm/vendor/tree-sitter-ring/grammar.js, the parser regenerated from it with tree-sitter 0.25.10 (runtime/tools/tree-sitter.exe),
built into runtime/v88/plant-build (ReleaseFast, -j2, under jobcap.py with a memory cap), and the court run on that build alone.
grammar.js and the three generated files are restored byte for byte, verified by their digests, even when a step fails.

  python -I spike/v88/plants.py
"""
import hashlib
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
VM_DIR = os.path.join(ROOT, 'vm')
TS = os.path.join(VM_DIR, 'vendor', 'tree-sitter-ring')
CLI = os.path.join(ROOT, 'runtime', 'tools', 'tree-sitter.exe')
OUT = os.path.join(ROOT, 'runtime', 'v88', 'plant-build')
COURT = os.path.join(HERE, 'court.py')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
FILES = [os.path.join(TS, p) for p in ('grammar.js', 'src/parser.c', 'src/grammar.json', 'src/node-types.json')]

STMT = '''		_stmt_postfix_expression: ($) =>
			prec.left(
				PREC.CALL,
				seq(
					choice($.identifier, alias($._demoted_ident, $.identifier), $.member_expression, $.subscript_expression),'''
PLANTS = [
    ('P1', ['F01', 'F02', 'F03', 'F04', 'F05', 'F06', 'F07', 'F08'], 'the statement form takes no demoted name (v0.87)',
     [(STMT, STMT.replace('alias($._demoted_ident, $.identifier), ', ''))]),
]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def main():
    originals = {p: open(p, 'rb').read() for p in FILES}

    def restore():
        for p, b in originals.items():
            if open(p, 'rb').read() != b:
                open(p, 'wb').write(b)
            assert digest(open(p, 'rb').read()) == digest(b)

    results = []
    try:
        for pid, fixtures, why, subs in PLANTS:
            text = originals[FILES[0]].decode('utf-8')
            for o, n in subs:
                if text.count(o) != 1:
                    print(f'{pid} STALE: {o[:60]!r} ({text.count(o)} found)', flush=True)
                    results.append((pid, 'STALE'))
                    break
                text = text.replace(o, n)
            else:
                open(FILES[0], 'wb').write(text.encode('utf-8'))
                t0 = time.time()
                g = subprocess.run([CLI, 'generate'], cwd=TS, capture_output=True, timeout=1200)
                if g.returncode != 0:
                    restore()
                    print(f'{pid} GENERATE FAILED: {(g.stdout + g.stderr).decode("utf-8", "replace")[-300:]}', flush=True)
                    results.append((pid, 'GENERATE FAILED'))
                    continue
                b = subprocess.run([sys.executable, '-I', JOBCAP, '--mb', '6000', '--', 'zig', 'build', '-Doptimize=ReleaseFast', '-j2',
                                    '-p', OUT], cwd=VM_DIR, capture_output=True, timeout=3600)
                restore()
                said = (b.stdout + b.stderr).decode('utf-8', 'replace')
                peak = re.search(r'peak committed (\d+) MB', said)
                if b.returncode != 0:
                    print(f'{pid} BUILD FAILED: {said[-300:]}', flush=True)
                    results.append((pid, 'BUILD FAILED'))
                    continue
                r = subprocess.run([sys.executable, '-I', COURT, '--vm', os.path.join(OUT, 'bin', 'haro.exe')], capture_output=True, timeout=900)
                failed = re.findall(r'^([A-Z]\d+) FAIL', r.stdout.decode('utf-8', 'replace'), re.M)
                verdict = 'CAUGHT' if all(f in failed for f in fixtures) else 'MISSED'
                print(f'{pid} {verdict} ({why}): wanted {", ".join(fixtures)}, failed {", ".join(failed) or "none"}; '
                      f'{time.time() - t0:.0f} s, peak {peak.group(1) if peak else "?"} MB', flush=True)
                results.append((pid, verdict))
    finally:
        restore()
    caught = sum(1 for _, v in results if v == 'CAUGHT')
    print(f'PLANTS {caught} of {len(results)} caught')
    return 0 if caught == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
