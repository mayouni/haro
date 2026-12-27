r"""Softanza's engine for the browser build of Haro (v0.100, D128): the sources of the modules a page can hold, ready to be linked INTO haro.wasm.

On a desktop each domain of the engine is a library haro.exe opens while a program runs. A page has no such library to open, so the
modules chosen here are compiled into haro.wasm itself, and `LoadLib` of a module's library finds it there, by its name.

  python engine/build_web.py --dst=<folder>                 copy the engine's sources at the ref below and write the web entry
  python engine/build_web.py --dst=<folder> --ref=<commit>  from another ref of stzlib
  python engine/build_web.py --dst=<folder> --only=stz_solver,stz_graph    these modules alone
  python engine/build_web.py --library=<folder>             Softanza's core library as a page loads it, in <folder>/softanza/
  python engine/build_web.py --forge=<file.json>            the forge's files as a page is given them, one JSON object

Then, from vm/ (one heavy job at a time, under jobcap.py):

  zig build -Dtarget=wasm32-wasi -Doptimize=ReleaseSmall -Dengine=<folder> -p <prefix>

What it writes in the folder: src/ and three vendored C libraries of the engine, by `git archive` of stzlib (its checkout is never
touched); src/ring_api.zig replaced by engine/ring_api_haro.zig, as build_engine.py does; src/haro_web_engine.zig, which names each
module and calls its own registration; and src/haro_web_none.zig, a thread and a library in a page that has neither. The lines
changed in the copy are PATCHES, below. REF.txt says the commit, MODULES.txt the modules.
"""
import io, json, os, re, shutil, subprocess, sys, tarfile

STZLIB = os.environ.get('STZLIB') or r'D:\GitHub\stzlib'
HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, 'ring_api_haro.zig')
REF = 'b1df173d2'
PREFIX = 'libraries/stzlib/engine/'
VENDOR = ('vendor/pcre2', 'vendor/utf8proc', 'vendor/snowball', 'vendor/wgpu/include')

# What a page lacks, said to the engine in its own terms: a thread that cannot be started, a library that cannot be opened. The
# engine already answers both (it does the work itself; it says there is no graphics card), so its code is not changed: in the
# copy, `std.Thread` and `std.DynLib` name these two.
WEB_NONE = '''//! Written by engine/build_web.py: a thread and a library, in a page that starts and opens none.
const std = @import("std");
pub const Thread = struct {
    pub const Mutex = std.Thread.Mutex;
    pub fn spawn(_: anytype, comptime _: anytype, _: anytype) error{SystemResources}!Thread {
        return error.SystemResources;
    }
    pub fn join(_: Thread) void {}
    pub fn detach(_: Thread) void {}
    pub fn getCpuCount() error{Unsupported}!usize {
        return 1;
    }
    pub fn sleep(_: u64) void {}
};
pub const DynLib = struct {
    pub fn open(_: []const u8) error{FileNotFound}!DynLib {
        return error.FileNotFound;
    }
    pub fn lookup(_: *DynLib, comptime T: type, _: [:0]const u8) ?T {
        return null;
    }
    pub fn close(_: *DynLib) void {}
};
'''

# Lines that hold only where an address is 64 bits (a page's is 32): each is changed in the copy, and a ref whose line reads
# otherwise stops this script. Reported to stzlib's desk (ENGINE-32BIT-01).
PATCHES = [
    ('geo_process.zig', 'seed +% (s + 1) *% 0x9E3779B97F4A7C15, pts)', 'seed +% (@as(u64, s) + 1) *% 0x9E3779B97F4A7C15, pts)'),
    ('geo_stats.zig', 'seed +% (s + 1) *% 0x9E3779B97F4A7C15, pts)', 'seed +% (@as(u64, s) + 1) *% 0x9E3779B97F4A7C15, pts)'),
    ('geo_stats.zig', 'seed +% (k + 7) *% 0x9E3779B97F4A7C15, &pbuf)', 'seed +% (@as(u64, k) + 7) *% 0x9E3779B97F4A7C15, &pbuf)'),
    ('ann.zig', 'init(seed +% built *% 0x9E3779B97F4A7C15)', 'init(seed +% @as(u64, built) *% 0x9E3779B97F4A7C15)'),
    # a page takes no lock on a file: it has no graphics card to hold one for
    ('gpu.zig', 'if (lease_file) |f| {\n        f.unlock();\n', 'if (lease_file) |f| {\n'),
    ('gpu.zig', 'fn tryLockFile(f: std.fs.File) !bool {\n', 'fn tryLockFile(f: std.fs.File) !bool {\n    if (builtin.os.tag == .wasi) return error.Unsupported;\n'),
    ('random.zig', 'allocator.alloc(i64, range) catch return 0;', 'allocator.alloc(i64, @intCast(range)) catch return 0;'),
]

# The modules a page holds. Each is Zig alone, or Zig over one of the three C libraries above; none opens a file, a socket, a
# device or another library. (library, its bridge)
MODULES = [
    ('stk_string', 'string'), ('stz_string', 'string'), ('stz_regex', 'regex'), ('stz_unicode', 'unicode'), ('stz_text', 'text'),
    ('stz_similarity', 'similarity'), ('stz_natlang', 'natlang'), ('stz_pattern', 'pattern'), ('stz_stringart', 'stringart'),
    ('stz_number', 'number'), ('stz_arith', 'arith'), ('stz_numtheory', 'numtheory'), ('stz_intseq', 'intseq'),
    ('stz_bits', 'bits'), ('stz_random', 'random'), ('stz_solver', 'solver'), ('stz_constraint', 'constraint'),
    ('stz_list', 'list'), ('stz_hashmap', 'hashmap'), ('stz_sequence', 'sequence'), ('stz_splitter', 'splitter'),
    ('stz_table', 'table'), ('stz_csv', 'csv'), ('stz_json', 'json'), ('stz_html', 'html'), ('stz_url', 'url'),
    ('stz_uuid', 'uuid'), ('stz_datetime', 'datetime'), ('stz_timeline', 'timeline'), ('stz_statemachine', 'statemachine'),
    ('stz_histogram', 'histogram'), ('stz_validator', 'validator'), ('stz_relations', 'relations'), ('stz_geo', 'geo'),
    ('stz_graph', 'graph'), ('stz_stats', 'stats'), ('stz_gridnav', 'gridnav'), ('stz_display', 'display'), ('stz_bytes', 'bytes'), ('stz_value', 'value'),
]

# Nine functions of the text module read dictionaries of 19 MB (WordNet; the word forms of English, French and Arabic; the weights
# of the word-class tagger). A page is not given them: these functions are not registered in the copy, so a program that calls one
# is told its name is unknown, at its line, and never a wrong answer.
WITHHELD = ('postagslist', 'namedentitieslist', 'synonymslist', 'hypernymslist', 'aresynonyms', 'lemmatized', 'lemmatizewordslist',
            'arabicalefrepaired', 'isknownword')


def arg(name, default=None):
    for a in sys.argv[1:]:
        if a.startswith('--' + name + '='):
            return a.split('=', 1)[1]
    return default


# Softanza's library for a page. Its core is written in Haro files whole and is taken as it is. One file is written here in its
# place: the core's loader of the engine's text module, which looks for a library file by the name of the operating system; in a
# page the module is part of haro.wasm, and the loader is one LoadLib.
PAGE_LOADERS = {
    'engine/stk_string.haro': '# Softanza\'s engine in a page: the text module is part of haro.wasm (Haro, engine/build_web.py).\n'
                              '$tStkStringLib = "stk_string"\n$hStkStringHandle = LoadLib($tStkStringLib)\n',
}


def library(ref):
    """-> {path: text}: Softanza's core library at `ref`, as a page loads it (`load "softanza/core/stkLib.haro"`)."""
    sha = subprocess.run(['git', '-C', STZLIB, 'rev-parse', '--short', ref], capture_output=True, text=True).stdout.strip()
    if not sha:
        sys.exit(f'no ref {ref!r} in {STZLIB}')
    arc = subprocess.run(['git', '-C', STZLIB, 'archive', '--format=tar', sha, '--', 'libraries/stzlib/core'], capture_output=True)
    if arc.returncode != 0:
        sys.exit(arc.stderr.decode('utf-8', 'replace'))
    out = {}
    with tarfile.open(fileobj=io.BytesIO(arc.stdout)) as tf:
        for m in tf.getmembers():
            rel = m.name[len('libraries/stzlib/'):]
            if m.isfile() and rel.endswith('.haro') and '/test/' not in rel and '/doc/' not in rel and '/temp/' not in rel:
                out['softanza/' + rel] = tf.extractfile(m).read().decode('utf-8').replace('\r\n', '\n')
    for rel, text in PAGE_LOADERS.items():
        out['softanza/' + rel] = text
    return out, sha


def library_loaders(ref):
    """-> {path: text}: the loaders of PAGE_LOADERS as stzlib writes them at `ref`, for a desktop, where the engine is a folder of
    library files."""
    out = {}
    for rel in PAGE_LOADERS:
        r = subprocess.run(['git', '-C', STZLIB, 'show', f'{ref}:libraries/stzlib/{rel}'], capture_output=True)
        if r.returncode != 0:
            sys.exit(r.stderr.decode('utf-8', 'replace'))
        out['softanza/' + rel] = r.stdout.decode('utf-8').replace('\r\n', '\n')
    return out


def forge_files(spike):
    """-> the names of the files a page needs to forge a declared language's court and judge with it: the forge, what stands
    between a program and a court, Haro's standard language of doors, and every library one of them loads."""
    want, seen = ['forge.haro', 'judge_lib.haro', 'doors.haro'], []
    while want:
        name = want.pop()
        if name in seen or not os.path.exists(os.path.join(spike, name)):
            continue
        seen.append(name)
        text = io.open(os.path.join(spike, name), encoding='utf-8').read()
        want += re.findall(r'load \\?"([A-Za-z_]+\.haro)', text)
        # a declaration carried here names the file of its court's cases, read from its own folder when it is forged (D98)
        if re.match(r'(?:\s|#[^\n]*\n|--[^\n]*\n)*DEFINE\s', text):
            cases = re.search(r'\bCOURT\s+"([^"]+)"', text)
            if cases and os.path.exists(os.path.join(spike, *cases.group(1).split('/'))):
                seen.append(cases.group(1))
    return sorted(seen)


def main():
    forge = arg('forge')
    if forge:
        spike = os.path.join(os.path.dirname(HERE), 'spike')
        names = forge_files(spike)
        doc = {n: io.open(os.path.join(spike, *n.split('/')), encoding='utf-8').read().replace('\r\n', '\n') for n in names}
        io.open(forge, 'w', encoding='utf-8', newline='\n').write(json.dumps(doc, ensure_ascii=False))
        print(f'{len(names)} files of the forge in {forge}')
        return
    lib = arg('library')
    if lib:
        files, sha = library(arg('ref', REF))
        for rel, text in files.items():
            p = os.path.join(os.path.abspath(lib), *rel.split('/'))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, 'w', encoding='utf-8', newline='\n').write(text)
        print(f'{len(files)} files of Softanza\'s core library at stzlib {sha}, in {os.path.abspath(lib)}')
        return
    dst = arg('dst')
    if not dst:
        sys.exit(__doc__)
    dst = os.path.abspath(dst)
    ref = arg('ref', REF)
    only = [m for m in (arg('only') or '').split(',') if m]
    mods = [m for m in MODULES if not only or m[0] in only]
    unknown = [m for m in only if m not in [x[0] for x in MODULES]]
    if unknown:
        sys.exit('no such module for a page: ' + ', '.join(unknown))
    sha = subprocess.run(['git', '-C', STZLIB, 'rev-parse', '--short', ref], capture_output=True, text=True).stdout.strip()
    if not sha:
        sys.exit(f'no ref {ref!r} in {STZLIB}')
    for name in ('src', 'vendor'):
        shutil.rmtree(os.path.join(dst, name), ignore_errors=True)
    os.makedirs(dst, exist_ok=True)
    paths = [PREFIX + 'src'] + [PREFIX + v for v in VENDOR]
    arc = subprocess.run(['git', '-C', STZLIB, 'archive', '--format=tar', sha, '--'] + paths, capture_output=True)
    if arc.returncode != 0:
        sys.exit(arc.stderr.decode('utf-8', 'replace'))
    n = 0
    with tarfile.open(fileobj=io.BytesIO(arc.stdout)) as tf:
        for m in tf.getmembers():
            if not m.isfile() or not m.name.startswith(PREFIX):
                continue
            rel = m.name[len(PREFIX):]
            if rel.startswith('src/fuzz_seeds/'):
                continue
            out = os.path.join(dst, *rel.split('/'))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, 'wb') as fh:
                fh.write(tf.extractfile(m).read())
            n += 1
    src = os.path.join(dst, 'src')
    for name in os.listdir(src):
        if not name.endswith('.zig'):
            continue
        p = os.path.join(src, name)
        t = io.open(p, encoding='utf-8', newline='').read()
        new = re.sub(r'\bstd\.(Thread|DynLib)\b', r'haro_web_none.\1', t)
        if new != t:
            io.open(p, 'w', encoding='utf-8', newline='').write(new.rstrip('\n') + '\n\nconst haro_web_none = @import("haro_web_none.zig");\n')
    io.open(os.path.join(src, 'haro_web_none.zig'), 'w', encoding='utf-8', newline='\n').write(WEB_NONE)
    for name, old, new in PATCHES:
        p = os.path.join(src, name)
        t = io.open(p, encoding='utf-8', newline='').read().replace('\r\n', '\n')
        if t.count(old) != 1:
            sys.exit(f'{name}: this ref reads otherwise than the line this script changes: {old}')
        io.open(p, 'w', encoding='utf-8', newline='').write(t.replace(old, new))
    p = os.path.join(src, 'ring_bridge_string.zig')
    t = io.open(p, encoding='utf-8', newline='').read()
    for name in WITHHELD:
        t, k = re.subn(r'(?m)^    \.\{ \.name = "stzenginestring' + name + r'",.*\n', '', t)
        if k != 1:
            sys.exit(f'stzenginestring{name}: {k} registrations at this ref, and this script withholds one')
    io.open(p, 'w', encoding='utf-8', newline='').write(t)
    rows, funcs, seen = [], 0, set()
    for lib, dom in mods:
        text = io.open(os.path.join(src, f'ring_bridge_{dom}.zig'), encoding='utf-8').read()
        if dom not in seen:
            seen.add(dom)
            funcs += len(re.findall(r'\.func\s*=', text))
        if re.search(r'^pub fn registerAll\(', text, re.M):
            call = f'@import("ring_bridge_{dom}.zig").registerAll(state)'
        elif re.search(r'^pub (export )?fn ringlib_init\(', text, re.M):
            call = f'@import("ring_bridge_{dom}.zig").ringlib_init(state)'
        elif re.search(r'^pub const ring_funcs = ', text, re.M):
            call = f'R.registerAll(state, &@import("ring_bridge_{dom}.zig").ring_funcs)'
        else:
            sys.exit(f'{lib}: its bridge has no public registration')
        # a bridge two libraries share (the core's text module and the base's) is registered once
        rows.append(f'    if (std.mem.eql(u8, name, "{lib}")) {{\n        if (!loaded.{dom}) {call};\n        loaded.{dom} = true;\n        return true;\n    }}')
    # one table for every module of the page, where a desktop library has one of its own
    back = io.open(BACKEND, encoding='utf-8', newline='').read()
    assert back.count('const MAX_FUNCS = 1024;') == 1
    io.open(os.path.join(src, 'ring_api.zig'), 'w', encoding='utf-8', newline='').write(back.replace('const MAX_FUNCS = 1024;', f'const MAX_FUNCS = {funcs + 32};'))
    entry = ('//! Written by engine/build_web.py. The modules of Softanza\'s engine that haro.wasm holds, each registered when a program\n'
             '//! loads it (vm/src/native.zig, loadLib).\n'
             'const std = @import("std");\nconst R = @import("ring_api.zig");\n\n'
             f'// stzlib {sha}\n'
             'const names = "' + ' '.join(m[0] for m in mods) + '";\n\n'
             'export fn haro_web_engine_names(len: *usize) callconv(.c) [*]const u8 {\n    len.* = names.len;\n    return names;\n}\n\n'
             'var loaded: packed struct { ' + ', '.join(f'{d}: bool = false' for d in sorted(seen)) + ' } = .{};\n\n'
             'export fn haro_web_engine_init(host: *const anyopaque, name_ptr: [*]const u8, name_len: usize) callconv(.c) bool {\n'
             '    const name = name_ptr[0..name_len];\n'
             '    R.setHost(@ptrCast(@alignCast(host)));\n'
             '    var dummy: u8 = 0;\n    const state: *anyopaque = @ptrCast(&dummy);\n'
             + '\n'.join(rows) + '\n    return false;\n}\n')
    io.open(os.path.join(src, 'haro_web_engine.zig'), 'w', encoding='utf-8', newline='\n').write(entry)
    io.open(os.path.join(dst, 'REF.txt'), 'w', encoding='utf-8', newline='\n').write(f'stzlib {ref} = {sha}\n')
    io.open(os.path.join(dst, 'MODULES.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(m[0] for m in mods) + '\n')
    print(f'{n} files of stzlib {sha}, {len(mods)} modules for a page with {funcs} functions, in {dst}')


if __name__ == '__main__':
    main()
