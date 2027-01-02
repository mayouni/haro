"""Writes v114/fixtures.json: what a program is answered when it asks a declaration about every sentence it admits (HARO-ASKDECL-01; doc/PROOF.md 5.4, D81 (b)).
Written before any code.

  python spike/v114/gen_fixtures.py

A question is a kind, or a kind and a condition, `payment where amount > 500 and approver absent`: the ON and the WHEN of a CONSTRAINT, in the same words.
`Example` answers a sentence that the language admits and that holds such a declaration, or none when no sentence does; `Never` answers true or false;
`Findings` says which rules and kinds of the declaration can do nothing. Every case is a program and the files beside it. The values an example holds
are pinned where the first one that serves is the only natural one, and the questions are made so that most have one shape of answer, or none.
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
    return f'DEFINE CONSTRAINT {name} AS (\n  ON {on}, WHEN "{when}"{then},\n  MESSAGE "{on.upper()} {{name}} meets {name}", CODE "{name.upper()}"{more}\n) RATIONALE "x"\n'


def menu(name, words):
    return f'DEFINE MENU {name} AS (\n  WORDS [{words}], MESSAGE "unknown {name}", CODE "{name.upper()}_UNKNOWN"\n) RATIONALE "x"\n'


def span(name, low, high):
    return f'DEFINE RANGE {name} AS (\n  MIN {low}, MAX {high}, MESSAGE "out of {name}", CODE "{name.upper()}_RANGE"\n) RATIONALE "x"\n'


ROLE = menu('role', 'clerk, manager, director')
AMOUNT = span('amount', 1, 100000)
ACCOUNT = kind('account', 'owner: text, frozen: flag?')
PAYMENT = kind('payment', 'amount: amount, to: account, approver: role?, note: text?')
LARGE = rule('large_needs_approval', 'payment', 'amount > 500 and approver absent')
CLERK = rule('clerk_limit', 'payment', 'amount > 5000 and approver = clerk')
PAY = language('pay', ROLE, AMOUNT, ACCOUNT, PAYMENT, LARGE, CLERK)

LOAD = 'load "pay.haro"\n'
SHOW = ('func Show(ptQuestion)\n\txIt = pay.Example(ptQuestion) else ""\n\tif IsString(xIt)\n\t\tprint "no sentence"\n\t\treturn\n\tend\n'
        '\tprint xIt.Text()\n\tif pay.Judge(xIt.Text()).Text() = xIt.Text() print "admitted: true" end\nend\n')
CODE = 'func CodeOf(ptQuestion)\n\ttry\n\t\tpay.Example(ptQuestion) else ""\n\t\treturn "answered"\n\tcatch e\n\t\treturn e.Code()\n\tend\nend\n'
LIST = 'for rOne in pay.Findings()\n\tprint "- " + rOne.tCode + " " + rOne.tName\nend\nprint "that is all"\n'

cases = []


def run(i, what, main, has=(), lacks=(), code=0, of=PAY, files=None, **more):
    f = {'pay.haro': of, 'cases.txt': 'x\n', 'main.haro': main}
    f.update(files or {})
    cases.append({'id': i, 'what': what, 'kind': 'run', 'files': f, 'has': list(has), 'lacks': list(lacks), 'exit': code, **more})


def asks(i, what, question, has=(), lacks=(), of=PAY, **more):
    """one question, and a sentence that is admitted"""
    run(i, what, LOAD + f'Show("{question}")\n' + SHOW, ['admitted: true\n', *has], ['no sentence', *lacks], of=of, **more)


def none(i, what, question, of=PAY, **more):
    run(i, what, LOAD + f'Show("{question}")\n' + SHOW, ['no sentence\n'], ['DEFINE'], of=of, **more)


def code(i, what, question, expected, has=(), of=PAY, **more):
    run(i, what, LOAD + f'print CodeOf("{question}")\npay.Example("{question}") else ""\n' + CODE, [expected + '\n', 'Error (' + expected + ')', *has], code=1, of=of, **more)


# ---- one declaration, its seats and the rules that look at it alone
asks('A01', 'a kind alone: the shortest sentence that holds one, and what it refers to', 'payment',
     ['DEFINE ACCOUNT account_1 AS (OWNER "owner_1") RATIONALE "an example"\nDEFINE PAYMENT payment_1 AS (AMOUNT 1, TO account_1) RATIONALE "an example"\n'])
asks('A02', 'the first amount over 500 is 501, and the rule asks for somebody who approves', 'payment where amount > 500', ['AMOUNT 501,', 'APPROVER clerk'])
none('A03', 'what a rule refuses is in no sentence', 'payment where amount > 500 and approver absent')
none('A04', 'nor what the other refuses', 'payment where amount > 5000 and approver = clerk')
asks('A05', 'over 5000 the two rules leave a manager', 'payment where amount > 5000', ['AMOUNT 5001,', 'APPROVER manager'])
asks('A06', 'the last amount of the RANGE', 'payment where amount > 99999', ['AMOUNT 100000,'])
none('A07', 'and nothing above it', 'payment where amount > 100000')
asks('A08', 'between two numbers', 'payment where amount > 5 and amount < 7', ['AMOUNT 6,'])
none('A09', 'there is no whole amount between two that follow each other', 'payment where amount > 5 and amount < 6')
asks('A10', 'and there is one where the RANGE takes a point', 'payment where amount > 5 and amount < 6', ['AMOUNT 5.5,'],
     of=PAY.replace('MIN 1, MAX 100000', 'MIN 0.5, MAX 100000'))
ROOM = language('pay', kind('room', 'places: number, name_of: name?'))
asks('A11', 'a number that no RANGE bounds', 'room where places > 5 and places < 6', ['PLACES 5.5'], of=ROOM)
none('A12', 'a MENU whose every word is refused', 'payment where approver present and approver != clerk and approver != manager and approver != director')
asks('A13', 'not equal, asked of what is absent, holds with not', 'payment where not approver = clerk and approver absent', ['AMOUNT 1,'], ['APPROVER'])
none('A14', 'a comparison of what is absent does not hold', 'payment where approver != clerk and approver absent')
asks('A15', 'a text that the question writes', "payment where note = 'urgent'", ['NOTE "urgent"'])
asks('A16', 'a text that is another one', "payment where note != 'urgent'", ['NOTE "note_1"'])
asks('A17', 'the empty text is written, and is neither equal to another nor different from it', "payment where note present and not note = 'x' and not note != 'x'", ['NOTE ""'])
asks('A18', 'a name that is written', 'room where name_of = hall', ['NAME_OF hall'], of=ROOM)
asks('A19', 'the name of the declaration itself', 'payment where self = rent', ['DEFINE PAYMENT rent AS'])
THEN = language('pay', ROLE, AMOUNT, ACCOUNT, PAYMENT, rule('large', 'payment', 'amount > 500', 'approver present and approver != clerk'))
none('A20', 'a rule that says what must hold then', 'payment where amount > 500 and approver = clerk', of=THEN)
asks('A21', 'and an example that holds it', 'payment where amount > 500', ['APPROVER manager'], of=THEN)
WARN = PAY.replace('CODE "LARGE_NEEDS_APPROVAL"', 'CODE "LARGE_NEEDS_APPROVAL", SEVERITY warning')
run('A22', 'a rule that only warns refuses nothing: the example is admitted, with its warning', LOAD
    + 'xIt = pay.Example("payment where amount > 500 and approver absent") else Raise("no sentence")\nprint xIt.Text()\nprint Len(xIt.Warnings())\n', ['AMOUNT 501,', '\n1\n'], of=WARN)
asks('A23', 'a number written 05 is not the text 5, and a rule that says amount = 5 lets it pass (HF-245)', 'payment where not amount = 5 and not amount > 5 and not amount < 5', ['AMOUNT 05,'])
none('A24', 'or and not, in a question and in a rule', 'payment where not (amount < 6 or not amount < 5001 or approver present)', of=language(
    'pay', ROLE, AMOUNT, ACCOUNT, PAYMENT, rule('small', 'payment', 'not (amount < 6 or approver present)')))
SELF = language('pay', ACCOUNT, kind('transfer', 'from: account, to: account, memo: text?'), rule('other_account', 'transfer', 'self.from = self.to'))
none('A25', 'two seats compared with each other', 'transfer where self.from = self.to', of=SELF)
asks('A26', 'so a transfer has two accounts', 'transfer', ['FROM account_1, TO account_2', 'DEFINE ACCOUNT account_2'], of=SELF)
asks('A27', 'a seat compared with the name of its declaration', 'transfer where memo = self', ['DEFINE TRANSFER transfer_1 AS', 'MEMO "transfer_1"'], of=SELF)
asks('A29', 'a text that is the text of another seat', 'transfer where self.memo = self.from', ['FROM account_1', 'MEMO "account_1"'], of=SELF)

asks('A30', 'a RANGE that begins far from nothing, and no rule that says a number', 'room', ['PLACES 50'], of=language('pay', span('places', 50, 60), kind('room', 'places: places')))
asks('A31', 'more than any number that is written, where nothing bounds it', 'room where places > 5', ['PLACES 6'], of=ROOM)

code('A32', 'a number compared with a text: the values that are tried do not stand for all, and none is not said', 'room where label = self.places', 'NOT_DECIDED',
     of=language('pay', kind('room', 'places: number, label: text')))

asks('A33', 'a flag takes any word, and a rule that says = yes lets another pass (HF-246)', 'account where frozen present and frozen != yes and frozen != no', ['FROZEN frozen_1'])

# ---- lists
FORMS = 'DEFINE FORM person AS (SEATS [called: name]) RATIONALE "x"\nDEFINE FORM line AS (SEATS [said: text]) RATIONALE "x"\n'
TEAM = language('pay', ROLE, FORMS, kind('team', 'members: [person], roles: [role]?, notes: [line]?'), rule('somebody', 'team', 'members empty'), rule('once', 'team', 'not members distinct'))
asks('B01', 'a list that a rule wants to hold something', 'team where members nonempty', ['MEMBERS [members_1]'], of=TEAM)
asks('B02', 'a list that holds two names', 'team where members contains amina and members contains brahim', ['MEMBERS [amina, brahim]'], of=TEAM)
none('B03', 'an empty list is refused', 'team where members empty', of=TEAM)
none('B04', 'and a list that says a name twice', 'team where not members distinct', of=TEAM)
none('B05', 'a list of words of a MENU that holds none of them and is not empty',
     'team where roles nonempty and not roles contains clerk and not roles contains manager and not roles contains director', of=TEAM)
asks('B06', 'and is empty', 'team where roles present and not roles contains clerk and not roles contains manager and not roles contains director', ['ROLES []'], of=TEAM)
asks('B07', 'a word twice, where no rule forbids it', 'team where not roles distinct', ['ROLES [clerk, clerk]'], of=TEAM)
asks('B08', 'a list of texts', "team where notes contains 'late' and not notes contains 'early'", ['NOTES ["late"]'], of=TEAM)

asks('B09', 'a list is left out as what is optional is: a court asks for no list', 'team where members absent', ['DEFINE TEAM team_1 AS ()'], of=TEAM)

asks('B10', 'the words that a rule asks for in a list of a MENU', 'team where roles contains director', ['ROLES [manager, director]'],
     of=TEAM + rule('with_a_manager', 'team', 'roles contains director and not roles contains manager'))

asks('B11', 'a name twice, where a rule wants what differs to be refused', 'team where members contains amina', ['MEMBERS [amina, amina]'],
     of=language('pay', FORMS, kind('team', 'members: [person]'), rule('alike', 'team', 'members distinct')))

# ---- what a reference leads to
asks('C01', 'an account with the name that the question writes', 'payment where to = treasury', ['DEFINE ACCOUNT treasury AS', 'TO treasury'])
FROZEN = language('pay', ROLE, AMOUNT, ACCOUNT, PAYMENT, rule('not_to_a_frozen_one', 'payment', 'to.frozen = yes and amount > 100'))
none('C02', 'a rule that follows a reference', 'payment where to.frozen = yes and amount > 500', of=FROZEN)
asks('C03', 'and what it leaves', 'payment where to.frozen = yes and amount > 10', ['AMOUNT 11,', 'FROZEN yes'], of=FROZEN)
none('C04', 'one account has one owner, whichever way it is asked', "payment where to.owner = 'amina' and to.owner = 'brahim'", of=FROZEN)
OWNED = language('pay', ROLE, AMOUNT, ACCOUNT, PAYMENT, rule('named', 'account', "owner != 'amina' and owner != 'brahim'"))
none('C05', 'the rules of what is referred to count too', "payment where to.owner = 'carole'", of=OWNED)
VIA = language('pay', AMOUNT, ACCOUNT, kind('payment', 'amount: amount, via: account?'), rule('careful', 'payment', 'via.frozen = yes or amount > 10'))
asks('C06', 'a rule that reads through a reference that is absent says nothing, whatever else it says', 'payment where amount > 10 and via absent', ['AMOUNT 11)'], of=VIA)
none('C07', 'and it speaks when the reference is there', 'payment where amount > 10 and via present', of=VIA)
CHAIN = language('pay', kind('step', 'next: step?, rank: number'), rule('rising', 'step', 'next.rank < 10'))
asks('C08', 'three steps, one after the other', 'step where next.next.rank = 12 and rank = 3', ['RANK 12', 'RANK 3'], of=CHAIN)
none('C09', 'the rule is asked of each of them', 'step where next.next.rank = 5', of=CHAIN)
asks('C10', 'a step may be its own next one', 'step where self.next = self', ['NEXT step_1'], of=language('pay', kind('step', 'next: step?, rank: number')))

asks('C11', 'an account that has the name a payment would be given: a name is of one declaration in a sentence, and the payment has another', 'payment where to = payment_1',
     ['DEFINE ACCOUNT payment_1 AS', 'DEFINE PAYMENT payment_2 AS', 'TO payment_1'])
LOOSE = language('pay', ACCOUNT, kind('payment', 'to: account', ', SEVERITIES [to: warning]'), rule('one', 'account', 'frozen absent'), rule('other', 'account', 'frozen present'))
run('C13', 'a reference that the declaration holds as a warning may name nothing, and no account can be', LOAD + 'sIt = pay.Example("payment") else Raise("none")\nprint sIt.Text()\n'
    'print Len(sIt.Warnings())\n', ['DEFINE PAYMENT payment_1 AS (TO to_1)', '\n1\n'], ['ACCOUNT'], of=LOOSE)
LOOSE_LIST = language('pay', ACCOUNT, kind('payment', 'to: [account]', ', SEVERITIES [to: warning]'), rule('one', 'account', 'frozen absent'), rule('other', 'account', 'frozen present'))
code('C14', 'nor is none said of a list of such references: what is not built is refused', 'payment where to contains rent', 'NOT_DECIDED', ['to contains rent'], of=LOOSE_LIST)
none('C12', 'and no payment has the name of the account that it is to', 'payment where self = rent and to = rent')

# ---- what other declarations say
asks('D01', 'another declaration that the question asks for', 'payment where some account where frozen = yes', ['FROZEN yes'])
asks('D02', 'a payment after a large one', 'payment where earlier payment where amount > 500', ['AMOUNT 501,', 'APPROVER clerk'], count={'DEFINE PAYMENT': 2})
ONCE = language('pay', AMOUNT, ACCOUNT, kind('payment', 'amount: amount, note: text?'), rule('note_once', 'payment', 'not note unique'))
none('D03', 'what a rule says of all the declarations together, asked as it says it', 'payment where not note unique', of=ONCE)
asks('D04', 'and two payments with one note, where none forbids it', 'payment where not note unique', ['NOTE "note_1"'], of=ONCE.replace(rule('note_once', 'payment', 'not note unique'), ''),
     count={'DEFINE PAYMENT': 2, 'NOTE "note_1"': 2})
asks('D05', 'nobody else', 'account where not exists payment', ['DEFINE ACCOUNT account_1'], ['DEFINE PAYMENT'])
code('D06', 'two conditions on other declarations that cannot both hold: no sentence is found, and none is not said', 'payment where (some account where frozen = yes) and not exists account',
     'NOT_DECIDED', ['some account where frozen = yes', 'exists account'])
WORLD = language('pay', kind('bank', 'country: name'), ACCOUNT, kind('payment', 'to: account'), rule('home', 'payment', 'bank.country = nowhere'),
                 'DEFINE WORLD pay AS (ONE [bank], FIRST bank) RATIONALE "x"\n')
asks('D07', 'the declaration that every sentence has, and has first', 'payment', ['DEFINE BANK bank_1 AS (COUNTRY country_1) RATIONALE "an example"\nDEFINE ACCOUNT'], of=WORLD, count={'DEFINE BANK': 1})
asks('D08', 'and what a rule reads of it', 'payment where bank.country = niger', ['COUNTRY niger'], of=WORLD)
none('D09', 'which it refuses', 'payment where bank.country = nowhere', of=WORLD)
code('D10', 'a second one is in no sentence, and the WORLD is not what the question is answered from', 'bank where earlier bank', 'NOT_DECIDED', ['earlier bank'], of=WORLD)

asks('D11', 'a rule that reads through a reference that is absent, beside an earlier declaration, says nothing either', 'payment where amount > 10 and via absent', ['AMOUNT 11)'],
     of=language('pay', AMOUNT, ACCOUNT, kind('payment', 'amount: amount, via: account?, note: text?'),
                 rule('careful', 'payment', '(earlier payment where note = this.via.owner) or amount > 10')), count={'DEFINE PAYMENT': 2})

# ---- the other types of a seat
NAMED = language('pay', menu('day', 'monday, tuesday'), kind('shift', 'hours: number', ', NAMES day'), rule('short_monday', 'shift', 'self = monday and hours > 4'))
asks('E01', 'a name that is a word of a MENU', 'shift where hours > 4', ['DEFINE SHIFT tuesday AS (HOURS 5)'], of=NAMED)
none('E02', 'and no other', 'shift where self != monday and self != tuesday', of=NAMED)
NET = language('pay', 'DEFINE FORMAT address AS (SHAPE ipv4, MESSAGE "no address", CODE "NO_ADDRESS") RATIONALE "x"\n', kind('host', 'at: address, back: address?'),
               rule('inside', 'host', "not at within '10.9.0.0/16'"))
asks('E03', 'a text of a FORMAT, inside a net', 'host', ['AT "10.9.'], of=NET)
none('E04', 'a rule about a net, asked as it says it', "host where not at within '10.9.0.0/16'", of=NET)
asks('E05', 'an address that is another one', "host where back != '10.9.0.1'", ['BACK "'], of=NET)
EITHER = language('pay', ROLE, ACCOUNT, 'DEFINE UNION payee AS (OF [account, text]) RATIONALE "x"\n', kind('payment', 'to: payee'))
asks('E06', 'a seat of several types', 'payment', ['DEFINE PAYMENT payment_1 AS (TO '], of=EITHER)

none('E07', 'nor one that the MENU has not', 'shift where self = sunday', of=NAMED)

# ---- what a program is told
run('F01', 'Never answers true and false', LOAD + 'print pay.Never("payment where amount > 500 and approver absent")\nprint pay.Never("payment where amount > 500")\n', ['true\nfalse\n'])
run('F02', 'a policy is checked before it is used', LOAD + 'if not pay.Never("payment where amount > 5000 and approver = clerk") Raise("a clerk approves too much") end\nprint "the policy holds"\n',
    ['the policy holds\n'])
run('F03', 'Never does not guess either', LOAD + 'pay.Never("payment where (some account where frozen = yes) and not exists account")\n', ['Error (NOT_DECIDED)'], code=1)
run('F04', 'an example is a sentence as any other: it is asked what holds, and another is judged after it', LOAD
    + 'sBefore = pay.Judge(Read("day.pay"))\nxIt = pay.Example("payment where amount > 5000") else Raise("no sentence")\nprint xIt.Holds("payment(amount: 5001, approver: manager)")\n'
    + 'print sBefore.Holds("payment(amount: 40)")\nprint pay.Judge(Read("day.pay")).Text() = sBefore.Text()\nprint xIt.Language() + " " + xIt.Version()\n', ['true\ntrue\ntrue\npay 1.0\n'],
    files={'day.pay': 'DEFINE ACCOUNT a AS (OWNER "a") RATIONALE "x"\nDEFINE PAYMENT p AS (AMOUNT 40, TO a) RATIONALE "x"\n'})
run('F05', 'two languages in one program, each asked of its own', LOAD + 'load "team/team.haro"\nprint pay.Never("payment where amount > 100000")\nprint team.Never("team where members empty")\n'
    + 'print pay.Never("payment where amount > 99999")\n', ['true\ntrue\nfalse\n'], files={'team/team.haro': TEAM.replace('LANGUAGE pay', 'LANGUAGE team').replace('".pay"', '".team"'), 'team/cases.txt': 'x\n'})
OLD = PAY.replace('amount > 5000 and approver = clerk', 'amount > 1000 and approver = clerk')
run('F06', 'what a second version admits that the first refused: the rule of the first, asked of the second', LOAD + 'load "old/old.haro"\n'
    + 'tWas = "payment where amount > 1000 and approver = clerk"\nprint old.Never(tWas)\nxIt = pay.Example(tWas) else Raise("no sentence")\nprint xIt.Text()\n', ['true\n', 'AMOUNT 1001,', 'APPROVER clerk'],
    files={'old/old.haro': OLD.replace('LANGUAGE pay', 'LANGUAGE old').replace('".pay"', '".old"'), 'old/cases.txt': 'x\n'})
run('F07', 'the same question has the same answer', LOAD + 'xOne = pay.Example("payment where amount > 700") else Raise("x")\nxTwo = pay.Example("payment where amount > 700") else Raise("x")\nprint xOne.Text() = xTwo.Text()\n',
    ['true\n'])
run('F08', 'haro check finds nothing wrong in a program that asks', LOAD + 'if pay.Never("payment where amount > 7") print "never" end\nShow("payment")\n' + SHOW + LIST, ['0 error'], check=True)

# ---- what is refused
code('G01', 'a kind that the language has not', 'invoice where amount > 5', 'QUESTION_FORM', ['invoice', 'account, payment'])
code('G02', 'a seat that the kind has not', 'payment where colour = red', 'QUESTION_FORM', ["no seat 'colour' on payment"])
code('G03', 'a question that is not a kind and a condition', 'payment with amount > 5', 'QUESTION_FORM', ['payment where'])
code('G04', 'a condition that is not one', 'payment where amount >', 'QUESTION_FORM')
code('G05', 'nothing at all', '', 'QUESTION_FORM', ['and nothing is asked'])
code('G06', 'where, and nothing after it', 'payment where', 'QUESTION_FORM', ['no condition comes after where'])
WIDE = language('pay', kind('grid', ', '.join(f's{i}: name?' for i in range(1, 15))),
                *[rule(f'r{i}_{j}', 'grid', f'self.s{i} = self.s{j}') for i in range(1, 15) for j in range(i + 1, 15)],
                rule('few', 'grid', ' or '.join(f'(s{i} present and s{i} != a and s{i} != b and s{i} != c and s{i} != d and s{i} != e and s{i} != f and s{i} != g and s{i} != h and s{i} != i and s{i} != j and s{i} != k and s{i} != l and s{i} != m)'
                                                for i in range(1, 15))))
code('G07', 'a question whose cases are too many to be gone through is not answered, and says so', 'grid where ' + ' and '.join(f's{i} present' for i in range(1, 15)), 'QUESTION_TOO_LARGE', of=WIDE)

# ---- what the rules and the kinds of a declaration can do
run('H01', 'a declaration whose every rule has something to refuse', LOAD + LIST, ['that is all\n'], ['- '])
DEAD = rule('never_met', 'payment', 'amount > 200000 and approver absent')
run('H02', 'a rule that no payment can meet, since the RANGE stops before it', LOAD + LIST, ['- RULE_NEVER_SPEAKS never_met\nthat is all\n'], of=PAY + DEAD)
COVER = rule('very_large', 'payment', 'amount > 5000 and approver absent')
run('H03', 'a rule that refuses only what another refuses already', LOAD + LIST, ['- RULE_COVERED very_large\nthat is all\n'], of=PAY + COVER)
ALWAYS = rule('always', 'account', 'owner present')
run('H04', 'a rule that refuses every account, and so there is no payment either', LOAD + LIST, ['- RULE_ALWAYS_SPEAKS always\n', '- KIND_REFUSED account\n', '- KIND_REFUSED payment\n'], of=PAY + ALWAYS)
AGAINST = rule('one', 'account', 'frozen absent') + rule('other', 'account', 'frozen present')
run('H05', 'two rules that leave nothing between them', LOAD + LIST, ['- KIND_REFUSED account\n', '- KIND_REFUSED payment\n'], ['RULE_'], of=PAY + AGAINST)
run('H06', 'each finding says what it is in a sentence', LOAD + 'for rOne in pay.Findings()\n\tprint rOne.tText\nend\n', ['never_met', 'payment'], of=PAY + DEAD)
run('H07', 'what cannot be told is not listed', LOAD + LIST, ['that is all\n'], ['- '], of=PAY + rule('crossed', 'payment', '(some account where frozen = yes) and not exists account'))
run('H08', 'a rule that only warns, about what another refuses', LOAD + LIST, ['- RULE_COVERED very_large\nthat is all\n'], of=PAY + COVER.replace('CODE "VERY_LARGE"', 'CODE "VERY_LARGE", SEVERITY warning'))
run('H09', 'and a rule that refuses is not covered by one that only warns', LOAD + LIST, ['that is all\n'], ['- '],
    of=PAY + COVER.replace('5000', '400000') .replace('amount > 400000', 'amount = 7') + rule('warned', 'payment', 'amount = 7').replace('CODE "WARNED"', 'CODE "WARNED", SEVERITY warning'))

run('H10', 'an account that cannot be takes no payment with it, where the reference is held as a warning', LOAD + LIST, ['- KIND_REFUSED account\nthat is all\n'], of=LOOSE)

cases = [c for c in cases if c]
json.dump({'rung': 'v0.114', 'id': 'HARO-ASKDECL-01', 'written': 'before any code of the rung, but those that SPIKE.md names', 'cases': cases},
          open(os.path.join(HERE, 'fixtures.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
print(len(cases), 'cases')
