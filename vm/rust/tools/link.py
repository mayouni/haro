"""The linker of Haro in Rust for the targets that are not this machine: `zig cc`, a clang driver over lld that holds each target's C library
(doc/RUST.md 5: a tool, not Zig code).   python -I link.py <zig's name of the target> <rustc's arguments ...>

rustc writes for a linker of its own; what `zig cc` does not take is changed here, each for its reason:
  -fuse-ld=, -B<folder>     dropped: zig has one linker, its own lld
  -lgcc_s, -lgcc            the unwinder of LLVM: the target has no gcc, and haro ends at a panic
  -Wl,-O1                   dropped: zig's lld ignores it with a warning
  -Wl,--fix-cortex-a53-843419   dropped: zig takes no such flag; it is for a fault of the Cortex-A53, and the Raspberry Pi 4 is a Cortex-A72
  --stack-first, --no-demangle, --target=, and the size of the stack rustc gives, all for a browser
                            dropped: zig puts the stack first, names the target itself, and is told the size by .cargo/config.toml
  the C library of Rust     dropped, its start files with it: the C library is zig's, the one the Zig program holds, so numbers print alike
"""
import os
import re
import subprocess
import sys
import tempfile

OWN = re.compile(r'[\\/]self-contained[\\/](S?crt1|rcrt1|crti|crtn|crtbeginS?|crtendS?|crt1-command|crt1-reactor)\.o$')


def words(args):
    """the arguments, those of rustc's response files among them"""
    for a in args:
        if a.startswith('@'):
            with open(a[1:], encoding='utf-8') as f:
                for line in f.read().splitlines():
                    yield re.sub(r'\\(.)', r'\1', line.strip('"'))
        else:
            yield a


WEB = ('-Wl,--stack-first', '-Wl,--no-demangle', '-Wl,-z', '-Wl,stack-size=1048576')


def for_zig(target, args):
    out = []
    for a in words(args):
        if target.startswith('wasm32') and (a in WEB or a.startswith('--target=')):
            continue
        if a.startswith(('-fuse-ld=', '-B')) or a in ('-Wl,-O1', '-m64', '-Wl,--fix-cortex-a53-843419') or OWN.search(a):
            continue
        out.append('-lunwind' if a in ('-lgcc_s', '-lgcc', '-lgcc_eh') else a.replace('\\', '/'))
    return [os.environ.get('HARO_ZIG_CC', 'zig'), 'cc', '-target', target], out


def main():
    first, rest = for_zig(sys.argv[1], sys.argv[2:])
    with tempfile.TemporaryDirectory(prefix='haro-link-') as d:
        with open(os.path.join(d, 'link.rsp'), 'w', encoding='utf-8', newline='\n') as f:
            f.writelines('"%s"\n' % a.replace('"', '\\"') for a in rest)
        return subprocess.run(first + ['@' + os.path.join(d, 'link.rsp')], env=dict(os.environ, SOURCE_DATE_EPOCH='0')).returncode


if __name__ == '__main__':
    sys.exit(main())
