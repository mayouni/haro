"""Every protection of v0.86 switched off in turn: the court must fail, for the fixtures that protection exists for. A plant is text
substitutions in vm/src/main.zig, built into runtime/v86/plant-build (ReleaseFast, -j2, one build at a time, under stzlib's jobcap.py
with a memory cap, and only when the machine has 8 GB free), and the court run on that build alone. Every file is restored byte for
byte, verified by its digest, and restored even when a build fails or the script is stopped.

jobcap.py is read from stzlib's origin/main (engine/tools/jobcap.py) into runtime/v86/ when it is not there already.

  python -I spike/v86/plants.py            all plants
  python -I spike/v86/plants.py P1 P3      some
"""
import ctypes, hashlib, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
sys.path.insert(0, ROOT)
import paths

VM_DIR = os.path.join(ROOT, 'vm')
MAIN_ZIG = os.path.join(VM_DIR, 'src', 'main.zig')
OUT = os.path.join(ROOT, 'runtime', 'v86', 'plant-build')
COURT = os.path.join(HERE, 'court.py')
JOBCAP = os.path.join(ROOT, 'runtime', 'v85', 'jobcap.py')
CAP_MB = 6000
NEED_GB = 8.0

FLOATS = ['F01', 'F02', 'F03', 'F04', 'F05', 'F06', 'F07']
KEEP = '        if (float_in and self.strictAt(pc)) return Value.num(d);\n'
PLANTS = [
    ('P1', FLOATS, 'a whole answer is an integer whatever the argument (v0.85)', MAIN_ZIG, [(KEEP, '        _ = self;\n        _ = pc;\n        _ = float_in;\n')]),
    ('P2', ['K05'], 'a float argument keeps a float answer in .ring code too', MAIN_ZIG,
     [(KEEP, '        _ = self;\n        _ = pc;\n        if (float_in) return Value.num(d);\n')]),
    ('P3', ['K01', 'K02', 'K03'], 'every argument in .haro code gives a float, an integer or a decimal included', MAIN_ZIG,
     [(KEEP, '        _ = float_in;\n        if (self.strictAt(pc)) return Value.num(d);\n')]),
    ('P4', ['F03'], 'Pow and ATan2 read only their first argument for a float', MAIN_ZIG,
     [('regs[A].tag == .num or regs[A + 1].tag == .num),\n                    .sinh', 'regs[A].tag == .num),\n                    .sinh'),
      ('regs[A].tag == .num or regs[A + 1].tag == .num),\n                    .direxists', 'regs[A].tag == .num),\n                    .direxists')]),
    ('P5', ['F03', 'F05'], 'Sqrt left out of the family', MAIN_ZIG,
     [('.sqrt => out = self.mathOut(pc, @sqrt(asF64(regs[A])), regs[A].tag == .num),', '.sqrt => out = narrow(@sqrt(asF64(regs[A]))),')]),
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
