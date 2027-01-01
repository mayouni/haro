"""Writes v111/fixtures.json: what a question about a large map must do (HARO-LARGEMAP-01, D99). Written before any code of the questions.

  python spike/v111/gen_fixtures.py

A map is large when all that its rules say of it passes its BUDGET, or a million facts where it declares none. Most cases make a small map large by a small
BUDGET, so that what they say can be read; L01 to L04 are large by themselves. The language and its map are v0.108's own, read from its generator. `free`
marks a case that asks nothing of Softanza's logic engine.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(os.path.dirname(HERE), 'v108', 'gen_fixtures.py'), encoding='utf-8').read()
exec(src[src.index("HEAD = '''"):src.index('\ncases = []')])          # HEAD, WAYS and MAP: the language of towns and roads, and a sentence of it
exec(src[src.index('def rule('):src.index('\nWAY = ')])
exec(src[src.index('JUDGE = '):src.index("\nrun('P01'")])            # JUDGE, ROWS, CODE: what the programs begin and end with

cases = []


def run(i, what, main, has=(), lacks=(), code=0, files=None, **more):
    f = {'atlas.haro': HEAD + WAYS, 'cases.txt': 'x\n', 'morocco.atlas': MAP, 'main.haro': main}
    f.update(files or {})
    cases.append({'id': i, 'what': what, 'files': f, 'has': list(has), 'lacks': list(lacks), 'exit': code, **more})


def relation(name, seats):
    return f'DEFINE RELATION {name} AS (OF [{seats}]) RATIONALE "x"\n'


def world(budget, facts=()):
    f = ', FACTS [' + ', '.join(f'"{x}"' for x in facts) + ']' if facts else ''
    return f'DEFINE WORLD atlas AS (BUDGET {budget}{f}) RATIONALE "x"\n'


def row(n, more=''):
    """n towns, and a road from each to the next; the people of town k are k thousand"""
    return (''.join(f'DEFINE TOWN t{k} AS (PEOPLE {k}000) RATIONALE "x"\n' for k in range(1, n + 1))
            + ''.join(f'DEFINE ROAD r{k} AS (FROM t{k}, TO t{k + 1}, KM {k}) RATIONALE "x"\n' for k in range(1, n)) + more)


ROAD = '\nDEFINE RELATION way AS (OF [from, to]) RATIONALE "One can drive from a town to another"\n\nDEFINE RULE a_road_is_a_way AS (\n  WHEN "road(from: Here, to: There)", THEN "way(Here, There)"\n) RATIONALE "a road joins two towns"\n'
LEFT = WAYS
RIGHT = ROAD + rule('road(from: Here, to: Between) and way(Between, There)', 'way(Here, There)', 'begins_with_a_road')
BOTH = ROAD + rule('way(Here, Between) and way(Between, There)', 'way(Here, There)', 'joins_two_ways')
SIDES = LEFT + rule('road(from: Here, to: Between) and way(Between, There)', 'way(Here, There)', 'begins_with_a_road')


def small(rules, n=60, budget=400, facts=(), more=''):
    return {'atlas.haro': HEAD + rules + world(budget, facts), 'morocco.atlas': row(n, more)}


# a row of towns too long to be worked out whole: 1,500 towns have 1,124,250 ways
LONG = '''load "atlas.haro"
sMap = atlas.Judge(Row(1500))
'''
MAKES = '''func Row(piTowns)
	vText = []
	tText = ""
	for i = 1 to piTowns
		tText = tText + "DEFINE TOWN t" + String(i) + " AS (PEOPLE " + String(i * 1000) + ") RATIONALE ''x''" + Char(10)
		if i < piTowns tText = tText + "DEFINE ROAD r" + String(i) + " AS (FROM t" + String(i) + ", TO t" + String(i + 1) + ") RATIONALE ''x''" + Char(10) end
		if Len(tText) < 4000 loop end
		vText + tText
		tText = ""
	end
	tAll = ""
	for i = 1 to Len(vText)
		tAll = tAll + vText[i]
	end
	return tAll + tText
end
'''.replace("''", '" + Char(34) + "')
ASKED = ('print Len(sMap.Ask("way(t1, Where)"))\nprint Len(sMap.Ask("way(Where, t1500)"))\nprint Len(sMap.Ask("way(t1490, Where)"))\nprint Len(sMap.Ask("way(Where, t11)"))\n'
         'print sMap.Holds("way(t3, t1400)")\nprint sMap.Holds("way(t1400, t3)")\nprint CodeOf(sMap, "ask", "way(A, B)")\n')
SAYS = ['1499\n1499\n10\n10\ntrue\nfalse\nBUDGET_EXCEEDED\n']

run('L01', 'a question about a map too large to be worked out whole is answered from what it names: where one can go, and from where', LONG + ASKED + CODE + MAKES, SAYS, files={'atlas.haro': HEAD + LEFT})
run('L02', 'whichever way the rule is written: a way begins with a road', LONG + ASKED + CODE + MAKES, SAYS, files={'atlas.haro': HEAD + RIGHT})
run('L03', 'a way is two ways, one after the other', LONG + ASKED + CODE + MAKES, SAYS, files={'atlas.haro': HEAD + BOTH})
run('L04', 'several conditions, the one that names a place last', LONG + 'for vRow in sMap.Ask("town(name: T, people: P) and P > 1497000 and way(T, W) and way(t1, T)")\n\tprint vRow[1] + " " + String(vRow[2]) + " " + vRow[3]\nend\n' + MAKES,
    ['t1498 1498000 t1499\n', 't1498 1498000 t1500\n', 't1499 1499000 t1500\n'], files={'atlas.haro': HEAD + LEFT})

FIRST = 'func First(psMap, ptQuestion)\n\ttWhy = psMap.Why(ptQuestion) else "no"\n\tprint Left(tWhy, SubStr(tWhy, ":") - 1)\nend\n'
# ---- Ask
run('L05', 'two rules, one that goes on at each end', JUDGE + 'print Len(sMap.Ask("way(t1, W)"))\nprint Len(sMap.Ask("way(W, t60)"))\nRows(sMap.Ask("way(t57, W)"))\nprint sMap.Holds("way(t20, t40)")\n' + ROWS, ['59\n59\n- t58\n- t59\n- t60\ntrue\n'], files=small(SIDES))
run('L06', 'what a question names may come from a declaration: the ways from the towns that few people live in', JUDGE + 'Rows(sMap.Ask("town(name: T, people: P) and P > 57000 and way(T, W)"))\n' + ROWS,
    ['- t58|58000|t59\n', '- t58|58000|t60\n', '- t59|59000|t60\n'], ['t57'], files=small(LEFT))
run('L07', 'what must not hold, in a question', JUDGE + 'Rows(sMap.Ask("way(t1, W) and not way(W, t58)"))\n' + ROWS, ['- t58\n', '- t59\n', '- t60\n'], ['- t57', '- t1\n'], files=small(LEFT))
AWAY = relation('away', 'from, to') + rule('town(name: A) and town(name: B, people: P) and P > 58000 and not way(A, B)', 'away(A, B)', 'no_way_leads_there')
run('L08', 'and in a rule', JUDGE + 'print Len(sMap.Ask("away(t60, W)"))\nRows(sMap.Ask("away(t59, W)"))\nprint CodeOf(sMap, "ask", "way(A, B)")\n' + CODE + ROWS, ['2\n- t59\nBUDGET_EXCEEDED\n'], files=small(LEFT + AWAY))
run('L09', 'a fact of the world stands among what rules say', JUDGE + 'print sMap.Holds("way(t50, t2)")\nprint Len(sMap.Ask("way(t50, W)"))\nRows(sMap.Ask("way(W, t900)"))\nprint Len(sMap.Ask("way(t900, W)"))\n' + ROWS, ['true\n59\n- t7\n0\n'],
    ['- t1\n'], files=small(LEFT, budget=500, facts=('way(t50, t2)', 'way(t7, t900)')))
LEVEL = (relation('level', 'one, other') + rule('road(from: P, to: A) and road(from: P, to: B)', 'level(A, B)', 'one_road_from_the_same_town')
         + rule('road(from: P, to: A) and level(P, Q) and road(from: Q, to: B)', 'level(A, B)', 'one_road_from_towns_of_a_level'))
TREE = ''.join(f'DEFINE TOWN t{k} AS () RATIONALE "x"\n' for k in range(1, 64)) + ''.join(f'DEFINE ROAD r{k} AS (FROM t{k // 2}, TO t{k}) RATIONALE "x"\n' for k in range(2, 64))
run('L10', 'a rule that goes on at both ends at once', JUDGE + 'print Len(sMap.Ask("level(t32, W)"))\nprint Len(sMap.Ask("level(W, t9)"))\nprint sMap.Holds("level(t9, t14)")\nprint sMap.Holds("level(t9, t16)")\nprint CodeOf(sMap, "ask", "level(A, B)")\n' + CODE,
    ['32\n8\ntrue\nfalse\nBUDGET_EXCEEDED\n'], files={'atlas.haro': HEAD + LEVEL + world(400), 'morocco.atlas': TREE})
STEPS = (relation('odd', 'from, to') + relation('even', 'from, to') + rule('road(from: A, to: B)', 'odd(A, B)', 'one') + rule('odd(A, B) and road(from: B, to: C)', 'even(A, C)', 'one_more')
         + rule('even(A, B) and road(from: B, to: C)', 'odd(A, C)', 'and_one_more'))
run('L11', 'two relations that rest on each other', JUDGE + 'print Len(sMap.Ask("odd(t1, W)"))\nprint Len(sMap.Ask("even(t1, W)"))\nprint sMap.Holds("even(t10, t20)")\nprint sMap.Holds("odd(t10, t20)")\nprint CodeOf(sMap, "ask", "even(A, B)")\n' + CODE,
    ['30\n29\ntrue\nfalse\nBUDGET_EXCEEDED\n'], files=small(STEPS, budget=500))
NEAR = relation('from_the_first', 'town') + rule('way(t1, T)', 'from_the_first(T)', 'begins_there') + relation('whole', '') + rule('way(t1, t60)', 'whole', 'from_end_to_end')
run('L12', 'the place may be named in a rule, and the question name none', JUDGE + 'print Len(sMap.Ask("from_the_first(T)"))\nprint sMap.Holds("whole")\nprint sMap.Holds("not whole")\n', ['59\ntrue\nfalse\n'], files=small(LEFT + NEAR))
run('L13', 'any value, and one unknown in two places', JUDGE + 'print sMap.Holds("way(t1, _)")\nprint sMap.Holds("way(_, t1)")\nprint sMap.Holds("way(t4, W) and way(W, t4)")\nprint CodeOf(sMap, "holds", "way(T, T)")\n' + CODE,
    ['true\nfalse\nfalse\nBUDGET_EXCEEDED\n'], files=small(LEFT))
TRIP = relation('trip', 'from, by, to') + rule('road(name: R, from: A, to: B)', 'trip(A, R, B)', 'by_one_road') + rule('trip(A, R, B) and road(from: B, to: C)', 'trip(A, R, C)', 'and_on')
run('L14', 'a relation of three places, asked by the second, by the third, and by two', JUDGE + 'print Len(sMap.Ask("trip(A, r3, W)"))\nprint Len(sMap.Ask("trip(A, R, t5)"))\nRows(sMap.Ask("trip(A, r3, t9)"))\nprint Len(sMap.Ask("trip(t2, _, W)"))\n' + ROWS,
    ['57\n4\n- t3\n58\n'], files=small(TRIP))
COUNT = relation('at', 'km, town') + rule('road(to: T, km: K)', 'at(K, T)', 'said') + rule('at(K, A) and road(from: A, to: B)', 'at(K, B)', 'on')
run('L15', 'a value that is a number, and one that is a text with a mark in it', JUDGE + 'print Len(sMap.Ask("at(3, W)"))\nprint Len(sMap.Ask("at(3.0, W)"))\nprint Len(sMap.Ask("at(\'3\', W)"))\nprint Len(sMap.Ask("at(K, t5)"))\nprint Len(sMap.Ask("at(K, \'t ' + '\\' + ' 5, (x)\')"))\n',
    ['57\n57\n0\n4\n0\n'], files=small(COUNT))
run('L16', 'a rule that says something of the place it begins at: the long ways begin in two towns alone', JUDGE + 'print Len(sMap.Ask("way(t1, W)"))\nRows(sMap.Ask("way(W, t5)"))\nprint Len(sMap.Ask("way(t3, W)"))\n' + ROWS,
    ['59\n- ', '- t4\n', '- t2\n', '- t1\n', '\n1\n'], ['- t3\n'],
    files=small(ROAD + rule('way(Here, Between) and road(from: Between, to: There) and town(name: Here, people: P) and P < 3000', 'way(Here, There)', 'on') + relation('more', 'from, to')
                + rule('town(name: A) and town(name: B)', 'more(A, B)', 'so')))

# ---- Holds and Why
WHY = ('way(t1, t4): a way goes on by one more road (rule a_way_goes_on)\n  way(t1, t3): a way goes on by one more road (rule a_way_goes_on)\n    way(t1, t2): a road joins two towns (rule a_road_is_a_way)\n'
       '      road(from: t1, to: t2): ROAD r1, line 61\n    road(from: t2, to: t3): ROAD r2, line 62\n  road(from: t3, to: t4): ROAD r3, line 63\n')
run('L17', 'why it holds: the reason that a small map gives, and nothing of how it was found', JUDGE + 'print sMap.Why("way(t1, t4)") else "no"\nprint sMap.Why("way(t4, t1)") else "no"\n', [WHY + 'no\n'], files=small(LEFT))
run('L18', 'why, when the rule begins with a road', JUDGE + 'print sMap.Why("way(t1, t3)") else "no"\n',
    ['way(t1, t3): x (rule begins_with_a_road)\n  road(from: t1, to: t2): ROAD r1, line 61\n  way(t2, t3): a road joins two towns (rule a_road_is_a_way)\n    road(from: t2, to: t3): ROAD r2, line 62\n'], files=small(RIGHT))
run('L19', 'why, when a way is two ways', JUDGE + 'print sMap.Why("way(t1, t3)") else "no"\n',
    ['way(t1, t3): x (rule joins_two_ways)\n  way(t1, t2): a road joins two towns (rule a_road_is_a_way)\n    road(from: t1, to: t2): ROAD r1, line 61\n  way(t2, t3): a road joins two towns (rule a_road_is_a_way)\n    road(from: t2, to: t3): ROAD r2, line 62\n'],
    files=small(BOTH))
run('L20', 'why several conditions hold, an unknown among them', JUDGE + 'print sMap.Why("way(W, t3) and town(name: W, people: P) and P < 2000 and not way(t3, W)") else "no"\n',
    ['way(t1, t3): a way goes on by one more road (rule a_way_goes_on)\n  way(t1, t2): a road joins two towns (rule a_road_is_a_way)\n    road(from: t1, to: t2): ROAD r1, line 61\n  road(from: t2, to: t3): ROAD r2, line 62\n'
     'town(name: t1, people: 1000): TOWN t1, line 1\n1000 < 2000\nnot way(t3, t1): nothing says it holds\n'], files=small(LEFT))
run('L21', 'why, for the first that answers', JUDGE + 'print sMap.Why("way(_, t2)") else "no"\nprint sMap.Why("way(_, t1)") else "no"\nFirst(sMap, "way(_, t60)")\nFirst(sMap, "way(_, t60) and town(name: t1)")\nFirst(sMap, "way(W, t60) and town(name: W, people: P) and P < 3000")\n' + FIRST, ['way(t1, t2): a road joins two towns (rule a_road_is_a_way)\n  road(from: t1, to: t2): ROAD r1, line 61\nno\nway(t1, t60)\nway(t1, t60)\nway(t1, t60)\n'], files=small(LEFT))
run('L22', 'why, through a fact of the world', JUDGE + 'print sMap.Why("way(t50, t3)") else "no"\n',
    ['way(t50, t3): a way goes on by one more road (rule a_way_goes_on)\n  way(t50, t2): a fact of atlas\n  road(from: t2, to: t3): ROAD r2, line 62\n'], files=small(LEFT, budget=500, facts=('way(t50, t2)',)))
run('L23', 'why, where a rule goes on at both ends at once: each reason is told where it stands', JUDGE + 'print sMap.Why("level(t4, t6)") else "no"\n',
    ['level(t4, t6): x (rule one_road_from_towns_of_a_level)\n  road(from: t2, to: t4): ROAD r4, line 66\n  level(t2, t3): x (rule one_road_from_the_same_town)\n    road(from: t1, to: t2): ROAD r2, line 64\n'
     '    road(from: t1, to: t3): ROAD r3, line 65\n  road(from: t3, to: t6): ROAD r6, line 68\n'], files={'atlas.haro': HEAD + LEVEL + world(400), 'morocco.atlas': TREE})
run('L24', 'why, where a rule says what must not hold', JUDGE + 'print sMap.Why("away(t60, t59)") else "no"\n',
    ['away(t60, t59): x (rule no_way_leads_there)\n  town(name: t60): TOWN t60, line 60\n  town(name: t59, people: 59000): TOWN t59, line 59\n  59000 > 58000\n  not way(t60, t59): nothing says it holds\n'], files=small(LEFT + AWAY))

run('L38', 'whether it holds, and then why: the second is told as if it were asked alone', JUDGE + 'print sMap.Holds("way(t2, t4)")\nprint sMap.Why("way(t2, t4)") else "no"\n',
    ['true\nway(t2, t4): a way goes on by one more road (rule a_way_goes_on)\n  way(t2, t3): a road joins two towns (rule a_road_is_a_way)\n    road(from: t2, to: t3): ROAD r2, line 62\n  road(from: t3, to: t4): ROAD r3, line 63\n'], files=small(SIDES, budget=800))

# ---- the BUDGET
run('L25', 'the BUDGET bounds what a question leads to, and the refusal says so', JUDGE + 'try\n\tprint Len(sMap.Ask("way(t1, W)"))\ncatch e\n\tprint e.Message()\nend\nprint Len(sMap.Ask("way(t55, W)"))\n',
    ['BUDGET_EXCEEDED', 'what the question names', '100', '\n5\n'], files=small(LEFT, budget=100))
run('L26', 'a question that names nothing is refused, and told what would be answered', JUDGE + 'try\n\tprint Len(sMap.Ask("way(A, B)"))\ncatch e\n\tprint e.Message()\nend\n', ['BUDGET_EXCEEDED', 'BUDGET of 400', 'names a value'], files=small(LEFT))
run('L27', 'a map that is worked out whole answers as it did', JUDGE + 'print Len(sMap.Ask("way(A, B)"))\nprint Len(sMap.Ask("way(t1, W)"))\nprint sMap.Why("way(t1, t2)") else "no"\n', ['1770\n59\nway(t1, t2): a road joins two towns'], files=small(LEFT, budget=2000))
run('L28', 'several conditions that fit are answered where the whole does not fit', JUDGE + 'print CodeOf(sMap, "ask", "way(A, B)")\nprint Len(sMap.Ask("town(name: T, people: P) and P > 1000"))\nprint Len(sMap.Ask("town(name: A) and town(name: B) and A = t1"))\n' + CODE, ['BUDGET_EXCEEDED\n59\n60\n'],
    files=small(LEFT, budget=200))
run('L35', 'a relation that rests on little is answered whole, where the sentence is too large for all the others', JUDGE + 'print Len(sMap.Ask("big(T)"))\nprint sMap.Holds("big(t59)")\nprint sMap.Why("big(_)") else "no"\nprint CodeOf(sMap, "ask", "way(A, B)")\n' + CODE,
    ['2\ntrue\nbig(t59): x (rule so)\n  town(name: t59, people: 59000): TOWN t59, line 59\n  59000 > 58000\nBUDGET_EXCEEDED\n'], files=small(LEFT + relation('big', 'town') + rule('town(name: T, people: P) and P > 58000', 'big(T)', 'so')))
run('L36', 'from a town and to the same town are two questions', JUDGE + 'print Len(sMap.Ask("way(t5, W)"))\nprint Len(sMap.Ask("way(W, t5)"))\nprint Len(sMap.Ask("way(t5, W)"))\nprint sMap.Holds("way(t5, t4)")\nprint sMap.Holds("way(t4, t5)")\n',
    ['55\n4\n55\nfalse\ntrue\n'], files=small(LEFT))
run('L37', 'a way is two ways, the second written first', JUDGE + 'print Len(sMap.Ask("way(t1, W)"))\nprint Len(sMap.Ask("way(W, t60)"))\nRows(sMap.Ask("way(t57, W)"))\n' + ROWS, ['59\n59\n- t58\n- t59\n- t60\n'],
    files=small(ROAD + rule('way(Between, There) and way(Here, Between)', 'way(Here, There)', 'joins_two_ways')))
run('L29', 'questions by turns, about two sentences, each answered as alone', JUDGE + 'sFar = atlas.Judge(Read("far.atlas"))\nfor i = 1 to 3\n\tprint Len(sMap.Ask("way(t1, W)"))\n\tprint Len(sFar.Ask("way(t1, W)"))\n\tprint Len(sMap.Ask("way(t2, W)"))\n\tprint Len(sFar.Ask("way(W, t2)"))\nend\n',
    ['59\n49\n58\n1\n59\n49\n58\n1\n'], files={**small(LEFT), 'far.atlas': row(50)})
ALIVE = 'func Alive\n\txNew = StzEngineLogicNew()\n\tStzEngineLogicFree(xNew)\n\treturn xNew % 4294967296 - 1\nend\n'
run('L30', 'what a question works out is given back to the engine', JUDGE + 'for i = 1 to 40\n\tiFound = Len(sMap.Ask("way(t" + String(i) + ", W)"))\n\tbHolds = sMap.Holds("way(t" + String(i) + ", T) and way(T, t60)")\n\ttWhy = sMap.Why("way(t" + String(i) + ", t" + String(i + 2) + ")") else ""\n\ttSome = sMap.Why("way(t" + String(i) + ", T) and way(T, t60)") else ""\nend\nprint iFound\nprint Alive() < 9\n'
    + ALIVE, ['20\ntrue\n'], files=small(LEFT))
DECIDES = relation('guard', 'town, by') + 'DEFINE DECISION guards AS (FOR "town(name: T, people: P) and P > 57000", TAKE 1, FROM "town(name: G, people: Q) and Q < 2000", THEN "guard(T, G)") RATIONALE "x"\n'
run('L31', 'what follows from a solution is answered so too', JUDGE + 'xPlan = sMap.Solve() else ""\nRows(xPlan.Ask("guard(T, G)"))\nprint Len(xPlan.Ask("way(t1, W) and guard(W, _)"))\n' + ROWS, ['- t58|t1\n', '- t59|t1\n', '- t60|t1\n', '3\n'], files=small(LEFT + DECIDES))
run('L46', 'the same, where a rule goes on at both ends at once', JUDGE + 'print sMap.Holds("level(t4, t6)")\nprint sMap.Why("level(t4, t6)") else "no"\n',
    ['true\nlevel(t4, t6): x (rule one_road_from_towns_of_a_level)\n  road(from: t2, to: t4): ROAD r4, line 66\n  level(t2, t3): x (rule one_road_from_the_same_town)\n    road(from: t1, to: t2): ROAD r2, line 64\n'
     '    road(from: t1, to: t3): ROAD r3, line 65\n  road(from: t3, to: t6): ROAD r6, line 68\n'], files={'atlas.haro': HEAD + LEVEL + world(400), 'morocco.atlas': TREE})
run('L48', 'why, where what must not hold may have any value, and where nothing answers', JUDGE + 'print sMap.Why("way(t1, t2) and not way(_, t1)") else "no"\nprint sMap.Why("way(W, t1) and town(name: W)") else "no"\n',
    ['way(t1, t2): a road joins two towns (rule a_road_is_a_way)\n  road(from: t1, to: t2): ROAD r1, line 61\nnot way(_, t1): nothing says it holds\nno\n'], files=small(LEFT))
run('L40', 'why, where a fact of the world is asked about twice', JUDGE + 'print sMap.Why("way(t50, t3) and way(t50, t2)") else "no"\n',
    ['way(t50, t3): a way goes on by one more road (rule a_way_goes_on)\n  way(t50, t2): a fact of atlas\n  road(from: t2, to: t3): ROAD r2, line 62\nway(t50, t2): a fact of atlas\n'], files=small(LEFT, budget=500, facts=('way(t50, t2)',)))
FREE = ROAD.replace('"road(from: Here, to: There)"', '"road(from: Here, to: There) and not closed(Here, There)"') + rule('way(Here, Between) and road(from: Between, to: There) and not closed(Between, There)', 'way(Here, There)', 'goes_on') + relation('closed', 'from, to') \
    + rule('road(from: A, to: B) and town(name: B, people: P) and P > 30000 and P < 32000', 'closed(A, B)', 'so')
run('L41', 'what must not hold is asked of what goes on: it is then worked out whole, its own facts among it', JUDGE + 'Rows(sMap.Ask("way(t7, W)"))\nprint Len(sMap.Ask("way(t11, W)"))\nprint Len(sMap.Ask("way(t31, W)"))\n' + ROWS, ['- t8\n- t9\n- t10\n19\n29\n'],
    files=small(FREE, budget=300, facts=('closed(t10, t11)',)))
run('L42', 'a rule that does not say from where its next step is asked', JUDGE + 'print Len(sMap.Ask("near(W, t60)"))\nprint Len(sMap.Ask("near(t2, W)"))\n', ['59\n2\n'],
    files=small(LEFT + relation('near', 'from, to') + rule('road(from: A, to: B)', 'near(A, B)', 'so') + rule('near(A, B) and town(name: C, people: P) and P > 59000', 'near(A, C)', 'hub')))
run('L43', 'two roads that meet are no way that goes on', JUDGE + 'Rows(sMap.Ask("meets(x, W)"))\n' + ROWS, ['- a\n', '- c\n', '- x\n'],
    files=small(LEFT + relation('meets', 'from, to') + rule('road(from: A, to: B)', 'meets(A, B)', 'so') + rule('meets(A, B) and meets(C, B)', 'meets(A, C)', 'both'),
                more=''.join(f'DEFINE TOWN {t} AS (PEOPLE 1) RATIONALE "x"\n' for t in 'abcx') + ''.join(f'DEFINE ROAD m{i} AS (FROM {a}, TO {b}) RATIONALE "x"\n' for i, (a, b) in enumerate([('a', 'b'), ('c', 'b'), ('x', 'c')]))))
run('L44', 'the ways from a town are worked out once, whatever town is asked about after', JUDGE + 'bOne = sMap.Holds("way(t1, t5)")\nbTwo = sMap.Holds("way(t1, t9)")\nvRows = sMap.Ask("way(t1, W)")\nprint Len($vHaroLogic[1].vParts)\n', ['1\n'], files=small(LEFT))
RAIL = RIGHT.replace('way(', 'rail(').replace('RELATION way ', 'RELATION rail ').replace('a_road_is_a_way', 'a_road_has_a_rail').replace('begins_with_a_road', 'rails_go_on')
run('L45', 'a rule asked from a value asks from it what it rests on, and not from all that it finds', JUDGE + 'print Len(sMap.Ask("both(t1, W)"))\nprint Len(sMap.Ask("way(t1, W) and rail(t1, W)"))\n', ['59\n59\n'],
    files=small(RIGHT + RAIL + relation('both', 'from, to') + rule('way(A, B) and rail(A, B)', 'both(A, B)', 'so')))
run('L47', 'a relation asked by two of its places, which its rule changes together', JUDGE + 'print Len(sMap.Ask("pair(W, t58, t59)"))\nprint sMap.Holds("pair(t9, t30, t31)")\nprint sMap.Holds("pair(t9, t30, t32)")\n', ['60\ntrue\nfalse\n'],
    files=small(relation('pair', 'who, one, other') + rule('town(name: X) and road(from: t1, to: B)', 'pair(X, t1, B)', 'so') + rule('pair(X, A, B) and road(from: A, to: C) and road(from: B, to: D)', 'pair(X, C, D)', 'on')))
run('L39', 'each solution is answered by what it decided', JUDGE + 'vPlans = sMap.Solutions(2)\nfor oPlan in vPlans\n\tprint Len(oPlan.Ask("guard(T, G)"))\nend\nprint Said(vPlans[1]) = Said(vPlans[2])\nprint Said(vPlans[1]) = Said(vPlans[1])\n'
    + 'func Said(poPlan)\n\ttSaid = ""\n\tfor vRow in poPlan.Ask("guard(T, G)")\n\t\ttSaid = tSaid + vRow[1] + vRow[2]\n\tend\n\treturn tSaid\nend\n', ['3\n3\nfalse\ntrue\n'], files=small(LEFT + DECIDES.replace('Q < 2000', 'Q < 3000')))
run('L32', 'a long number is refused where the question puts it in order, on a large map too', JUDGE + 'print CodeOf(sMap, "ask", "way(t1, W) and town(name: W, people: P) and P > 5")\nprint Len(sMap.Ask("way(t1, W) and town(name: W, people: P)"))\n' + CODE, ['NUMBER_TOO_LONG\n59\n'],
    files={**small(LEFT), 'morocco.atlas': row(60).replace('PEOPLE 9000)', 'PEOPLE 9007199254740993)')})

# ---- what a court says of a large sentence, whatever its size
TWICE = 'DEFINE TOWN a AS () RATIONALE "x"\nDEFINE TOWN b AS () RATIONALE "x"\nDEFINE TOWN a AS () RATIONALE "x"\nDEFINE ROAD a AS (FROM b, TO b) RATIONALE "x"\n'
run('L33', 'a name declared three times: each is told the line of the first', 'load "atlas.haro"\ntry\n\tsMap = atlas.Judge(Read("morocco.atlas"))\ncatch e\n\tprint e.Code() + " " + e.Message()\nend\n', ["'a' is already declared (line 1)"], files={'morocco.atlas': TWICE}, free=True)
run('L34', 'a name is looked for among the declarations of its kind: a road is no town', 'load "atlas.haro"\ntry\n\tsMap = atlas.Judge(Read("morocco.atlas"))\ncatch e\n\tprint e.Message()\nend\n', ["resolves to nothing: no such TOWN"],
    files={'morocco.atlas': 'DEFINE TOWN a AS () RATIONALE "x"\nDEFINE ROAD r AS (FROM a, TO a) RATIONALE "x"\nDEFINE ROAD s AS (FROM a, TO r) RATIONALE "x"\n'}, free=True)

json.dump({'version': '0.111', 'what': 'questions about a map too large to be worked out whole', 'cases': cases},
          open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(len(cases), 'cases')
