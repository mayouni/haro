# Haro v0.114 -- asking a declaration about all of its sentences

**HARO-ASKDECL-01; doc/PROOF.md 5.4, D81 (b), D160.** A court judges one sentence. Here a program asks a question of the declaration itself, and the answer
holds for every sentence that the declaration admits. The file `pay.haro` says what an agent may pay:

    DEFINE LANGUAGE pay AS (VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".pay") RATIONALE "what an agent may pay"
    DEFINE MENU role AS (WORDS [clerk, manager, director], MESSAGE "unknown role", CODE "ROLE_UNKNOWN") RATIONALE "who approves"
    DEFINE RANGE amount AS (MIN 1, MAX 100000, MESSAGE "out of range", CODE "AMOUNT_RANGE") RATIONALE "what is paid at once"
    DEFINE DECLARATION account AS (VERB "ACCOUNT", SEATS [owner: text, frozen: flag?]) RATIONALE "where money goes"
    DEFINE DECLARATION payment AS (VERB "PAYMENT", SEATS [amount: amount, to: account, approver: role?, note: text?]) RATIONALE "what is paid"

    DEFINE CONSTRAINT large_needs_approval AS (
        ON payment, WHEN "amount > 500 and approver absent", MESSAGE "{name} is over 500 and nobody approves it", CODE "APPROVAL_MISSING"
    ) RATIONALE "a large payment is seen by somebody"
    DEFINE CONSTRAINT clerk_limit AS (
        ON payment, WHEN "amount > 5000 and approver = clerk", MESSAGE "a clerk approves {name}", CODE "CLERK_LIMIT"
    ) RATIONALE "a clerk approves what is small"
    DEFINE CONSTRAINT very_large AS (
        ON payment, WHEN "amount > 20000 and approver absent", MESSAGE "nobody approves {name}", CODE "NOBODY"
    ) RATIONALE "a very large payment is seen by somebody"

A program asks it, before any payment is made:

    load "pay.haro"

    print pay.Never("payment where amount > 500 and approver absent")

    sLimit = pay.Example("payment where amount > 5000") else Raise("nothing is over 5000")
    print sLimit.Text()

    if not pay.Never("payment where to.frozen = yes")
        print "money may go to a frozen account"
    end

    for rFound in pay.Findings()
        print rFound.tCode + " " + rFound.tName + ": " + rFound.tText
    end

It prints:

    true
    DEFINE ACCOUNT account_1 AS (OWNER "owner_1") RATIONALE "an example"
    DEFINE PAYMENT payment_1 AS (AMOUNT 5001, TO account_1, APPROVER manager) RATIONALE "an example"

    money may go to a frozen account
    RULE_COVERED very_large: every payment that the rule very_large speaks of is refused by another rule

Every payment over 500 has somebody who approves it: no sentence of `pay` says otherwise. Two things were not known before they were asked. Money may go to
an account that is frozen, since no rule speaks of it, and the third rule refuses only what the first one refuses.

## What is written

    pay.Example(question)     a sentence of pay that holds what is asked, or none when there is none
    pay.Never(question)       true when there is none, false when there is one
    pay.Findings()            a list: for each rule and each kind that can do nothing, rFound.tCode, rFound.tName and rFound.tText

    question                  kind [ "where" condition ]

The kind is one of the declaration, and the condition is what the WHEN of a CONSTRAINT on that kind may be: the same words, read by the same library.
A bare word on the right of a comparison is that word, and a seat is written `self.seat`, as in a CONSTRAINT.

## The rule

| | what holds | cases |
|---|---|---|
| R1 | `Example` answers a sentence that the court of the language has judged and admitted, and the question holds of a declaration in it. What searches is not believed | A01, A02, F04, the plants `rules-not-asked` and `question-not-asked` |
| R2 | none, and `Never` true, are said of every sentence there is, of any length. They are said only when the types and the rules that read one declaration, and what it refers to, leave nothing | A03, A04, C02 to C05, twin.py |
| R3 | A condition on other declarations (`earlier`, `some`, `unique`, `exists`...) is taken there as true or false, whichever serves, and the same condition is the same each time | D03, E04, H07 |
| R4 | What can be neither shown nor excluded is refused, `NOT_DECIDED`, with the reason. It is never answered as none | A32, D06, D10, F03 |
| R5 | A seat is given the values that stand for all: each that a rule or the question writes, one between each two, one above and one below, one that is none of them, the same number in other digits, the empty text | A06, A08 to A11, A16, A17, A23, A30, A31, A33 |
| R6 | A rule whose SEVERITY is `warning` refuses nothing, so it excludes nothing | A22, H09 |
| R7 | The example is short: it holds what the question needs, what that refers to, what every sentence of the language must have, and a declaration more only where a rule looks for one | A01, D02, D04, D05, D07 |
| R8 | A sentence has one declaration of a name | C11, C12 |
| R9 | `RULE_NEVER_SPEAKS`: no declaration can meet the rule. `RULE_COVERED`: it refuses only what the other rules refuse. `RULE_ALWAYS_SPEAKS`: it speaks of every declaration of its kind. `KIND_REFUSED`: no sentence holds such a declaration. What cannot be told is not listed | H01 to H09 |
| R10 | The same question has the same answer on every machine: what is counted is how many times the rules are asked, and never the time | F07, G07 |
| R11 | Two versions of a declaration are compared by asking the one what the other refuses, rule by rule | F06 |
| R12 | A reference that the declaration holds as a warning (`SEVERITIES`, v0.35) may name nothing, and the sentence is admitted. Such a seat is given names of nothing too; of a list of such references, none is not said | C13, C14, H10 |

## The refusals

| code | what is refused |
|---|---|
| `QUESTION_FORM` | a kind that the language has not, a word other than `where` after it, a condition that could not be the WHEN of a CONSTRAINT on that kind |
| `NOT_DECIDED` | no sentence was found, and it cannot be said that there is none. The reason names the conditions on other declarations, the seat for which no value is known, or what the court refused |
| `QUESTION_TOO_LARGE` | the rules were asked 50,000 times, and the cases are not all gone through |

## Two gaps that every court has, which the questions showed

- In a condition `=` compares two texts. A RANGE of whole numbers admits `05`, and a rule `amount = 5` lets it pass. `amount > 4 and amount < 6` forbids the number in
  every writing (A23; HF-245, HARO-NUMBERTEXT-01).
- A seat of the type `flag` takes any word. `FROZEN true` is admitted, and a rule `frozen = yes` lets it pass. A MENU of the words that are meant refuses any other
  (A33; HF-246, HARO-FLAGWORD-01).

## What it does not do

- It does not read what a court is told outside its declaration: a file of another language that a seat names, the folder of a sentence. Such a seat is given no
  value, and the refusal names it.
- Two seats of different sorts that are compared with each other, a number with a text, are `NOT_DECIDED` where no example is found.
- It says nothing of runs, of what a sentence makes a program do, or of a sequence of sentences. Nothing it prints says that anything is proved (D108).
- On haro v0.103 to v0.113 the libraries answer, and the language is named by a text: `HaroLang("pay").Example(question)`. From v0.114 the name alone is read,
  `pay.Example(question)`.
