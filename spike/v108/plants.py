"""Each protection of v0.108, switched off in turn: the court must then fail, for the cases that protection exists for (PLANTS).

They are protections of libraries: each is switched off by one change of text, in a copy of the forge's folder that HARO_HOME names. With none off the
court must pass whole: that run is first. `net` is asked for apart: with Haro's own check of an unknown off, it is the logic engine that refuses, by
name, and no answer is given. `forged-by` is a protection of haro itself: it is off in the build that HARO_PLANTED names, made with the plants in
(bash runtime/rust/cargo.sh build --example planted --release --features plants).

  python -I spike/v108/plants.py [--seen] [name ...]      --seen: every case is run under each plant, and those that fail are listed
"""
import glob
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SPIKE = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'runtime', 'v108', 'plants')
EXE = os.environ.get('HARO_VM') or os.path.join(ROOT, 'vm', 'zig-out', 'bin', 'haro.exe')
R, L, J, H = 'rule_lib.haro', 'logic_lib.haro', 'judge_lib.haro', 'haro_lib.haro'

# name: (the file, the text that protects, what stands in its place, the cases that must then fail)
PLANTS = {
    # how a rule is written
    'closed': (R, 'if iEnd > iLen RlForm("a text is not closed") end', '', ['M34']),
    'number': (R, 'if not RlIsNumber(tNumber) or ', 'if ', ['M60']),
    'underscore': (R, '			elseif tSign = "_"\n				RlForm(', '			elseif tSign = "?"\n				RlForm(', ['M61']),
    'sign': (R, 'RlForm("`" + tSign + "` is no sign of a rule")', 'iHere = iHere + 1', ['M35']),
    'reserved-value': (R, 'if vWord[1] = "name" and RlIsReserved(vWord[2]) RlForm(', 'if false RlForm(', ['M64']),
    'reserved-fact': (R, 'if vWord[1] != "name" or RlIsReserved(vWord[2]) RlForm(', 'if vWord[1] != "name" RlForm(', ['M40']),
    'nothing-given': (R, 'if RlWord()[1] = ")" RlForm(', 'if false RlForm(', ['M37']),
    'comma': (R, 'if vNext[1] != "," RlForm(', 'if false RlForm(', ['M65']),
    'not-compared': (R, 'if RlWord()[1] != "name" or $vRlWords[$iRlAt + 1][1] = "op" RlForm(', 'if false RlForm(', ['M38']),
    'comparison': (R, 'if vOp[1] != "op" RlForm(', 'if false RlForm(', ['M43']),
    'or': (R, 'if vNext[1] = "name" and vNext[2] = "or" RlForm(', 'if false RlForm(', ['M33']),
    'and': (R, 'if vNext[1] != "name" or vNext[2] != "and" RlForm(', 'if false RlForm(', ['M41']),
    'one-fact': (R, 'if RlWord()[1] != "end" RlForm(', 'if false RlForm(', ['M39']),
    # what it names
    'in-order': (R, 'if vGiven[i][1] != "" RlForm(', 'if false RlForm(', ['M31']),
    'arity': (R, 'if Len(vGiven) != Len(vPlaces)', 'if false', ['M54', 'P15', 'shared:arity-twice-in-a-premise', 'shared:arity-zero-and-one']),
    'undeclared': (R, 'if iAt = 0 RlRefuse("RELATION_UNDECLARED", ', 'if iAt = 0 return end\n	if false RlRefuse("RELATION_UNDECLARED", ', ['M10', 'M11', 'M12', 'P15', 'P20']),
    'seats-said': (R, 'if Len(vGiven) = 0 RlForm(', 'if false RlForm(', ['M32']),
    'by-name': (R, 'if tSeat = "" RlForm(', 'if tSeat = "" loop end\n		if false RlForm(', ['M30']),
    'seat-twice': (R, 'if vGiven[j][1] = tSeat RlRefuse(', 'if false RlRefuse(', ['M16']),
    'seat-unknown': (R, 'if iSeat = 0 RlRefuse(', 'if iSeat = 0 loop end\n		if false RlRefuse(', ['M15', 'P15']),
    'name-twice': (R, 'if tSeat = "name" RlRefuse("SEAT_UNREADABLE", ', 'if false RlRefuse("SEAT_UNREADABLE", ', ['M57']),
    'readable': (R, 'if not vSeats[iSeat][2] RlRefuse(', 'if false RlRefuse(', ['M17']),
    'limit': (R, 'if piCount > 32 RlRefuse(', 'if false RlRefuse(', ['M58', 'shared:arity-33']),
    'limit-of-a-relation': (R, '	RlLimit(ptName, Len(pvPlaces))\n', '', ['shared:arity-33']),
    'limit-of-a-declaration': (R, '	RlLimit(tName, Len(vGiven))\n', '', ['M58']),
    'concluded': (R, 'if RlIsKind(pvWorld, pvThen[3]) and RlAt(pvWorld[1], pvThen[3]) = 0', 'if false', ['M13', 'M14']),
    'relation-name': (R, 'if RlIsReserved(ptName) RlRefuse("RELATION_NAME"', 'if false RlRefuse("RELATION_NAME"', ['M18']),
    'place-twice': (R, 'if pvPlaces[j] = pvPlaces[i] RlRefuse(', 'if false RlRefuse(', ['M19']),
    'budget': (R, 'if iBudget < 1 or iBudget > 1000000000 RlRefuse(', 'if false RlRefuse(', ['M56', 'shared:budget-zero', 'shared:budget-past-the-most']),
    # what it means
    'head': (R, 'if vValue[1] = "any" or (vValue[1] = "unknown" and not RlHolds(vBound, vValue[2]))\n			RlRefuse("UNBOUND_HEAD_VARIABLE"', 'if false\n			RlRefuse("UNBOUND_HEAD_VARIABLE"', ['M55', 'shared:head-anonymous-variable', 'shared:head-variable-bound-only-under-not']),
    'negated': (R, 'if vValue[1] = "unknown" and not RlHolds(vBound, vValue[2])\n					RlRefuse("UNBOUND_NEGATED_VARIABLE"', 'if false\n					RlRefuse("UNBOUND_NEGATED_VARIABLE"', ['M52']),
    'compared': (R, 'if vValue[1] = "any" or (vValue[1] = "unknown" and not RlHolds(vBound, vValue[2]))\n				RlRefuse("UNBOUND_COMPARED_VARIABLE"', 'if false\n				RlRefuse("UNBOUND_COMPARED_VARIABLE"', ['M50']),
    'negation-gives-nothing': (R, 'if pvPremises[i][2] loop end\n		vGiven = pvPremises[i][4]', 'vGiven = pvPremises[i][4]', ['M52']),
    'world-fact': (R, 'if vValue[1] = "any" or vValue[1] = "unknown" RlRefuse("UNBOUND_HEAD_VARIABLE"', 'if false RlRefuse("UNBOUND_HEAD_VARIABLE"', ['M66', 'M67', 'shared:fact-with-a-variable']),
    'cycle': (H, '	if Len(vCycle) > 0\n', '	if false\n', ['M53', 'P26', 'shared:negation-of-itself']),
    'every-rule': (H, '	catch\n		StzuNote(cCatchError)\n	end\nend\n# ---- the printed verdict', '	catch\n		Raise(cCatchError)\n	end\nend\n# ---- the printed verdict', ['M55']),
    # numbers and texts on their way to the engine and back
    'long-compared': (R, 'if RlIsLong(vValue[2]) RlTooLong(vValue[2]) end\n			end', 'end', ['M62']),
    'long-equal': (R, 'return ptOp != "=" and ptOp != "!="', 'return true', ['M63']),
    'long-declared': (L, 'if RlIsLong(tValue) RlTooLong(tValue) end', '', ['P12']),
    'long-concluded': (L, 'if bOrders this.Short(vRead[i][2]) end', '', ['P32']),
    'long-in-the-world': (L, 'if bOrders this.Short(vFact) end', '', ['P33']),
    'long-where-ordered': (L, 'if bOrders and Left(tValue, 1) != "~"', 'if Left(tValue, 1) != "~"', ['P13']),
    'one-number': (R, '		while Right(tRest, 1) = "0"\n', '		while false\n', ['P11']),
    'text-is-no-number': (R, 'return "~" + ptText', 'return ptText', ['P10']),
    'apart': (J, 'tKey = tKey + String(Len(vFound[j])) + ":" + vFound[j]', 'tKey = tKey + vFound[j]', ['P38']),
    'slash': (R, 'tText = SubStr(RlKept(pvValue[2]), Char(92), Char(92) + Char(92))', 'tText = RlKept(pvValue[2])', ['P10']),
    # a question
    'engine-unsaid': (L, 'if tFolder = "" RlRefuse(', 'if false RlRefuse(', ['P16']),
    'engine-absent': (L, 'if not FExists(HaroNamed(tFile, ["read"])) RlRefuse(', 'if false RlRefuse(', ['P17']),
    'budget-given': (L, 'if pvRules[4] > 0 StzEngineLogicSetBudget(', 'if false StzEngineLogicSetBudget(', ['P14']),
    'this-sentence': (L, 'if vRuns[i][1] = ptLanguage and vRuns[i][2] = ptText return', 'if vRuns[i][1] = ptLanguage return', ['P19', 'P24']),
    'this-language': (L, 'iAt = RlAt(vHeld, ptLanguage)', 'iAt = Min(1, Len(vHeld))', ['P19']),
    'said-by-this-sentence': (J, 'if $vHaroSaid[i][1] = tLanguage and $vHaroSaid[i][2] = tText return', 'if $vHaroSaid[i][1] = tLanguage return', ['P19', 'P24']),
    'once': (J, 'if HasKey(mSeen, tKey) loop end', '', ['P34']),
    'one-value': (R, 'elseif vFound[j] != pvValues[i]', 'elseif false', ['P21']),
    'no-unknown': (J, 'if Len(vNames) = 0 HaroRefuse(', 'if false HaroRefuse(', ['P15']),
    'unknown-given': (J, 'if Len(vNames) > 0 HaroRefuse(', 'if false HaroRefuse(', ['P15']),
    'any-in-a-proof': (J, 'if vFact[4][i][2][1] = "any" HaroRefuse(', 'if false HaroRefuse(', ['P15']),
    'answer-too-long': (R, 'RlRefuse("NUMBER_TOO_LONG", ptKept + " has more digits than a number of a program holds")', 'return 0', ['P39']),
}


def home(name):
    """a copy of the forge's folder with one protection off"""
    to = os.path.join(OUT, 'home-' + name)
    shutil.rmtree(to, ignore_errors=True)
    os.makedirs(to)
    for f in glob.glob(os.path.join(SPIKE, '*.haro')):
        shutil.copy2(f, to)
    f, protects, instead, _ = PLANTS[name]
    p = os.path.join(to, f)
    text = open(p, encoding='utf-8', newline='').read()
    if text.count(protects) != 1:
        raise SystemExit(f'{name}: {protects!r} stands {text.count(protects)} times in {f}')
    open(p, 'w', encoding='utf-8', newline='').write(text.replace(protects, instead))
    return to


def court(name, only, where, exe=EXE, more=None):
    """the cases that fail, of those asked, and what was said"""
    argv = [sys.executable, '-I', os.path.join(HERE, 'court.py'), '--vm', exe] + (['--only', ','.join(only)] if only else [])
    r = subprocess.run(argv, capture_output=True, env={**os.environ, 'HARO_V108_WORK': os.path.join(OUT, name), 'HARO_HOME': where, **(more or {})}, timeout=600)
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
    bad = 0
    if not names:
        fails = court('none', None, SPIKE)[0]
        print('none'.ljust(24), 'every case passes' if not fails else 'FAIL ' + ', '.join(fails), flush=True)
        bad += bool(fails)
        said = court('net', ['P36'], home('negated'))[1]
        print('net'.ljust(24), 'the engine refuses by name' if 'ENGINE_REFUSED' in said else 'FAIL: ' + said[:300], flush=True)
        bad += 'ENGINE_REFUSED' not in said
    if not names and os.environ.get('HARO_PLANTED'):
        planted = os.environ['HARO_PLANTED']
        fails = [court('by-' + k, ['forged-again'], SPIKE, planted, {'HARO_PLANT': k})[0] for k in ('', 'forged-by')]
        print('forged-by'.ljust(24), 'the court fails for forged-again' if fails == [[], ['forged-again']] else f'FAIL: {fails}', flush=True)
        bad += fails != [[], ['forged-again']]
    with ThreadPoolExecutor(4) as pool:
        def one(n):
            want = PLANTS[n][3]
            return n, want, court(n, None if seen else want, home(n))[0]
        for n, want, fails in pool.map(one, [n for n in PLANTS if not names or n in names]):
            missed = [w for w in want if w not in fails]
            bad += bool(missed)
            print(n.ljust(24), 'FAIL: not asked for by ' + ', '.join(missed) if missed else 'the court fails for ' + ', '.join(want), ('| ' + ', '.join(fails)) if seen else '', flush=True)
    print('every protection is asked for' if not bad else f'{bad} are not')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
