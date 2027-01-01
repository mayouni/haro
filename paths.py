"""Where Haro finds what it runs on -- one place, so every script agrees.

Haro's courts are code written in .haro files and run on the Haro VM, `haro` (vm/rust, in Rust, the shared program since 2027-01-01,
D149; written from the Zig one of vm/src). Each court is judged twice: on the VM as it ships and on its CHECKED build (every integer
overflow, bound and refcount checked), and the two must print the same bytes. Since the cut no Ring
runs in a court.

    HARO          this repository's root
    HARO_VM       $HARO_VM, else vm\\zig-out\\bin\\haro.exe                       the VM a court is judged on
    TWIN          $HARO_TWIN, else vm\\zig-out-safe\\bin\\haro.exe                 its checked build: the second judge
    OUT           runtime\\ (gitignored): what a run writes; TWIN_OUT, the second judge's forge folder
    ENGINE_DIR    $STZ_ENGINE_DIR: Softanza's engine as Haro builds it (engine/build_engine.py); haro.exe loads its domains from there
    STZLIB        $STZLIB, else a Softanza checkout beside this one (<parent>\\stzlib): what loads Softanza's library on haro.exe
    RINGPP        $RINGPP, else <parent>\\ringpp -- RETIRED: Ring and Ring++ left this machine on 2026-11-29, on the Principal's word
                  ("remove anything related to Ring and Ring++"). Kept only so the studies OF Ring's behaviour can name what they
                  were taken on; the guard needs none of it, and what judged with Ring++'s package now judges on haro.exe
    RING_ORACLE   Ring 1.27's VM as Ring++ built it: RETIRED with it

    python paths.py              what this checkout runs on

    cargo build --release --bin haro             in vm\\rust     -> runtime\\rust\\target\\<target>\\release\\haro.exe, for HARO_VM
    cargo build --profile checked --bin haro     in vm\\rust     -> runtime\\rust\\target\\<target>\\checked\\haro.exe, for TWIN
    vm\\zig-out holds the program every desk of this machine runs. It keeps its old name; no build writes there (D149).
"""
import os, re, subprocess, sys, time

HARO = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.join(HARO, 'spike')
STUDY = os.path.join(HARO, 'study')
VM_DIR = os.path.join(HARO, 'vm')
HARO_VM = os.environ.get('HARO_VM') or os.path.join(VM_DIR, 'zig-out', 'bin', 'haro.exe')
TWIN = os.environ.get('HARO_TWIN') or os.path.join(VM_DIR, 'zig-out-safe', 'bin', 'haro.exe')


def two_parsers(exe):
    """the program to ask `haro twin`, which compares two parsers: the Zig one has two, the Rust one has its own alone (doc/RUST.md, section 12).
    $HARO_ZIG names a build of the Zig program and $HARO_ZIG_TWIN its checked build, else runtime/v103x holds both; with none, the program
    judged is asked"""
    kept = [os.path.join(HARO, 'runtime', 'v103x', d, 'bin', 'haro.exe') for d in ('inst-fast', 'inst-safe')]
    zig = os.environ.get('HARO_ZIG') or next(filter(os.path.isfile, kept), None)
    return exe if not zig else zig if exe != TWIN else os.environ.get('HARO_ZIG_TWIN') or (zig if os.environ.get('HARO_ZIG') else kept[1])


OUT = os.path.join(HARO, 'runtime')
TWIN_OUT = os.path.join(OUT, 'haro-forge-twin')
ENGINE_DIR = os.environ.get('STZ_ENGINE_DIR') or ''
STZLIB = os.path.abspath(os.environ.get('STZLIB') or os.path.join(os.path.dirname(HARO), 'stzlib'))
RINGPP = os.path.abspath(os.environ.get('RINGPP') or os.path.join(os.path.dirname(HARO), 'ringpp'))
RINGPP_RETIRED = ('Ring++ is retired (2026-11-29, the Principal: "remove anything related to Ring and Ring++"); '
                  'no checkout at %s' % RINGPP)
GBNF_ENGINE = os.path.join(SPIKE, 'gbnf_engine.haro')    # the engine's grammar questions, asked on haro.exe


def ringpp_present():
    """Whether a Ring++ checkout is on this machine: a check reading one of its files says by name what it skips when it is not."""
    return os.path.isdir(RINGPP)


def stzlib_main():
    """-> (the folder of a copy of Softanza's library at the stzlib checkout's origin/main, that commit), or (None, why). The copy is
    made with `git archive` (the library's .ring, .haro, .json and .txt files) into runtime/stzlib-main/<commit>/ once per commit, so a
    court reads main whatever branch the checkout is on, and names the commit it read (CENTRAL-READONLYPIN-01). Nothing is written in
    the checkout."""
    import tarfile
    try:
        sha = subprocess.run(['git', '-C', STZLIB, 'rev-parse', '--short', 'origin/main'], capture_output=True, text=True,
                             timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError) as e:
        return None, 'git could not read %s: %s' % (STZLIB, e)
    if not sha:
        return None, 'no origin/main in %s' % STZLIB
    dst = os.path.join(OUT, 'stzlib-main', sha)
    done = os.path.join(dst, '.complete')
    if not os.path.exists(done):
        os.makedirs(dst, exist_ok=True)
        tar = os.path.join(OUT, 'stzlib-main', sha + '.tar')
        r = subprocess.run(['git', '-C', STZLIB, 'archive', '--format=tar', '-o', tar, 'origin/main', '--',
                            ':(glob)libraries/**/*.ring', ':(glob)libraries/**/*.haro', ':(glob)libraries/**/*.json',
                            ':(glob)libraries/**/*.txt',
                            # a test's own data, whatever it is: without it a test stops for want of a file and seems to accuse the repository
                            # (stzlib's image tests, 2026-12-23)
                            'libraries/stzlib/base/test'], capture_output=True, timeout=900)
        if r.returncode != 0:
            return None, 'git archive failed: %s' % r.stderr.decode('utf-8', 'replace')[:200]
        with tarfile.open(tar) as t:
            t.extractall(dst)
        os.remove(tar)
        open(done, 'w').write(sha + '\n')
    return dst, sha


def engine_present():
    """Whether STZ_ENGINE_DIR names a folder holding the engine's neural domain, which answers the grammar questions."""
    return bool(ENGINE_DIR) and os.path.isfile(os.path.join(ENGINE_DIR, 'zig-out', 'bin', 'stz_neural.dll'))
RINGPP_RNXC = os.path.join(RINGPP, 'zig-out', 'bin', 'rnxc.exe')
RING_ORACLE = os.path.join(RINGPP, 'runtime', 'win64', 'ring.exe')


def rel(path, start):
    """`path` relative to `start`, with forward slashes: what a court is handed when it must write by a relative name (the guard's
    stage 2: a write to the temp folder's absolute path was refused on this machine)."""
    return os.path.relpath(path, start).replace(os.sep, '/')


def is_declaration(path):
    """A .haro file is a DECLARATION when its first word, past `--` comments and blank lines, is DEFINE; any other .haro file is code."""
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                s = line.strip()
                if not s or s.startswith('--'):
                    continue
                return s.split()[0] == 'DEFINE'
    except OSError:
        return False
    return False


def code_files(folder):
    """The code in a folder: its .haro files that are not declarations, sorted."""
    import glob
    return sorted(p for p in glob.glob(os.path.join(folder, '*.haro')) if not is_declaration(p))


def need_ringpp():
    """Stop, naming the way out, when a script needs Ring++ (the bridge) and there is no checkout."""
    if not os.path.isdir(RINGPP):
        how = '$RINGPP' if os.environ.get('RINGPP') else 'a checkout beside this one'
        sys.exit('no Ring++ checkout at %s (%s) -- clone it there, or set RINGPP=<a Ring++ checkout>' % (RINGPP, how))
    return RINGPP


def waits_for_its_desk(said, folder):
    """v0.104: another desk's program, run by a check at the commit it pins, may still give a door a text from outside, which this haro refuses until that
    desk has converted it. -> the refusal and its place, for a check to name what it does NOT run; None when `said` holds no such refusal in `folder`."""
    import re
    m = re.search(r'Line (\d+) Error \((UNJUDGED_\w+)\) : (.*?)(?:, and no root judged it| -- |\n)[^\n]*\n(?:[^\n]*? )?in file ([^\n]*)', said.replace('\r\n', '\n'), re.S | re.I)
    if not m or folder.replace('\\', '/').lower() not in m[4].replace('\\', '/').lower():
        return None
    return '%s at %s:%s: %s; it waits for that desk (HARO-UNJUDGED-01)' % (m[2], os.path.basename(m[4].strip()), m[1], m[3])


def need_bins():
    """Stop when the VM or its checked build is missing, naming which and how to build it."""
    for name, p, how in (('the Haro VM', HARO_VM, 'cargo build --release --bin haro in vm/rust, then HARO_VM=<path>'),
                         ('its checked build', TWIN, 'cargo build --profile checked --bin haro in vm/rust, then HARO_TWIN=<path>')):
        if not os.path.isfile(p):
            sys.exit('no %s at %s -- %s' % (name, p, how))
    return HARO_VM, TWIN


def build_of(exe=None):
    """Which build an executable is: the Haro VM or its checked build (vm/'s last commit and when the binary was built), Ring++'s
    rnxc (its checkout's HEAD, or the package's PACKAGE.txt), or a path, a size and a date."""
    exe = os.path.abspath(exe or HARO_VM)
    if not os.path.isfile(exe):
        return 'nothing at ' + exe
    built = time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(exe)))

    def head(repo, *pathspec):
        try:
            return subprocess.run(['git', '-C', repo, 'log', '-1', '--format=%h'] + (['--'] + list(pathspec) if pathspec else []),
                                  capture_output=True, text=True, timeout=30).stdout.strip() or 'uncommitted'
        except (OSError, subprocess.SubprocessError):
            return '?'
    for label, p in (('the Haro VM', HARO_VM), ('its checked build', TWIN)):
        if os.path.normcase(exe) == os.path.normcase(os.path.abspath(p)):
            return '%s %s (vm/ at %s), built %s' % (label, exe, head(HARO, 'vm'), built)
    pkg = os.path.join(os.path.dirname(os.path.dirname(exe)), 'PACKAGE.txt')
    if os.path.isfile(pkg):
        m = re.search(r'rnxc\s+ringpp\s+(\S+)\s+(\S+)', open(pkg, encoding='utf-8').read())
        if m:
            return 'Ring++ %s %s, installed' % (m.group(1), m.group(2))
    d = os.path.dirname(exe)
    while os.path.dirname(d) != d:
        if os.path.exists(os.path.join(d, '.git')) and os.path.isfile(os.path.join(d, 'src', 'rnxc.zig')):
            return 'Ring++ checkout %s (HEAD %s), built %s' % (d, head(d), built)
        d = os.path.dirname(d)
    return '%s, %d bytes, built %s' % (exe, os.path.getsize(exe), built)


if __name__ == '__main__':
    for name, p, isdir in (('HARO', HARO, True), ('HARO_VM', HARO_VM, False), ('TWIN', TWIN, False), ('OUT', OUT, None),
                           ('ENGINE_DIR', ENGINE_DIR or '(STZ_ENGINE_DIR not set)', True), ('STZLIB', STZLIB, True)):
        ok = '' if isdir is None else ('' if (os.path.isdir(p) if isdir else os.path.isfile(p)) else '  -- MISSING')
        print('%-12s %s%s' % (name, p, ok))
    print('the VM       ', build_of(HARO_VM))
    print('the twin     ', build_of(TWIN))
