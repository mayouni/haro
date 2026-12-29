"""The time a compile takes, Zig beside Rust, each a whole process that reads a program with all it loads, compiles it and writes what a kept library
holds. The two are run in turn, and the least of the runs is kept.

  python -I spike/rust/u2/speed.py [--library]     the programs of spike/, five runs; or Softanza's library, two runs
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compiled  # noqa: E402

c = compiled.corpus()
os.makedirs(compiled.ENV['HARO_CACHE'], exist_ok=True)
library = '--library' in sys.argv
names = [n for n in compiled.whole_of(c) if (n in compiled.FIX['whole']) == library and not n.startswith('case/')]
exe = compiled.RUST[0][1]
least = {}
for _ in range(2 if library else 5):
    for n in names:
        path = compiled.whole_of(c)[n]
        at, f = os.path.dirname(path), os.path.basename(path)
        for who, ask in (('zig', lambda: compiled.zig(['prefix', f], at)), ('rust', lambda: compiled.rust(exe, ['state', f], at))):
            t = time.perf_counter()
            ask()
            least[n, who] = min(least.get((n, who), 1e9), time.perf_counter() - t)
for n in names if library else sorted(names, key=lambda n: -least[n, 'zig'])[:5]:
    print('%-44s zig %8.3f s   rust %8.3f s   %.2f' % (n, least[n, 'zig'], least[n, 'rust'], least[n, 'rust'] / least[n, 'zig']))
z, r = (sum(least[n, w] for n in names) for w in ('zig', 'rust'))
print('%-44s zig %8.3f s   rust %8.3f s   %.2f' % ('all %d' % len(names), z, r, r / z))
