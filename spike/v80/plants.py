"""Every protection of v0.80 switched off in turn: the court must fail, for the fixture that protection exists for. A plant is one
text substitution in a COPY of one library, in a temporary folder holding copies of spike/'s libraries; no file of the spike is
changed and nothing is built (v0.80 is the libraries' alone). The court (v80/court.py --spike <copy> --vm haro) must pass the
unplanted copy first, or the script stops.

  python spike/v80/plants.py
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
    ('P1', ['C08', 'C09'], 'a fraction is admitted where both bounds are whole', 'court_lib.haro',
     'if SubStr(tLo + tHi, ".") = 0 and SubStr(tValue, ".") > 0 bIn = false end', ''),
    ('P2', ['C12'], 'the court compares a value with its bounds as floats', 'court_lib.haro',
     'if dN >= Decimal(tLo) and dN <= Decimal(tHi) return "" end',
     'if Float(tValue) >= Float(tLo) and Float(tValue) <= Float(tHi) return "" end'),
    ('P3', ['M05'], 'the meta-court compares MIN and MAX as floats', 'haro_lib.haro',
     'if dMin > dMax', 'if Float(ClauseValue(xClauses, "MIN")) > Float(ClauseValue(xClauses, "MAX"))'),
    ('P4', ['C13', 'C15'], 'a condition reads a value with a point as no number', 'cond_lib.haro',
     'if not CondIsDecimalText(xV) return false end', 'if not CondIsNumberText(xV) return false end'),
    ('P5', ['C15'], 'a condition compares as floats', 'cond_lib.haro',
     'if xOp = ">" return Decimal(xV) > Decimal(tW) end', 'if xOp = ">" return Float(xV) > Float(tW) end'),
    ('P6', ['G01', 'E01'], 'the forged grammar writes every RANGE as a whole number', 'forge.haro',
     'if tK = "range" and RangeHasPoint(xLang, tOf) return "decimal" end', ''),
    ('P7', ['G02'], 'the forged grammar writes the decimal rule for every language', 'forge.haro',
     'if RangeHasPoint(xLang, "") tG +=', 'if true tG +='),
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
        print(f'v0.80 plants: {caught} of {len(PLANTS)} caught')
        sys.exit(0 if caught == len(PLANTS) else 1)


main()
