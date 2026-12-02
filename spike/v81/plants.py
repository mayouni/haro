"""Every protection of v0.81 switched off in turn: the court must fail, for the fixture that protection exists for. A plant is one
text substitution in a COPY of one library, in a temporary folder holding copies of spike/'s libraries; no file of the spike is
changed and nothing is built (v0.81 is the libraries' alone). The court (v81/court.py --spike <copy> --vm haro) must pass the
unplanted copy first, or the script stops.

  python spike/v81/plants.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
sys.path.insert(0, ROOT)
import paths

HARO_VM, _ = paths.need_bins()
COURT = os.path.join(HERE, 'court.py')

PLANTS = [
    ('P1', ['F12'], 'an absolute COURT is read as it is written', 'forge.haro',
     'if Left(ptCourt, 1) = "/" or Left(ptCourt, 1) = Char(92) or SubStr(ptCourt, ":") = 2', 'if false'),
    ('P2', ['F06', 'F07', 'F10', 'F11', 'L02'], 'a COURT naming no file is forged', 'forge.haro',
     'if not FExists(tPath)', 'if false'),
    ('P3', ['F02', 'F08', 'F09'], "COURT is read from the folder the forge runs in, not the declaration's", 'forge.haro',
     'if $tStzuDir != "" tPath = $tStzuDir + "/" + ptCourt end', ''),
    ('P4', ['F07'], 'a COURT naming a folder is taken for a file', 'forge.haro',
     'if not FExists(tPath)', 'if not FExists(tPath) and not DirExists(tPath)'),
    ('P5', ['F13'], "the refusal stands at the LANGUAGE's first line, not the COURT clause's", 'forge.haro',
     'nLine = ForgeCourtLine(ptSrc)', 'nLine = 1'),
    ('P6', ['F06', 'L02'], 'the forge does not ask', 'forge.haro',
     '\t\tForgeCourtNamesAFile(LangGet(xForgedLang, "court"), tStzuText)\n', ''),
]


def copy_libs(dst):
    for f in os.listdir(SPIKE):
        if f.endswith('.haro'):
            shutil.copy2(os.path.join(SPIKE, f), dst)


def court(folder):
    r = subprocess.run([sys.executable, COURT, '--spike', folder, '--vm', HARO_VM], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=1800)
    failed = [l.split()[0] for l in r.stdout.splitlines() if ' FAIL ' in l + ' ']
    return r.returncode, failed, r.stdout


def main():
    with tempfile.TemporaryDirectory() as td:
        copy_libs(td)
        code, failed, out = court(td)
        if code != 0:
            print('the unplanted copy fails:', failed)
            print(out)
            sys.exit(2)
        print('unplanted copy: every case passes')
        caught = 0
        for pid, want, what, fname, old, new in PLANTS:
            p = os.path.join(td, fname)
            keep = open(p, encoding='utf-8', newline='').read()
            assert keep.count(old) == 1, (pid, fname, keep.count(old))
            open(p, 'w', encoding='utf-8', newline='').write(keep.replace(old, new))
            try:
                code, failed, _ = court(td)
            finally:
                open(p, 'w', encoding='utf-8', newline='').write(keep)
            ok = code != 0 and all(w in failed for w in want)
            caught += ok
            print(f"{pid} {'CAUGHT' if ok else 'MISSED'}  {what} ({fname}) -- wanted {', '.join(want)}, failed {', '.join(failed) or 'none'}")
        print(f'v0.81 plants: {caught} of {len(PLANTS)} caught')
        sys.exit(0 if caught == len(PLANTS) else 1)


main()
