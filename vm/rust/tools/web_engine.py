"""The forty modules of Softanza's engine that a page's haro holds, as one static library: vm/build.zig's addEngine, asked of `zig build-lib`.

  python -I vm/rust/tools/web_engine.py          writes runtime/engine-web/libharo_web_engine.a from the folder engine/build_web.py wrote
  bash runtime/rust/cargo.sh build --profile page --bin haro --target wasm32-wasip1 --features engine --target-dir ../../runtime/rust/target-engine

It runs under the memory cap of runtime/v85/jobcap.py, as every heavy build here. HARO-RUSTWEB-01 asks for the same modules in Rust.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DIR = os.path.join(ROOT, 'runtime', 'engine-web')


def main():
    with open(os.path.join(ROOT, 'vm', 'build.zig'), encoding='utf-8') as f:
        text = f.read()
    # the C files and their flags are read from the Zig program's own build, so the two hold the same
    at = text[text.index('fn addEngine('):]
    lists = [(re.findall(r'"([^"]+\.c)"', files), re.findall(r'"(-D[^"]+)"', flags)) for files, flags in re.findall(r'\.files = &\.\{(.*?)\}, \.flags = &\.\{(.*?)\}', at, re.S)]
    if [len(files) for files, _ in lists] != [31, 27]:
        sys.exit('vm/build.zig names other C files than this script knows: %s' % [len(files) for files, _ in lists])
    vendor = os.path.join(DIR, 'vendor')
    pcre2, utf8proc, snowball = os.path.join(vendor, 'pcre2', 'pcre2-10.47', 'src'), os.path.join(vendor, 'utf8proc'), os.path.join(vendor, 'snowball')
    out = os.path.join(DIR, 'libharo_web_engine.a')
    zig = ['zig', 'build-lib', '-target', 'wasm32-wasi', '-OReleaseSmall', '-fstrip', '-lc', '--name', 'haro_web_engine', '-femit-bin=' + out]
    for i in (pcre2, utf8proc, os.path.join(snowball, 'runtime'), os.path.join(snowball, 'src_c'), os.path.join(vendor, 'wgpu', 'include')):
        zig += ['-I', i]
    zig += ['-cflags', '-DUTF8PROC_STATIC', '--', os.path.join(utf8proc, 'utf8proc.c')]
    for folder, (files, flags) in zip((pcre2, snowball), lists):
        zig += ['-cflags', *flags, '--', *(os.path.join(folder, *f.split('/')) for f in files)]
    zig.append(os.path.join(DIR, 'src', 'haro_web_engine.zig'))
    cap = [sys.executable, '-I', os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py'), '--mb', '6000', '--']
    return subprocess.run(cap + zig, cwd=DIR).returncode


if __name__ == '__main__':
    sys.exit(main())
