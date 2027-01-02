"""Writes v115/fixtures.json: a rule reads a number by what it is worth, and a flag is yes or no (HARO-NUMBERTEXT-01, HARO-NUMBERSIGN-01, HARO-FLAGWORD-01;
HF-245 to HF-247). Written before any code.

  python spike/v115/gen_fixtures.py

Every case is a program that gives sentences to a court and prints what the court said of each, and the declaration beside it. A sentence that a rule speaks of
is refused with the rule's code; the same number in other digits, or with a sign, meets the same rule.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def language(name, *parts):
    return f'DEFINE LANGUAGE {name} AS (\n  VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".{name}"\n) RATIONALE "x"\n' + ''.join(parts)


def kind(name, seats, more=''):
    return f'DEFINE DECLARATION {name} AS (\n  VERB "{name.upper()}", SEATS [{seats}]{more}\n) RATIONALE "x"\n'


def rule(name, on, when, then='', more=''):
    then = f', THEN "{then}"' if then else ''
    return f'DEFINE CONSTRAINT {name} AS (\n  ON {on}, WHEN "{when}"{then},\n  MESSAGE "{on.upper()} {{name}} meets {name} {{other}}", CODE "{name.upper()}"{more}\n) RATIONALE "x"\n'


def menu(name, words):
    return f'DEFINE MENU {name} AS (\n  WORDS [{words}], MESSAGE "unknown {name}", CODE "{name.upper()}_UNKNOWN"\n) RATIONALE "x"\n'


def span(name, low, high):
    return f'DEFINE RANGE {name} AS (\n  MIN {low}, MAX {high}, MESSAGE "out of {name}", CODE "{name.upper()}_RANGE"\n) RATIONALE "x"\n'


ASK = ('func Ask(ptText)\n\ttry\n\t\tHaroLang("acc").Judge(ptText)\n\t\tprint "admitted"\n\tcatch e\n\t\tprint "refused " + e.Code()\n\tend\nend\n')
SAY = ('func Ask(ptText)\n\ttry\n\t\tHaroLang("acc").Judge(ptText)\n\t\tprint "admitted"\n\tcatch e\n\t\tprint e.Message()\n\tend\nend\n')
cases = []


def run(i, what, main, has=(), lacks=(), code=0, files=None, **more):
    f = {'cases.txt': 'x\n', 'main.haro': main}
    f.update(files or {})
    cases.append({'id': i, 'what': what, 'kind': 'run', 'files': f, 'has': list(has), 'lacks': list(lacks), 'exit': code, **more})


def one(clauses, name='a'):
    return f'DEFINE ACCOUNT {name} AS ({clauses}) RATIONALE "x"'


def court(i, what, of, *pairs, say=False, **more):
    """pairs: a sentence, and what the court says of it"""
    main = 'load "acc.haro"\n' + ''.join(f"Ask('{s}')\n" for s, _ in pairs) + (SAY if say else ASK)
    run(i, what, main, [''.join(('admitted' if t == '' else t if say else 'refused ' + t) + '\n' for _, t in pairs)], files={'acc.haro': of}, **more)


# ---- = and != compare what two numbers are worth
MONEY = span('money', -1000, 1000)
SEVEN = language('acc', kind('account', 'size: number?, label: text?, other: number?'), rule('seven', 'account', 'size = 7'))
court('N01', 'the number a rule forbids, as the rule writes it and in other digits', SEVEN,
      (one('SIZE 7'), 'SEVEN'), (one('SIZE 07'), 'SEVEN'), (one('SIZE 007'), 'SEVEN'), (one('SIZE 7.0'), 'SEVEN'), (one('SIZE 07.00'), 'SEVEN'))
court('N02', 'and no other number', SEVEN, (one('SIZE 70'), ''), (one('SIZE 0.7'), ''), (one('SIZE 7.01'), ''), (one('SIZE -7'), ''), (one('SIZE 17'), ''), (one('LABEL "7"'), ''))
court('N03', '!= is the other way round', language('acc', kind('account', 'size: number'), rule('not_seven', 'account', 'size != 7')),
      (one('SIZE 7'), ''), (one('SIZE 07'), ''), (one('SIZE 7.0'), ''), (one('SIZE 8'), 'NOT_SEVEN'), (one('SIZE 70'), 'NOT_SEVEN'), (one('SIZE -7'), 'NOT_SEVEN'))
court('N04', 'a list of numbers that a rule allows, as Minwel and Zaheer write one', language('acc', kind('account', 'size: number'), rule('allowed', 'account', 'not (size = 3 or size = 4 or size = 29)')),
      (one('SIZE 3'), ''), (one('SIZE 03'), ''), (one('SIZE 29.0'), ''), (one('SIZE 5'), 'ALLOWED'), (one('SIZE 30'), 'ALLOWED'))
court('N05', 'nothing and nothing with a sign are one number', language('acc', MONEY, kind('account', 'balance: money'), rule('zero', 'account', 'balance = 0')),
      (one('BALANCE 0'), 'ZERO'), (one('BALANCE 00'), 'ZERO'), (one('BALANCE -0'), 'ZERO'), (one('BALANCE 1'), ''), (one('BALANCE -1'), ''))
court('N06', 'a number with a point, that a rule writes between quotes', language('acc', span('rate', '0.5', '9.5'), kind('account', 'pay: rate'), rule('half', 'account', "pay = '2.5'")),
      (one('PAY 2.5'), 'HALF'), (one('PAY 2.50'), 'HALF'), (one('PAY 02.5'), 'HALF'), (one('PAY 2.05'), ''), (one('PAY 2'), ''))
court('N07', 'two seats of one declaration', language('acc', kind('account', 'size: number, other: number'), rule('same', 'account', 'size = self.other')),
      (one('SIZE 5, OTHER 5'), 'SAME'), (one('SIZE 5, OTHER 05'), 'SAME'), (one('SIZE 5.0, OTHER 5'), 'SAME'), (one('SIZE 5, OTHER -5'), ''), (one('SIZE 5, OTHER 50'), ''))
court('N08', 'a seat of another declaration', language('acc', kind('account', 'size: number, to: account?'), rule('same', 'account', 'to present and to.size = self.size')),
      (one('SIZE 5', 'b') + ' ' + one('SIZE 05, TO b'), 'SAME'), (one('SIZE 6', 'b') + ' ' + one('SIZE 05, TO b'), ''))
court('N09', 'a number and a text that reads as one: what was written as a number is compared as one', language('acc', kind('account', 'size: number, label: text'), rule('same', 'account', 'label = self.size')),
      (one('SIZE 5, LABEL "5"'), 'SAME'), (one('SIZE 5, LABEL "05"'), 'SAME'), (one('SIZE 5, LABEL "five"'), ''), (one('SIZE 5, LABEL ""'), ''))
court('N10', 'two texts are two texts, digits or not: a postcode 05 is not 5', language('acc', kind('account', 'post: text'), rule('five', 'account', 'post = 5')),
      (one('POST "5"'), 'FIVE'), (one('POST "05"'), ''), (one('POST "5.0"'), ''))
court('N11', 'a word is a word', language('acc', menu('role', 'clerk, n05, n5'), kind('account', 'role: role'), rule('five', 'account', 'role = n5')), (one('ROLE n5'), 'FIVE'), (one('ROLE n05'), ''))
court('N12', 'a number longer than any that a program holds', SEVEN, (one('SIZE ' + '0' * 60 + '7'), 'SEVEN'), (one('SIZE 7' + '0' * 60), ''), (one('SIZE 7.' + '0' * 60), 'SEVEN'), (one('SIZE 7.' + '0' * 60 + '1'), ''))
court('N13', 'in a question put to other declarations', language('acc', kind('account', 'size: number'), rule('twice', 'account', 'earlier account where size = this.size')),
      (one('SIZE 5') + ' ' + one('SIZE 05', 'b'), 'TWICE'), (one('SIZE 5') + ' ' + one('SIZE 50', 'b'), ''))

# ---- unique
PORT = language('acc', kind('account', 'port: number?, label: text?'), rule('port_taken', 'account', 'not port unique'), rule('label_taken', 'account', 'not label unique'))
court('U01', 'one port in two writings is one port', PORT, (one('PORT 80') + ' ' + one('PORT 80', 'b'), 'PORT_TAKEN'), (one('PORT 80') + ' ' + one('PORT 080', 'b'), 'PORT_TAKEN'),
      (one('PORT 80.0') + ' ' + one('PORT 80', 'b'), 'PORT_TAKEN'), (one('PORT 80') + ' ' + one('PORT 81', 'b'), ''), (one('PORT 80') + ' ' + one('PORT 8', 'b'), ''))
court('U02', 'the refusal names the one that has it', PORT, (one('PORT 80') + ' ' + one('PORT 080', 'b'), 'Error (PORT_TAKEN) : ACCOUNT b meets port_taken a'), say=True)
court('U03', 'two texts are two texts', PORT, (one('LABEL "80"') + ' ' + one('LABEL "080"', 'b'), ''), (one('LABEL "80"') + ' ' + one('LABEL "80"', 'b'), 'LABEL_TAKEN'))

# ---- < and > read a sign
OVERDRAWN = language('acc', MONEY, kind('account', 'balance: money'), rule('overdrawn', 'account', 'balance < 0'))
court('S01', 'a balance under nothing', OVERDRAWN, (one('BALANCE -5'), 'OVERDRAWN'), (one('BALANCE -1000'), 'OVERDRAWN'), (one('BALANCE -05'), 'OVERDRAWN'), (one('BALANCE 5'), ''), (one('BALANCE 0'), ''), (one('BALANCE -0'), ''))
court('S02', 'a part of one, under nothing', language('acc', span('money', '-9.5', '9.5'), kind('account', 'balance: money'), rule('overdrawn', 'account', 'balance < 0')),
      (one('BALANCE -0.5'), 'OVERDRAWN'), (one('BALANCE 0.5'), ''), (one('BALANCE -0.0'), ''))
court('S03', 'and it is not over what is above it', language('acc', MONEY, kind('account', 'balance: money'), rule('rich', 'account', 'balance > 3'), rule('poor', 'account', 'not balance > 0')),
      (one('BALANCE 5'), 'RICH'), (one('BALANCE -5'), 'POOR'), (one('BALANCE 2'), ''))
court('S04', 'what is no number is neither over nor under', language('acc', kind('account', 'label: text'), rule('small', 'account', 'label < 10 or label > 20')),
      (one('LABEL "-"'), ''), (one('LABEL "- 5"'), ''), (one('LABEL "--5"'), ''), (one('LABEL "5-"'), ''), (one('LABEL "word"'), ''), (one('LABEL "-5"'), 'SMALL'), (one('LABEL "5"'), 'SMALL'), (one('LABEL "15"'), ''))

# ---- a flag is yes or no
FROZEN = language('acc', kind('account', 'owner: text?, frozen: flag?'), rule('is_frozen', 'account', 'frozen = yes'))
court('F01', 'yes and no, and nothing at all', FROZEN, (one('FROZEN yes'), 'IS_FROZEN'), (one('FROZEN no'), ''), (one('OWNER "o"'), ''))
court('F02', 'every other word is refused, so none passes a rule on yes', FROZEN, (one('FROZEN true'), 'FLAG'), (one('FROZEN perhaps'), 'FLAG'), (one('FROZEN on'), 'FLAG'), (one('FROZEN y'), 'FLAG'), (one('FROZEN frozen'), 'FLAG'))
court('F03', 'the refusal says the seat, the declaration, the two words and the one that was written', FROZEN,
      (one('FROZEN true', 'rent'), "Error (FLAG) : FROZEN of ACCOUNT rent is yes or no, not 'true'"), say=True)
court('F04', 'a flag in a list of pairs', language('acc', 'DEFINE FORM switch AS (SEATS [name: name, on: flag]) RATIONALE "x"\n', kind('account', 'set: [switch]')),
      (one('SET [heat: yes, light: no]'), ''), (one('SET [heat: yes, light: off]'), 'FLAG'))
court('F05', 'a flag among the shapes of a UNION', language('acc', 'DEFINE UNION answer AS (OF [flag, text], MESSAGE "a flag or a text", CODE "ANSWER") RATIONALE "x"\n', kind('account', 'set: answer')),
      (one('SET yes'), ''), (one('SET "why"'), ''), (one('SET maybe'), 'FLAG'))
run('F06', 'a MENU named as a type that every language has would be asked of nothing: it is refused', 'load "acc.haro"\nprint "after"\n',
    ["'flag' is a type that every language has, and a seat would take that one: give the MENU another name"], ['after'], code=1,
    files={'acc.haro': language('acc', menu('flag', 'up, down'), kind('account', 'set: flag'))})
run('F07', 'and so is a RANGE named number', 'load "acc.haro"\nprint "after"\n', ["'number' is a type that every language has", 'give the RANGE another name'], ['after'], code=1,
    files={'acc.haro': language('acc', span('number', 1, 9), kind('account', 'set: number'))})

# ---- a question about the declaration is answered by the same rules
run('Q01', 'no account whose flag is neither yes nor no', 'load "acc.haro"\nprint HaroLang("acc").Never("account where frozen present and frozen != yes and frozen != no")\n', ['true\n'], files={'acc.haro': FROZEN})
run('Q02', 'no account of the number that is forbidden, in any writing', 'load "acc.haro"\nprint HaroLang("acc").Never("account where size > 6 and size < 8")\n'
    'print HaroLang("acc").Never("account where size > 7 and size < 9")\n', ['true\nfalse\n'],
    files={'acc.haro': language('acc', span('whole', 0, 100), kind('account', 'size: whole'), rule('seven', 'account', 'size = 7'))})
run('Q03', 'an account under nothing, where no rule forbids one', 'load "acc.haro"\nsIt = HaroLang("acc").Example("account where balance < 0") else Raise("none")\nprint sIt.Text()\n', ['BALANCE -'],
    files={'acc.haro': language('acc', MONEY, kind('account', 'balance: money'))})
run('Q04', 'and a rule on what is under nothing is not a dead one', 'load "acc.haro"\nfor rOne in HaroLang("acc").Findings()\n\tprint rOne.tCode + " " + rOne.tName\nend\nprint "that is all"\n'
    'print HaroLang("acc").Never("account where balance < 0")\n', ['that is all\ntrue\n'], ['RULE_'], files={'acc.haro': OVERDRAWN})
run('Q05', 'a rule on a word that no flag is can do nothing', 'load "acc.haro"\nfor rOne in HaroLang("acc").Findings()\n\tprint rOne.tCode + " " + rOne.tName\nend\n', ['RULE_NEVER_SPEAKS is_true\n'],
    files={'acc.haro': language('acc', kind('account', 'frozen: flag'), rule('is_true', 'account', 'frozen = true'))})

run('Q06', 'a number between two that are both under nothing', 'load "acc.haro"\nsIt = HaroLang("acc").Example("account where balance != \'-9.5\' and balance != \'-9\'") else Raise("none")\nprint sIt.Text()\n', ['BALANCE -9.'],
    files={'acc.haro': language('acc', span('money', '-9.5', '-9'), kind('account', 'balance: money'))})
run('Q07', 'one under every number that is written', 'load "acc.haro"\nsIt = HaroLang("acc").Example("account where balance < 0 and balance != \'-5\'") else Raise("none")\nprint sIt.Text()\n', ['BALANCE -6'],
    files={'acc.haro': language('acc', kind('account', 'balance: number'))})
run('Q08', 'and two of them, where no two may be the same', 'load "acc.haro"\nsIt = HaroLang("acc").Example("account where balance < 0 and earlier account where balance < 0") else Raise("none")\nprint sIt.Text()\n', ['BALANCE -2', 'BALANCE -1'],
    files={'acc.haro': language('acc', kind('account', 'balance: number'), rule('taken', 'account', 'not balance unique'))})

# ---- the grammar a language model is held to writes the two words, and no third
def grammar(i, what, of, has=(), lacks=(), accepts=(), rejects=()):
    cases.append({'id': i, 'what': what, 'kind': 'grammar', 'files': {'cases.txt': 'x\n', 'acc.haro': of}, 'has': list(has), 'lacks': list(lacks), 'accepts': list(accepts), 'rejects': list(rejects)})


grammar('G01', 'a flag is written yes or no', FROZEN, ['clause_ACCOUNT ::= "OWNER" sp string | "FROZEN" sp flag', 'flag ::= "yes" | "no"'],
        accepts=[one('FROZEN yes'), one('OWNER "o", FROZEN no')], rejects=[one('FROZEN true'), one('FROZEN perhaps'), one('FROZEN yesterday'), one('FROZEN')])
grammar('G02', 'a flag among the shapes of a UNION', language('acc', 'DEFINE UNION answer AS (OF [flag, text], MESSAGE "a flag or a text", CODE "ANSWER") RATIONALE "x"\n', kind('account', 'set: answer')),
        ['clause_ACCOUNT ::= "SET" sp (flag | string)', 'flag ::= "yes" | "no"'], accepts=[one('SET yes'), one('SET "why"')], rejects=[one('SET maybe')])
grammar('G03', 'a language with no flag has the grammar that it had', SEVEN, ['clause_ACCOUNT ::= "SIZE" sp number | "LABEL" sp string | "OTHER" sp number'], ['flag'])

# ---- Haro's own doors: a flag that says no says no
DOOR = 'load "doors.haro"\n'
DOORS = 'func Door(ptText)\n\ttry\n\t\tdoors.Judge(ptText)\n\t\tprint "admitted"\n\tcatch e\n\t\tprint "refused " + e.Code()\n\tend\nend\n'


def doors(i, what, *pairs, **more):
    run(i, what, DOOR + ''.join(f"Door('{s}')\n" for s, _ in pairs) + DOORS, [''.join(('admitted' if t == '' else 'refused ' + t) + '\n' for _, t in pairs)], **more)


doors('D01', 'a root that is not anywhere, and names no folder, stands nowhere', ('DEFINE ROOT data AS (ANYWHERE yes) RATIONALE "x"', ''), ('DEFINE ROOT data AS (ANYWHERE no) RATIONALE "x"', 'ROOT_NOWHERE'),
      ('DEFINE ROOT data AS (ANYWHERE true) RATIONALE "x"', 'FLAG'))
doors('D02', 'a root that is not anywhere, in a folder, is a root in a folder', ('DEFINE ROOT data AS (AT "data", ANYWHERE no, ALLOWS [read, write]) RATIONALE "x"', ''),
      ('DEFINE ROOT data AS (AT "data", ANYWHERE yes) RATIONALE "x"', 'ROOT_TWICE'))
doors('D03', 'a command that is not this haro runs what it names', ('DEFINE COMMAND c AS (ITSELF yes) RATIONALE "x"', ''), ('DEFINE COMMAND c AS (ITSELF no) RATIONALE "x"', 'COMMAND_NOTHING'),
      ('DEFINE COMMAND c AS (ITSELF no, RUNS "git") RATIONALE "x"', ''), ('DEFINE COMMAND c AS (ITSELF yes, RUNS "git") RATIONALE "x"', 'COMMAND_TWICE'))

doors('D04', 'nor does a flag that says no give a root a second place', ('DEFINE ROOT data AS (VARIABLE "HOME", ANYWHERE no) RATIONALE "x"', ''), ('DEFINE ROOT data AS (VARIABLE "HOME", ANYWHERE yes) RATIONALE "x"', 'ROOT_TWICE'),
      ('DEFINE ROOT data AS (ARGUMENT 1, ANYWHERE no) RATIONALE "x"', ''), ('DEFINE ROOT data AS (ARGUMENT 1, ANYWHERE yes) RATIONALE "x"', 'ROOT_TWICE'))

def step(more):
    return ('DEFINE WORKFLOW w AS (DEFINITION_VERSION "0.1.0", ZQL "x/app.zql", SURFACES "x.face", CALENDAR c, CALENDAR_VERSION "1", LOCALE fr) RATIONALE "x" '
            f'DEFINE INVOCATION go AS (INVOKES do_it{more}, ON_COMMITTED fini, ON_REJECTED fini, ON_HELD fini) RATIONALE "x" DEFINE TERMINAL fini AS (OUTCOME success) RATIONALE "x"')


STEPS = [(step(''), 'C3'), (step(', IRREVERSIBLE yes'), ''), (step(', IRREVERSIBLE no'), 'C3'), (step(', COMPENSATED_BY undo_it'), ''), (step(', COMPENSATED_BY undo_it, IRREVERSIBLE no'), ''),
         (step(', COMPENSATED_BY undo_it, IRREVERSIBLE yes'), 'C3')]
run('D05', 'a step of a workflow that says it is not irreversible must say what takes it back', 'load "f.haro"\n' + ''.join(f"Door('{s}')\n" for s, _ in STEPS) + DOORS.replace('doors.Judge', 'f.Judge'),
    [''.join(('admitted' if t == '' else 'refused ' + t) + '\n' for _, t in STEPS)], files={'v13/fixtures.json': 'x\n'}, own={'f.haro': 'f_v13.haro'})

json.dump({'rung': 'v0.115', 'id': 'HARO-NUMBERTEXT-01, HARO-NUMBERSIGN-01, HARO-FLAGWORD-01', 'written': 'before any code of the rung, but those that SPIKE.md names', 'cases': cases},
          open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), indent=1, ensure_ascii=False)
print(len(cases), 'cases')
