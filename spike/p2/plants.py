"""HARO-PARSER-01 P2: every protection load-bearing. Each plant switches one off (HARO_P1_PLANT, read by parse.zig), and the court must
FAIL for the cases it exists for.

  refuse           the first form that cannot be read refuses the file                          (R01, R32)
  deep             a nesting or a chain too long to hold is refused in words                    (R61, R64)
  keyword          a word that opens or closes a block is no value                              (R41, R42)
  brace            a `}` closes only what a `{` opened                                          (R62)
  unclosed         a text or a comment never closed is refused before any token is read         (R56, R57)
  comment-operand  a comment among operands is none of them                                     (K13, K15)
  rangeword        a range's `to` is no shift                                                    (K16)
  nameless         a definition named by a text is read, for the one stzlib's library loads       (K17)
  ofrow            a check `of` asks for stands on its line of the file      (v0.71's court: Q07, a function of a language answers)
  plan             the token pass, whose own words go first                                     (R60)

  python spike/p2/plants.py [--vm X.exe]
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

PLANTS = {
    'refuse': ['R01', 'R32'],
    'deep': ['R61', 'R64'],
    'keyword': ['R41', 'R42'],
    'brace': ['R62'],
    'unclosed': ['R56', 'R57'],
    'comment-operand': ['K13', 'K15'],
    'plan': ['R60'],
    'rangeword': ['K16'],
    'ofrow': ['Q07'],
    'nameless': ['K17'],
}


def one(name):
    exe = VM or paths.HARO_VM
    if name == 'ofrow':
        cmd, at = [os.path.join(ROOT, 'spike', 'v71', 'literal_court.py')], 1
    else:
        cmd, at = [os.path.join(HERE, 'court.py'), '--vm', exe, '--only', ','.join(PLANTS[name])], 2
    r = subprocess.run([sys.executable] + cmd, capture_output=True, env=dict(os.environ, HARO_P1_PLANT=name, HARO_VM=exe), timeout=300)
    out = r.stdout.decode('utf-8', 'replace')
    failed = {ln.split()[at].rstrip(':') for ln in out.splitlines() if ln.startswith('  FAIL ')}
    return name, failed, [w for w in PLANTS[name] if w not in failed]


def main():
    with ThreadPoolExecutor(3) as ex:
        res = list(ex.map(one, PLANTS))
    for name, failed, missing in res:
        print('%-16s %s  (failed: %s%s)' % (name, 'NOT CAUGHT' if missing else 'caught', ', '.join(sorted(failed)) or 'none',
                                            '; wanted also ' + ', '.join(missing) if missing else ''))
    caught = sum(not m for _, _, m in res)
    print('plants: %d of %d caught' % (caught, len(PLANTS)))
    return 0 if caught == len(PLANTS) else 1


if __name__ == '__main__':
    sys.exit(main())
