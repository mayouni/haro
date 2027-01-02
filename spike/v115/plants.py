"""Each part of v0.115's repair, switched off in turn: the court must then fail, for the cases that part exists for. They are parts of libraries, switched off as
v108/plants.py switches its own off.

  python -I spike/v115/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and those that fail are listed
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('plants_of_v108', os.path.join(os.path.dirname(HERE), 'v108', 'plants.py'))
p8 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p8)
OUT = os.path.join(p8.ROOT, 'runtime', 'v115', 'plants')
p8.SPIKE = os.environ.get('HARO_HOME') or p8.SPIKE
C, K, H, E, D, F, W = 'cond_lib.haro', 'court_lib.haro', 'haro_lib.haro', 'example_lib.haro', 'doors.haro', 'forge.haro', 'f_v13.haro'

# name: (the file, the text that protects, what stands in its place, the cases that must then fail)
PLANTS = {
    'worth': (C, 'if not CondSameNumber(xV, tW) return false end', 'if true return false end', ['N01', 'N03', 'N04', 'N07', 'N08', 'N12', 'N13']),
    'texts-apart': (C, 'return CondIsNumberAt(xAst[3], xOuter, xInner) or CondIsNumberAt(xAst[4], xOuter, xInner)', 'return true', ['N10']),
    'left-number': (C, 'return CondIsNumberAt(xAst[3], xOuter, xInner) or CondIsNumberAt(xAst[4], xOuter, xInner)', 'return CondIsNumberAt(xAst[4], xOuter, xInner)', ['N01', 'N04']),
    'right-number': (C, 'return CondIsNumberAt(xAst[3], xOuter, xInner) or CondIsNumberAt(xAst[4], xOuter, xInner)', 'return CondIsNumberAt(xAst[3], xOuter, xInner)', ['N09']),
    'zeros-in-front': (C, 'while iFrom < iTo and tS[iFrom] = "0" and tS[iFrom + 1] != "."', 'while false', ['N01', 'N12']),
    'zeros-at-the-end': (C, 'if SubStr(tS, ".") > 0\n		while tS[iTo] = "0"', 'if false\n		while tS[iTo] = "0"', ['N01', 'N06', 'N12']),
    'nothing-signed': (C, 'if tOut = "0" return "0" end', '', ['N05']),
    'sign': (C, 'if xV[1] = "-" iFirst = 2 end', '', ['S01', 'S02', 'S04']),
    'unique-worth': (C, 'if not bSame and bNumber', 'if false', ['U01', 'U02']),
    'unique-texts': (C, 'bNumber = (CondClauseOf(xD, tSeat)[3][1] = "number")', 'bNumber = true', ['U03']),
    'flag-words': (K, 'if tValue = "yes" or tValue = "no" return "" end', 'return ""', ['F02', 'F03', 'F04', 'F05', 'D01']),
    'flag-two-values': (E, '			if not CondInList(tWord, vOut) vOut + tWord end\n		end\n		return vOut', '			if not CondInList(tWord, vOut) vOut + tWord end\n		end', ['Q01']),
    'under-nothing': (E, 'vTry + String(iHigh - i)', 'loop', ['Q07', 'Q08']),
    'under-the-lowest': (E, 'if ptHigh != "" iHigh = Min(0, Floor(Decimal(ptHigh))) end', '', ['Q07']),
    'names-of-types': (H, 'if InStrList(tName, StzuPrimitives()) and InStrList(tKind, ', 'if false and InStrList(tKind, ', ['F06', 'F07']),
    'flag-written': (F, 'if tOf = "flag" and tK = "prim" return "flag" end', '', ['G01', 'G02']),
    'flag-where-used': (F, 'if bFlag tG += ', 'if true tG += ', ['G03']),
    'anywhere-no': (D, 'WHEN "not anywhere = yes and variable absent and argument absent"', 'WHEN "anywhere absent and variable absent and argument absent"', ['D01']),
    'anywhere-no-at': (D, 'ON root, WHEN "anywhere = yes", THEN "at absent"', 'ON root, WHEN "anywhere present", THEN "at absent"', ['D02']),
    'anywhere-no-allows': (D, 'ON root, WHEN "anywhere = yes", THEN "allows absent"', 'ON root, WHEN "anywhere present", THEN "allows absent"', ['D02']),
    'itself-no': (D, 'ON command, WHEN "not itself = yes", THEN "runs present"', 'ON command, WHEN "itself absent", THEN "runs present"', ['D03']),
    'itself-no-runs': (D, 'ON command, WHEN "itself = yes", THEN "runs absent"', 'ON command, WHEN "itself present", THEN "runs absent"', ['D03']),
    'irreversible-no': (W, 'WHEN "compensated_by absent and not irreversible = yes"', 'WHEN "compensated_by absent and irreversible absent"', ['D05']),
    'irreversible-no-both': (W, 'WHEN "compensated_by present and irreversible = yes"', 'WHEN "compensated_by present and irreversible present"', ['D05']),
    'variable-anywhere-no': (D, 'THEN "at absent and argument absent and not anywhere = yes"', 'THEN "at absent and argument absent and anywhere absent"', ['D04']),
    'argument-anywhere-no': (D, 'THEN "at absent and not anywhere = yes"', 'THEN "at absent and anywhere absent"', ['D04']),
}


def told(argv, name, where):
    env = {**os.environ, 'HARO_V115_WORK': os.path.join(OUT, name), 'HARO_HOME': where, 'HARO_CACHE': os.path.join(OUT, name, 'cache'), 'HARO_NOIMAGE': '1'}
    r = subprocess.run([sys.executable, '-I'] + argv, capture_output=True, env=env, timeout=600)
    return r.stdout.decode('utf-8', 'replace'), r.stderr.decode('utf-8', 'replace')


def court(name, only, where):
    """the cases that fail, of those asked"""
    out, err = told([os.path.join(HERE, 'court.py'), '--vm', p8.EXE] + (['--only', ','.join(only)] if only else []), name, where)
    ran = re.search(r'(\d+) of (\d+) pass', out)
    if not ran or int(ran[2]) < (len(only) if only else 1):
        raise SystemExit(f'{name}: the court did not run -- {(out + err)[-400:]}')
    return re.findall(r'^  (\S+) FAIL', out, re.M)


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    seen = '--seen' in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    os.makedirs(OUT, exist_ok=True)
    p8.OUT, p8.PLANTS = OUT, PLANTS
    bad = 0
    if not names:
        fails = court('none', None, p8.SPIKE)
        print('none'.ljust(24), 'every case passes' if not fails else 'FAIL ' + ', '.join(fails), flush=True)
        bad += bool(fails)

    def one(n):
        where = p8.home(n)
        os.makedirs(os.path.join(where, 'v72'), exist_ok=True)                  # the COURT that doors.haro names, beside it
        shutil.copy(os.path.join(p8.SPIKE, 'v72', 'fixtures.json'), os.path.join(where, 'v72', 'fixtures.json'))
        return n, court(n, None if seen else PLANTS[n][3] or None, where)

    with ThreadPoolExecutor(4) as pool:
        for n, fails in pool.map(one, [n for n in PLANTS if not names or n in names]):
            want = PLANTS[n][3]
            missed = [w for w in want if w not in fails] if want else (['any case'] if not fails else [])
            bad += bool(missed)
            print(n.ljust(24), 'FAIL: not asked for by ' + ', '.join(missed) if missed else 'the court fails for ' + ', '.join(want or fails), ('| ' + ', '.join(fails)) if seen else '', flush=True)
    print('every part is asked for' if not bad else f'{bad} are not')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
