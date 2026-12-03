"""Every protection of v0.83 switched off in turn: the court must fail, for the fixtures that protection exists for. A plant is text
substitutions in one file of vm/src, built for wasm32-wasi into runtime/v83/plant-build (ReleaseSmall, -j2, one build at a time, and only when the
machine has 8 GB free), and the court run with that haro.wasm. Every file is restored byte for byte, verified by its digest, and
restored even when a build fails or the script is stopped.

  python spike/v83/plants.py            all plants
  python spike/v83/plants.py P1 P3      some
"""
import ctypes, hashlib, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
VM_DIR = os.path.join(ROOT, 'vm')
SRC = os.path.join(VM_DIR, 'src')
HARO = os.path.join(SRC, 'haro.zig')
MAIN = os.path.join(SRC, 'main.zig')
PLAT = os.path.join(SRC, 'plat.zig')
OUT = os.path.join(ROOT, 'runtime', 'v83', 'plant-build')
COURT = os.path.join(HERE, 'court.py')
NEED_GB = 8.0

PLANTS = [
    ('P1', ['W05'], "System is not refused on WASI: C's system() answers -1 and the program goes on", MAIN,
     [('                        if (plat.wasi) {\n'
       '                            self.pending = "Error (COMMAND_NOT_STARTED) : this haro runs where no program can be started (a browser)";\n'
       '                            continue :dispatch .raise;\n'
       '                        }\n'
       '                        if (isInvocation(regs[A])) {',
       '                        if (isInvocation(regs[A])) {')]),
    ('P2', ['W06'], 'a load of a declaration looks for the forge first, and is refused for the wrong reason', HARO,
     [('    if (plat.wasi) return forgeRefused(alloc, p, "a declaration is loaded and this haro starts no forge where no program can be started (a browser); written", 1);\n'
       '    const home = forgeHome(alloc) orelse\n'
       '        return forgeRefused(alloc, p, "a declaration is loaded and this haro finds no forge (HARO_HOME names its folder); written", 1);\n',
       '    const home = forgeHome(alloc) orelse\n'
       '        return forgeRefused(alloc, p, "a declaration is loaded and this haro finds no forge (HARO_HOME names its folder); written", 1);\n'
       '    if (plat.wasi) return forgeRefused(alloc, p, "a declaration is loaded and this haro starts no forge where no program can be started (a browser); written", 1);\n')]),
    ('P3', ['W01', 'W09'], "clock() declared as C long on WASI, where WASI's C library answers 64 bits: the module does not validate", MAIN,
     [('extern "c" fn clock() if (@import("builtin").os.tag == .wasi) i64 else c_long;', 'extern "c" fn clock() c_long;')]),
    ('P4', ['W09'], 'a C function WASI lacks is left undefined: the module imports tcgetattr from env', PLAT,
     [('        @export(&absent.tcgetattr, .{ .name = "tcgetattr" });\n', '')]),
    ('P5', ['W11', 'W12'], "the page's offset from UTC is not read: haro.wasm says UTC's hour", MAIN,
     [('        if (getenv("HARO_UTC_OFFSET")) |z| {', '        if (getenv("HARO_UTC_OFFSET_NOT_READ")) |z| {')]),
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
            b = subprocess.run(['zig', 'build', '-Dtarget=wasm32-wasi', '-Doptimize=ReleaseSmall', '-j2', '-p', OUT], cwd=VM_DIR, capture_output=True, timeout=3600)
            restore()
            if b.returncode != 0:
                print(f'{pid} BUILD FAILED: {b.stderr.decode("utf-8", "replace")[-400:]}', flush=True)
                results.append((pid, 'BUILD FAILED'))
                continue
            exe = os.path.join(OUT, 'bin', 'haro.wasm')
            r = subprocess.run([sys.executable, COURT, '--wasm', exe], capture_output=True, timeout=900)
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
