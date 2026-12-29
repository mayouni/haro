r"""Build Softanza's engine for Haro's native ABI -- from a COPY of stzlib's engine sources at a stated ref, never stzlib's tree.

UNDER THE AUTHOR'S HARO-FIRST RULING, 2026-11-08: "Ring++ will be retired as Ring and all it's libraries, only Haro will remain." The only
build Haro could load was Ring++'s engine copy (ringpp runtime/engine-copy), older than stzlib's main; this brings the build here. Forked
from ringpp 98642d9 bench/engine_copy.py, carrying what Haro needs and nothing of Ring:

  1. `git archive <ref> libraries/stzlib/engine` of D:\GitHub\stzlib -> runtime/engine (gitignored), keeping its zig-out and .zig-cache
     across refreshes, so a refresh rebuilds only what changed. The ref is read, never checked out (stzlib's checkout stands on a branch)
  2. src/ring_api.zig := engine/ring_api_haro.zig, the backend over Haro's ABI; it exports the 37 names the bridges import, so no bridge
     file changes
  3. every domain's entry file gains rpp_init / rpp_abi_version (the names the VM looks for), handing the bridge's table to its registerAll
  4. build.zig: only the domains named in ONLY are built (batches share one cache); addRing does nothing; the three installs outside the
     domain loops are off; and NO Ring installation is searched -- the build is pointed at a folder that does not exist, so readRingMinor
     answers its default, 27, which only Ring's own backend reads. No Ring header is carried (D50)
  5. the ggml pool estimate for Qwen2.5-Coder 1.5B, a quarter more and a gigabyte (ringpp's K4 fix, 2026-10-20), re-applied after a copy

NOT CARRIED, named: ringpp's Linux patches (libcurl's config, ggml's and tree-sitter's feature macros, setenv) -- this machine builds for
Windows; a Linux Haro brings them when it is built. The --oracle and --official flavours, which served Ring and the oracle.

A FOLDER IS ALWAYS NAMED. `--dst=<folder>` is where the copy and its build go, and STZ_ENGINE_DIR then names that folder: a desk that
builds an engine of its own names a folder of its own. `--staging` is runtime/engine of this repository, the Haro desk's staging copy
of the shared engine: what is built there is what the shared folder receives next, so no other build goes there. With neither, nothing
is done (2026-11-13: a branch build made there by the default was taken for the shared engine's, and replaced without a notice).

  python engine/build_engine.py --dst=<folder>                    copy and patch from stzlib origin/main
  python engine/build_engine.py --dst=<folder> --ref=<commit>     from another ref
  python engine/build_engine.py --dst=<folder> --build            copy, patch and build every domain, in batches, ReleaseSafe (the engine's own default)
  python engine/build_engine.py --dst=<folder> --build stk_string stz_string   these only (the two string libraries go together:
                                                                  ring_bridge_string.zig compiles into both)
  python engine/build_engine.py --staging --build                 the Haro desk's staging copy, runtime/engine

Each batch checks the free space on the drive first and stops below 11 GB (this machine freezes under pressure; a hook refuses builds
under 10). What built and what did not is written to BUILT.txt in the folder, one line a domain; a run rewrites the lines of what it
built and keeps the others, so the file says what the folder holds.

RUST GROUPS (HARO-ENGINE-RUSTBUILD-01, 2026-12-20; stzlib's engine/rust/S2-BUILD-SPEC.md, the stzlib-rust desk's specification):

  python engine/build_engine.py --staging --build --rust=stz_text,stz_bits     these two from their Rust crates, every other domain by Zig
  python engine/build_engine.py --staging --build --rust=all                   every group of engine/rust/GROUPS.tsv from Rust
  python engine/build_engine.py --staging --build --rust=stz_bits stz_bits     this group alone, from Rust: a name after --build says
                                                                               what the run builds, in either language

The groups are read from the copy's engine/rust/GROUPS.tsv (group, crate folder, rustc target); a name not there is refused, and so is
a toolchain whose rustc -V is not the pin (rustc 1.99.1), before anything is built. The Zig batches run first, over the domains not
named in --rust; then one cargo build per group (--release --offline -j2, CARGO_TARGET_DIR=<folder>/rust-target, a gnullvm group
linked by rust/tools/zig-cc-gnullvm.cmd). The library goes to zig-out/bin/<group>.dll; the Zig library it replaces is kept once in
zig-out/zig-replaced/. BUILT.txt reads `built rust <sha256>` for it. GOING BACK: a build that does not name a group in --rust, and
builds it (it is named after --build, or nothing is), moves its kept Zig library back to zig-out/bin, or deletes the Rust one where no
Zig library was kept, so Zig's install writes its own; a group with no Zig domain (stz_agentslots) is then simply absent. Run the whole
under a memory cap (jobcap.py): cargo starts compilers of its own.
"""
import hashlib
import io, os, shutil, subprocess, sys, tarfile, time

STZLIB = r'D:\GitHub\stzlib'
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DST = os.path.join(ROOT, 'runtime', 'engine')
BACKEND = os.path.join(HERE, 'ring_api_haro.zig')
KEEP = ('.zig-cache', 'zig-out', 'BUILT.txt', 'REF.txt', 'SUMS.txt', 'rust-target')
BATCH = 12
FLOOR_GB = 11.0
GNULLVM = 'x86_64-pc-windows-gnullvm'
RUST_PIN = 'rustc 1.99.1'

RPP_A = """

// Haro (engine/build_engine.py): the same table, through the same ringlib_init, over Haro's backend of ring_api.zig. Two exports, named as
// the VM looks for them.
const RPP = @import("ring_api.zig");
export fn rpp_init(h: *const RPP.HostApi) callconv(.c) c_int {
    RPP.setHost(h);
    var dummy: u8 = 0;
    ring_bridge.ringlib_init(@ptrCast(&dummy));
    return 0;
}
export fn rpp_abi_version() callconv(.c) u32 {
    return 3;
}
"""
RPP_B = RPP_A.replace('ring_bridge.ringlib_init(@ptrCast(&dummy));', 'ringlib_init(@ptrCast(&dummy));')

NEURAL_OLD = "    const mem_size: usize = 128 * 1024 * 1024 + kv_len * n_new * n_head * n_layer * 24 + n_new * n_embd * n_layer * 64;"
NEURAL_NEW = (
    "    const mem_size_est: usize = 128 * 1024 * 1024 + kv_len * n_new * n_head * n_layer * 24 + n_new * n_embd * n_layer * 64;\n"
    "    // Haro's copy (ringpp's K4 fix, 2026-10-20): the estimate above is short for Qwen2.5-1.5B, so the model cannot run at all. A quarter more,\n"
    "    // and a constant gigabyte: the estimate under-counts something that does not grow with the prompt.\n"
    "    const mem_size: usize = mem_size_est + mem_size_est / 4 + 1024 * 1024 * 1024;")


def rw(path):
    s = io.open(path, encoding='utf-8', newline='').read()
    return s, ('\r\n' if '\r\n' in s else '\n')


def save(path, s):
    io.open(path, 'w', encoding='utf-8', newline='').write(s)


def free_gb(path):
    return shutil.disk_usage(path).free / 1e9


def copy_sources(ref):
    """the engine at `ref`, from git archive, into DST; the build's cache and output kept"""
    sha = subprocess.run(['git', 'rev-parse', '--short', ref], cwd=STZLIB, capture_output=True, text=True).stdout.strip()
    if not sha:
        sys.exit(f'no ref {ref!r} in {STZLIB}')
    os.makedirs(DST, exist_ok=True)
    for name in os.listdir(DST):
        if name in KEEP:
            continue
        p = os.path.join(DST, name)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    t0 = time.time()
    arc = subprocess.run(['git', 'archive', '--format=tar', sha, 'libraries/stzlib/engine'], cwd=STZLIB, capture_output=True)
    if arc.returncode != 0:
        sys.exit(arc.stderr.decode('utf-8', 'replace'))
    n = 0
    prefix = 'libraries/stzlib/engine/'
    with tarfile.open(fileobj=io.BytesIO(arc.stdout)) as tf:
        for m in tf.getmembers():
            if not m.name.startswith(prefix):
                continue
            rel = m.name[len(prefix):]
            if not rel or rel.split('/')[0] in ('zig-out', '.zig-cache'):
                continue
            out = os.path.join(DST, *rel.split('/'))
            if m.isdir():
                os.makedirs(out, exist_ok=True)
            elif m.isfile():
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with open(out, 'wb') as fh:
                    fh.write(tf.extractfile(m).read())
                n += 1
    open(os.path.join(DST, 'REF.txt'), 'w').write(f'stzlib {ref} = {sha}\n')
    print(f'copied {n} files of stzlib {ref} ({sha}) in {time.time() - t0:.0f} s')
    return sha


def patch_copy():
    shutil.copyfile(BACKEND, os.path.join(DST, 'src', 'ring_api.zig'))
    p = os.path.join(DST, 'src', 'neural_gen.zig')
    if os.path.exists(p):
        s, nl = rw(p)
        if s.count(NEURAL_OLD) == 1:
            save(p, s.replace(NEURAL_OLD, NEURAL_NEW.replace('\n', nl)))
            print('neural_gen.zig: the pool-size fix applied')
        elif 'mem_size_est' in s:
            print('neural_gen.zig: already carries the pool-size fix')
        elif 'graphPoolBytes' in s:
            # HARO-NEURALGEN-POOL-01, 2026-11-09: since stzlib fe871d7e2 the decoder sizes its pool from the graph it builds (a shape
            # pass, then the graph in a pool of exactly that size) -- the estimate this fix corrected is gone, and the fix with it
            print('neural_gen.zig: sizes its pool from the graph (stzlib fe871d7e2 on): the pool-size fix is not needed')
        else:
            print('neural_gen.zig: the line changed upstream -- the pool-size fix was NOT applied; check the 1.5B model runs')
    domains, skipped = [], []
    src = os.path.join(DST, 'src')
    for f in sorted(os.listdir(src)):
        if not f.endswith('_entry.zig'):
            continue
        dom = f[:-len('_entry.zig')]
        s, nl = rw(os.path.join(src, f))
        if '@export(&ring_bridge.ringlib_init, .{ .name = "ringlib_init" });' in s:
            s = s.rstrip('\r\n') + RPP_A.replace('\n', nl) + nl
        elif 'fn ringlib_init(' in s:
            s = s.rstrip('\r\n') + RPP_B.replace('\n', nl) + nl
        else:
            skipped.append((dom, 'no ringlib_init in the entry'))
            continue
        save(os.path.join(src, f), s)
        domains.append(dom)
    print(f'entries patched: {len(domains)}')
    for d, why in skipped:
        print(f'  skipped {d:18s} {why}')

    bz = os.path.join(DST, 'build.zig')
    s, nl = rw(bz)

    def patch(old, new):
        nonlocal s
        old, new = old.replace('\n', nl), new.replace('\n', nl)
        if s.count(old) != 1:
            sys.exit(f'build.zig: {s.count(old)} of {old[:70]!r} -- the engine\'s build.zig changed; read it before patching')
        s = s.replace(old, new)

    patch('pub fn build(b: *std.Build) void {',
          '/// Haro: only the domains named in the ONLY environment variable (comma-separated) are built, so batches share one cache.\n'
          'fn wanted(b: *std.Build, name: []const u8) bool {\n'
          '    const only = std.process.getEnvVarOwned(b.allocator, "ONLY") catch return false;\n'
          '    var it = std.mem.splitScalar(u8, only, \',\');\n'
          '    while (it.next()) |o| if (std.mem.eql(u8, std.mem.trim(u8, o, " "), name)) return true;\n'
          '    return false;\n'
          '}\n\n'
          'pub fn build(b: *std.Build) void {')
    patch('    for (core_domains) |dom| {\n', '    for (core_domains) |dom| {\n        if (!wanted(b, dom.name)) continue;\n')
    patch('    for (base_domains) |dom| {\n', '    for (base_domains) |dom| {\n        if (!wanted(b, dom.name)) continue;\n')
    for old in ('        b.installArtifact(studio);', '    b.installArtifact(static_lib);', '    b.installArtifact(gen_refdata);'):
        patch(old, old.replace('b.installArtifact', 'if (false) b.installArtifact'))
    patch('fn addRing(b: *std.Build, mod: *std.Build.Module, lib: *std.Build.Step.Compile, ring_dir: []const u8) void {\n'
          '    mod.addIncludePath(.{ .cwd_relative = b.fmt("{s}/language/include", .{ring_dir}) });\n'
          '    lib.addLibraryPath(.{ .cwd_relative = b.fmt("{s}/lib", .{ring_dir}) });\n'
          '    lib.linkSystemLibrary("ring");\n'
          '}',
          'fn addRing(b: *std.Build, mod: *std.Build.Module, lib: *std.Build.Step.Compile, ring_dir: []const u8) void {\n'
          '    // Haro: nothing references Ring\'s C API, and no part of Ring is carried (D50).\n'
          '    _ = b;\n    _ = mod;\n    _ = lib;\n    _ = ring_dir;\n'
          '}')
    patch('orelse (discoverRingDir(b) orelse {', 'orelse (@as(?[]const u8, "_no_ring_haro_D50") orelse {')
    save(bz, s)
    print('build.zig: ONLY from the environment; addRing a no-op; extra installs off; no Ring installation searched')
    return domains


def read_built():
    """BUILT.txt as it stands: group -> its record"""
    p = os.path.join(DST, 'BUILT.txt')
    out = {}
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            if '\t' in line:
                g, rec = line.rstrip('\r\n').split('\t', 1)
                out[g] = rec
    return out


def write_built(results, order):
    """this run's records over the ones it did not touch"""
    rec = read_built()
    rec.update(results)
    with open(os.path.join(DST, 'BUILT.txt'), 'w', encoding='utf-8', newline='\n') as fh:
        for g in order + sorted(k for k in rec if k not in order):
            if g in rec:
                fh.write(f'{g}\t{rec[g]}\n')


def write_sums(built):
    """SUMS.txt beside REF.txt: each library's sha256, its bytes and the commit it was built from. REF.txt names the commit of the sources alone,
    and a build of some names leaves the other libraries as an earlier commit made them. `?` stands for a commit nobody wrote down."""
    p = os.path.join(DST, 'SUMS.txt')
    ref = open(os.path.join(DST, 'REF.txt')).read().split()[-1]
    had = {}
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            if not line.startswith('#'):
                name, sha, _, commit = line.split()
                had[name] = (sha, commit)
    bindir = os.path.join(DST, 'zig-out', 'bin')
    with open(p, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('# library\tsha256\tbytes\tthe stzlib commit it was built from\n')
        for f in sorted(n for n in os.listdir(bindir) if n.endswith('.dll')):
            b = open(os.path.join(bindir, f), 'rb').read()
            sha = hashlib.sha256(b).hexdigest()
            commit = ref if f[:-4] in built else had[f][1] if had.get(f, ('',))[0] == sha else '?'
            fh.write(f'{f}\t{sha}\t{len(b)}\t{commit}\n')


def rust_groups():
    """the copy's engine/rust/GROUPS.tsv: group -> (crate folder, target)"""
    p = os.path.join(DST, 'rust', 'GROUPS.tsv')
    table = {}
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            if line.startswith('#') or not line.strip():
                continue
            g, folder, target = line.rstrip('\r\n').split('\t')
            table[g] = (folder, target)
    return table


def rust_env():
    env = dict(os.environ)
    env['RUSTUP_TOOLCHAIN'] = env.get('STZ_RUST_TOOLCHAIN', 'stable')
    env['RUSTUP_AUTO_INSTALL'] = '0'
    env['CARGO_TARGET_DIR'] = os.path.join(DST, 'rust-target')
    return env


def cargo_bin(name):
    return os.path.join(os.environ.get('USERPROFILE', ''), '.cargo', 'bin', name)


def rust_toolchain():
    """rustc -V, or None when it cannot run"""
    try:
        return subprocess.run([cargo_bin('rustc'), '-V'], env=rust_env(), capture_output=True, text=True).stdout.strip()
    except OSError:
        return None


def go_back(groups, before):
    """S2-BUILD-SPEC section 4: each group that was built by Rust and is now built without it returns to Zig"""
    bindir = os.path.join(DST, 'zig-out', 'bin')
    kept = os.path.join(DST, 'zig-out', 'zig-replaced')
    back = {}
    for g in groups:
        k = os.path.join(kept, g + '.dll')
        live = os.path.join(bindir, g + '.dll')
        if os.path.exists(k):
            if os.path.exists(live):
                os.remove(live)
            shutil.move(k, live)
            back[g] = 'kept Zig library restored'
        elif before.get(g, '').startswith('built rust') and os.path.exists(live):
            os.remove(live)
            back[g] = 'Rust library deleted'
    for g, what in back.items():
        print(f'{g}\tback to Zig: {what}', flush=True)
    return back


def rust_build(groups, before):
    """S2-BUILD-SPEC section 3, its appendix's function, one cargo build a group; a Rust library over a Rust one is not kept as Zig"""
    rust = os.path.join(DST, 'rust')
    table = rust_groups()
    env = rust_env()
    bindir = os.path.join(DST, 'zig-out', 'bin')
    kept = os.path.join(DST, 'zig-out', 'zig-replaced')
    os.makedirs(kept, exist_ok=True)
    results = {}
    for g in groups:
        folder, target = table[g]
        gb = free_gb(DST)
        if gb < FLOOR_GB:
            print(f'STOPPED before {g}: {gb:.1f} GB free, under the {FLOOR_GB:.0f} GB floor', flush=True)
            results[g] = 'not built (disk)'
            continue
        cmd = [cargo_bin('cargo'), 'build', '--release', '--offline', '-j2', '-p', g]
        genv = dict(env)
        if target == GNULLVM:
            cmd += ['--target', GNULLVM]
            genv['CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_LINKER'] = os.path.join(rust, 'tools', 'zig-cc-gnullvm.cmd')
            out = os.path.join(DST, 'rust-target', GNULLVM, 'release', g + '.dll')
        else:
            out = os.path.join(DST, 'rust-target', 'release', g + '.dll')
        t0 = time.time()
        r = subprocess.run(cmd, cwd=rust, env=genv, capture_output=True, timeout=7200)
        dt = time.time() - t0
        if r.returncode != 0 or not os.path.exists(out):
            results[g] = 'FAILED'
            print(f'{g}\tFAILED\t{dt:.0f} s\n' + r.stderr.decode('utf-8', 'replace')[-800:], flush=True)
            continue
        live = os.path.join(bindir, g + '.dll')
        was_rust = before.get(g, '').startswith('built rust')
        if os.path.exists(live) and not was_rust and not os.path.exists(os.path.join(kept, g + '.dll')):
            shutil.move(live, os.path.join(kept, g + '.dll'))
        shutil.copyfile(out, live)
        sha = hashlib.sha256(open(live, 'rb').read()).hexdigest()
        results[g] = 'built rust ' + sha
        print(f'{g}\tbuilt rust {sha}\t{dt:.0f} s', flush=True)
    return results


def build(domains, rust=(), back=()):
    before = read_built()
    went = go_back(back, before)
    zig_env = dict(os.environ)
    zig_env['ZIG_GLOBAL_CACHE_DIR'] = os.path.join(ROOT, 'runtime', 'zig-global')
    results = {}
    t_all = time.time()
    for k in range(0, len(domains), BATCH):
        batch = domains[k:k + BATCH]
        gb = free_gb(DST)
        if gb < FLOOR_GB:
            print(f'STOPPED before batch {k // BATCH + 1}: {gb:.1f} GB free, under the {FLOOR_GB:.0f} GB floor', flush=True)
            for d in domains[k:]:
                results[d] = 'not built (disk)'
            break
        env = dict(zig_env)
        env['ONLY'] = ','.join(batch)
        t0 = time.time()
        r = subprocess.run(['zig', 'build', '-j2'], cwd=DST, env=env, capture_output=True, timeout=3600)
        dt = time.time() - t0
        bindir = os.path.join(DST, 'zig-out', 'bin')
        for d in batch:
            ok = os.path.exists(os.path.join(bindir, d + '.dll'))
            results[d] = 'built' if ok else 'FAILED'
        tail = r.stderr.decode('utf-8', 'replace')[-600:] if r.returncode != 0 else ''
        print(f'batch {k // BATCH + 1}: {",".join(batch)} -- exit {r.returncode}, {dt:.0f} s, {free_gb(DST):.1f} GB free'
              + (f'\n{tail}' if tail else ''), flush=True)
    for d in domains:
        results.setdefault(d, 'not built')
    for g in went:
        if g not in domains:
            results[g] = 'absent (back to Zig: no Zig domain)'
    nb = sum(1 for v in results.values() if v == 'built')
    rres = rust_build(list(rust), before) if rust else {}
    results.update(rres)
    write_built(results, list(domains) + list(rust))
    write_sums([g for g, v in results.items() if v.startswith('built')])
    nr = sum(1 for v in rres.values() if v.startswith('built rust'))
    print(f'ENGINE {nb} of {len(domains)} domains built by Zig, {nr} of {len(rust)} groups by Rust, in {time.time() - t_all:.0f} s; '
          + os.path.join(DST, 'BUILT.txt'))
    return 0 if nb == len(domains) and nr == len(rust) else 1


def a_folder(text):
    """a --dst value names a folder: not empty, and not this repository's staging folder under another spelling"""
    if not text.strip():
        return False
    return os.path.normcase(os.path.abspath(text)) != os.path.normcase(os.path.join(ROOT, 'runtime', 'engine'))


def main():
    global DST
    ref = 'origin/main'
    # 2026-11-09: `--help` was not parsed, so it refreshed the copy from origin/main (stzlib-haroport, reported). Anything this does not
    # read is refused before any work.
    if any(a in ('-h', '--help', '/?') for a in sys.argv[1:]):
        print(__doc__)
        return 0
    unknown = [a for a in sys.argv[1:] if a.startswith('-') and a not in ('--build', '--staging')
               and not a.startswith(('--ref=', '--dst=', '--rust='))]
    if unknown:
        print('build_engine: not an option here: ' + ' '.join(unknown) + ' -- `--help` lists them; nothing was done')
        return 2
    for a in sys.argv[1:]:
        if a.startswith('--ref='):
            ref = a[6:]
        elif a.startswith('--dst='):
            # another folder for the copy and its build (2026-11-08: D: was at its floor, C:\haro-engine on the author's word);
            # stzlib finds it through STZ_ENGINE_DIR
            DST = os.path.abspath(a[6:])
    named = [a for a in sys.argv[1:] if a.startswith('--dst=')]
    if '--staging' in sys.argv[1:] and named:
        print('build_engine: --staging and --dst name two folders -- give one; nothing was done')
        return 2
    if '--staging' not in sys.argv[1:] and not named:
        print('build_engine: no folder named -- give --dst=<your folder> for an engine of your own (STZ_ENGINE_DIR then names it); '
              "--staging is the Haro desk's staging copy of the shared engine, runtime/engine. Nothing was done")
        return 2
    if named and not a_folder(named[0][6:]):
        print('build_engine: --dst= names no folder, or names the staging folder (say --staging for that); nothing was done')
        return 2
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    rust_arg = [a[7:] for a in sys.argv[1:] if a.startswith('--rust=')]
    if rust_arg and '--build' not in sys.argv[1:]:
        print('build_engine: --rust is read with --build; nothing was done')
        return 2
    if not os.path.isdir(STZLIB):
        print('SKIP: no stzlib at ' + STZLIB)
        return 0
    copy_sources(ref)
    domains = patch_copy()
    table = rust_groups()
    rust = []
    for a in rust_arg:
        rust += [g.strip() for g in a.split(',') if g.strip()]
    if rust == ['all']:
        rust = sorted(table)
    unknown = [g for g in rust if g not in table]
    if unknown:
        print('build_engine: not a Rust group of engine/rust/GROUPS.tsv: ' + ' '.join(unknown) + '; nothing was built')
        return 2
    if rust:
        v = rust_toolchain()
        if not v or not v.startswith(RUST_PIN + ' '):
            print(f'build_engine: the toolchain reports {v!r}, not {RUST_PIN}; nothing was built')
            return 2
    if names:
        rust = [g for g in rust if g in names]
    every = list(dict.fromkeys(domains + sorted(table)))
    built_here = [g for g in every if not names or g in names]
    back = [g for g in built_here if g not in rust]
    domains = [d for d in domains if d in built_here and d not in rust]
    if '--build' in sys.argv:
        return build(domains, rust, back)
    print('copy at: ' + DST)
    return 0


if __name__ == '__main__':
    sys.exit(main())
