"""Every protection of v0.85 switched off in turn: the court must fail, for the fixtures that protection exists for. A plant is text
substitutions in vm/src/haro.zig, built into runtime/v85/plant-build (ReleaseFast, -j2, one build at a time, under stzlib's jobcap.py
with a memory cap, and only when the machine has 8 GB free), and the court run on that build alone. Every file is restored byte for
byte, verified by its digest, and restored even when a build fails or the script is stopped.

jobcap.py is read from stzlib's origin/main (engine/tools/jobcap.py) into runtime/v85/ when it is not there already.

  python -I spike/v85/plants.py            all plants
  python -I spike/v85/plants.py P1 P3      some
"""
import ctypes, hashlib, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
sys.path.insert(0, ROOT)
import paths

VM_DIR = os.path.join(ROOT, 'vm')
HARO_ZIG = os.path.join(VM_DIR, 'src', 'haro.zig')
OUT = os.path.join(ROOT, 'runtime', 'v85', 'plant-build')
COURT = os.path.join(HERE, 'court.py')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
CAP_MB = 6000
NEED_GB = 8.0

ERRS = ['C02', 'C03', 'C05', 'C06', 'C08']
PLANTS = [
    ('P1', ERRS, 'check ends with 0 whatever its report counts (v0.84)', HARO_ZIG,
     [('        if (c.err > 0) std.process.exit(1);\n', '')]),
    ('P2', ['C04'], 'a warning ends check with 1, as an error does', HARO_ZIG,
     [('        if (c.err > 0) std.process.exit(1);\n', '        if (c.err + c.warn > 0) std.process.exit(1);\n')]),
    ('P3', ['C09'], '`check --facts` ends with 1 when a record holds an error, so a reader of the data reads a refusal', HARO_ZIG,
     [('            try w.flush();\n            return;\n        }\n        var last_file: []const u8 = "";\n',
       '            try w.flush();\n            if (report.counts().err > 0) std.process.exit(1);\n            return;\n        }\n'
       '        var last_file: []const u8 = "";\n')]),
    ('P4', ['C01', 'C04', 'C07'], 'check ends with 1 on every report, a clean one included', HARO_ZIG,
     [('        if (c.err > 0) std.process.exit(1);\n', '        if (c.err >= 0) std.process.exit(1);\n')]),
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


def jobcap():
    if not os.path.isfile(JOBCAP):
        os.makedirs(os.path.dirname(JOBCAP), exist_ok=True)
        r = subprocess.run(['git', '-C', paths.STZLIB, 'show', 'origin/main:libraries/stzlib/engine/tools/jobcap.py'], capture_output=True)
        if r.returncode != 0:
            sys.exit('jobcap.py could not be read from stzlib origin/main: ' + r.stderr.decode('utf-8', 'replace'))
        open(JOBCAP, 'wb').write(r.stdout)
    return JOBCAP


def main():
    want = set(sys.argv[1:])
    files = {p for _, _, _, p, _ in PLANTS}
    originals = {p: open(p, 'rb').read() for p in files}
    cap = jobcap()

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
            b = subprocess.run([sys.executable, '-I', cap, '--mb', str(CAP_MB), '--', 'zig', 'build', '-Doptimize=ReleaseFast', '-j2',
                                '-p', OUT], cwd=VM_DIR, capture_output=True, timeout=3600)
            restore()
            said = (b.stdout + b.stderr).decode('utf-8', 'replace')
            peak = re.search(r'peak committed (\d+) MB', said)
            if b.returncode != 0:
                print(f'{pid} BUILD FAILED: {said[-400:]}', flush=True)
                results.append((pid, 'BUILD FAILED'))
                continue
            exe = os.path.join(OUT, 'bin', 'haro.exe')
            r = subprocess.run([sys.executable, '-I', COURT, '--vm', exe], capture_output=True, timeout=900)
            out = r.stdout.decode('utf-8', 'replace')
            failed = re.findall(r'^([A-Z]\d+) FAIL', out, re.M)
            verdict = 'CAUGHT' if all(f in failed for f in fixtures) else 'MISSED'
            print(f'{pid} {verdict} ({why}): wanted {", ".join(fixtures)}, failed {", ".join(failed) or "none"}; built in '
                  f'{time.time() - t0:.0f} s, peak {peak.group(1) if peak else "?"} MB', flush=True)
            results.append((pid, verdict))
    finally:
        restore()
    caught = sum(1 for _, v in results if v == 'CAUGHT')
    print(f'PLANTS {caught} of {len(results)} caught')
    return 0 if caught == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
