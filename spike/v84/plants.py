"""Every protection of v0.84 switched off in turn: the court must fail, for the fixtures that protection exists for. A plant is text
substitutions in one file of vm/src, built into runtime/v84/plant-build (ReleaseFast, -j2, one build at a time, and only when the
machine has 8 GB free), and the court run on that build alone. Every file is restored byte for byte, verified by its digest, and
restored even when a build fails or the script is stopped.

  python spike/v84/plants.py            all plants
  python spike/v84/plants.py P1 P3      some
"""
import ctypes, hashlib, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
VM_DIR = os.path.join(ROOT, 'vm')
SRC = os.path.join(VM_DIR, 'src')
MAIN = os.path.join(SRC, 'main.zig')
COMPILE = os.path.join(SRC, 'compile.zig')
NUMLIT = os.path.join(SRC, 'numlit.zig')
OUT = os.path.join(ROOT, 'runtime', 'v84', 'plant-build')
COURT = os.path.join(HERE, 'court.py')
NEED_GB = 8.0

PLANTS = [
    ('P1', ['T01'], 'TempName is never seeded per process: every run draws the one fixed sequence', MAIN,
     [('                        seedTempName();\n', '')]),
    ('P2', ['T02'], 'HARO_TEMPNAME_SEED is not read, so no court can make two runs draw alike', MAIN,
     [('    if (getenv("HARO_TEMPNAME_SEED")) |z| {', '    if (getenv("HARO_TEMPNAME_SEED_NOT_READ")) |z| {')]),
    ('P3', ['T04'], 'when every name drawn is taken, the last is answered anyway', MAIN,
     [('                        if (!free) {\n', '                        if (false and !free) {\n')]),
    ('P4', ['H02', 'E01', 'E02', 'E03', 'E04'], 'a .haro literal is read as it is written on the value path: hex a float, an exact exponent no number (H01 holds by the letter check, which reads through numlit too; a float exponent by the float reader)', COMPILE,
     [('            const t = if (self.haroNode(n)) numlit.plain(t0) else t0;\n', '            const t = t0;\n'),
      ('    const t = if (haro) numlit.plain(t0) else t0;\n', '    const t = t0;\n')]),
    ('P5', ['E09'], 'a .ring file reads an exponent literal as a number', COMPILE,
     [('            if (numlit.isExponent(t0) and !self.haroNode(n))\n', '            if (false and numlit.isExponent(t0) and !self.haroNode(n))\n'),
      ('    if (!haro and numlit.isExponent(t0)) return null;\n', '')]),
    ('P6', ['E02'], 'an exponent literal written with a point loses its point: 1.5e3 is the integer 1500', NUMLIT,
     [('        if (seen_point or is_float) out.appendSlice(A, ".0") catch return t;\n', '        if (is_float) out.appendSlice(A, ".0") catch return t;\n')]),
    ('P7', ['E05'], 'an exact exponent literal past its digits is refused without its float spelling', COMPILE,
     [('                if (numlit.isExponent(t0) and floatLiteral(t0) == null)\n', '                if (false and numlit.isExponent(t0) and floatLiteral(t0) == null)\n')]),
    ('P8', ['H05'], 'a hex literal past 64 bits wraps instead of being refused', NUMLIT,
     [('        if (v > (std.math.maxInt(u128) >> 4)) return PAST;\n        v = v * 16 + d;\n', '        v = (v *% 16 +% d) & 0xFFFFFFFFFFFFFFF;\n')]),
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
