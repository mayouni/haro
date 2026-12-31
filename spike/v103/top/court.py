"""haro check in the top folder of a disk (HF-232). The cases run in a small Linux of their own, a folder in memory that is the top of its disk, so no
file is ever written into the top folder of this machine's: WSL's Linux, haro's Linux build.

  python -I spike/v103/top/court.py [<haro for Linux> ...]     without one: main's (runtime/v103x) and the Rust program's two builds
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FIX = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
RUST = 'runtime/rust/target/x86_64-unknown-linux-gnu/%s/haro'
AT = '/dev/shm/haro-top'
# a protection that U6's plants switch off (spike/rust/u6/plants.py)
PLANT = {k: v for k, v in os.environ.items() if k == 'HARO_PLANT'}
# the folder is this command's alone: it is mounted where nothing else sees it, and goes when the command ends
DISK = 'mkdir -p {0} && mount -t tmpfs none {0} && cd {0} && mkdir usr lib64 tmp dev proc && mount --bind /usr usr && ln -s usr/lib lib && mount --bind /lib64 lib64 && mount --bind /proc proc && exec python3 -B "$1" --inside "$2"'


def inside(haro):
    os.chdir(AT)
    for name, text in FIX['files'].items():
        os.makedirs(os.path.dirname(name) or '.', exist_ok=True)
        with open(name, 'w', encoding='utf-8') as f:
            f.write(text + FIX['error'])
    with open(haro, 'rb') as a, open('haro', 'wb') as b:
        b.write(a.read())
    os.chmod('haro', 0o755)
    failed = 0
    for c in FIX['cases']:
        hook = json.dumps({'tool_input': {'file_path': c['hook']}}).encode() if 'hook' in c else b''
        r = subprocess.run(['chroot', '.', '/haro', 'check'] + (['--hook'] if hook else c['check']), input=hook, capture_output=True, env=dict(PLANT, HARO_NOIMAGE='1', HOME='/tmp'))
        out = (r.stdout + r.stderr).decode('utf-8', 'replace')
        wrong = [] if r.returncode == c['exit'] else ['it ended with %d' % r.returncode]
        if hook:
            wrong += [] if c['says'] in out else ['it does not say %s: %r' % (c['says'], out[:200])]
        else:
            named = [os.path.normpath(n) for n in re.findall(r'^(/\S+\.haro)$', out, re.M)]
            wrong += [] if named == c['reports'] else ['it reports %s' % (' '.join(named) or 'no file')]
            outside = re.search(r'(\d+) file\(s\) loaded from outside', out)
            wrong += [] if int(outside[1] if outside else 0) == c.get('outside', 0) else ['%s file(s) outside' % (outside[1] if outside else 0)]
        failed += bool(wrong)
        print('  %s %s  %s%s' % (c['id'], 'FAIL' if wrong else 'pass', c['what'], ' -- ' + '; '.join(wrong) if wrong else ''))
    return 1 if failed else 0


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if '--inside' in sys.argv:
        return inside(sys.argv[2])
    failed = 0
    for haro in sys.argv[1:] or ['runtime/v103x/inst-linux/bin/haro', RUST % 'release', RUST % 'checked']:
        print(haro, flush=True)
        linux = lambda p: '/mnt/' + p[0].lower() + p[2:].replace('\\', '/')
        failed += subprocess.run(['wsl', '-e', 'unshare', '-m', 'sh', '-c', DISK.format(AT), 'sh', linux(os.path.abspath(__file__)), linux(os.path.abspath(os.path.join(ROOT, haro)))],
                                 stdin=subprocess.DEVNULL).returncode != 0
    print('v0.103, the top folder: %s' % ('%d program(s) FAIL' % failed if failed else 'every case passes'))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
