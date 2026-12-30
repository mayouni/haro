"""U5b at its real size: one running program is given the whole of Softanza's library, then Softanza's own tests one after the other, by a program that
asks for each with `AdmitCode`, and with `ReplaceCode` when it is refused. The Rust program must answer what the Zig program answers.

  python -I spike/rust/u5b/softanza.py [folder ...]      the folders of the library's tests (string and list, when none is named)
        --keep                                           the answers of the two programs stay in runtime/rust/u5b/softanza

The library is a copy of stzlib's main (paths.stzlib_main). A test that opens a window, plays a sound, asks for the time, starts another program or
writes a file is left out, since its answer is not its own; the line that ends a test's program is made a line that says so.
"""
import glob
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
import paths

ZIG = os.environ.get('HARO_ZIG', os.path.join(ROOT, 'runtime', 'v103v', 'inst-fast', 'bin', 'haro.exe'))
RUST = os.path.join(ROOT, 'runtime', 'rust', 'target', 'x86_64-pc-windows-gnullvm', 'release', 'haro.exe')
WORK = os.path.join(ROOT, 'runtime', 'rust', 'u5b', 'softanza')
OUT = re.compile(rb'(?im)^\s*pf\(\)|^\s*pr\(\)|\bbye\b|stop\(\)|\bgive\b|getchar|stzWindow|stzSound|speak|random|clock\(|now\(|systemcmd|system\(|write\(|remove\('
                 rb'|chdir|webserver|listen|download')
DRIVER = '''for cFile in aFiles
 see "@@ TEST " + cFile + nl
 cCode = substr(read(cFile), "shutdown(", "its_end(")
 try
  admitcode(cFile, cCode)
 catch
  see "REFUSED " + cCatchError + nl
  try
   replacecode(cFile, cCode)
  catch
   see "REFUSED AGAIN " + cCatchError + nl
  done
 done
next
func its_end x
 see "ends with " + x + nl
'''
# how long a thing took is no answer
TIMES = [(re.compile(rb'\d+ ms -- '), b'N ms -- '), (re.compile(rb'\[?\d+\.\d+ ms\]?'), b'N ms'), (re.compile(rb'(?i)in [\d.]+ (second|ms)'), rb'in N \1')]


def main():
    folders = [a for a in sys.argv[1:] if not a.startswith('--')] or ['string', 'list']
    library, commit = paths.stzlib_main()
    if library is None:
        raise SystemExit(commit)
    tests = os.path.join(library, 'libraries', 'stzlib', 'base', 'test')
    given = []
    for d in folders:
        for f in sorted(glob.glob(os.path.join(tests, d, '*.ring'))):
            with open(f, 'rb') as text:
                if not OUT.search(text.read()):
                    given.append(d + '/' + os.path.basename(f))
    os.makedirs(WORK, exist_ok=True)
    driver = os.path.join(WORK, 'asks.ring')
    with open(driver, 'w', encoding='utf-8', newline='\n') as f:
        f.write('aFiles = [\n' + ',\n'.join('"%s"' % g for g in given) + '\n]\n' + DRIVER)
    env = dict(os.environ, HARO_HOME=os.path.join(ROOT, 'spike'))
    env.setdefault('STZ_ENGINE_DIR', paths.ENGINE_DIR)
    said = []
    for who, exe in (('zig', ZIG), ('rust', RUST)):
        at = time.time()
        r = subprocess.run([exe, 'resident', '../stzBase.ring', '_narrated.ring', driver], cwd=tests, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=900)
        text = r.stdout.replace(b'\r', b'')
        for t, to in TIMES:
            text = t.sub(to, text)
        said.append((r.returncode, text))
        print('%-5s %6.1f s, ends with %d, %d lines' % (who, time.time() - at, r.returncode, text.count(b'\n')), flush=True)
        if '--keep' in sys.argv:
            with open(os.path.join(WORK, who + '.txt'), 'wb') as f:
                f.write(r.stdout)
    parts = [t.split(b'@@ TEST ')[1:] for _, t in said]
    apart = [z.split(b'\n')[0].decode('utf-8', 'replace') for z, r in zip(*parts) if z != r]
    same = said[0] == said[1]
    print('softanza %s: %d tests given to one program, %d answered the same' % (commit, len(given), min(map(len, parts)) - len(apart)) + ('' if same else '; they part at ' + ', '.join(apart[:8] or ['the end'])))
    print((said[1][1].strip().split(b'\n') or [b''])[-1].decode('utf-8', 'replace'))
    return 0 if same and len(parts[0]) == len(given) else 1


if __name__ == '__main__':
    sys.exit(main())
