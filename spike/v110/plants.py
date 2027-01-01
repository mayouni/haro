"""Each protection of v0.110, switched off in turn: the court must then fail, for the cases that protection exists for (PLANTS). They are protections of
libraries, switched off as v108/plants.py switches its own off; that file and v109/plants.py hold those that a rule, a question and a decision share.
CHECKED holds what a wrong answer of the solver would be: what the solver is given is spoilt, and every one must be refused as SOLUTION_WRONG.

  python -I spike/v110/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and those that fail are listed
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
OUT = os.path.join(p8.ROOT, 'runtime', 'v110', 'plants')
R, L, J, H, V = p8.R, p8.L, p8.J, p8.H, 'solve_lib.haro'

# name: (the file, the text that protects, what stands in its place, the cases that must then fail)
PLANTS = {
    # how a decision is judged
    'never-alone': (H, 'if HasClause(xClauses, "WHEN") or HasClause(xClauses, "THEN")', 'if false', ['M12a', 'M12b', 'M12c']),
    'for-says-nothing': (H, 'if tFor = "" tFor = " " end', '', ['M36']),
    'for-facts': (R, '		RlJudgeFacts(vFor, pvWorld)\n', '', ['M30a']),
    'for-unknowns': (R, '		RlJudgeUnknowns(vFor, ptFor)\n', '', ['M27']),
    'from-facts': (R, '	RlJudgeFacts(vFrom, pvWorld)\n', '', ['M30b']),
    'from-unknowns': (R, '	RlJudgeUnknowns(RlBoth(vFor, vFrom), ptFrom)\n', '', ['M28']),
    'then-concluded': (R, 'vThen = RlFact(ptThen)\n	RlConcludes(vThen, pvWorld)\n	RlJudgeThen(vThen, RlBound(RlBoth(vFor, vFrom)), ptThen)',
                       'vThen = RlFact(ptThen)\n	RlJudgeThen(vThen, RlBound(RlBoth(vFor, vFrom)), ptThen)', ['M30c', 'M31', 'M32']),
    'then-has-values': (R, '	RlJudgeThen(vThen, RlBound(RlBoth(vFor, vFrom)), ptThen)\n', '', ['M18', 'M19']),
    'decides': (R, 'if not bDecides RlRefuse(', 'if false RlRefuse(', ['M20', 'M21']),
    'known-before': (R, 'if vThen[4][i][2][1] = "unknown" and not RlHolds(vKnown, vThen[4][i][2][2]) bDecides', 'if vThen[4][i][2][1] = "unknown" bDecides', ['M21']),
    'names': (R, 'if iNames > 32 RlRefuse(', 'if false RlRefuse(', ['M37']),
    'take': (R, 'if iTake = 0 RlRefuse(', 'if false RlRefuse(', ['M13a', 'M13b', 'M13c']),
    'whole-most': (R, 'if iWhole > piMost return 0 end', '', ['M13b', 'M14b']),
    'whole-digits': (R, '		if not RlIsDigit(ptText[i]) return 0 end\n', '', ['M13c', 'M14c']),
    'seconds': (R, 'if iSeconds = 0 RlRefuse(', 'if false RlRefuse(', ['M14a', 'M14b', 'M14c']),
    'never-facts': (R, '	RlJudgeFacts(vPremises, pvWorld)\n	RlJudgeUnknowns(vPremises, ptNever)', '	RlJudgeUnknowns(vPremises, ptNever)', ['M30d']),
    'never-unknowns': (R, '	RlJudgeUnknowns(vPremises, ptNever)\n', '', ['M29', 'M34']),
    'given-once': (R, 'if iAt > 0 RlRefuse("DECIDED_TWICE"', 'if false RlRefuse("DECIDED_TWICE"', ['M15', 'M16', 'M17']),
    'itself': (R, 'if Len(vWay) > 0 return [i, "`" + tGives', 'if false return [i, "`" + tGives', ['M24', 'M25', 'M26']),
    'rests-on-a-decision': (H, 'if RlRestsOn(vNever[i], vOpen) > 0 loop end', 'loop', ['M22', 'M23']),
    'open-through-rules': (R, 'if iAt > 0 vOpen + [pvRules[i][2][3]', 'if false vOpen + [pvRules[i][2][3]', ['S08', 'S10', 'S40', 'S41']),
    'decisions-read': (H, '			bDecisionsRead = false\n', '', ['M35']),
    # what a sentence leaves to decide
    'undecided': (J, 'if iAt = 0 return vPremises end\n	tAsks', 'return vPremises\n	tAsks', ['S40', 'S41']),
    'most': (J, 'if piMost < 1 or piMost > 1000 HaroRefuse(', 'if false HaroRefuse(', ['S53']),
    'no-decision': (V, 'if Len(pvRules) < 5 RlRefuse(', 'if false RlRefuse(', ['S43', 'S44']),
    'solver-loaded': (V, '	HaroEngine("stz_asp"', '	if false HaroEngine("stz_asp"', ['S54']),
    # what a solution is asked
    'solutions-apart': (L, 'if vRuns[i][8] = pvWith[1] return i end', 'return i', ['S45', 'S47']),
    'never-is-no-rule': (L, '			if pvRules[2][i][3] = "" loop end\n', '', ['S01']),
    'decided-facts': (L, 'vFacts + pvWith[2][i]', 'loop', ['S04', 'S05', 'S06']),
    'decided-said': (R, 'if iBy > 0 tHow =', 'if false tHow =', ['S06', 'S07']),
    # what the search is given
    'rules-needed': (V, 'if not RlHolds(vNeeded, vRule[2][3]) loop end', '', ['S59']),
    'ways-counted': (V, '		vMay + [vPremises, SvCount(iCount, vPremises), "", ""]\n	end\n	for i = 1 to Len($vHaroLogic[1].vRuns[iRun][7])', '	end\n	for i = 1 to Len($vHaroLogic[1].vRuns[iRun][7])', ['S57']),
    'may-hold': (V, 'if pvPremises[i][2] and RlAt(pvOpen, pvPremises[i][3]) > 0 loop end', '', ['S27']),
    'order': (V, 'if bOrder vValues = SvInOrder(vValues) end', '', ['S23']),
    'order-of-numbers': (V, 'vShort + [Decimal(pvValues[i]), pvValues[i]]', 'vShort + [pvValues[i], pvValues[i]]', ['S20']),
    'order-of-texts': (V, 'Sort(vTexts, 1)', 'vTexts', ['S23']),
    'long-apart': (V, 'elseif RlIsLong(pvValues[i])', 'elseif false', ['S34']),
    'text-kept': (V, 'if Left(tValue, 1) = "~" tIs = "text" end', '', ['S21']),
    # what the search answers
    'stopped': (V, 'if not bAll and Len(vSets) < piMost', 'if false', ['S51', 'S52']),
    'stopped-with-some': (V, 'if not bAll and Len(vSets) < piMost', 'if not bAll and Len(vSets) = 0', ['S52']),
    'enough-found': (V, 'if not bAll and Len(vSets) < piMost', 'if not bAll', ['S02']),
    'solver-freed': (V, '	StzEngineAspFree(xSolver)\n	if not bAll', '	if not bAll', ['S55']),
    'logic-freed': (V, '	StzEngineLogicFree(xProgram)\n', '', ['S55']),
}

# name: (what the solver is given wrong, in its place, a case, what is said of it)
CHECKED = {
    'forbidden': ('tText = tText + ":- " + SvPremises(', 'tText = tText + "x :- " + SvPremises(', 'S03', 'a rule says NEVER'),
    'too-few': ('" } " + tTake\n', '" }"\n', 'S11', 'DECISION d takes 2'),
    'too-many': ('tText = tText + tTake + " { "', 'tText = tText + " { "', 'S11', 'DECISION d takes 2'),
    'no-choice': ('if iPlace = 0 SvWrong(', 'if true SvWrong(', 'S01', 'what is no choice'),
}


def court(name, only, where):
    """the cases that fail, of those asked, and all that was said"""
    argv = [sys.executable, '-I', os.path.join(HERE, 'court.py'), '--vm', p8.EXE] + (['--only', ','.join(only)] if only else [])
    r = subprocess.run(argv, capture_output=True, env={**os.environ, 'HARO_V110_WORK': os.path.join(OUT, name), 'HARO_HOME': where}, timeout=600)
    out = r.stdout.decode('utf-8', 'replace')
    ran = re.search(r'(\d+) of (\d+) pass', out)
    if not ran or int(ran[2]) < (len(only) if only else 1):
        raise SystemExit(f'{name}: the court did not run -- {(out + r.stderr.decode("utf-8", "replace"))[-400:]}')
    return re.findall(r'^  (\S+) FAIL', out, re.M), out


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    seen = '--seen' in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    os.makedirs(OUT, exist_ok=True)
    p8.OUT, p8.PLANTS = OUT, {**PLANTS, **{'wrong-' + n: (V, a, b, [c]) for n, (a, b, c, _) in CHECKED.items()}}
    bad = 0
    if not names:
        fails = court('none', None, p8.SPIKE)[0]
        print('none'.ljust(24), 'every case passes' if not fails else 'FAIL ' + ', '.join(fails), flush=True)
        bad += bool(fails)
    with ThreadPoolExecutor(4) as pool:
        for n, (fails, out) in pool.map(lambda n: (n, court(n, None if seen else p8.PLANTS[n][3], p8.home(n))), [n for n in p8.PLANTS if not names or n in names]):
            missed = [w for w in p8.PLANTS[n][3] if w not in fails]
            said = CHECKED[n[6:]][3] if n.startswith('wrong-') else ''
            if said and ('SOLUTION_WRONG' not in out or said not in out):
                missed = missed or ['SOLUTION_WRONG: ' + said]
            bad += bool(missed)
            print(n.ljust(24), 'FAIL: not asked for by ' + ', '.join(missed) if missed else ('a wrong answer is refused, ' + said if said else 'the court fails for ' + ', '.join(PLANTS[n][3])),
                  ('| ' + ', '.join(fails)) if seen else '', flush=True)
    print('every protection is asked for' if not bad else f'{bad} are not')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
