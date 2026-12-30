"""Each protection of `haro resident`, switched off in turn: residing.py must then find a sequence of files that answers another thing (fixtures.json,
`plants`).

  python -I spike/rust/u5b/plants.py [name ...]     from a build made with the plants in (runtime/rust: --example planted --release --features plants)
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
KINDS = ('replaced', 'admitted', 'released', 'inside', 'app', 'background', 'harder', 'steps')


def asked(name):
    """the first kind of sequence whose answers change, and what was said of each"""
    said = []
    for kind in KINDS:
        r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'residing.py'), '--with', name, '--kind', kind], capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        got = re.search(r'planted +(\d+) of +(\d+) the same', r.stdout)
        if not got:
            raise SystemExit('%s, %s: nothing was compared -- %s' % (name, kind, (r.stdout + r.stderr)[-300:].strip()))
        first = re.search(r'the same, .*\n  (\S+?): ', r.stdout)
        said.append('%s: %s of %s the same%s' % (kind, *got.groups(), ', ' + first[1] if r.returncode and first else ''))
        if r.returncode:
            return kind, said
    return None, said


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    names = sys.argv[1:] or list(FIX['plants'])
    missed = []
    # `none` names no protection: the build with plants must then be the same everywhere, or the others show nothing
    for name in ['none'] + names:
        kind, said = asked(name)
        print('%-22s %s  (%s)' % (name, 'the comparison fails' if kind else 'the same', '; '.join(said)), flush=True)
        if (kind is None) != (name == 'none'):
            missed.append(name)
    print('every protection is asked for' if not missed else 'not asked for: ' + ', '.join(missed))
    return 1 if missed else 0


if __name__ == '__main__':
    sys.exit(main())
