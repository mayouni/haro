"""Writes v110/fixtures.json: what a language that leaves something to decide must do, and a program that asks for a solution (HARO-DECISIONS-01, D99).
Written before any code.

  python spike/v110/gen_fixtures.py

A `meta` case is a declaration that the meta-court judges: `ok`, or a code at a line. A `run` case is a program and the files beside it. `free` marks a
case that asks nothing of Softanza's engine. Most sentences have one solution, or none, so that what a solver says first is nowhere what a case asks.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

HEAD = '''DEFINE LANGUAGE school AS (
  VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".school"
) RATIONALE "Lessons, and the hours and the rooms they may have"
DEFINE DECLARATION lesson AS (
  VERB "LESSON", SEATS [teacher: name, pupils: number, before: number?]
) RATIONALE "What a teacher gives to a class"
DEFINE DECLARATION hour AS (
  VERB "HOUR", SEATS [at: number]
) RATIONALE "When a lesson may begin"
DEFINE DECLARATION room AS (
  VERB "ROOM", SEATS [places: number, called: text?]
) RATIONALE "Where a lesson may be given"
'''

TAUGHT = 'DEFINE RELATION taught AS (OF [lesson, hour, room]) RATIONALE "x"\n'

TIMETABLE = '''DEFINE DECISION timetable AS (
  FOR "lesson(name: L)", FROM "hour(at: H) and room(name: R)", THEN "taught(L, H, R)"
) RATIONALE "a lesson is given once, at one hour, in one room"
'''

RULES = '''DEFINE RULE one_room AS (NEVER "taught(A, H, R) and taught(B, H, R) and A != B") RATIONALE "a room holds one lesson at a time"
DEFINE RULE one_teacher AS (
  NEVER "taught(A, H, _) and taught(B, H, _) and lesson(name: A, teacher: T) and lesson(name: B, teacher: T) and A != B"
) RATIONALE "a teacher gives one lesson at a time"
DEFINE RULE room_enough AS (
  NEVER "taught(L, _, R) and lesson(name: L, pupils: P) and room(name: R, places: N) and P > N"
) RATIONALE "a class has a place for every pupil"
DEFINE RULE in_time AS (NEVER "taught(L, H, _) and lesson(name: L, before: B) and H >= B") RATIONALE "a lesson is given before its hour"
'''

SCHOOL = HEAD + TAUGHT + TIMETABLE + RULES


def sentence(lessons, hours, rooms):
    """the text of a school: lessons (name, teacher, pupils, before or None), hours, rooms (name, places)"""
    out = ''
    for n, t, p, b in lessons:
        out += f'DEFINE LESSON {n} AS (TEACHER {t}, PUPILS {p}{"" if b is None else ", BEFORE " + str(b)}) RATIONALE "x"\n'
    for i, h in enumerate(hours):
        out += f'DEFINE HOUR h{i + 1} AS (AT {h}) RATIONALE "x"\n'
    for n, p in rooms:
        out += f'DEFINE ROOM {n} AS (PLACES {p}) RATIONALE "x"\n'
    return out


# Maths before nine is at eight. Physics has the same teacher, and history needs the same room: both are at nine, and physics has the room that is left
MONDAY = sentence([('maths', 'amina', 30, 9), ('physics', 'amina', 12, None), ('history', 'brahim', 30, None)], [8, 9], [('hall', 40), ('small', 15)])
OPEN = MONDAY.replace(', BEFORE 9', '')                      # two solutions: the two hours change places
TOO_MANY = MONDAY.replace('DEFINE HOUR h2 AS (AT 9) RATIONALE "x"\n', '')
ANSWER = 'taught(maths, 8, hall)\ntaught(physics, 9, small)\ntaught(history, 9, hall)\n'

JUDGE = 'load "school.haro"\nsSchool = school.Judge(Read("monday.school"))\n'
SOLVE = JUDGE + 'oPlan = sSchool.Solve() else Raise("no solution")\n'
ROWS = ('func Rows(pvRows)\n\tfor vRow in pvRows\n\t\ttLine = ""\n\t\tfor i = 1 to Len(vRow)\n\t\t\tif i > 1 tLine = tLine + "|" end\n'
        '\t\t\ttLine = tLine + String(vRow[i])\n\t\tend\n\t\tprint "- " + tLine\n\tend\nend\n')
CODE = ('func CodeOf(poOf, ptHow, ptText)\n\ttry\n\t\tif ptHow = "ask" poOf.Ask(ptText) end\n\t\tif ptHow = "holds" poOf.Holds(ptText) end\n'
        '\t\tif ptHow = "why"\n\t\t\txText = poOf.Why(ptText) else ""\n\t\tend\n\t\tif ptHow = "solve" poOf.Solutions(2) end\n'
        '\t\treturn "no refusal"\n\tcatch e\n\t\treturn e.Code()\n\tend\nend\n')

cases = []


def meta(i, what, text, code=None, wrong=None, has=(), every=False, lacks=()):
    """wrong: the declaration at whose line the refusal stands"""
    c = {'id': i, 'what': what, 'kind': 'meta', 'text': text}
    if code:
        c['code'] = code
    if wrong:
        c['line'] = text[:text.rindex(wrong)].count('\n') + 1
    if has:
        c['has'] = list(has)
    if every:
        c['every'] = True
    if lacks:
        c['lacks'] = list(lacks)
    cases.append(c)


def run(i, what, main, has=(), lacks=(), code=0, language=SCHOOL, text=MONDAY, files=None, **more):
    f = {'school.haro': language, 'cases.txt': 'x\n', 'monday.school': text, 'main.haro': main}
    f.update(files or {})
    cases.append({'id': i, 'what': what, 'kind': 'run', 'files': f, 'has': list(has), 'lacks': list(lacks), 'exit': code, **more})


def relation(name, seats):
    return f'DEFINE RELATION {name} AS (OF [{seats}]) RATIONALE "x"\n'


def rule(name, when, then):
    return f'DEFINE RULE {name} AS (WHEN "{when}", THEN "{then}") RATIONALE "x"\n'


def never(name, what):
    return f'DEFINE RULE {name} AS (NEVER "{what}") RATIONALE "x"\n'


def decision(name, then, source, each='', take=''):
    each = f'FOR "{each}", ' if each else ''
    take = f'TAKE {take}, ' if take else ''
    return f'DEFINE DECISION {name} AS ({each}{take}FROM "{source}", THEN "{then}") RATIONALE "x"\n'


ALL = decision('d', 'taught(L, H, R)', 'hour(at: H) and room(name: R)', 'lesson(name: L)')
BASE = HEAD + TAUGHT

# ---- what the meta-court admits
meta('M01', 'a decision and four rules of what never holds, and the meta-court says how many it read', SCHOOL, has=['ok', 'decisions 1', 'rules 4'])
meta('M02', 'a decision that is made once, of two things, and the seconds that a search may take',
     HEAD + relation('chosen', 'room') + decision('d', 'chosen(R)', 'room(name: R)', take='2') + 'DEFINE WORLD school AS (SECONDS 5) RATIONALE "x"\n', has=['ok', 'decisions 1'])
meta('M03', 'what FOR gives is compared in FROM', BASE + relation('fits', 'lesson, room') + decision('d', 'fits(L, R)', 'room(name: R, places: N) and N >= P', 'lesson(name: L, pupils: P)'), has=['ok'])
meta('M04', 'a decision may rest on another', HEAD + relation('at', 'lesson, hour') + relation('in_room', 'lesson, room') + decision('one', 'at(L, H)', 'hour(at: H)', 'lesson(name: L)')
     + decision('two', 'in_room(L, R)', 'room(name: R)', 'at(L, _)'), has=['ok', 'decisions 2'])

# ---- what it refuses
meta('M10', 'a decision says what it decides from', BASE + 'DEFINE DECISION d AS (THEN "taught(maths, 8, hall)") RATIONALE "x"\n', wrong='DEFINE DECISION', has=['DECISION requires the FROM clause'])
meta('M11', 'and what holds then', BASE + 'DEFINE DECISION d AS (FROM "room(name: R)") RATIONALE "x"\n', wrong='DEFINE DECISION', has=['DECISION requires the THEN clause'])
for n, more in enumerate([', WHEN "hour(at: H)"', ', THEN "taught(maths, 8, hall)"', ', WHEN "hour(at: H)", THEN "taught(maths, H, hall)"']):
    meta(f'M12{"abc"[n]}', 'a rule says NEVER, or WHEN and THEN', BASE + ALL + f'DEFINE RULE r AS (NEVER "taught(maths, 8, _)"{more}) RATIONALE "x"\n', 'RULE_FORM', 'DEFINE RULE', ['RULE r', 'NEVER'])
for n, t in enumerate(['0', '1001', 'many']):
    meta(f'M13{"abc"[n]}', 'how many a decision takes is a whole number from 1 to 1000', BASE + decision('d', 'taught(L, H, R)', 'hour(at: H) and room(name: R)', 'lesson(name: L)', t),
         'TAKE_UNREADABLE', 'DEFINE DECISION', ['DECISION d', f'`{t}`'])
for n, t in enumerate(['0', '3601', 'long']):
    meta(f'M14{"abc"[n]}', 'the seconds of a search are a whole number from 1 to 3600', BASE + ALL + f'DEFINE WORLD school AS (SECONDS {t}) RATIONALE "x"\n', 'SECONDS_UNREADABLE', 'DEFINE WORLD', [f'`{t}`'])
meta('M15', 'what a decision gives, no rule concludes', BASE + ALL + rule('r', 'lesson(name: L) and hour(at: H)', 'taught(L, H, hall)'), 'DECIDED_TWICE', 'DEFINE RULE', ['RULE r', '`taught`', 'DECISION d'])
meta('M16', 'and no fact of the world states', BASE + ALL + 'DEFINE WORLD school AS (FACTS ["taught(maths, 8, hall)"]) RATIONALE "x"\n', 'DECIDED_TWICE', 'DEFINE WORLD', ['`taught`', 'DECISION d'])
meta('M17', 'and no other decision gives', BASE + ALL + ALL.replace('DECISION d', 'DECISION e'), 'DECIDED_TWICE', 'DEFINE DECISION e', ['DECISION e', 'DECISION d'])
meta('M18', 'what holds then is given its values by FOR and FROM', BASE + decision('d', 'taught(L, H, R)', 'hour(at: H)', 'lesson(name: L)'), 'UNBOUND_HEAD_VARIABLE', 'DEFINE DECISION', ['DECISION d', '`R`'])
meta('M19', 'and never by any value', BASE + decision('d', 'taught(L, H, _)', 'hour(at: H)', 'lesson(name: L)'), 'UNBOUND_HEAD_VARIABLE', 'DEFINE DECISION')
meta('M20', 'a decision decides something that FROM gives', BASE + decision('d', 'taught(L, 8, hall)', 'room(name: R)', 'lesson(name: L)'), 'NOTHING_DECIDED', 'DEFINE DECISION', ['DECISION d'])
meta('M21', 'what FOR gives already is not decided', BASE + decision('d', 'taught(L, H, hall)', 'hour(at: H)', 'lesson(name: L) and hour(at: H)'), 'NOTHING_DECIDED', 'DEFINE DECISION')
meta('M22', 'what never holds rests on a decision', BASE + ALL + never('r', 'lesson(name: L, pupils: P) and P > 100'), 'NOTHING_DECIDED', 'DEFINE RULE', ['RULE r'])
meta('M23', 'and in a language that leaves nothing to decide, nothing is forbidden so', BASE + never('r', 'taught(maths, 8, _)'), 'NOTHING_DECIDED', 'DEFINE RULE')
meta('M24', 'a decision does not rest on what it gives', BASE + decision('d', 'taught(L, H, R)', 'hour(at: H) and room(name: R) and not taught(_, H, R)', 'lesson(name: L)'), 'DECISION_CYCLE', 'DEFINE DECISION', ['`taught`'])
meta('M25', 'nor through a rule, and the way back is named', BASE + relation('free', 'room') + rule('r', 'room(name: R) and not taught(_, _, R)', 'free(R)')
     + decision('d', 'taught(L, H, R)', 'hour(at: H) and free(R)', 'lesson(name: L)'), 'DECISION_CYCLE', 'DEFINE DECISION', ['free, which needs taught'])
meta('M26', 'nor through another decision', HEAD + relation('at', 'lesson, hour') + relation('in_room', 'lesson, room') + decision('one', 'at(L, H)', 'hour(at: H)', 'in_room(L, _)')
     + decision('two', 'in_room(L, R)', 'room(name: R)', 'at(L, _)'), 'DECISION_CYCLE', 'DEFINE DECISION one', ['DECISION one'])
meta('M27', 'what FOR compares, FOR gives a value', BASE + decision('d', 'taught(L, H, R)', 'hour(at: H) and room(name: R, places: N)', 'lesson(name: L) and N > 3'), 'UNBOUND_COMPARED_VARIABLE', 'DEFINE DECISION')
meta('M28', 'what FROM compares has a value', BASE + decision('d', 'taught(L, H, R)', 'hour(at: H) and room(name: R) and N > 3', 'lesson(name: L)'), 'UNBOUND_COMPARED_VARIABLE', 'DEFINE DECISION')
meta('M29', 'what never holds is judged as the WHEN of a rule is', BASE + ALL + never('r', 'taught(maths, H, _) and H > P'), 'UNBOUND_COMPARED_VARIABLE', 'DEFINE RULE', ['RULE r'])
for n, (e, s, t) in enumerate([('lessons(name: L)', 'hour(at: H) and room(name: R)', 'taught(L, H, R)'), ('lesson(name: L)', 'hours(at: H) and room(name: R)', 'taught(L, H, R)'),
                               ('lesson(name: L)', 'hour(at: H) and room(name: R)', 'teaches(L, H, R)')]):
    meta(f'M30{"abc"[n]}', 'a name that nothing declares, in FOR, FROM and THEN', BASE + decision('d', t, s, e), 'RELATION_UNDECLARED', 'DEFINE DECISION')
meta('M30d', 'and in NEVER', BASE + ALL + never('r', 'taught(maths, _, _) and holiday(8)'), 'RELATION_UNDECLARED', 'DEFINE RULE')
meta('M31', 'a declaration is what a sentence said, and no decision makes one', BASE + decision('d', 'room(name: R)', 'hour(at: H) and room(name: R)', 'lesson(name: L)'), 'DECLARATION_CONCLUDED', 'DEFINE DECISION')
meta('M32', 'a relation takes as many values as it was declared with', BASE + decision('d', 'taught(L, H)', 'hour(at: H)', 'lesson(name: L)'), 'ARITY_TWICE', 'DEFINE DECISION')
meta('M33', 'everything that is wrong is named in one reading', BASE + ALL + decision('e', 'taught(L, H)', 'hour(at: H)', 'lesson(name: L)') + never('r', 'holiday(8)'), every=True,
     has=['ARITY_TWICE: DECISION e', 'RELATION_UNDECLARED: RULE r'])
meta('M34', 'a number of more than fifteen digits is put in order by nothing', BASE + ALL + never('r', 'taught(_, H, _) and H < 1234567890123456'), 'NUMBER_TOO_LONG', 'DEFINE RULE')
meta('M35', 'what never holds is not said to rest on nothing when the decision it rests on could not be read', BASE + decision('e', 'taught(L, H)', 'hour(at: H)', 'lesson(name: L)') + never('r', 'taught(maths, 8, _)'),
     every=True, has=['ARITY_TWICE: DECISION e'], lacks=['NOTHING_DECIDED'])
meta('M36', 'a FOR that says nothing is no FOR left out', BASE + 'DEFINE DECISION d AS (FOR "", FROM "lesson(name: L) and hour(at: H) and room(name: R)", THEN "taught(L, H, R)") RATIONALE "x"\n', 'RULE_FORM', 'DEFINE DECISION')
wide = lambda count: ' and '.join(f'hour(name: N{i})' for i in range(count))
meta('M37', 'FOR and THEN name 32 unknowns at most, as a relation takes 32 values', BASE + decision('d', 'taught(maths, N1, R)', 'room(name: R)', wide(32)), 'ARITY_OVER_LIMIT', 'DEFINE DECISION')
meta('M38', 'and 32 are read', BASE + decision('d', 'taught(maths, N1, R)', 'room(name: R)', wide(31)), has=['decisions 1'])

# ---- a solution
run('S01', 'the one timetable there is', SOLVE + 'print oPlan.Text()\n', [ANSWER])
run('S02', 'how many there are: one, and two when maths may be at nine', JUDGE + 'print "one " + String(Len(sSchool.Solutions(10)))\nsOpen = school.Judge(Read("open.school"))\nprint "two " + String(Len(sOpen.Solutions(10)))\nprint "most " + String(Len(sOpen.Solutions(1)))\n',
    ['one 1\n', 'two 2\n', 'most 1\n'], files={'open.school': OPEN})
run('S03', 'there is none when one hour is left, and Solve answers none', JUDGE + 'xPlan = sSchool.Solve() else "none at all"\nprint xPlan\nprint Len(sSchool.Solutions(10))\n', ['none at all\n0\n'], text=TOO_MANY)
run('S04', 'a solution is asked as a sentence is, what was decided and what was declared together', SOLVE + 'Rows(oPlan.Ask("taught(L, H, R) and room(name: R, places: N) and N > 20"))\n' + ROWS,
    ['- maths|8|hall|40\n', '- history|9|hall|40\n'], ['physics'])
run('S05', 'whether something holds in it', SOLVE + 'print oPlan.Holds("taught(maths, 8, _)")\nprint oPlan.Holds("taught(maths, 9, _)")\nprint oPlan.Holds("taught(maths, 8, hall)")\nprint oPlan.Holds("taught(A, H, R) and taught(B, H, R) and A != B")\nprint oPlan.Holds("lesson(name: maths)")\n',
    ['true\nfalse\ntrue\nfalse\ntrue\n'])
run('S06', 'why it holds: what was decided is said so, in the words of the decision', SOLVE + 'print oPlan.Why("taught(physics, 9, _)") else "none"\nprint oPlan.Why("taught(_, 8, R) and room(name: R, places: N) and N > 20") else "none"\nprint oPlan.Why("taught(maths, 9, _)") else "none"\n',
    ['taught(physics, 9, small): a lesson is given once, at one hour, in one room (decision timetable)\n',
     'taught(maths, 8, hall): a lesson is given once, at one hour, in one room (decision timetable)\nroom(name: hall, places: 40): ROOM hall, line 6\n40 > 20\nnone\n'])
BUSY = relation('busy', 'teacher, hour') + rule('works', 'taught(L, H, _) and lesson(name: L, teacher: T)', 'busy(T, H)')
run('S07', 'what rules conclude from what was decided', SOLVE + 'Rows(oPlan.Ask("busy(T, H)"))\nprint oPlan.Why("busy(brahim, 9)") else "none"\n' + ROWS,
    ['- amina|8\n', '- amina|9\n', '- brahim|9\n', 'busy(brahim, 9): x (rule works)\n  taught(history, 9, hall): a lesson is given once', '\n  lesson(name: history, teacher: brahim): LESSON history, line 3\n'], language=SCHOOL + BUSY)
run('S08', 'a rule forbids through what other rules conclude: brahim does not work at nine', JUDGE + 'xPlan = sSchool.Solve() else "none at all"\nprint xPlan\n', ['none at all\n'],
    language=SCHOOL + BUSY + never('free_at_nine', 'busy(brahim, 9)'))
USED = relation('used', 'hour') + rule('uses', 'taught(_, H, _)', 'used(H)') + never('no_gap', 'hour(at: H) and not used(H)')
run('S09', 'and what must be, by what never lacks: every hour is used', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tRows(oPlan.Ask("taught(L, H, _)"))\n\tprint "."\nend\n' + ROWS,
    ['- one|8\n- two|9\n.\n', '- one|9\n- two|8\n.\n'], language=HEAD + TAUGHT + TIMETABLE + USED, text=sentence([('one', 'a', 1, None), ('two', 'a', 1, None)], [8, 9], [('hall', 40)]), count={'.\n': 2})

TOUR = '''DEFINE LANGUAGE school AS (
  VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".school"
) RATIONALE "Towns, roads, and a way round them"
DEFINE DECLARATION town AS (VERB "TOWN", SEATS [first: name?]) RATIONALE "x"
DEFINE DECLARATION road AS (VERB "ROAD", SEATS [from: town, to: town]) RATIONALE "x"
''' + relation('goes', 'from, to') + relation('reached', 'town') + decision('tour', 'goes(A, B)', 'road(from: A, to: B)', 'town(name: A)') \
    + rule('begins', 'town(name: A, first: yes) and goes(A, B)', 'reached(B)') + rule('goes_on', 'reached(A) and goes(A, B)', 'reached(B)') + never('all', 'town(name: T) and not reached(T)')
ROADS = ''.join(f'DEFINE TOWN {t} AS ({"FIRST yes" if t == "fes" else ""}) RATIONALE "x"\n' for t in ('fes', 'rabat', 'tetouan', 'tangier')) \
    + ''.join(f'DEFINE ROAD r{i} AS (FROM {a}, TO {b}) RATIONALE "x"\n' for i, (a, b) in enumerate([('fes', 'rabat'), ('rabat', 'fes'), ('rabat', 'tangier'), ('tangier', 'tetouan'), ('tetouan', 'tangier'), ('tetouan', 'fes')]))
run('S10', 'a rule that goes on from itself: the tour that leads to every town, and not two that lead nowhere', JUDGE + 'for oTour in sSchool.Solutions(50)\n\tprint oTour.Text()\nend\n',
    ['goes(fes, rabat)\ngoes(rabat, tangier)\ngoes(tetouan, fes)\ngoes(tangier, tetouan)\n'], ['goes(rabat, fes)'], language=TOUR, text=ROADS, count={'goes(': 4})

CREW = HEAD.replace('teacher: name, pupils: number, before: number?', 'teacher: name') + relation('helps', 'lesson, room') + never('not_the_hall', 'helps(maths, hall)')
THREE = 'DEFINE LESSON maths AS (TEACHER a) RATIONALE "x"\nDEFINE LESSON art AS (TEACHER a) RATIONALE "x"\n' + sentence([], [], [('hall', 1), ('small', 1), ('attic', 1)])
run('S11', 'a decision that takes two: every pair of them', JUDGE + 'print "pairs " + String(Len(sSchool.Solutions(50)))\noPlan = sSchool.Solve() else Raise("no solution")\nRows(oPlan.Ask("helps(maths, R)"))\nprint Len(oPlan.Ask("helps(art, R)"))\n' + ROWS,
    ['pairs 3\n- small\n- attic\n2\n'], language=CREW + decision('d', 'helps(L, R)', 'room(name: R)', 'lesson(name: L)', '2'), text=THREE)
run('S12', 'there is no solution where a decision finds fewer than it takes', JUDGE + 'print Len(sSchool.Solutions(50))\n', ['0\n'],
    language=CREW + decision('d', 'helps(L, R)', 'room(name: R)', 'lesson(name: L)', '4'), text=THREE)
CHOSEN = HEAD + relation('chosen', 'room') + relation('near', 'room, other') + relation('served', 'room')
run('S13', 'a decision that is made once for the whole sentence, over what the world knows', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Text()\nend\n', ['chosen(small)\n'], ['hall', 'attic'],
    language=CHOSEN + decision('d', 'chosen(R)', 'room(name: R)') + rule('itself', 'chosen(R)', 'served(R)') + rule('nearby', 'chosen(R) and near(R, S)', 'served(S)') + never('all', 'room(name: R) and not served(R)')
    + 'DEFINE WORLD school AS (FACTS ["near(small, hall)", "near(small, attic)", "near(hall, small)"]) RATIONALE "x"\n', text=THREE.replace('AS (TEACHER a)', 'AS (TEACHER a, PUPILS 1)'))
TWO = HEAD + relation('at', 'lesson, hour') + relation('in_room', 'lesson, room') + decision('when', 'at(L, H)', 'hour(at: H)', 'lesson(name: L)') \
    + decision('where', 'in_room(L, R)', 'room(name: R, places: N) and N >= P', 'at(L, _) and lesson(name: L, pupils: P)') \
    + never('apart', 'at(A, H) and at(B, H) and in_room(A, R) and in_room(B, R) and A != B') + never('first', 'at(maths, H) and H > 8') + never('then', 'at(physics, H) and H < 9') + never('last', 'at(history, H) and H < 9')
run('S14', 'two decisions, the second over what the first decided', SOLVE + 'print oPlan.Text()\n',
    ['at(maths, 8)\nat(physics, 9)\nat(history, 9)\nin_room(maths, hall)\nin_room(physics, small)\nin_room(history, hall)\n'], language=TWO)
GRID = '''DEFINE LANGUAGE school AS (
  VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".school"
) RATIONALE "A square of sixteen cells, each row, column and quarter of it holding 1 to 4"
DEFINE DECLARATION cell AS (VERB "CELL", SEATS [row: number, column: number, quarter: number, given: number?]) RATIONALE "x"
DEFINE DECLARATION digit AS (VERB "DIGIT", SEATS [is: number]) RATIONALE "x"
''' + relation('holds', 'cell, digit') + decision('fill', 'holds(C, D)', 'digit(is: D)', 'cell(name: C)') + never('given', 'cell(name: C, given: G) and not holds(C, G)') \
    + ''.join(never('one_' + s, f'holds(A, D) and holds(B, D) and cell(name: A, {s}: S) and cell(name: B, {s}: S) and A != B') for s in ('row', 'column', 'quarter'))
WHOLE = ['1234', '3412', '2143', '4321']
SHOWN = ['1...', '..1.', '..4.', '.3..']
CELLS = ''.join(f'DEFINE CELL c{r + 1}{c + 1} AS (ROW {r + 1}, COLUMN {c + 1}, QUARTER {r // 2 * 2 + c // 2 + 1}{"" if SHOWN[r][c] == "." else ", GIVEN " + SHOWN[r][c]}) RATIONALE "x"\n'
                for r in range(4) for c in range(4)) + ''.join(f'DEFINE DIGIT d{d} AS (IS {d}) RATIONALE "x"\n' for d in range(1, 5))
run('S15', 'a small Sudoku', JUDGE + 'for oGrid in sSchool.Solutions(50)\n\tfor i = 1 to 4\n\t\ttLine = ""\n\t\tfor vCell in oGrid.Ask("cell(name: C, row: " + String(i) + ", column: N) and holds(C, D)")\n\t\t\ttLine = tLine + String(vCell[3])\n\t\tend\n\t\tprint tLine\n\tend\nend\n',
    ['\n'.join(WHOLE) + '\n'], language=GRID, text=CELLS)

# ---- values
LATE = HEAD + TAUGHT + ALL + never('r', 'taught(_, H, _) and H < 9.5')
run('S20', 'numbers are put in order by what they are worth, and come back as they are', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tRows(oPlan.Ask("taught(_, H, _)"))\nend\nprint IsNumber(sSchool.Solutions(1)[1].Ask("taught(_, H, _)")[1][1])\n' + ROWS,
    ['- 10\n', '- 9.5\n', '- 11.25\n', 'true\n'], ['- 9\n', '- 8.5\n', '- -3\n'], language=LATE, text=sentence([('maths', 'a', 1, None)], ['10', '9', '8.5', '9.50', '11.25', '-3'], [('hall', 1)]), count={'- ': 3})
TAGS = HEAD.replace('called: text?', 'called: text, code: number?') + relation('tag', 'lesson, text') + decision('d', 'tag(L, T)', 'room(called: T)', 'lesson(name: L)')
NAMED = 'DEFINE LESSON maths AS (TEACHER a, PUPILS 1) RATIONALE "x"\n' + ''.join(f'DEFINE ROOM r{i} AS (PLACES {p}, CALLED "{t}") RATIONALE "x"\n' for i, (p, t) in enumerate([(12, '12'), (7, "Tanger l'ancienne, (1)"), (8, 'Fès'), (9, '~')]))
run('S21', 'a text is itself, whatever it holds, and is not the number it looks like', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint "<" + oPlan.Ask("tag(maths, T)")[1][1] + ">"\n\tprint oPlan.Text()\nend\nprint Len(sSchool.Solutions(50))\n',
    ["<12>\ntag(maths, '12')\n", "<Tanger l'ancienne, (1)>\n", '<Fès>\n', '<~>\n', '4\n'], language=TAGS, text=NAMED)
run('S22', 'a text and a number that look the same are two', JUDGE + 'print Len(sSchool.Solutions(50))\n', ['4\n'], language=TAGS + never('r', 'tag(_, T) and room(places: T)'), text=NAMED)
run('S23', 'texts are put in order as the rules put them', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Ask("tag(maths, T)")[1][1]\nend\n', ['Fès\n', '~\n'], ['Tanger', '12'],
    language=TAGS + never('r', "tag(_, T) and T > 'G' and T < 'a'") + never('s', "tag(_, T) and T < 'F'"), text=NAMED)
LONG = NAMED.replace('CALLED "12"', 'CALLED "12", CODE 12345678901234567890')
run('S24', 'a long number that nothing puts in order is the number it is', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Ask("tag(maths, T)")[1][1]\nend\n', ['12\n'], ['Tanger', 'Fès'],
    language=TAGS + never('r', 'tag(_, T) and not coded(T)') + relation('coded', 'text') + rule('c', 'room(called: T, code: 12345678901234567890)', 'coded(T)'), text=LONG)
run('S25', 'and one that is put in order is refused', JUDGE + 'print CodeOf(sSchool, "solve", "")\n' + CODE, ['NUMBER_TOO_LONG\n'],
    language=TAGS + never('r', 'tag(_, T) and room(called: T, code: C) and C > 5'), text=LONG)
run('S34', 'a long number stands beside numbers that are put in order', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Ask("tag(maths, T)")[1][1]\nend\n', ['12\n'], ['Tanger', 'Fès'],
    language=TAGS + never('r', 'tag(_, T) and not coded(T)') + relation('coded', 'text') + rule('c', 'room(called: T, code: ' + '1234567890' * 6 + ')', 'coded(T)') + never('s', 'tag(_, T) and room(called: T, places: P, code: C) and C != 5 and P > 12'), text=NAMED.replace('CALLED "12"', 'CALLED "12", CODE ' + '1234567890' * 6))
run('S26', 'a value that nothing in the sentence holds', JUDGE + 'print Len(sSchool.Solutions(50))\n', ['1\n'], language=SCHOOL + never('r', 'taught(maths, 17, _)') + never('s', 'taught(L, _, _) and not taught(L, _, _)'))

LEFT = HEAD + relation('first', 'lesson, room') + relation('second', 'lesson, room') + decision('one', 'first(L, R)', 'room(name: R)', 'lesson(name: L)') \
    + decision('two', 'second(L, R)', 'room(name: R) and not first(_, R)', 'lesson(name: L)')
run('S27', 'a decision over what another left: each pair of two rooms', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Text()\nend\n', ['first(maths, hall)\nsecond(maths, small)\n', 'first(maths, small)\nsecond(maths, hall)\n'],
    language=LEFT, text=sentence([('maths', 'a', 1, None)], [], [('hall', 1), ('small', 1)]), count={'first(': 2})
ONE = sentence([('maths', 'a', 1, None)], [8, 9], [('hall', 1)])
QUIET = relation('quiet', 'hour').replace('OF [hour]', 'OF []')
run('S28', 'a rule that says only what does not hold', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Text()\nend\n', ['taught(maths, 9, hall)\n'], ['8'],
    language=BASE + ALL + QUIET + rule('q', 'not taught(_, 9, _)', 'quiet') + never('n', 'quiet'), text=ONE)
run('S28b', 'and one that says it beside what is settled', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Text()\nend\n', ['taught(maths, 9, hall)\n'], ['8'],
    language=BASE + ALL + QUIET + relation('shut', 'room') + rule('s', 'room(name: R) and R = nowhere', 'shut(R)') + rule('q', 'not shut(hall) and 2 > 1 and not taught(_, 9, _)', 'quiet') + never('n', 'quiet and not shut(_)'), text=ONE)
run('S60', 'a decision made over as many unknowns as there may be', JUDGE + 'print Len(sSchool.Solutions(50))\n', ['1\n'],
    language=BASE + decision('d', 'taught(maths, N1, R)', 'room(name: R)', wide(31)), text=sentence([('maths', 'a', 1, None)], [8], [('hall', 1)]))
run('S29', 'what never holds may be that something does not', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Text()\nend\n', ['taught(maths, 9, hall)\n'], ['8'],
    language=BASE + ALL + never('n', 'not taught(maths, 9, _)'), text=ONE)

# ---- what is worked out before
FREE = HEAD + TAUGHT + relation('shut', 'room') + relation('free', 'room') + relation('next_to', 'room, other') + relation('joined', 'room, other') + rule('f', 'room(name: R) and not shut(R)', 'free(R)') \
    + rule('j', 'next_to(A, B)', 'joined(A, B)') + rule('k', 'joined(A, B) and next_to(B, C)', 'joined(A, C)') + decision('d', 'taught(L, H, R)', 'hour(at: H) and free(R) and joined(hall, R)', 'lesson(name: L)') \
    + 'DEFINE WORLD school AS (FACTS ["shut(small)", "next_to(hall, small)", "next_to(small, attic)"]) RATIONALE "x"\n'
run('S30', 'what the rules settle before anything is decided: a room that is not shut, and that one can walk to', JUDGE + 'for oPlan in sSchool.Solutions(50)\n\tprint oPlan.Text()\nend\n', ['taught(maths, 8, attic)\n'], ['small', 'hall'],
    language=FREE, text=sentence([('maths', 'a', 1, None)], [8], [('hall', 1), ('small', 1), ('attic', 1)]))
run('S31', 'a school without a lesson has one solution, which decides nothing', JUDGE + 'print Len(sSchool.Solutions(50))\noPlan = sSchool.Solve() else Raise("no solution")\nprint "<" + oPlan.Text() + ">"\nprint Len(oPlan.Ask("taught(L, H, R)"))\nprint oPlan.Holds("taught(_, _, _)")\n', ['1\n<>\n0\nfalse\n'],
    text=sentence([], [8], [('hall', 1)]))
run('S32', 'a lesson that finds no hour has none', JUDGE + 'print Len(sSchool.Solutions(50))\n', ['0\n'], text=sentence([('maths', 'a', 1, None)], [], [('hall', 1)]))
CROWD = relation('crowded', 'hour') .replace('crowded AS (OF [hour])', 'crowded AS (OF [])')
run('S33', 'a relation that takes nothing', JUDGE + 'print Len(sSchool.Solutions(50))\n', ['1\n'], language=SCHOOL + CROWD + rule('c', 'taught(maths, 9, _)', 'crowded') + never('n', 'crowded'), text=OPEN)

# ---- what a sentence says, and what it leaves to decide
run('S40', 'a sentence is not asked what it leaves to decide', JUDGE + 'print CodeOf(sSchool, "ask", "taught(L, H, R)")\nprint CodeOf(sSchool, "holds", "taught(maths, 8, _)")\nprint CodeOf(sSchool, "why", "taught(maths, 8, _)")\nprint CodeOf(sSchool, "ask", "lesson(name: L) and not taught(L, _, _)")\nprint CodeOf(sSchool, "holds", "busy(amina, 8)")\nprint CodeOf(sSchool, "holds", "busy(amina, 8) and hour(at: 8)")\n' + CODE,
    ['UNDECIDED\n'], ['no refusal'], language=SCHOOL + BUSY, count={'UNDECIDED\n': 6}, free=True)
run('S41', 'the refusal says what decides it, and where to ask', JUDGE + 'sSchool.Holds("busy(amina, 8)")\n', ['Error (UNDECIDED)', '`taught`', 'DECISION timetable', 'Solve()'], code=1, language=SCHOOL + BUSY, free=True)
run('S42', 'what it does not leave to decide is answered as before', JUDGE + 'Rows(sSchool.Ask("lesson(name: L, pupils: P) and P > 20"))\nprint sSchool.Holds("big(maths)")\nprint sSchool.Why("big(maths)") else "none"\n' + ROWS, ['- maths|30\n- history|30\n', 'true\nbig(maths): x (rule b)\n'],
    language=SCHOOL + relation('big', 'lesson') + rule('b', 'lesson(name: L, pupils: P) and P > 20', 'big(L)'))
run('S43', 'a language that leaves nothing to decide has nothing to solve', JUDGE + 'print CodeOf(sSchool, "solve", "")\n' + CODE, ['NO_DECISION\n'], language=HEAD, free=True)
run('S44', 'nor has one with rules alone', JUDGE + 'sSchool.Solutions(3)\n', ['Error (NO_DECISION)', '`school`'], code=1, language=HEAD + relation('big', 'lesson') + rule('b', 'lesson(name: L, pupils: P) and P > 20', 'big(L)'), free=True)
run('S45', 'two solutions of one sentence are two', JUDGE + 'voAll = sSchool.Solutions(2)\nRows(voAll[1].Ask("taught(maths, H, _)"))\nRows(voAll[2].Ask("taught(maths, H, _)"))\nprint voAll[1].Text() = voAll[2].Text()\nRows(voAll[1].Ask("taught(physics, H, _) and hour(at: H)"))\nRows(voAll[2].Ask("taught(physics, H, _) and hour(at: H)"))\n' + ROWS,
    ['false\n'], text=OPEN, count={'- 8\n': 2, '- 9\n': 2})
run('S46', 'the same sentence has the same solution, asked again', JUDGE + 'oOne = sSchool.Solve() else Raise("no solution")\noTwo = sSchool.Solve() else Raise("no solution")\nprint oOne.Text() = oTwo.Text()\n', ['true\n'], text=OPEN)
run('S47', 'a solution answers after nine sentences more were worked out', SOLVE + 'for i = 1 to 9\n\tsOther = school.Judge(Read("monday.school") + Copy(Char(10), i))\n\toOther = sOther.Solve() else Raise("no solution")\n\tprint Len(oOther.Ask("taught(L, H, R)"))\nend\nprint oPlan.Holds("taught(physics, 9, small)")\nRows(oPlan.Ask("taught(physics, H, _) and hour(at: H)"))\n' + ROWS,
    ['true\n- 9\n'], count={'3\n': 9})
run('S48', 'what a solution is asked is refused as it is for a sentence', SOLVE + 'print CodeOf(oPlan, "ask", "taught(L, H)")\nprint CodeOf(oPlan, "ask", "taught(maths, 8, hall)")\nprint CodeOf(oPlan, "holds", "taught(L, 8, hall)")\nprint CodeOf(oPlan, "why", "holiday(8)")\n' + CODE,
    ['ARITY_TWICE\nNO_UNKNOWN\nUNKNOWN_GIVEN\nRELATION_UNDECLARED\n'])

# ---- bounds
run('S50', 'every choice the search may make counts in the BUDGET, and it is not begun past it', JUDGE + 'sSchool.Solve() else ""\n', ['Error (BUDGET_EXCEEDED)', 'BUDGET of 20'], code=1, language=SCHOOL + 'DEFINE WORLD school AS (BUDGET 20) RATIONALE "x"\n')
SIX = sentence([(f'l{i}', 'a', 1, None) for i in range(1, 7)], range(1, 7), [('hall', 40)])
ONE_ROOM = BASE + ALL + never('r', 'taught(A, H, R) and taught(B, H, R) and A != B')
run('S57', 'what counts is each way that a rule may hold, and not the choices alone: 36 choices here, and 180 pairs of them', JUDGE + 'print CodeOf(sSchool, "solve", "")\n' + CODE, ['BUDGET_EXCEEDED\n'],
    language=ONE_ROOM + 'DEFINE WORLD school AS (BUDGET 200) RATIONALE "x"\n', text=SIX)
run('S58', 'and it is enough when the BUDGET holds them', JUDGE + 'print CodeOf(sSchool, "solve", "")\n' + CODE, ['no refusal\n'], language=ONE_ROOM + 'DEFINE WORLD school AS (BUDGET 300) RATIONALE "x"\n', text=SIX)
run('S59', 'a rule that no decision rests on, and nothing forbidden, counts for nothing', JUDGE + 'print CodeOf(sSchool, "solve", "")\n' + CODE, ['no refusal\n'],
    language=ONE_ROOM + relation('triple', 'one, two, three') + rule('t', 'hour(at: A) and hour(at: B) and hour(at: C)', 'triple(A, B, C)') + 'DEFINE WORLD school AS (BUDGET 300) RATIONALE "x"\n', text=SIX)
HOLES = sentence([(f'l{i}', 'a', 1, None) for i in range(1, 15)], range(1, 14), [('hall', 40)])
run('S51', 'a search that takes longer than its SECONDS is stopped and said so', JUDGE + 'sSchool.Solve() else ""\n', ['Error (SEARCH_STOPPED)', '1 second'], code=1, language=SCHOOL + 'DEFINE WORLD school AS (SECONDS 1) RATIONALE "x"\n', text=HOLES)
EITHER = SCHOOL.replace(RULES, '') + relation('way', 'hour') + decision('which', 'way(H)', 'hour(at: H) and H <= 2') + never('apart', 'way(1) and taught(A, H, _) and taught(B, H, _) and A != B') \
    + never('fixed', 'way(2) and taught(_, H, _) and H > 1') + 'DEFINE WORLD school AS (SECONDS 1) RATIONALE "x"\n'
run('S52', 'so is one that found a solution and cannot say that there is no other', JUDGE + 'print CodeOf(sSchool, "solve", "")\n' + CODE, ['SEARCH_STOPPED\n'], language=EITHER, text=HOLES)
run('S53', 'the most solutions is a whole number from 1 to 1000', JUDGE + 'for iMost in [0, -1, 1001]\n\ttry\n\t\tsSchool.Solutions(iMost)\n\tcatch e\n\t\tprint e.Code()\n\tend\nend\n', count={'MOST_UNREADABLE\n': 3}, free=True)
run('S54', 'the solver stands where STZ_ENGINE_DIR says, or the refusal names it', JUDGE + 'sSchool.Solve() else ""\n', ['Error (ENGINE_ABSENT)', 'stz_asp'], code=1, env={'STZ_ENGINE_DIR': ''}, free=True)
run('S55', 'a search leaves nothing behind in the two engines', JUDGE + 'oPlan = sSchool.Solve() else Raise("no solution")\niLogic = Live("logic")\niAsp = Live("asp")\nfor i = 1 to 5\n\tsSchool.Solutions(3)\nend\nprint Live("logic") - iLogic\nprint Live("asp") - iAsp\n'
    'func Live(ptWhich)\n\tif ptWhich = "logic"\n\t\txNew = StzEngineLogicNew()\n\t\tStzEngineLogicFree(xNew)\n\telse\n\t\txNew = StzEngineAspNew()\n\t\tStzEngineAspFree(xNew)\n\tend\n\treturn xNew % 4294967296\nend\n', ['0\n0\n'])
run('S56', 'haro check finds nothing wrong in a program that solves', SOLVE + 'print oPlan.Text()\nfor vRow in oPlan.Ask("taught(L, H, R)")\n\tprint vRow[1]\nend\n', ['0 error'], check=True, free=True)

json.dump({'rung': 'v0.110', 'id': 'HARO-DECISIONS-01', 'written': 'before any code of the rung', 'cases': cases},
          open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(len(cases), 'cases')
