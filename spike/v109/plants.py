"""Each protection of v0.109, switched off in turn: the court must then fail, for the cases that protection exists for (PLANTS). They are protections of
libraries, switched off as v108/plants.py switches its own off; that file holds the protections that a rule and a question share.

  python -I spike/v109/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and those that fail are listed
"""
import importlib.util
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('plants_of_v108', os.path.join(os.path.dirname(HERE), 'v108', 'plants.py'))
p8 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p8)
OUT = os.path.join(p8.ROOT, 'runtime', 'v109', 'plants')
R, L, J = p8.R, p8.L, p8.J

# name: (the file, the text that protects, what stands in its place, the cases that must then fail)
PLANTS = {
    # how a question is judged
    'or': (R, 'if pbQuestion RlForm(', 'if false RlForm(', ['Q21']),
    'facts-judged': (R, 'vPremises = RlPremises(ptText, true)\n	RlJudgeFacts(vPremises, pvWorld)', 'vPremises = RlPremises(ptText, true)', ['Q20']),
    'unknowns-judged': (R, 'RlJudgeUnknowns(vPremises, ptText)\n	bFact = false', 'bFact = false', ['Q20']),
    'about-a-fact': (R, 'if not bFact RlForm(', 'if false RlForm(', ['Q20']),
    'stands-once': (J, 'if vNames[i][2] = 1 HaroRefuse(', 'if false HaroRefuse(', ['Q14']),
    'counted': (R, 'vFound[iAt][2] = vFound[iAt][2] + 1', 'vFound[iAt][2] = 1', ['Q13', 'Q15', 'Q16']),
    'most-unknowns': (J, 'if Len(vNames) > 32 HaroRefuse(', 'if false HaroRefuse(', ['Q22']),
    'not-is-no-fact': (J, 'return pvPremises[1][1] = "fact" and not pvPremises[1][2]', 'return pvPremises[1][1] = "fact"', ['Q12']),
    # what is worked out for it
    'rules-needed': (L, 'if RlHolds(vNeeded, vRuns[iRun][6][i][2][3]) vRead', 'if true vRead', ['Q32']),
    'facts-needed': (L, 'if RlHolds(vNeeded, vRuns[iRun][7][i][3]) vFacts', 'if true vFacts', ['Q35']),
    'needed-through-rules': (R, 'if pvRules[i][2][3] = vNames[iHere] RlNameAll(', 'if false RlNameAll(', ['Q33']),
    'asked-before': (R, 'vAsked = pvBefore', 'vAsked = []', ['Q38']),
    'given-back': (L, 'StzEngineLogicFree(xProgram)\n		return [vRows, vRun]', 'return [vRows, vRun]', ['Q36']),
    'eight-kept': (L, 'StzEngineLogicFree(vRuns[1][3])', '', ['Q36']),
    'budget': (L, 'if piBudget > 0 StzEngineLogicSetBudget(', 'if false StzEngineLogicSetBudget(', ['Q24', 'Q32']),
    # numbers of more than fifteen digits
    'ordered': (R, 'if vPremises[j][k][1] = "unknown" vNames + vPremises[j][k][2] end', '', ['Q25', 'Q27', 'Q28', 'Q29', 'Q31']),
    'ordered-through-rules': (R, 'if vThen[4][j][2][1] = "unknown" and RlHolds(vSeats, RlSeat(vThen, j)) vNames', 'if false vNames', ['Q27', 'Q31']),
    'ordered-again': (R, 'while Len(vSeats) != iBefore', 'while iBefore = -1', ['Q27', 'Q31']),
    'equal-is-no-order': (R, 'if not RlPutsInOrder(vPremises[j][2]) loop end', '', ['Q28']),
    'seat-of-a-fact': (R, 'if RlIsLong(pvFact[4][i][2][2]) and RlHolds(pvOrdered, RlSeat(pvFact, i)) RlTooLong', 'if RlIsLong(pvFact[4][i][2][2]) RlTooLong', ['Q28', 'Q29']),
    'seat-of-a-declaration': (L, 'if vLook[j] and Left(tValue, 1) != "~"', 'if Left(tValue, 1) != "~"', ['Q26', 'Q27', 'Q30']),
    'fact-short': (L, 'RlShort(pvFacts[i], vOrdered)', '', ['Q28']),
    'rule-short': (L, 'RlShort(pvRead[i][2], vOrdered)', '', ['Q29']),
    # what is answered
    'values': (J, 'vRow + RlValue(vRows[i][j])', 'vRow + vRows[i][j]', ['Q01', 'Q04']),
    'every-value-given': (J, 'if tIs = "any" or tIs = "unknown" return [] end', '', ['Q15', 'Q18']),
    'takes-nothing': (J, 'if Len(vFacts[i]) = 0 return [""] end', '', ['Q37']),
    'none-found': (J, 'if Len(vValues) = 0 return "" end', '', ['Q39']),
    'no-name': (R, 'if pvRun[6][iRule][3] != "" vLines', 'if true vLines', ['Q16', 'Q19', 'Q34']),
    'begins-at-the-edge': (R, '2 * (vLines[i][1] - vLines[1][1])', '2 * vLines[i][1]', ['Q16', 'Q19', 'Q34']),
}


def court(name, only, where):
    """the cases that fail, of those asked"""
    argv = [sys.executable, '-I', os.path.join(HERE, 'court.py'), '--vm', p8.EXE] + (['--only', ','.join(only)] if only else [])
    r = subprocess.run(argv, capture_output=True, env={**os.environ, 'HARO_V109_WORK': os.path.join(OUT, name), 'HARO_HOME': where}, timeout=600)
    out = r.stdout.decode('utf-8', 'replace')
    ran = re.search(r'(\d+) of (\d+) pass', out)
    if not ran or int(ran[2]) < (len(only) if only else 1):
        raise SystemExit(f'{name}: the court did not run -- {(out + r.stderr.decode("utf-8", "replace"))[-400:]}')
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
    with ThreadPoolExecutor(4) as pool:
        for n, fails in pool.map(lambda n: (n, court(n, None if seen else PLANTS[n][3], p8.home(n))), [n for n in PLANTS if not names or n in names]):
            missed = [w for w in PLANTS[n][3] if w not in fails]
            bad += bool(missed)
            print(n.ljust(24), 'FAIL: not asked for by ' + ', '.join(missed) if missed else 'the court fails for ' + ', '.join(PLANTS[n][3]), ('| ' + ', '.join(fails)) if seen else '', flush=True)
    print('every protection is asked for' if not bad else f'{bad} are not')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
