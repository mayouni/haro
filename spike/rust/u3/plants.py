"""Each protection of the Rust machine switched off in turn: running.py must then find a program that answers something else (fixtures.json, `plants`).
And what no program reaches: the instructions, the built-ins and the errors that the machine never came to while the comparison ran.

  python -I spike/rust/u3/plants.py [name ...]     from a build made with the plants in (runtime/rust: --example planted --release --features plants)
  python -I spike/rust/u3/plants.py --seen         the second half alone
"""
import concurrent.futures
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
KINDS = ('hand', 'case', 'raise', 'rung', 'grid', 'served', 'site')
SEEN = os.path.join(ROOT, 'runtime', 'rust', 'u3', 'seen')


def asked(name, kinds=KINDS, **env):
    """the first kind of program whose answers change, and what was said of each"""
    said = []
    for kind in kinds:
        r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'running.py'), '--with', name, '--kind', kind, '--limit', '10'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, **env))
        got = re.search(r'planted +(\d+) of +(\d+) the same', r.stdout)
        if not got:
            raise SystemExit('%s, %s: nothing was compared -- %s' % (name, kind, (r.stdout + r.stderr)[-300:].strip()))
        said.append('%s: %s of %s the same' % (kind, *got.groups()))
        if r.returncode:
            return kind, said
    return None, said


def words(path, pattern):
    with open(os.path.join(ROOT, 'vm', 'rust', 'src', *path.split('/')), encoding='utf-8') as f:
        return re.findall(pattern, f.read())


def reached():
    """what the machine has, less what the programs came to, and why it is not reached when fixtures.json says so"""
    os.makedirs(SEEN, exist_ok=True)
    for n in os.listdir(SEEN):
        os.remove(os.path.join(SEEN, n))
    kinds = KINDS + ('forge', 'court')
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for kind, (bad, said) in zip(kinds, pool.map(lambda k: asked('none', (k,), HARO_SEEN=os.path.join(SEEN, k)), kinds)):
            print('  %s%s' % (said[0], '  NOT the same' if bad else ''))
    seen = set()
    for n in os.listdir(SEEN):
        with open(os.path.join(SEEN, n), encoding='utf-8') as f:
            seen |= set(f.read().splitlines())
    run = os.path.join(ROOT, 'vm', 'rust', 'src', 'run')
    have = {kind + ' ' + n for kind, path, table in (('op', 'op.rs', 'ops'), ('built-in', 'builtin.rs', 'builtins')) for n in words(path, r'(?s)\n%s! \{\n(.*?)\n\}' % table)[0].replace('r#', '').split()}
    have |= {'error ' + c for n in os.listdir(run) for c in words('run/' + n, r'Error \(([A-Z_0-9]+)\)')}
    left = {x: why for why, its in FIX['unreached'].items() for x in its}
    lost = sorted(x for x in have - seen if x not in left)
    odd = sorted(x for x in left if x in seen or x not in have)
    print('%d of the %d instructions, built-ins and errors of the machine are reached; %d are not, for a reason fixtures.json gives' % (len(have & seen), len(have), len(left)))
    if lost:
        print('NOT reached, and no reason given: ' + ', '.join(lost))
    if odd:
        print('said to be out of reach, and it is not: ' + ', '.join(odd))
    return not lost and not odd


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or list(FIX['plants'])
    missed = []
    if '--seen' not in sys.argv:
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            # `none` names no protection: the build with plants must then be the same everywhere, or the others show nothing
            for name, (kind, said) in zip(['none'] + names, pool.map(asked, ['none'] + names)):
                print('%-10s %s  (%s)' % (name, 'the comparison fails' if kind else 'the same', '; '.join(said)), flush=True)
                if (kind is None) != (name == 'none'):
                    missed.append(name)
        print('every protection is asked for' if not missed else 'not asked for: ' + ', '.join(missed))
    return 1 if missed or not reached() else 0


if __name__ == '__main__':
    sys.exit(main())
