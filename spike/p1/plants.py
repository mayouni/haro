"""HARO-PARSER-01 P1: every protection load-bearing. Each plant switches one protection off (HARO_P1_PLANT, read by parse.zig and
twin.zig, or by the court itself for `tree`), and the court's fixtures must FAIL for it, naming the fixture it exists for.

  bom          a UTF-8 byte order mark before the first token is no token                     (f13)
  dotstmt      `G().`: a call standing as the statement may end with a dot                     (f13)
  withincatch  a `catch` inside `within` is the catch of the try the lift writes               (f13)
  scanlast     the scanner's state moves only on a token the scanner emits                     (f12)
  notfield     a lifted `not` keeps the field its chain held                                   (f09)
  notlift      Ring's `not`, lifted as the lift lifts it                                       (f09)
  comments     comments are placed as tree-sitter places its extras                            (every fixture)
  plan         the lift's token pass (heads, end, print, maybe, record, maps)                  (f04 to f08)
  mend         the twin reads a cut the compiler mends as the one statement                    (f13)
  tree         the court's own: one fixture's .tree doctored, so the comparison must fail      (f01)

  python spike/p1/plants.py [--vm X.exe]
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
sys.argv = [sys.argv[0]]
import paths

PLANTS = {
    'bom': ['f13_corpus_forms.haro'],
    'dotstmt': ['f13_corpus_forms.haro'],
    'withincatch': ['f13_corpus_forms.haro'],
    'scanlast': ['f12_layout.haro'],
    'notfield': ['f09_not.haro'],
    'notlift': ['f09_not.haro'],
    'comments': ['f01_tokens.haro'],
    'plan': ['f04_definitions.haro', 'f05_print.haro', 'f06_maybe.haro', 'f07_record.haro', 'f08_map.haro'],
    'mend': ['f13_corpus_forms.haro'],
    'tree': ['f01_tokens.haro'],
}


def main():
    exe = VM or paths.HARO_VM
    caught = 0
    for name, wanted in PLANTS.items():
        env = dict(os.environ)
        env['HARO_P1_PLANT'] = name
        r = subprocess.run([sys.executable, os.path.join(HERE, 'court.py'), '--vm', exe, '--fixtures'], capture_output=True,
                           env=env, timeout=600)
        out = r.stdout.decode('utf-8', 'replace')
        failed = {ln.split()[1].rstrip(':') for ln in out.splitlines() if ln.strip().startswith('FAIL ')}
        missing = [w for w in wanted if w not in failed]
        ok = r.returncode != 0 and not missing
        caught += ok
        print('%-12s %s  (failed: %s%s)' % (name, 'caught' if ok else 'NOT CAUGHT', ', '.join(sorted(failed)) or 'none',
                                            '; wanted also ' + ', '.join(missing) if missing else ''))
    print('plants: %d of %d caught' % (caught, len(PLANTS)))
    return 0 if caught == len(PLANTS) else 1


if __name__ == '__main__':
    sys.exit(main())
