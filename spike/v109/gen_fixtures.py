"""Writes v109/fixtures.json: what a question of several conditions must do (HARO-QUESTIONS-01, D99). Written before any code.

  python spike/v109/gen_fixtures.py

Each case is a program and the files beside it. The language and its map are v0.108's own, read from its generator. `free` marks a case that asks nothing
of Softanza's logic engine.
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


def ask(q):
    return JUDGE + f'Rows(sMap.Ask("{q}"))\n' + ROWS


def relation(name, seats):
    return f'DEFINE RELATION {name} AS (OF [{seats}]) RATIONALE "x"\n'


# ---- Ask
run('Q01', 'the towns one can reach from Fes that have more than 900,000 people', ask('way(fes, W) and town(name: W, people: P) and P > 900000'), ['- tangier|950000\n'], ['rabat'])
run('Q02', 'the conditions stand in any order, a comparison before what gives its value too', ask('P > 900000 and town(name: W, people: P) and way(fes, W)'), ['- 950000|tangier\n'], ['rabat'])
run('Q03', 'what must not hold: the towns that no way leads to', ask('town(name: T) and not way(_, T)'), ['- fes\n', '- zagora\n'], ['rabat', 'tangier'])
run('Q04', 'declarations alone, joined, in a language that declares no relation', ask('road(from: A, to: B, km: K) and K > 210 and town(name: B, people: P)'),
    ['- rabat|tangier|250.5|950000\n'], ['fes'], files={'atlas.haro': HEAD})
run('Q05', 'an answer is given once, however many ways it holds', ask('way(fes, _) and way(_, T)'), ['- rabat\n', '- tangier\n'])
cases[-1]['count'] = {'- rabat\n': 1, '- tangier\n': 1}
run('Q06', 'a text that holds the words of a question, and a number that is its value', JUDGE + 'print Len(sMap.Ask("town(name: T, called: \'Salt and Pepper, or not\') and T != fes"))\nprint sMap.Ask("road(name: R, km: 250.500) and road(name: R, to: W)")[1][2]\n',
    ['1\ntangier\n'], files={'morocco.atlas': MAP.replace('CALLED "Rabat"', 'CALLED "Salt and Pepper, or not"')})
run('Q07', 'two unknowns compared with each other', ask('town(name: A, people: M) and town(name: B, people: N) and M < N and N < 1000000'), ['- rabat|580000|tangier|950000\n'], ['fes'])
run('Q08', 'the seats of a declaration in another order than the rules name them', ask('road(to: B, from: A) and way(B, C)'), ['- rabat|fes|tangier\n'])
run('Q09', 'nothing answers: no row, and no refusal', JUDGE + 'print Len(sMap.Ask("way(tangier, W) and town(name: W, people: P)"))\n', ['0\n'])
run('Q10', 'a question leaves the sentence as it was: what was asked before answers the same after', JUDGE + 'iBefore = Len(sMap.Ask("way(A, B)"))\nfor i = 1 to 40\n\tiRows = Len(sMap.Ask("way(A, B) and way(B, C) and A != " + sMap.Ask("town(name: T)")[1][1]))\nend\nprint iBefore = Len(sMap.Ask("way(A, B)"))\nprint iRows\n', ['true\n0\n'])
run('Q11', 'two sentences asked by turns', JUDGE + 'sFar = atlas.Judge(Read("far.atlas"))\nfor i = 1 to 2\n\tRows(sMap.Ask("way(A, B) and town(name: B, people: P) and P > 1"))\n\tprint "--"\n\tRows(sFar.Ask("way(A, B) and town(name: B, people: P) and P > 1"))\nend\n' + ROWS,
    ['--\n- agadir|tiznit|53000\n'], files={'far.atlas': 'DEFINE TOWN agadir AS () RATIONALE "x"\nDEFINE TOWN tiznit AS (PEOPLE 53000) RATIONALE "x"\nDEFINE ROAD south AS (FROM agadir, TO tiznit) RATIONALE "x"\n'})

# ---- Holds
run('Q12', 'whether several conditions hold together', JUDGE + 'print sMap.Holds("way(fes, tangier) and town(name: tangier, people: 950000)")\nprint sMap.Holds("way(fes, tangier) and town(name: tangier, people: 1)")\n'
    + 'print sMap.Holds("way(fes, tangier) and not way(tangier, fes)")\nprint sMap.Holds("not way(fes, tangier)")\n', ['true\nfalse\ntrue\nfalse\n'])
run('Q13', 'an unknown that joins two conditions: is there a town that', JUDGE + 'print sMap.Holds("way(fes, W) and town(name: W, people: P) and P > 900000")\nprint sMap.Holds("way(fes, W) and town(name: W, people: P) and P > 2000000")\n', ['true\nfalse\n'])
run('Q14', 'an unknown that stands once joins nothing: most often it is a slip of the hand', JUDGE + 'print CodeOf(sMap, "holds", "way(fes, Town) and town(name: Twon, people: 950000)")\nprint CodeOf(sMap, "why", "way(fes, Town) and town(name: Twon, people: 950000)")\n'
    + 'try\n\tsMap.Holds("way(fes, W) and town(name: fes)")\ncatch e\n\tprint e.Message()\nend\n' + CODE, ['UNKNOWN_GIVEN\nUNKNOWN_GIVEN\n', '`W`', '_'], free=True)
run('Q15', 'one fact that names an unknown twice', JUDGE + 'print sMap.Holds("way(T, T)")\nprint atlas.Judge(Read("morocco.atlas") + Char(10) + Read("back.atlas")).Holds("way(T, T)")\n', ['false\ntrue\n'],
    files={'back.atlas': 'DEFINE ROAD back AS (FROM tangier, TO fes) RATIONALE "x"\n'})

# ---- Why
run('Q16', 'why several conditions hold: the reason of each fact in their order, then what is compared and what must not hold', JUDGE + 'print sMap.Why("way(fes, tangier) and town(name: tangier, people: P) and P > 900000 and not way(tangier, _)") else "no"\n',
    ['way(fes, tangier): a way goes on by one more road (rule a_way_goes_on)\n  way(fes, rabat): a road joins two towns (rule a_road_is_a_way)\n    road(from: fes, to: rabat): ROAD first, line 5\n'
     '  road(from: rabat, to: tangier): ROAD second, line 6\ntown(name: tangier, people: 950000): TOWN tangier, line 3\n950000 > 900000\nnot way(tangier, _): nothing says it holds\n'])
run('Q17', 'none when they do not hold together', JUDGE + 'print sMap.Why("way(fes, T) and way(T, fes)") else "no such town"\n', ['no such town\n'])
run('Q18', 'why one fact holds, any value taken: the first that does', JUDGE + 'print sMap.Why("way(rabat, _)") else "no"\nprint sMap.Why("road(from: rabat, to: _)") else "no"\nprint sMap.Why("way(tangier, _)") else "no"\n',
    ['way(rabat, tangier): a road joins two towns (rule a_road_is_a_way)\n  road(from: rabat, to: tangier): ROAD second, line 6\nroad(from: rabat, to: tangier): ROAD second, line 6\nno\n'])
run('Q19', 'what compares two values alone is its own reason', JUDGE + 'print sMap.Why("town(name: fes, people: N) and town(name: rabat, people: M) and N > M") else "no"\n',
    ['town(name: fes, people: 1200000): TOWN fes, line 1\ntown(name: rabat, people: 580000): TOWN rabat, line 2\n1200000 > 580000\n'])

# ---- refusals
QUESTIONS = [('ask', 'way(fes, W) and P > 5', 'UNBOUND_COMPARED_VARIABLE'), ('ask', 'town(name: T) and not way(U, T)', 'UNBOUND_NEGATED_VARIABLE'), ('ask', 'not way(fes, W)', 'UNBOUND_NEGATED_VARIABLE'),
             ('ask', 'way(fes, W) or way(rabat, W)', 'RULE_FORM'), ('ask', 'way(fes, W) and', 'RULE_FORM'), ('ask', 'way(fes, W), way(W, V)', 'RULE_FORM'), ('ask', 'way(fes, rabat) and way(rabat, tangier)', 'NO_UNKNOWN'),
             ('ask', 'way(fes, W) and path(W, V)', 'RELATION_UNDECLARED'), ('ask', 'way(fes, W) and road(until: W)', 'SEAT_UNKNOWN'), ('ask', 'way(fes, W) and way(W)', 'ARITY_TWICE'),
             ('holds', '3 < 5', 'RULE_FORM'), ('ask', 'town(name: T, people: P) and P > 1234567890123456', 'NUMBER_TOO_LONG')]
run('Q20', 'a question is refused as a rule is, and by the same codes', JUDGE + ''.join(f'print CodeOf(sMap, "{h}", "{q}")\n' for h, q, _ in QUESTIONS) + CODE, [''.join(c + '\n' for _, _, c in QUESTIONS)], free=True)
run('Q21', 'a refusal speaks of a question, and not of a rule', JUDGE + 'try\n\tsMap.Ask("way(fes, W) or way(rabat, W)")\ncatch e\n\tprint e.Message()\nend\n', ['a question has no `or`'], ['a rule has no'], free=True)
run('Q22', 'the most unknowns that a question names', JUDGE + 'tMany = "road(from: A1, to: B1)"\nfor i = 2 to 17\n\ttMany = tMany + " and road(from: A" + String(i) + ", to: B" + String(i) + ")"\nend\nprint CodeOf(sMap, "ask", tMany)\n' + CODE, ['ARITY_OVER_LIMIT\n'], free=True)
run('Q23', 'the engine is asked for, and its absence said, where one declaration alone is asked without it', JUDGE + 'print Len(sMap.Ask("town(name: T, people: P)"))\nprint CodeOf(sMap, "ask", "town(name: T, people: P) and P > 900000")\n' + CODE, ['3\nENGINE_ABSENT\n'],
    files={'atlas.haro': HEAD}, env={'STZ_ENGINE_DIR': ''}, free=True)
SMALL = {'atlas.haro': HEAD + WAYS + 'DEFINE WORLD atlas AS (BUDGET 12) RATIONALE "x"\n'}
run('Q24', 'what a question comes to counts in the BUDGET', JUDGE + 'print Len(sMap.Ask("way(A, B)"))\nprint CodeOf(sMap, "ask", "way(A, B) and town(name: C) and town(name: D)")\nprint Len(sMap.Ask("way(A, B)"))\n' + CODE, ['3\nBUDGET_EXCEEDED\n3\n'], files=SMALL)

# ---- numbers of more than fifteen digits: refused where they would be put in order, and nowhere else
LONG_KM = MAP.replace('KM 206', 'KM 12345678901234567')
LONG_PEOPLE = MAP.replace('PEOPLE 580000', 'PEOPLE 9007199254740993')
POP = relation('pop', 'town, people') + rule('town(name: T, people: P)', 'pop(T, P)', 'so')
run('Q25', 'a long number is refused where the question puts it in order', JUDGE + 'print CodeOf(sMap, "ask", "town(name: T, people: P) and P > 900000")\n' + CODE, ['NUMBER_TOO_LONG\n'], files={'morocco.atlas': LONG_PEOPLE})
run('Q26', 'and is nothing to a question that orders other numbers', ask('road(from: T, km: K) and town(name: T, people: P) and P > 900000'), ['- fes|12345678901234567|1200000\n'], files={'morocco.atlas': LONG_KM})
run('Q27', 'it is followed through what rules derive', JUDGE + 'print CodeOf(sMap, "ask", "pop(T, P) and P > 900000")\nprint Len(sMap.Ask("pop(T, P) and way(T, B)"))\n' + CODE, ['NUMBER_TOO_LONG\n3\n'],
    files={'atlas.haro': HEAD + WAYS + POP, 'morocco.atlas': LONG_PEOPLE})
run('Q28', 'and to a fact of the world', JUDGE + 'print CodeOf(sMap, "ask", "pop(T, P) and P > 900000")\nprint Len(sMap.Ask("pop(T, P) and P = 9007199254740993"))\n' + CODE, ['NUMBER_TOO_LONG\n1\n'],
    files={'atlas.haro': HEAD + WAYS + relation('pop', 'town, people') + 'DEFINE WORLD atlas AS (FACTS ["pop(oujda, 9007199254740993)"]) RATIONALE "x"\n'})
run('Q29', 'and to what a rule concludes of itself', JUDGE + 'print CodeOf(sMap, "ask", "pop(T, P) and P > 900000")\nprint Len(sMap.Ask("pop(T, P) and way(T, B)"))\n' + CODE, ['NUMBER_TOO_LONG\n3\n'],
    files={'atlas.haro': HEAD + WAYS + relation('pop', 'town, people') + rule('town(name: T)', 'pop(T, 9007199254740993)', 'so')})
run('Q30', 'a rule that orders one seat leaves the long number of another alone', ask('big(T)'), ['- fes\n'], ['- tangier', '- rabat'],
    files={'atlas.haro': HEAD + WAYS + relation('big', 'town') + rule('road(from: T, km: _) and road(from: T, km: K) and K != 1 and town(name: T, people: P) and P > 900000', 'big(T)', 'so'), 'morocco.atlas': LONG_KM})
run('Q31', 'a rule over two relations is followed to the seat where the number is written', JUDGE + 'print CodeOf(sMap, "ask", "big(T)")\n' + CODE, ['NUMBER_TOO_LONG\n'],
    files={'atlas.haro': HEAD + WAYS + POP + relation('held', 'people, town') + rule('pop(T, P)', 'held(P, T)', 'turned') + relation('big', 'town') + rule('held(P, T) and P > 900000', 'big(T)', 'last'), 'morocco.atlas': LONG_PEOPLE})

# ---- what a question works out
FAR = MAP + 'DEFINE ROAD third AS (FROM tangier, TO zagora) RATIONALE "x"\n'
run('Q32', 'a question works out what it rests on, and nothing else: the rules it does not ask about count for nothing', JUDGE + 'print CodeOf(sMap, "ask", "way(A, B)")\nprint Len(sMap.Ask("town(name: T, people: P) and P > 900000"))\n' + CODE,
    ['BUDGET_EXCEEDED\n2\n'], files={'atlas.haro': HEAD + WAYS + 'DEFINE WORLD atlas AS (BUDGET 5) RATIONALE "x"\n', 'morocco.atlas': FAR})
run('Q33', 'and every rule that what it asks rests on, whatever their order', ask('end_of(A, T) and town(name: T, people: P)'), ['- fes|tangier|950000\n', '- rabat|tangier|950000\n'],
    files={'atlas.haro': HEAD + WAYS + relation('end_of', 'from, to') + rule('way(A, T) and not goes_on(T)', 'end_of(A, T)', 'ends') + relation('goes_on', 'town') + rule('way(T, _)', 'goes_on(T)', 'goes')})
run('Q34', 'a reason goes through the rules in the words of the rules, whatever rules the question leaves out', JUDGE + 'print sMap.Why("big(T) and way(_, T)") else "no"\n',
    ['big(tangier): many people live there (rule big_town)\n  town(name: tangier, people: 950000): TOWN tangier, line 3\n  950000 > 900000\nway('],
    files={'atlas.haro': HEAD + relation('dry', 'town') + rule('town(name: T)', 'dry(T)', 'unasked') + WAYS + relation('big', 'town')
           + 'DEFINE RULE big_town AS (WHEN "town(name: T, people: P) and P > 900000", THEN "big(T)") RATIONALE "many people live there"\n'})

# ---- written after the court first spoke, for protections that no case above asked for
run('Q35', 'a fact of the world that a question does not rest on counts for nothing', JUDGE + 'print Len(sMap.Ask("town(name: T, people: P) and P > 900000"))\nprint Len(sMap.Ask("way(fes, T) and way(fes, T)"))\n', ['2\n2\n'],
    files={'atlas.haro': HEAD + WAYS + relation('seen', 'town') + 'DEFINE WORLD atlas AS (FACTS ["seen(a)", "seen(b)", "seen(c)", "seen(d)"], BUDGET 7) RATIONALE "x"\n'})
ALIVE = 'func Alive\n\txNew = StzEngineLogicNew()\n\tStzEngineLogicFree(xNew)\n\treturn xNew % 4294967296 - 1\nend\n'        # the engine gives a new program the first place that is free
run('Q36', 'what a question works out is given back to the engine, and so are the sentences past the last eight', JUDGE + 'for i = 1 to 20\n\tbHolds = sMap.Holds("way(fes, rabat) and way(rabat, tangier)")\n\ttWhy = sMap.Why("way(fes, rabat) and way(rabat, tangier)") else ""\nend\nprint Alive()\n'
    + 'print Len(sMap.Ask("way(A, B)"))\nprint Alive()\nfor i = 1 to 20\n\tiRows = Len(atlas.Judge(Read("morocco.atlas") + Copy(Char(10), i)).Ask("way(A, B)"))\nend\nprint Alive() < 9\n' + ALIVE, ['0\n3\n1\ntrue\n'])
DONE = {'atlas.haro': HEAD + WAYS + relation('done', '') + rule('way(_, tangier)', 'done', 'all') + relation('never', '') + rule('way(tangier, _)', 'never', 'none')}
run('Q37', 'a relation that takes nothing, in a question and alone', JUDGE + 'print sMap.Holds("done")\nprint sMap.Holds("never")\nprint sMap.Holds("done and not never")\nprint Len(sMap.Ask("town(name: T) and done"))\nprint Len(sMap.Ask("town(name: T) and never"))\n'
    + 'print sMap.Why("never") else "no"\nprint sMap.Why("done and not never") else "no"\n', ['true\nfalse\ntrue\n4\n0\nno\ndone: x (rule all)\n  way(', 'not never: nothing says it holds\n'], files=DONE)
run('Q38', 'questions about different declarations, one after another', JUDGE + 'print Len(sMap.Ask("town(name: T, people: P) and P > 900000"))\nRows(sMap.Ask("road(name: R, km: K) and K > 210"))\nRows(sMap.Ask("way(A, B) and road(from: A, km: K) and K > 210"))\n'
    + 'print Len(sMap.Ask("town(name: T, people: P) and P > 900000"))\n' + ROWS, ['2\n- second|250.5\n- rabat|tangier|250.5\n2\n'])
run('Q39', 'why a declaration is there, when none is', JUDGE + 'print sMap.Why("road(from: zagora, to: _)") else "no such road"\n', ['no such road\n'])
run('Q40', 'a reason that two conditions share is told once', JUDGE + 'print sMap.Why("way(fes, rabat) and way(fes, tangier)") else "no"\n',
    ['way(fes, rabat): a road joins two towns (rule a_road_is_a_way)\n  road(from: fes, to: rabat): ROAD first, line 5\nway(fes, tangier): a way goes on by one more road (rule a_way_goes_on)\n'
     '  way(fes, rabat): shown above\n  road(from: rabat, to: tangier): ROAD second, line 6\n'])

json.dump({'version': '0.109', 'what': 'questions of several conditions, asked of a sentence', 'cases': cases},
          open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(len(cases), 'cases')
