"""Each protection of v0.111, switched off in turn: the court must then fail, for the cases that protection exists for (PLANTS). They are protections of
libraries, switched off as v108/plants.py switches its own off.

  python -I spike/v111/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and random questions (twin.py) too, and what fails is listed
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
OUT = os.path.join(p8.ROOT, 'runtime', 'v111', 'plants')
R, L, J, P, C = p8.R, p8.L, p8.J, 'part_lib.haro', 'court_lib.haro'

# name: (the file, the text that protects, what stands in its place, the cases that must then fail)
PLANTS = {
    # when a part answers
    'part-of-one': (J, 'if vRun[3] != -1 return', 'if true return', ['L01', 'L28']),
    'too-large-kept': (L, 'if xProgram = 0 xProgram = -1 end', 'if xProgram = 0 this.Passes(pvRules[4], "x", false) end', ['L01']),
    'part-of-several': (L, 'if not oPart.IsPart() this.Passes(pvRules[4], "what the question rests on', 'this.Passes(pvRules[4], "what the question rests on', ['L04', 'L06', 'L07']),
    'named-nothing': (P, 'return Len(vSeeds) > 0 or Len(this.AsksAbout()) > 0', 'return true', ['L26']),
    'named-by-a-declaration': (P, 'return Len(vSeeds) > 0 or Len(this.AsksAbout()) > 0', 'return Len(vSeeds) > 0', ['L06']),
    'whole-once': (P, 'if vCopies[i][1] = ptName and Len(vCopies[i][2]) = 0 and not vCopies[i][5] return [[], false] end', '', ['L26']),
    'rests-alone': (L, 'vRests = this.Rests(iRun, [pvFact])', 'vRests = [vRuns[iRun][6], vRuns[iRun][7]]', ['L35', 'L31', 'L39']),
    # which part is kept for the next question
    'kept-by-places': (L, 'tKey = tKey + " " + String(oPart.vCopies[1][2][i])', '', ['L36']),
    'kept-by-values': (L, 'tKey = tKey + Char(10) + RlEngineFact(oPart.vSeeds[i], [])', '', ['L01', 'L02', 'L03', 'L05']),
    'kept-by-why': (L, 'if pbWhy tKey = tKey + Char(10) + "why" end', '', ['L46']),
    'kept-by-text': (L, 'if vParts[i][1] = tKey and vParts[i][2] = ptText return', 'if vParts[i][1] = tKey return', ['L29']),
    'kept-by-solution': (L, 'tKey = ptLanguage + Char(10) + pvWith[1]', 'tKey = ptLanguage', ['L39']),
    'four-kept': (L, 'if Len(vParts) >= 4', 'if false', ['L30']),
    'part-freed': (L, 'StzEngineLogicFree(vParts[1][3][1][3])', '', ['L30']),
    'several-freed': (L, '		StzEngineLogicFree(vRun[3])\n		return [vRows, vRun]', '		return [vRows, vRun]', ['L30']),
    'first-answer-freed': (L, '				StzEngineLogicFree(vRun[3])\n', '', ['L30']),
    'asked-freed': (L, '			StzEngineLogicFree(xProgram)\n			xProgram =', '			xProgram =', ['L30']),
    # what is asked of each relation
    'joins': (P, 'if iNext > 0 this.GoOn(i, iNext) end', '', ['L03', 'L19', 'L37']),
    'joins-either': (P, 'if not PtSame(vPremises[1][4][1][2], vThen[4][1][2]) iFirst = 2 end', '', ['L37']),
    'joins-in-order': (P, 'if PtSame(vFirst[1][2], vThen[4][1][2]) and PtSame(vFirst[2][2], vNext[1][2]) and PtSame(vNext[2][2], vThen[4][2][2]) return', 'if true return', ['L43']),
    'kept-places': (P, 'if Len(vKept) > 0 return [vKept, true] end', '', ['L44']),
    'steps': (P, 'if Len(vPlaces) > 0 and not bWhy vKinds', 'if false vKinds', ['L01', 'L02', 'L03', 'L05']),
    'steps-same': (P, 'if not PtSame(vValue, vRules[piRule][1][piPremise][4][pvPlaces[i]][2]) return false end', '', ['L01', 'L02', 'L03', 'L04']),
    'steps-unsaid': (P, 'if this.Times(piRule, vValue[2]) != 2 return false end', '', ['L16']),
    'steps-lead': (P, 'if not this.Leads(i, iSelf, pvPlaces) return [] end', '', ['L42']),
    'steps-by-one-place': (P, 'if Len(this.Goes(ptName, [pvOne[i]])) > 0 return', 'if false return', ['L05', 'L45']),
    'steps-not-in-a-reason': (P, '			if bWhy exit end\n', '', ['L38']),
    'of-one-value': (P, 'if vCopies[piCopy][3] vOne = vKnown end', '', ['L45']),
    'copies-apart': (P, 'if Len(vCopies[i][2]) = Len(pvPlaces) and Len(PtBoth(vCopies[i][2], pvPlaces)) = Len(pvPlaces) return', 'if true return', ['L07', 'L11']),
    'compared-when-known': (P, 'if bKnown vBefore', 'if true vBefore', ['L16', 'L42']),
    'compared-first': (P, 'if bKnown vBefore', 'if false vBefore', ['L04', 'L06']),
    'known-first': (P, 'if iWorth <= iMost loop end', 'if i > 1 loop end', ['L10']),
    'any-is-not-known': (P, 'if vValue[1] = "any" loop end\n		if vValue[1] = "unknown" and not RlHolds(pvKnown', 'if vValue[1] = "unknown" and not RlHolds(pvKnown', ['L13', 'L14', 'L21', 'L35']),
    'given-too': (P, '		if not RlHolds(vGiven, this.Source(tName)) return end\n		vAll = PtFresh(iPlaces, [])\n		vFirst = []', '		return\n		vAll = []\n		vFirst = []', ['L09', 'L22', 'L40']),
    'given-in-steps': (P, '		if not RlHolds(vGiven, this.Source(ptName)) return end\n		vAll = PtFresh(iPlaces, [])\n		vFrom', '		return\n		vAll = []\n		vFrom', ['L09']),
    'given-alone': (P, '		if not RlHolds(vGiven, this.Source(ptName)) return end\n		vAll = PtFresh(iPlaces, [])\n		this', '		return\n		vAll = []\n		this', ['L41']),
    # what must not hold
    'not-round': (L, 'if not oPart.TurnsRound() return oPart end', 'return oPart', ['L41']),
    'not-asked': (P, 'vAsked[i] = this.Asked(pvPremises[i], vBefore, vKnown, pvOne)', 'vAsked[i][3] = this.Copy(pvPremises[i][3], [], true, true)', ['L07', 'L08', 'L12', 'L20']),
    # a reason
    'asked-untold': (P, 'if Right(tName, 2) = "_D" loop end', '', ['L17', 'L19', 'L20', 'L21']),
    'given-lifted': (P, '] = "given"\n					vTaken', '] = "no"\n					vTaken', ['L22', 'L40']),
    'given-said': (P, 'elseif RlHolds(vGivenHere, tFact)', 'elseif false', ['L40']),
    'own-names': (P, 'if tName = "r_" + vCopies[j][4] tName', 'if false tName', ['L17', 'L18', 'L19', 'L20']),
    'own-rules': (P, 'vShown + [pvOut[i][5],', 'vShown + [pvOut[i][1],', ['L20', 'L24', 'L35']),
    'values-put': (L, 'vPremises = RlWithValues(vPremises, vNames, vRows[1])', 'vPremises = pvPremises', ['L21', 'L30']),
    'each-named': (L, 'vPremises = RlEachNamed(pvPremises)', 'vPremises = pvPremises', ['L21']),
    'not-any-stays': (R, '		if vPremises[i][2] loop end\n		for j = 1 to Len(vPremises[i][4])\n			if vPremises[i][4][j][2][1] != "any"', '		for j = 1 to Len(vPremises[i][4])\n			if vPremises[i][4][j][2][1] != "any"', ['L48']),
    'compared-put': (R, '			vPremises[i][3] = RlPutValue(vPremises[i][3], pvNames, pvValues)\n', '', ['L20', 'L21']),
    'why-not': (L, 'if Len(vRows) = 0 return [[], vRun] end', '', ['L48']),
    'why-one-put': (J, 'if Len(vFact[4]) > 0 vFact[4][i][2] = RlPutValue', 'if false vFact[4][i][2] = RlPutValue', ['L21']),
    # the court of a large sentence
    'named-twice': (C, 'if iFirst = 0\n', 'if true\n', ['L33']),
}


def court(name, only, where):
    """the cases that fail, of those asked"""
    argv = [sys.executable, '-I', os.path.join(HERE, 'court.py'), '--vm', p8.EXE] + (['--only', ','.join(only)] if only else [])
    r = subprocess.run(argv, capture_output=True, env={**os.environ, 'HARO_V111_WORK': os.path.join(OUT, name), 'HARO_HOME': where}, timeout=600)
    out = r.stdout.decode('utf-8', 'replace')
    ran = re.search(r'(\d+) of (\d+) pass', out)
    if not ran or int(ran[2]) < (len(only) if only else 1):
        raise SystemExit(f'{name}: the court did not run -- {(out + r.stderr.decode("utf-8", "replace"))[-400:]}')
    return re.findall(r'^  (\S+) FAIL', out, re.M)


def twin(name, where):
    """whether the twin finds a question that the part answers otherwise than the whole"""
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'twin.py'), '120', '--vm', p8.EXE], capture_output=True,
                       env={**os.environ, 'HARO_V111_WORK': os.path.join(OUT, name + '-twin'), 'HARO_HOME': where}, timeout=600)
    out = r.stdout.decode('utf-8', 'replace')
    if 'languages,' not in out:
        raise SystemExit(f'{name}: the twin did not run -- {(out + r.stderr.decode("utf-8", "replace"))[-400:]}')
    return r.returncode != 0


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    seen = '--seen' in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    os.makedirs(OUT, exist_ok=True)
    p8.OUT, p8.PLANTS = OUT, PLANTS
    for n, (f, protects, _, _) in PLANTS.items():
        with open(os.path.join(p8.SPIKE, f), encoding='utf-8', newline='') as h:
            times = h.read().count(protects)
        if times != 1:
            raise SystemExit(f'{n}: {protects!r} stands {times} times in {f}')
    bad = 0
    if not names:
        fails = court('none', None, p8.SPIKE)
        print('none'.ljust(24), 'every case passes' if not fails else 'FAIL ' + ', '.join(fails), flush=True)
        bad += bool(fails)

    def one(n):
        where = p8.home(n)
        return n, court(n, None if seen else PLANTS[n][3], where), seen and twin(n, where)

    with ThreadPoolExecutor(4) as pool:
        for n, fails, parted in pool.map(one, [n for n in PLANTS if not names or n in names]):
            missed = [w for w in PLANTS[n][3] if w not in fails]
            bad += bool(missed)
            print(n.ljust(24), 'FAIL: not asked for by ' + ', '.join(missed) if missed else 'the court fails for ' + ', '.join(PLANTS[n][3]),
                  ('| ' + ', '.join(fails) + (' and the twin' if parted else '')) if seen else '', flush=True)
    print('every protection is asked for' if not bad else f'{bad} are not')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
