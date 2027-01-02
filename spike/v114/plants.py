"""Each protection of v0.114, switched off in turn: the court must then fail, for the cases that protection exists for (PLANTS), or the second judge must
disagree, on the languages that are named by their number (TWINS). They are protections of libraries, switched off as v108/plants.py switches its own off.
`asks-only-judge` is one of haro itself: it is off in the build that HARO_PLANTED names, made with the plants in
(bash runtime/rust/cargo.sh build --example planted --release --features plants).

  python -I spike/v114/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and those that fail are listed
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
OUT = os.path.join(p8.ROOT, 'runtime', 'v114', 'plants')
p8.SPIKE = os.environ.get('HARO_HOME') or p8.SPIKE            # a library that is not installed yet is read where it stands
PLANTED = os.environ.get('HARO_PLANTED') or os.path.join(p8.ROOT, 'runtime', 'v114', 'inst-plants', 'haro.exe')
E, C, J = 'example_lib.haro', 'cond_lib.haro', p8.J

# name: (the file, the text that protects, what stands in its place, the cases that must then fail)
PLANTS = {
    # the question
    'kind-known': (E, 'if IsEmpty(xKind)\n		tNames = ""\n		for i = 1 to Len($xCourtKinds)', 'if false\n		tNames = ""\n		for i = 1 to Len($xCourtKinds)', ['G01']),
    'where': (E, 'if vNext[1] != "where" XeRefuse(', 'if false XeRefuse(', ['G03']),
    'where-what': (E, 'if vNext[2] = "" XeRefuse(', 'if false XeRefuse(', ['G06']),
    'condition-valid': (E, 'if tWhy != "" XeRefuse(', 'if false XeRefuse(', ['G02', 'G04']),
    'nothing-asked': (E, 'if vHead[1] = "" XeRefuse(', 'if false XeRefuse(', ['G05']),
    # the values that stand for all
    'seat-asked': (C, 'if xC[i][3][1] = "asked" CondAsked(xDecl[3], tSeat) end', '', ['A02', 'A17', 'B02']),
    'bounds': (E, 'if not CondInList(tBound, vWritten) vWritten + tBound end', '', ['A30']),
    'between': (E, 'XeAdd(vOut, XeBetween(tBelow, vOrder[i], vTaken, pxSeat))\n', '\n', ['A08', 'A10']),
    'above': (E, '	XeAdd(vOut, XeBetween(tBelow, "", vTaken, pxSeat))\n', '', ['A31']),
    'halves': (E, 'vTry + XePlainDigits(dHigh)', 'loop', ['A10', 'A11']),
    'other-digits': (E, '		XeAdd(vOut, XeOther(tValue, vTaken, vWritten, pxSeat))\n', '', ['A23']),
    'text-written': (E, 'if XeAdmits(pxSeat, tValue) vOut + tValue end', '', ['A15', 'A29']),
    'text-other': (E, '	if tNew = ""\n		$bXeExact = false\n	else\n		vOut + tNew\n	end\n	for vFrom', '	for vFrom', ['A16', 'B01']),
    'text-empty': (E, 'if XeAdmits(pxSeat, "") vOut + "" end', '', ['A17']),
    'near-a-net': (E, 'if XeAdmits(pxSeat, tTry) vOut + tTry end\n			end\n		end\n	end\n	if bText', 'end\n		end\n	end\n	if bText', ['E03']),
    'taken': (E, 'if not CondInList(xClause[3][2], vOut) vOut + xClause[3][2] end', '', ['A29']),
    'joined': (E, '	XeJoin(vLeft[1] + "." + vLeft[2], vRight[1] + "." + vRight[2])\n', '', ['A29']),
    'name-written': (E, 'if XeNamed(tNames, tTry) vOut + tTry end', '', ['A19', 'C01']),
    'name-of-a-menu': (E, 'return CtCheckNamed(ptNames, ptName) = ""', 'return true', ['E07']),
    'name-left': (E, ' or XeIsWritten(tTry) loop end', ' loop end', ['C11']),
    'held-as-warning': (E, 'if vHeld[1] = ptSeat return vHeld[2] = "warning" end', 'if vHeld[1] = ptSeat return false end', ['C13', 'C14', 'H10']),
    'held-in-a-list': (E, 'if bLoose $bXeExact = false end', 'if false $bXeExact = false end', ['C14']),
    'left-out': (E, 'if xSeat[3] or xSeat[4] vWays + ["", []] end', '', ['B09']),
    'item-written': (E, 'if not CondInList(tWord, $vXeListed) $vXeListed + tWord end', '', ['B10']),
    'sets': (E, '	for iSize = 1 to Len(vCore)\n', '	for iSize = 1 to 1\n', ['B02', 'B10']),
    'said-twice': (E, '	if vOf[4]\n		for i = 1 to iPlain', '	if false\n		for i = 1 to iPlain', ['B11']),
    'empty-list': (E, '	iPlain = Len(vSets)\n	vSets + []\n', '	iPlain = Len(vSets)\n', ['B06']),
    # in the open
    'free': (E, '	if XeKept(pxAst, ptKind) return pxAst end\n', '	return pxAst\n', ['D01', 'D02']),
    'same-words': (E, 'if $vXeFree[i][1] = ptKind and $vXeFree[i][2] = tSays iAt = i end', '', ['D03', 'E04']),
    'says-nothing': (E, 'bNothing = XeMayUnread(pxAst, [$tXeLanguage, ptKind, $tXeLanguage, ""])', 'bNothing = false', ['D11']),
    'one-sort': (E, '$vXeGroups[piGroup][4] = bOne', '$vXeGroups[piGroup][4] = true', ['A32']),
    'what-it-names': (E, '		if tSeat != "" return ["ask", iWitness, tSeat, [iDecl, iRule]] end\n', '', ['H04', 'H05']),
    'rules-of-each': (E, '			iDecl++\n			iRule = 0\n', '			exit\n', ['C05', 'C09']),
    'warnings-apart': (E, '	vErrors = []\n	for vRule in $vXeRules\n		if vRule[5] != "warning" vErrors + vRule end\n	end\n	tOpen', '	vErrors = $vXeRules\n	tOpen', ['A22']),
    'stopped-open': (E, 'if $bXeStopped or not $bXeExact return "unknown" end', 'if not $bXeExact return "unknown" end', ['G07']),
    'not-exact': (E, 'if $bXeStopped or not $bXeExact return "unknown" end', 'if $bXeStopped return "unknown" end', ['A32']),
    'too-large': (E, '	if bTooLarge\n', '	if false\n', ['G07']),
    'none-not-guessed': (E, '	XeRefuse("NOT_DECIDED", "`" + tAsked + "`: " + XeWhyNot(vQuestion[1]))\n', '	return ""\n', ['D06', 'D10', 'F03']),
    # the example
    'what-is-looked-for': (E, '		return XeGrow(pvState, vLook[2], vLook[3])\n', '		return false\n', ['D02', 'D04']),
    'put-before': (E, 'for iAt in [iPlace, iNumber]', 'for iAt in [iNumber]', ['D02']),
    'the-world': (E, '	for tOne in vOnes\n', '	for tOne in []\n', ['D07', 'D08']),
    # the findings
    'never-speaks': (E, 'if XeOpen(vRule[2], vRule[3], vRule[4], []) = "none"', 'if false', ['H02']),
    'always-speaks': (E, 'if XeOpen(vRule[2], "", "", [vRule]) = "none"', 'if false', ['H04']),
    'refused-once': (E, '		if CondInList(vRule[2], vRefused) loop end\n', '', ['H05']),
    'others-only': (E, 'if vOther[1] != vRule[1] vOthers + vOther end', 'vOthers + vOther', ['H01']),
    'covered-by-errors': (E, '		if vRule[5] != "warning" vErrors + vRule end\n	end\n	vOut = []', '		vErrors + vRule\n	end\n	vOut = []', ['H09']),
    # the judge
    'tables-of-it': (J, 'func HaroQuestioned(ptName)\n	HaroTables(ptName)\n', 'func HaroQuestioned(ptName)\n', ['F05']),
}

# name: a language of the second judge that must then be answered differently
TWINS = {}

# What searches is not believed: where it is spoilt, a question is not answered, or is answered by an example that is true all the same. name: (the file, what
# is spoilt, what stands in its place, the cases that are then NOT_DECIDED), and every other case that gives an example must give one that holds
CHECKED = {
    'rules-not-asked': (E, '		if vRule[5] = "warning" loop end\n		vMore = []', '		if true loop end\n		vMore = []', ['A02', 'A05', 'A06']),
    'question-not-asked': (E, 'if not XeSpeaks(xDecl, $vXeQuestion[2], $vXeQuestion[3]) return ["no", $vXeQuestion[4], iDecl] end', '', ['A15', 'A17', 'D01']),
}


def told(argv, name, where):
    env = {**os.environ, 'HARO_V114_WORK': os.path.join(OUT, name), 'HARO_HOME': where, 'HARO_CACHE': os.path.join(OUT, name, 'cache'), 'HARO_NOIMAGE': '1'}
    r = subprocess.run([sys.executable, '-I'] + argv, capture_output=True, env=env, timeout=600)
    return r.stdout.decode('utf-8', 'replace'), r.stderr.decode('utf-8', 'replace')


def court(name, only, where, exe=p8.EXE):
    """the cases that fail, of those asked"""
    out, err = told([os.path.join(HERE, 'court.py'), '--vm', exe] + (['--only', ','.join(only)] if only else []), name, where)
    ran = re.search(r'(\d+) of (\d+) pass', out)
    if not ran or int(ran[2]) < (len(only) if only else 1):
        raise SystemExit(f'{name}: the court did not run -- {(out + err)[-400:]}')
    return re.findall(r'^  (\S+) FAIL', out, re.M)


def twin(name, number, where):
    out, err = told([os.path.join(HERE, 'twin.py'), '--vm', p8.EXE, '--first', str(number), '--count', '1'], name, where)
    if not re.search(r'(\d+) of 1 languages', out):
        raise SystemExit(f'{name}: the second judge did not run -- {(out + err)[-400:]}')
    return '0 of 1 languages' in out


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    seen = '--seen' in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    os.makedirs(OUT, exist_ok=True)
    p8.OUT, p8.PLANTS = OUT, {**PLANTS, **CHECKED}
    bad = 0
    if not names:
        fails = court('none', None, p8.SPIKE)
        print('none'.ljust(24), 'every case passes' if not fails else 'FAIL ' + ', '.join(fails), flush=True)
        bad += bool(fails)

    def one(n):
        where = p8.home(n)
        want = PLANTS[n][3]
        fails = court(n, None if seen else want, where) if want or seen else []
        return n, fails, [t for t in TWINS.get(n, []) if not twin(n, t, where)]

    with ThreadPoolExecutor(4) as pool:
        for n, fails, same in pool.map(one, [n for n in PLANTS if not names or n in names]):
            want, langs = PLANTS[n][3], TWINS.get(n, [])
            missed = [w for w in want if w not in fails] + [f'language {t}' for t in same] + ([] if want or langs else ['any case'])
            bad += bool(missed)
            by = (['the court fails for ' + ', '.join(want)] if want else []) + (['the second judge disagrees on ' + ', '.join(map(str, langs))] if langs else [])
            print(n.ljust(24), 'FAIL: not asked for by ' + ', '.join(missed) if missed else ', and '.join(by), ('| ' + ', '.join(fails)) if seen else '', flush=True)
    for n in [n for n in CHECKED if not names or n in names]:
        out, _ = told([os.path.join(HERE, 'court.py'), '--vm', p8.EXE], n, p8.home(n))
        fails = re.findall(r'^  (\S+) FAIL (.*)', out, re.M)
        wrong = [i for i, why in fails if 'NOT_DECIDED' not in why and 'QUESTION_TOO_LARGE' not in why and i[0] in 'ABCDE']
        missed = [w for w in CHECKED[n][3] if w not in [i for i, _ in fails]]
        bad += bool(wrong or missed)
        print(n.ljust(24), f'FAIL: a wrong example in {", ".join(wrong)}; not met by {", ".join(missed)}' if wrong or missed else
              f'{len(fails)} cases are not decided, and none has a wrong example', '| ' + ', '.join(i for i, _ in fails) if seen else '', flush=True)
    if not names or 'asks-only-judge' in names:
        if os.path.exists(PLANTED):
            os.environ['HARO_PLANT'] = 'asks-only-judge'
            fails = court('asks-only-judge', ['A01', 'F01', 'H01'], p8.SPIKE, PLANTED)
            del os.environ['HARO_PLANT']
            bad += len(fails) != 3
            print('asks-only-judge'.ljust(24), 'the court fails for A01, F01, H01' if len(fails) == 3 else 'FAIL: not asked for', flush=True)
        else:
            bad += 1
            print('asks-only-judge'.ljust(24), f'FAIL: no build with the plants at {PLANTED}', flush=True)
    print('every protection is asked for' if not bad else f'{bad} are not')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
