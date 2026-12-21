"""D109's run-time estate check: stzlib's narrated tests that reach a changed call, run on v0.86 (the shared haro.exe) and on
v0.87, one process at a time. Prints each test's exit code and last line on both, and whether they agree. Run with python -I."""
import os
import subprocess

ROOT = 'D:/GitHub/haro/runtime/stzlib-main/66cd931e9/libraries/stzlib/base/test'
TESTS = ['excursions/invariants_narrated.haro', 'gpu/gpu_f16_narrated.haro', 'gpu/gpu_fuzz_narrated.haro',
         'graphics/graph_force_gpu_narrated.haro', 'math/m7_engine_narrated.haro', 'math/plane_path_narrated.haro',
         'regex/softanzuter_s1_narrated.haro', 'stats/spc_narrated.haro']
BUILDS = [('v0.86', 'D:/GitHub/haro/vm/zig-out/bin/haro.exe'), ('v0.87', 'D:/GitHub/haro/runtime/v87/fast/bin/haro.exe')]
env = dict(os.environ, STZ_ENGINE_DIR='C:/haro-engine', HARO_NOIMAGE='1')

for t in TESTS:
    res = []
    for tag, exe in BUILDS:
        d, f = os.path.split(os.path.join(ROOT, t))
        try:
            r = subprocess.run([exe, f], cwd=d, env=env, capture_output=True, timeout=1500)
            out = (r.stdout + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n').strip().splitlines()
            tail = [l for l in out if l.strip()][-1:] or ['(no output)']
            res.append((tag, r.returncode, tail[0][:160]))
        except subprocess.TimeoutExpired:
            res.append((tag, None, 'TIMEOUT'))
    agree = res[0][1] == res[1][1]
    print(f'{t}: {"AGREE" if agree else "DIFFER"}', flush=True)
    for tag, rc, last in res:
        print(f'    {tag} exit {rc}: {last}', flush=True)
