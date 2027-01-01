"""Writes v108/fixtures.json: what facts and rules must do (HARO-RULES-01, D99). Written before any code.

  python spike/v108/gen_fixtures.py

A `meta` case is a declaration that the meta-court reads: `code` is the refusal it must name, at `line`, or none when it is admitted.
A `run` case is a program and the files beside it. The shared refusals of the logic engine are not here: court.py reads them where the engine's desk
keeps them, at the commit SHARED names, and carries each into a declaration.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED = {'commit': 'b83048c26', 'path': 'libraries/stzlib/base/logic/logic_court_cases.txt', 'sha256': '8bde6fbc65728c7022073d25c09de3c5f9e526f7ae9fef9c2c41c8d6b8ac5cef'}

HEAD = '''DEFINE LANGUAGE atlas AS (
  VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".atlas"
) RATIONALE "Towns, and the roads between them"
DEFINE FORM craft AS (SEATS [craft: name]) RATIONALE "A list of names is a list of these"
DEFINE DECLARATION town AS (
  VERB "TOWN", SEATS [people: number?, known_for: [craft]?, called: text?]
) RATIONALE "A place where people live"

DEFINE DECLARATION road AS (
  VERB "ROAD", SEATS [from: town, to: town, km: number?]
) RATIONALE "A road is driven one way"
'''                                                  # 11 lines: what follows begins at line 12

WAYS = '''
DEFINE RELATION way AS (OF [from, to]) RATIONALE "One can drive from a town to another"

DEFINE RULE a_road_is_a_way AS (
  WHEN "road(from: Here, to: There)", THEN "way(Here, There)"
) RATIONALE "a road joins two towns"

DEFINE RULE a_way_goes_on AS (
  WHEN "way(Here, Between) and road(from: Between, to: There)", THEN "way(Here, There)"
) RATIONALE "a way goes on by one more road"
'''

MAP = '''DEFINE TOWN fes AS (PEOPLE 1200000, KNOWN_FOR [leather, zellige]) RATIONALE "x"
DEFINE TOWN rabat AS (PEOPLE 580000, CALLED "Rabat") RATIONALE "x"
DEFINE TOWN tangier AS (PEOPLE 950000, CALLED "Tanger l'ancienne") RATIONALE "x"
DEFINE TOWN zagora AS () RATIONALE "x"
DEFINE ROAD first AS (FROM fes, TO rabat, KM 206) RATIONALE "x"
DEFINE ROAD second AS (FROM rabat, TO tangier, KM 250.50) RATIONALE "x"
'''

cases = []


def meta(i, what, more, code=None, line=None, has=(), whole=None, every=False):
    c = {'id': i, 'what': what, 'kind': 'meta', 'text': whole if whole is not None else HEAD + more}
    if code:
        c['code'] = code
    if line:
        c['line'] = line
    if has:
        c['has'] = list(has)
    if every:
        c['every'] = True
    cases.append(c)


def rule(when, then, name='r'):
    return f'DEFINE RULE {name} AS (WHEN "{when}", THEN "{then}") RATIONALE "x"\n'


WAY = 'DEFINE RELATION way AS (OF [from, to]) RATIONALE "x"\n'       # line 12 when it follows HEAD

# ---- what the meta-court admits
meta('M01', 'a relation, two rules over what a sentence declares, and the meta-court says how many it read', WAYS, has=['ok', 'relations 1', 'rules 2'])
meta('M02', 'a world holds facts of its own, and a bound on how many a run may hold', WAYS + 'DEFINE WORLD atlas AS (FACTS ["way(fes, sefrou)", "way(oujda, \'New York\')"], BUDGET 50000) RATIONALE "x"\n', has=['ok', 'facts 2'])
meta('M03', 'every form of a premise: a fact, a fact that does not hold, any value, a comparison, a number, a text', WAY + 'DEFINE RELATION last AS (OF [from, to]) RATIONALE "x"\n'
     + rule("road(name: R, from: A, to: B, km: K) and not way(B, _) and K >= 12.5 and A != B and B != 'New York' and R != first", 'last(A, B)'), has=['ok'])
meta('M04', 'a relation that takes nothing is written by its name alone', WAY + 'DEFINE RELATION done AS (OF []) RATIONALE "x"\n' + rule('way(_, _)', 'done'), has=['ok'])
meta('M05', 'a seat of every kind that holds one value, and a list of names, can be read', WAY + rule('town(name: T, people: P, known_for: F, called: C) and P > 0 and F != C', 'way(T, F)'), has=['ok'])

# ---- what it refuses: the names
meta('M10', 'a relation nobody declared, in what must hold', WAY + rule('path(A, B)', 'way(A, B)'), 'RELATION_UNDECLARED', 13)
meta('M11', 'a relation nobody declared, in what is concluded', WAY + rule('way(A, B)', 'path(A, B)'), 'RELATION_UNDECLARED', 13)
meta('M12', 'a relation nobody declared, in a fact of the world', WAY + 'DEFINE WORLD atlas AS (FACTS ["path(fes, rabat)"]) RATIONALE "x"\n', 'RELATION_UNDECLARED', 13)
meta('M13', 'a rule concludes no declaration: what is declared is what a sentence says', WAY + rule('way(A, B)', 'road(from: A, to: B)'), 'DECLARATION_CONCLUDED', 13)
meta('M14', 'nor does a fact of the world', WAY + 'DEFINE WORLD atlas AS (FACTS ["town(name: fes)"]) RATIONALE "x"\n', 'DECLARATION_CONCLUDED', 13)
meta('M15', 'a seat that the declaration has not', WAY + rule('road(from: A, until: B)', 'way(A, B)'), 'SEAT_UNKNOWN', 13, ['name, from, to, km'])
meta('M16', 'a seat given twice', WAY + rule('road(from: A, from: B)', 'way(A, B)'), 'SEAT_TWICE', 13)
meta('M17', 'a seat whose value has parts is no one value', 'DEFINE FORM leg AS (SEATS [town: name, hours: number]) RATIONALE "x"\nDEFINE DECLARATION trip AS (VERB "TRIP", SEATS [legs: [leg]]) RATIONALE "x"\n' + WAY
     + rule('trip(name: A, legs: B)', 'way(A, B)'), 'SEAT_UNREADABLE', 15)
meta('M18', 'a relation is not called by a word that rules use', 'DEFINE RELATION not AS (OF [a]) RATIONALE "x"\n', 'RELATION_NAME', 12)
meta('M19', 'two places of a relation have two names', 'DEFINE RELATION way AS (OF [from, from]) RATIONALE "x"\n', 'SEAT_TWICE', 12)
meta('M20', 'a relation and a declaration are two names', 'DEFINE RELATION road AS (OF [from, to]) RATIONALE "x"\n', line=12, has=["'road' is already declared"])

# ---- what it refuses: the form
for i, what, when, then in (
        ('M30', 'a declaration takes its values by the names of its seats', 'road(A, B)', 'way(A, B)'),
        ('M31', 'a relation takes its values in order', 'way(from: A, to: B)', 'way(A, B)'),
        ('M32', 'a declaration alone says nothing of its seats', 'road and way(A, B)', 'way(A, B)'),
        ('M33', 'a rule has no `or`: each case is a rule of its own', 'way(A, B) or way(B, A)', 'way(A, B)'),
        ('M34', 'a text that is not closed', "way(A, B) and A != 'fes", 'way(A, B)'),
        ('M35', 'a sign that no rule uses', 'way(A, B) & way(B, A)', 'way(A, B)'),
        ('M36', 'a rule with nothing that must hold', '', 'way(fes, rabat)'),
        ('M37', 'empty brackets', 'way()', 'way(fes, rabat)'),
        ('M38', '`not` stands before a fact', 'way(A, B) and not A > B', 'way(A, B)'),
        ('M39', 'a rule concludes one fact', 'way(A, B)', 'way(A, B) and way(B, A)'),
        ('M40', 'and a fact that holds', 'way(A, B)', 'not way(A, B)'),
        ('M41', 'two facts with nothing between them', 'way(A, B) way(B, C)', 'way(A, C)'),
        ('M42', 'a comparison of one side', 'way(A, B) and A >', 'way(A, B)'),
        ('M43', 'a value alone is no premise', 'way(A, B) and 12', 'way(A, B)')):
    meta(i, what, WAY + rule(when, then), 'RULE_FORM', 13, {'M33': ['RULE of its own'], 'M35': ['no sign of a rule'], 'M38': ['turned round'], 'M40': ['a fact was expected'], 'M37': ['written by its name alone'], 'M41': ['`and` was expected']}.get(i, ()))
meta('M44', 'a rule says what must hold', WAY + 'DEFINE RULE r AS (THEN "way(fes, rabat)") RATIONALE "x"\n', line=13, has=['RULE requires the WHEN clause'])
meta('M45', 'the words name what was expected and what was found', WAY + rule('way(A, )', 'way(A, A)'), 'RULE_FORM', 13, ['RULE r', 'way(A, )'])

# ---- what it refuses: the sense
meta('M50', 'an unknown that only a comparison names is bound by nothing', WAY + rule('way(A, B) and C > 3', 'way(A, B)'), 'UNBOUND_COMPARED_VARIABLE', 13, ['C'])
meta('M51', 'an unknown that a declaration names is bound', WAY + rule('road(from: A, km: K) and K > 3', 'way(A, A)'), has=['ok'])
meta('M52', 'an unknown under `not` is bound elsewhere, or written _', WAY + rule('way(A, B) and not road(from: A, to: C)', 'way(A, B)'), 'UNBOUND_NEGATED_VARIABLE', 13, ['C'])
meta('M53', 'a relation that rests on its own negation is named with what leads back to it', WAY + 'DEFINE RELATION shut AS (OF [from, to]) RATIONALE "x"\n'
     + rule('road(from: A, to: B) and not shut(A, B)', 'way(A, B)', 'one') + rule('way(A, B)', 'shut(A, B)', 'two'), 'NEGATION_CYCLE', 14, ['way', 'shut'])
meta('M54', 'a relation is used with the values it was declared with', WAY + rule('road(from: A, to: B)', 'way(A, B, B)'), 'ARITY_TWICE', 13, ['way', '3', '2'])
meta('M55', 'every rule that is wrong is named in one reading', WAY + rule('path(A, B)', 'way(A, B)', 'one') + rule('way(A, B)', 'way(A, C)', 'two'), every=True,
     has=['(line 13): RELATION_UNDECLARED', '(line 14): UNBOUND_HEAD_VARIABLE'])
meta('M56', 'a budget is a number, written as one', WAY + 'DEFINE WORLD atlas AS (BUDGET "many") RATIONALE "x"\n', 'BUDGET_UNREADABLE', 13)

# ---- added while the code was written
meta('M57', 'a declaration with a seat called `name` cannot say which of the two a rule means', 'DEFINE DECLARATION flag AS (VERB "FLAG", SEATS [name: text]) RATIONALE "x"\n' + WAY + rule('flag(name: A)', 'way(A, A)'), 'SEAT_UNREADABLE', 14)
SEATS33 = [f's{i}' for i in range(1, 34)]
meta('M58', 'a rule reads thirty-two seats of a declaration at most', 'DEFINE DECLARATION wide AS (VERB "WIDE", SEATS [' + ', '.join(s + ': name' for s in SEATS33) + ']) RATIONALE "x"\n' + WAY
     + rule('wide(' + ', '.join(s + ': A' for s in SEATS33) + ')', 'way(A, A)'), 'ARITY_OVER_LIMIT', 14)
meta('M59', 'seats of every readable kind: a menu, a range, a format, a reference, a list of references, a union', 'DEFINE MENU sky AS (WORDS [clear, rain]) RATIONALE "x"\nDEFINE RANGE degrees AS (MIN 0, MAX 50) RATIONALE "x"\n'
     'DEFINE UNION when_or_how AS (OF [sky, degrees]) RATIONALE "x"\nDEFINE DECLARATION day AS (VERB "DAY", SEATS [sky: sky, heat: degrees?, in: town?, near: [town]?, either: when_or_how?]) RATIONALE "x"\n' + WAY
     + rule('day(sky: A, heat: B, in: C, near: D, either: E) and B > 10', 'way(A, C)'), has=['ok'])
meta('M60', 'an unfinished number is none', WAY + rule('way(A, B) and A > 12.', 'way(A, B)'), 'RULE_FORM', 13, ['12.'])
meta('M61', 'a name that begins with _ is neither a name nor any value', WAY + rule('way(A, _b)', 'way(A, A)'), 'RULE_FORM', 13, ['_b'])
meta('M62', 'a number of more than fifteen digits is put in order by no rule', WAY + rule('road(from: A, km: K) and K < 1234567890123456', 'way(A, A)'), 'NUMBER_TOO_LONG', 13)
meta('M64', 'a word that rules are written with is no value', WAY + rule('way(A, not)', 'way(A, A)'), 'RULE_FORM', 13)
meta('M65', 'two values with nothing between them', WAY + rule('way(A B)', 'way(A, B)'), 'RULE_FORM', 13, ['`,` or `)` was expected'])
meta('M66', 'a fact of the world is about values', WAY + 'DEFINE WORLD atlas AS (FACTS ["way(fes, Where)"]) RATIONALE "x"\n', 'UNBOUND_HEAD_VARIABLE', 13)
meta('M67', 'and not about any value', WAY + 'DEFINE WORLD atlas AS (FACTS ["way(fes, _)"]) RATIONALE "x"\n', 'UNBOUND_HEAD_VARIABLE', 13)
meta('M63', 'and is the number it is where a rule asks only whether two are equal', WAY + rule('road(from: A, km: K) and K = 1234567890123456', 'way(A, A)'), has=['ok'])


def run(i, what, main, has=(), lacks=(), code=0, files=None, **more):
    f = {'atlas.haro': HEAD + WAYS, 'cases.txt': 'x\n', 'morocco.atlas': MAP, 'main.haro': main}
    f.update(files or {})
    cases.append({'id': i, 'what': what, 'kind': 'run', 'files': f, 'has': list(has), 'lacks': list(lacks), 'exit': code, **more})


JUDGE = 'load "atlas.haro"\nsMap = atlas.Judge(Read("morocco.atlas"))\n'
ROWS = 'func Rows(pvRows)\n\tfor vRow in pvRows\n\t\ttLine = ""\n\t\tfor i = 1 to Len(vRow)\n\t\t\tif i > 1 tLine = tLine + "|" end\n\t\t\ttLine = tLine + String(vRow[i])\n\t\tend\n\t\tprint "- " + tLine\n\tend\nend\n'
CODE = 'func CodeOf(psMap, ptHow, ptText)\n\ttry\n\t\tif ptHow = "ask" psMap.Ask(ptText) end\n\t\tif ptHow = "holds" psMap.Holds(ptText) end\n\t\tif ptHow = "why"\n\t\t\txText = psMap.Why(ptText) else ""\n\t\tend\n\t\treturn "no refusal"\n\tcatch e\n\t\treturn e.Code()\n\tend\nend\n'

run('P01', 'what the rules derive from what a sentence declares, asked with an unknown', JUDGE + 'Rows(sMap.Ask("way(fes, Where)"))\n' + ROWS, ['- rabat\n- tangier\n'])
run('P02', 'two unknowns answer in the order the question names them', JUDGE + 'Rows(sMap.Ask("way(From, To)"))\n' + ROWS, ['- fes|rabat\n- rabat|tangier\n- fes|tangier\n'])
run('P03', 'a declaration is asked by its seats, and a number comes back a number', JUDGE + 'vRows = sMap.Ask("road(name: R, to: tangier, km: K)")\nprint vRows[1][1]\nprint vRows[1][2] + 0.25\n'
    + 'print sMap.Ask("town(name: fes, people: N)")[1][1] + 1\n', ['second\n250.75\n1200001\n'])
run('P04', 'yes or no', JUDGE + 'print sMap.Holds("way(fes, tangier)")\nprint sMap.Holds("way(tangier, fes)")\nprint sMap.Holds("way(rabat, _)")\nprint sMap.Holds("road(from: fes, km: 206)")\nprint sMap.Holds("road(from: fes, km: 207)")\n',
    ['true\nfalse\ntrue\ntrue\nfalse\n'])
run('P05', 'why a fact holds, in the words of the rules', JUDGE + 'print sMap.Why("way(fes, tangier)") else "no"\n',
    ['way(fes, tangier): a way goes on by one more road (rule a_way_goes_on)\n  way(fes, rabat): a road joins two towns (rule a_road_is_a_way)\n'
     '    road(from: fes, to: rabat): ROAD first, line 5\n  road(from: rabat, to: tangier): ROAD second, line 6\n'])
run('P06', 'why a fact that does not hold holds: absent', JUDGE + 'print sMap.Why("way(tangier, fes)") else "no such way"\nprint sMap.Why("road(from: fes, to: rabat)") else "no"\n', ['no such way\nroad(from: fes, to: rabat): ROAD first, line 5\n'])
run('P07', 'a premise that must not hold', JUDGE + 'Rows(sMap.Ask("apart(Town)"))\n' + ROWS, ['- zagora\n'], ['- fes', '- rabat'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION apart AS (OF [town]) RATIONALE "x"\n' + rule('town(name: T) and not way(T, _) and not way(_, T)', 'apart(T)', 'alone')})
run('P08', 'numbers are compared as numbers', JUDGE + 'Rows(sMap.Ask("big(Town)"))\n' + ROWS, ['- fes\n- tangier\n'], ['- rabat', '- zagora'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION big AS (OF [town]) RATIONALE "x"\n' + rule('town(name: T, people: P) and P > 600000.5', 'big(T)', 'many')})
run('P09', 'a list gives a fact for each of its items, and a seat that is not written gives none', JUDGE + 'Rows(sMap.Ask("town(name: T, known_for: W)"))\nprint Len(sMap.Ask("town(name: T, people: P)"))\nprint Len(sMap.Ask("town(name: T)"))\n' + ROWS,
    ['- fes|leather\n- fes|zellige\n3\n4\n'])
run('P10', 'a text is any text, and is no number', JUDGE + 'Rows(sMap.Ask("named(Town, As)"))\nprint sMap.Holds("named(rabat, \'Rabat\')")\nprint sMap.Holds("named(zagora, \'12\')")\nprint sMap.Holds("named(zagora, 12)")\n' + ROWS,
    ["- zagora|12\n- fes|a \\ c\n- rabat|Rabat\n- tangier|Tanger l'ancienne\ntrue\ntrue\nfalse\n"],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION named AS (OF [town, as]) RATIONALE "x"\n' + rule('town(name: T, called: C)', 'named(T, C)', 'so')
           + 'DEFINE WORLD atlas AS (FACTS ["named(zagora, \'12\')", "named(fes, \'a \\ c\')"]) RATIONALE "x"\n'})
run('P11', 'a number is its value: 250.50 is 250.5', JUDGE + 'print sMap.Holds("road(name: second, km: 250.5)")\nprint sMap.Holds("far(second)")\n', ['true\ntrue\n'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION far AS (OF [road]) RATIONALE "x"\n' + rule('road(name: R, km: 250.5000)', 'far(R)', 'so')})
LONG = MAP.replace('PEOPLE 580000', 'PEOPLE 9007199254740993')
BIG = {'atlas.haro': HEAD + WAYS + 'DEFINE RELATION big AS (OF [town]) RATIONALE "x"\n' + rule('town(name: T, people: P) and P > 600000', 'big(T)', 'many')}
run('P12', 'a number too long for the engine to put in order is refused, and never rounded', JUDGE + 'print CodeOf(sMap, "ask", "big(T)")\n' + CODE, ['NUMBER_TOO_LONG\n'], files={**BIG, 'morocco.atlas': LONG})
run('P13', 'where nothing puts numbers in order it is the number it is', JUDGE + 'print sMap.Ask("way(rabat, W)")[1][1]\nprint sMap.Ask("town(name: rabat, people: P)")[1][1]\nprint sMap.Ask("sized(rabat, P)")[1][1]\n', ['tangier\n9007199254740993\n9007199254740993\n'],
    files={'morocco.atlas': LONG, 'atlas.haro': HEAD + WAYS + 'DEFINE RELATION sized AS (OF [town, people]) RATIONALE "x"\n' + rule('town(name: T, people: P) and P != 5', 'sized(T, P)', 'size')})
run('P14', 'more facts than the world allows', JUDGE + 'try\n\tsMap.Ask("way(A, B)")\ncatch e\n\tprint e.Code()\n\tprint e.Message()\nend\n', ['BUDGET_EXCEEDED\n', 'atlas', '3'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE WORLD atlas AS (BUDGET 3) RATIONALE "x"\n'})
run('P15', 'a question is judged as a rule is', JUDGE + ''.join(f'print CodeOf(sMap, "{h}", "{q}")\n' for h, q in (
    ('ask', 'path(fes, W)'), ('ask', 'way(W)'), ('ask', 'road(until: W)'), ('ask', 'way(fes, W'), ('ask', 'not way(fes, W)'), ('ask', 'way(fes, W) and way(W, _)'), ('ask', 'way(fes, rabat)'),
    ('holds', 'way(fes, W)'), ('why', 'way(fes, W)'), ('why', 'way(fes, _)'))) + CODE,
    ['RELATION_UNDECLARED\nARITY_TWICE\nSEAT_UNKNOWN\nRULE_FORM\nUNBOUND_NEGATED_VARIABLE\nno refusal\nNO_UNKNOWN\nUNKNOWN_GIVEN\nUNKNOWN_GIVEN\nno refusal\n'])
# P15 was changed by v0.109 (D155), which answers a question of several conditions and the reason of a fact that holds of any value: v0.108 refused
# the fifth, the sixth and the last of these as RULE_FORM, RULE_FORM and UNKNOWN_GIVEN
run('P16', "what a sentence declares is asked without Softanza's engine, and what rules derive is refused by name", JUDGE + 'print sMap.Holds("road(from: fes)")\nprint CodeOf(sMap, "ask", "way(A, B)")\ntry\n\tsMap.Ask("way(A, B)")\ncatch e\n\tprint e.Message()\nend\n' + CODE, ['true\nENGINE_ABSENT\n', 'STZ_ENGINE_DIR names no folder'], env={'STZ_ENGINE_DIR': ''})
run('P17', 'the same when the engine is not where it is said to be', JUDGE + 'print CodeOf(sMap, "ask", "way(A, B)")\n' + CODE, ['ENGINE_ABSENT\n'], env={'STZ_ENGINE_DIR': 'C:/nowhere'})
run('P18', "a fact of the world stands beside a sentence's", JUDGE + 'Rows(sMap.Ask("way(Where, sefrou)"))\nprint sMap.Why("way(fes, sefrou)") else "no"\n' + ROWS, ['- fes\nway(fes, sefrou): a fact of atlas\n'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE WORLD atlas AS (FACTS ["way(fes, sefrou)"]) RATIONALE "x"\n'})
OTHER = ('DEFINE LANGUAGE kin AS (VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".kin") RATIONALE "x"\n'
         'DEFINE FORM elder AS (SEATS [elder: name]) RATIONALE "x"\nDEFINE DECLARATION person AS (VERB "PERSON", SEATS [child_of: [elder]?]) RATIONALE "x"\n'
         'DEFINE RELATION way AS (OF [elder]) RATIONALE "x"\n' + rule('person(child_of: E)', 'way(E)'))
run('P19', 'two languages of one program have each its own rules, and two sentences each its own facts', JUDGE + 'load "kin.haro"\nsKin = kin.Judge(\'DEFINE PERSON ali AS (CHILD_OF [omar, sara]) RATIONALE "x"\')\n'
    + "sTwo = atlas.Judge('DEFINE TOWN a AS () RATIONALE \"x\" DEFINE TOWN b AS () RATIONALE \"x\" DEFINE ROAD r AS (FROM b, TO a) RATIONALE \"x\"')\n"
    + 'Rows(sKin.Ask("way(W)"))\nRows(sTwo.Ask("way(A, B)"))\nRows(sMap.Ask("way(rabat, W)"))\nRows(sKin.Ask("way(W)"))\n' + ROWS, ['- omar\n- sara\n- b|a\n- tangier\n- omar\n- sara\n'], files={'kin.haro': OTHER})
run('P20', 'a language that declares no relation is asked what its sentence declares', JUDGE + 'print sMap.Holds("town(name: fes)")\nprint CodeOf(sMap, "ask", "way(A, B)")\n' + CODE, ['true\nRELATION_UNDECLARED\n'], files={'atlas.haro': HEAD})
run('P21', 'an unknown named twice is one value', JUDGE + 'print Len(sMap.Ask("way(A, A)"))\nRows(sMap.Ask("loop(A, A)"))\n' + ROWS, ['0\n- fes\n'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION loop AS (OF [a, b]) RATIONALE "x"\nDEFINE WORLD atlas AS (FACTS ["loop(fes, rabat)", "loop(fes, fes)"]) RATIONALE "x"\n'})
run('P22', 'a relation that takes nothing holds or does not', JUDGE + 'print sMap.Holds("joined")\nprint sMap.Holds("empty")\nprint sMap.Why("joined") else "no"\n', ['true\nfalse\njoined: '],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION joined AS (OF []) RATIONALE "x"\nDEFINE RELATION empty AS (OF []) RATIONALE "x"\n' + rule('way(_, _)', 'joined', 'one') + rule('not joined', 'empty', 'two')})
run('P23', 'a sentence written in the program is asked as another is', 'load "atlas.haro"\nsMap = atlas\'DEFINE TOWN a AS () RATIONALE "x" DEFINE TOWN b AS () RATIONALE "x" DEFINE ROAD r AS (FROM a, TO b) RATIONALE "x"\'\nprint sMap.Holds("way(a, b)")\n', ['true\n'])
run('P24', 'many sentences, each asked again after the others', 'load "atlas.haro"\nvMaps = []\nfor i = 1 to 12\n\ttOne = \'DEFINE TOWN a\' + String(i) + \' AS () RATIONALE "x" DEFINE TOWN b AS () RATIONALE "x" DEFINE ROAD r AS (FROM a\' + String(i) + \', TO b) RATIONALE "x"\'\n\tvMaps + atlas.Judge(tOne)\nend\n'
    + 'tAll = ""\nfor iTurn = 1 to 2\n\tfor i = 1 to 12\n\t\ttAll = tAll + vMaps[i].Ask("way(A, b)")[1][1]\n\tend\nend\nprint tAll\n', [('a1a2a3a4a5a6a7a8a9a10a11a12' * 2) + '\n'])
run('P25', 'a chain of two hundred towns', 'load "atlas.haro"\ntAll = \'DEFINE TOWN t0 AS () RATIONALE "x"\'\nfor i = 1 to 200\n\ttAll = tAll + Char(10) + \'DEFINE TOWN t\' + String(i) + \' AS () RATIONALE "x" DEFINE ROAD r\' + String(i) + \' AS (FROM t\' + String(i - 1) + \', TO t\' + String(i) + \') RATIONALE "x"\'\nend\n'
    + 'sMap = atlas.Judge(tAll)\nprint Len(sMap.Ask("way(A, B)"))\nprint Len(sMap.Ask("way(t190, B)"))\nprint sMap.Holds("way(t0, t200)")\n', ['20100\n10\ntrue\n'])
run('P26', 'a language whose rules are refused stops the program that loads it, in the words of the refusal', JUDGE, ['NEGATION_CYCLE'], code=1,
    files={'atlas.haro': HEAD + WAY + rule('town(name: A) and not way(A, A)', 'way(A, A)')})
run('P27', 'haro check finds nothing wrong in such a program', JUDGE + 'for vRow in sMap.Ask("way(fes, Where)")\n\tprint vRow[1]\nend\nprint sMap.Why("way(fes, rabat)") else "no"\n', ['0 error'], check=True)
run('P28', 'the sentence stays what it was: its text, and a write into it refused', JUDGE + 'tWas = sMap.Text()\nsMap.Ask("way(A, B)")\nprint sMap.Text() = tWas\nprint String(Len(sMap.Warnings()))\n', ['true\n0\n'])

# ---- added while the code was written
run('P29', 'a proof says what was compared and what did not hold, with the values of this use of the rule', JUDGE + 'print sMap.Why("quiet(zagora)") else "no"\nprint sMap.Why("quiet(fes)") else "no"\n',
    ["quiet(zagora): no road comes near (rule still)\n  town(name: zagora): TOWN zagora, line 4\n  not way(zagora, _): nothing says it holds\n  not way(_, zagora): nothing says it holds\n  zagora != fes\nno\n"],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION quiet AS (OF [town]) RATIONALE "x"\n' + rule('town(name: T) and not way(T, _) and not way(_, T) and T != fes', 'quiet(T)', 'still').replace('RATIONALE "x"', 'RATIONALE "no road comes near"')})
run('P30', 'a fact that two steps of a proof need is proved once', JUDGE + 'print sMap.Why("round(fes)") else "no"\n',
    ['round(fes): x (rule both)\n  way(fes, rabat): a road joins two towns (rule a_road_is_a_way)\n    road(from: fes, to: rabat): ROAD first, line 5\n  pair(fes): x (rule one)\n    way(fes, rabat): shown above\n'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION pair AS (OF [town]) RATIONALE "x"\nDEFINE RELATION round AS (OF [town]) RATIONALE "x"\n' + rule('way(T, rabat)', 'pair(T)', 'one') + rule('way(T, rabat) and pair(T)', 'round(T)', 'both')})
ODD = MAP.replace('CALLED "Rabat"', 'CALLED "a | b, (c) \\ é العربية"')
run('P31', 'a text with every sign that an engine writes for itself comes back as it was written', JUDGE + 'for vRow in sMap.Ask("named(rabat, As)")\n\tprint "<" + vRow[1] + ">"\n\tprint sMap.Holds("named(rabat, \'" + vRow[1] + "\')")\n\tprint sMap.Why("named(rabat, \'" + vRow[1] + "\')") else "no"\nend\n',
    ['<a | b, (c) \\ é العربية>\ntrue\nnamed(rabat, \'a | b, (c) \\ é العربية\'): x (rule so)\n  town(name: rabat, called: \'a | b, (c) \\ é العربية\'): TOWN rabat, line 2\n'],
    files={'morocco.atlas': ODD, 'atlas.haro': HEAD + WAYS + 'DEFINE RELATION named AS (OF [town, as]) RATIONALE "x"\n' + rule('town(name: T, called: C)', 'named(T, C)', 'so')})
run('P32', 'a number too long is found where a rule concludes it, and in a fact of the world', JUDGE + 'print CodeOf(sMap, "ask", "way(A, B)")\n' + CODE, ['NUMBER_TOO_LONG\n'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION size AS (OF [town, n]) RATIONALE "x"\nDEFINE RELATION big AS (OF [town]) RATIONALE "x"\n' + rule('town(name: T)', 'size(T, 1234567890123456)', 'one') + rule('size(T, N) and N > 5', 'big(T)', 'two')})
run('P33', 'in a fact of the world', JUDGE + 'print CodeOf(sMap, "ask", "way(A, B)")\n' + CODE, ['NUMBER_TOO_LONG\n'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION size AS (OF [town, n]) RATIONALE "x"\nDEFINE RELATION big AS (OF [town]) RATIONALE "x"\nDEFINE WORLD atlas AS (FACTS ["size(fes, 1234567890123456)"]) RATIONALE "x"\n' + rule('size(T, N) and N > 5', 'big(T)', 'two')})
run('P34', 'the same answer is given once', JUDGE + 'Rows(sMap.Ask("way(_, To)"))\n' + ROWS, ['- rabat\n- tangier\n'], ['- tangier\n- tangier'])
run('P35', 'any function takes a question, and its answer is an ordinary list', JUDGE + 'func First(psMap, ptText)\n\treturn psMap.Ask(ptText)[1]\nend\nvOne = First(sMap, "town(name: T, people: P, called: C)")\nprint Len(vOne)\nprint vOne[2] - 1\n', ['3\n579999\n'])
run('P36', 'a language whose rule leaves an unknown with no value is refused before anything is asked', JUDGE + 'print sMap.Holds("way(fes, rabat)")\n', ['UNBOUND_NEGATED_VARIABLE'], ['true', 'false', 'ENGINE_REFUSED'], code=1,
    files={'atlas.haro': HEAD + WAY + rule('town(name: A) and not road(from: A, to: C)', 'way(A, A)')})
run('P37', 'a text written over two lines is read by the court as one, and asked about so', JUDGE + 'print Len(sMap.Ask("named(rabat, As)")[1][1])\nprint sMap.Holds("named(rabat, \'" + sMap.Ask("named(rabat, As)")[1][1] + "\')")\nprint sMap.Why("named(rabat, \'two lines\')") else "no"\n', ['9\ntrue\n', 'TOWN rabat, line 2'],
    files={'morocco.atlas': MAP.replace('CALLED "Rabat"', 'CALLED "two\nlines"'), 'atlas.haro': HEAD + WAYS + 'DEFINE RELATION named AS (OF [town, as]) RATIONALE "x"\n' + rule('town(name: T, called: C)', 'named(T, C)', 'so')})
run('P38', 'two answers that read alike when they are put end to end are two', JUDGE + 'print Len(sMap.Ask("pair(A, B)"))\n', ['2\n'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION pair AS (OF [a, b]) RATIONALE "x"\nDEFINE WORLD atlas AS (FACTS ["pair(\'a~b\', c)", "pair(a, \'b~c\')"]) RATIONALE "x"\n'})
run('P39', 'a number keeps every digit; one that a program cannot hold is refused by name, and can still be asked about', JUDGE + 'for tPlace in ["h", "i", "l", "m"]\n\ttry\n\t\tprint sMap.Ask("seen(" + tPlace + ", N)")[1][1]\n\tcatch e\n\t\tprint e.Message()\n\tend\nend\nprint sMap.Ask("seen(W, 9007199254740992)")[1][1]\nprint sMap.Holds("seen(h, 9007199254740992)")\nprint sMap.Holds("seen(l, 99999999999999999999)")\n',
    ['9007199254740993\n9007199254740992\nError (NUMBER_TOO_LONG) : 99999999999999999999 has more digits', 'Error (NUMBER_TOO_LONG) : 0.12345678901234567891 has more digits', '\ni\nfalse\ntrue\n'],
    files={'atlas.haro': HEAD + WAYS + 'DEFINE RELATION seen AS (OF [place, count]) RATIONALE "x"\nDEFINE WORLD atlas AS (FACTS ["seen(h, 9007199254740993)", "seen(i, 9007199254740992)", "seen(l, 99999999999999999999)", "seen(m, 0.12345678901234567891)"]) RATIONALE "x"\n'})

fx = {'version': '0.108', 'what': 'facts and rules declared in a language, and asked of its sentences', 'shared': SHARED, 'cases': cases}
json.dump(fx, open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(len(cases), 'cases')
