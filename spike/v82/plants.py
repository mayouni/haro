"""Every protection of v0.82 switched off in turn: the court must fail, for the fixtures that protection exists for. A plant is text
substitutions in one file of vm/src, built into runtime/v82/plant-build (ReleaseFast, -j2, one build at a time, and only when the
machine has 8 GB free), and the court run on that build alone. Every file is restored byte for byte, verified by its digest, and
restored even when a build fails or the script is stopped.

  python spike/v82/plants.py            all plants
  python spike/v82/plants.py P1 P3      some
"""
import ctypes, hashlib, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
VM_DIR = os.path.join(ROOT, 'vm')
SRC = os.path.join(VM_DIR, 'src')
HARO = os.path.join(SRC, 'haro.zig')
IMAGE = os.path.join(SRC, 'image.zig')
OUT = os.path.join(ROOT, 'runtime', 'v82', 'plant-build')
COURT = os.path.join(HERE, 'court.py')
NEED_GB = 8.0

ON_TOP = ('                for (nlib..n) |i| {\n                    const src = unit.origs.items[i];\n'
          '                    stamps[i] = .{\n                        .path = try H.dupe(u8, image.stampPath(alloc, unit.paths.items[i])),\n')

PLANTS = [
    ('P1', ['K01', 'K02'], 'on a kept library the root is stamped with the last file\'s bytes', HARO,
     [(ON_TOP, '                for (nlib..n) |i| {\n                    const src = unit.origs.items[n - 1];\n'
               '                    stamps[i] = .{\n                        .path = try H.dupe(u8, image.stampPath(alloc, unit.paths.items[i])),\n')]),
    ('P2', ['K03', 'K05'], 'on a kept library only the root is stamped: a file on top changes and the image is used', HARO,
     [('                const n = @min(unit.paths.items.len, unit.origs.items.len);\n',
       '                const n = nlib + 1;\n')]),
    ('P3', ['N01', 'N02', 'N04'], 'a stamp is the path as written, relative to the folder the run started in', IMAGE,
     [('    const cwd = std.process.getCwdAlloc(alloc) catch return p;\n', '    if (true) return p;\n    const cwd = std.process.getCwdAlloc(alloc) catch return p;\n')]),
    ('P4', ['K03', 'K04', 'N03'], 'verify does not compare a file\'s hash', IMAGE,
     [('        if (hashOf(src) != hash) return false;\n', '        _ = hash;\n')]),
]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def free_gb():
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong), ('ullTotalPhys', ctypes.c_ulonglong),
                    ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                    ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
    if os.name != 'nt':
        return 99.0
    st = MEMORYSTATUSEX()
    st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
        return 99.0
    return st.ullAvailPhys / (1024.0 ** 3)


def headroom(pid):
    for k in range(90):
        g = free_gb()
        if g >= NEED_GB:
            return True
        if k % 3 == 0:
            print(f'{pid} waits: {g:.1f} GB free, a build needs {NEED_GB:.0f}', flush=True)
        time.sleep(20)
    return False


def main():
    want = set(sys.argv[1:])
    files = {p for _, _, _, p, _ in PLANTS}
    originals = {p: open(p, 'rb').read() for p in files}

    def restore():
        for p, b in originals.items():
            if open(p, 'rb').read() != b:
                open(p, 'wb').write(b)
            assert digest(open(p, 'rb').read()) == digest(b)

    results = []
    try:
        for pid, fixtures, why, path, subs in PLANTS:
            if want and pid not in want:
                continue
            raw = originals[path].decode('utf-8')
            crlf = '\r\n' in raw
            text = raw.replace('\r\n', '\n')
            planted = text
            stale = None
            for o, n in subs:
                if planted.count(o) != 1:
                    stale = (o, planted.count(o))
                    break
                planted = planted.replace(o, n)
            if stale:
                print(f'{pid} STALE: {stale[0][:70]!r} ({stale[1]} found)', flush=True)
                results.append((pid, 'STALE'))
                continue
            if not headroom(pid):
                print(f'{pid} NOT RUN: the machine never had {NEED_GB:.0f} GB free', flush=True)
                results.append((pid, 'NOT RUN'))
                continue
            open(path, 'wb').write((planted.replace('\n', '\r\n') if crlf else planted).encode('utf-8'))
            t0 = time.time()
            b = subprocess.run(['zig', 'build', '-Doptimize=ReleaseFast', '-j2', '-p', OUT], cwd=VM_DIR, capture_output=True, timeout=3600)
            restore()
            if b.returncode != 0:
                print(f'{pid} BUILD FAILED: {b.stderr.decode("utf-8", "replace")[-400:]}', flush=True)
                results.append((pid, 'BUILD FAILED'))
                continue
            exe = os.path.join(OUT, 'bin', 'haro.exe')
            r = subprocess.run([sys.executable, COURT, '--vm', exe], capture_output=True, timeout=900)
            out = r.stdout.decode('utf-8', 'replace')
            failed = re.findall(r'^([A-Z]\d+) FAIL', out, re.M)
            verdict = 'CAUGHT' if all(f in failed for f in fixtures) else 'MISSED'
            print(f'{pid} {verdict} ({why}): wanted {", ".join(fixtures)}, failed {", ".join(failed) or "none"}; built in {time.time() - t0:.0f} s', flush=True)
            results.append((pid, verdict))
    finally:
        restore()
    caught = sum(1 for _, v in results if v == 'CAUGHT')
    print(f'PLANTS {caught} of {len(results)} caught')
    return 0 if caught == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
