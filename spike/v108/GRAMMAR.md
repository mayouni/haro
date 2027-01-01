# Haro v0.108 -- facts and rules

**HARO-RULES-01; D99, D154.** A language already says which declarations a sentence may make. It can now say what follows from them, and a program
asks:

    DEFINE LANGUAGE atlas AS (VERSION "1.0", GRAMMAR "1.0", COURT "cases.txt", EXTENSION ".atlas") RATIONALE "Towns, and the roads between them"
    DEFINE DECLARATION town AS (VERB "TOWN", SEATS [people: number?]) RATIONALE "A place where people live"
    DEFINE DECLARATION road AS (VERB "ROAD", SEATS [from: town, to: town, km: number?]) RATIONALE "A road is driven one way"

    DEFINE RELATION way AS (OF [from, to]) RATIONALE "One can drive from a town to another"

    DEFINE RULE a_road_is_a_way AS (
      WHEN "road(from: Here, to: There)", THEN "way(Here, There)"
    ) RATIONALE "a road joins two towns"

    DEFINE RULE a_way_goes_on AS (
      WHEN "way(Here, Between) and road(from: Between, to: There)", THEN "way(Here, There)"
    ) RATIONALE "a way goes on by one more road"

A sentence of `atlas` declares towns and roads, and says nothing of ways. The program asks for them:

    load "atlas.haro"
    sMap = atlas.Judge(Read("morocco.atlas"))

    for vRow in sMap.Ask("way(fes, Where)")
        print vRow[1]                                     # rabat, then tangier
    end
    print sMap.Holds("way(tangier, fes)")                 # false
    print sMap.Why("way(fes, tangier)") else "no way"

The last line prints the reason, in the words of the rules and down to the lines of the sentence:

    way(fes, tangier): a way goes on by one more road (rule a_way_goes_on)
      way(fes, rabat): a road joins two towns (rule a_road_is_a_way)
        road(from: fes, to: rabat): ROAD first, line 5
      road(from: rabat, to: tangier): ROAD second, line 6

Haro reads the rules, judges them and asks. What follows from them is worked out by Softanza's logic engine (`stz_logic`, in the folder that
`STZ_ENGINE_DIR` names): Haro holds no evaluator of its own (D99).

## What is written

    rule        premise { "and" premise }                      what must hold (WHEN)
    premise     [ "not" ] fact  |  value op value              op: = != < > <= >=
    fact        relation [ "(" value { "," value } ")" ]       a RELATION takes its values in order
             |  kind "(" seat ":" value { "," ... } ")"        a DECLARATION takes them by the names of its seats; `name` is its own name
    value       Unknown | _ | name | number | 'text'           an unknown begins with a capital letter; _ is any value

- **`DEFINE RELATION way AS (OF [from, to])`** names what rules conclude. `OF []` is a relation that holds or does not, and it is written `done`, with no
  brackets.
- **`DEFINE RULE r AS (WHEN "...", THEN "...")`** says that one fact follows when all that stands in `WHEN` holds. Two rules with the same `THEN` are two
  ways to come to it, so a rule has no `or`.
- **`DEFINE WORLD atlas AS (FACTS ["way(fes, sefrou)"], BUDGET 50000)`**: facts that hold for every sentence of the language, and the most facts that one
  sentence may come to. With no `BUDGET` it is a million.

## The rule

| | what holds | cases |
|---|---|---|
| R1 | A rule concludes a RELATION that the language declares, with as many values as it was declared with | M10 to M14, M54, the shared file |
| R2 | A rule reads a DECLARATION by its seats, those it needs and no more. A seat that is not written gives no fact; a list gives one for each item | M15, M16, M30, P03, P09 |
| R3 | A seat is read when it holds one name, number or text, or a list of them. A FORM with parts, an EXPRESSION and a SENTENCE are refused | M05, M17, M57, M59 |
| R4 | An unknown that is concluded, compared or stands under `not` is given its value by a fact that must hold | M50 to M52, M66, M67, P36, the shared file |
| R5 | No relation rests on its own negation. The refusal names the way that leads back | M53, P26, the shared file |
| R6 | Everything wrong in a declaration is named in one reading, each at its line | M55 |
| R7 | `Ask` answers a list for each way the question holds: the values of its unknowns in the order it names them, each answer once. A number comes back a number | P01 to P03, P10, P13, P21, P34, P35, P38 |
| R8 | `Holds` answers true or false; `_` in it is any value | P04, P10, P11, P22 |
| R9 | `Why` answers the reason as a text, or none when the fact does not hold. It shows each fact, each comparison and each fact that must not hold, with the values of that use of the rule | P05, P06, P18, P29 to P31 |
| R10 | A question is read and refused as a rule is, and with the same codes. v0.109 answers a question of several conditions (`spike/v109/GRAMMAR.md`) | P15 |
| R11 | A declaration is asked about in any language, from the sentence alone: no RELATION is needed and no engine | P16, P20 |
| R12 | A number is its value, digit for digit: `250.50` is `250.5`, and a text `'12'` is not the number 12 | P10, P11, P39 |
| R13 | Where a rule puts numbers in order, a number of more than 15 digits is refused and never rounded: the engine orders by 15. Since v0.109 a long number that no rule puts in order is left alone | M62, M63, P12, P13, P32, P33 |
| R14 | A sentence is fixed, so what follows from it is worked out once, at the first question that needs it. The last eight sentences are kept | P19, P24 |
| R15 | A refusal that the engine's court makes, Haro's makes too, and the two read one file of cases | the shared file |

## The refusals

In a declaration, `haro (line 13): UNBOUND_HEAD_VARIABLE: RULE two: ...`; in a program, `Error (CODE) : ...`, which a `try` catches.

| code | what is refused |
|---|---|
| `RULE_FORM` | a rule, a fact or a question that is not written as above |
| `RELATION_UNDECLARED` | a name that is neither a relation nor a declaration |
| `RELATION_NAME` | a relation called `and`, `or` or `not` |
| `DECLARATION_CONCLUDED` | a rule or a WORLD that makes a declaration: a sentence does that |
| `SEAT_UNKNOWN`, `SEAT_TWICE`, `SEAT_UNREADABLE` | a seat the declaration has not, one given twice, one that holds no single value |
| `ARITY_TWICE`, `ARITY_OVER_LIMIT` | a relation with another number of values than it was declared with; more than 32 |
| `UNBOUND_HEAD_VARIABLE`, `UNBOUND_NEGATED_VARIABLE`, `UNBOUND_COMPARED_VARIABLE` | an unknown with no value, in what is concluded, under `not`, in a comparison |
| `NEGATION_CYCLE` | a relation that rests on its own negation |
| `BUDGET_UNREADABLE`, `BUDGET_EXCEEDED` | a BUDGET that is no whole number from 1 to 1,000,000,000; a sentence whose facts would pass it |
| `NUMBER_TOO_LONG` | a number of more than 15 digits where a rule puts numbers in order; an answer with more digits than a number of a program holds |
| `NO_UNKNOWN`, `UNKNOWN_GIVEN` | an `Ask` with nothing to find; an unknown given to `Holds` or `Why` that stands once |
| `ENGINE_ABSENT`, `ENGINE_REFUSED` | the logic engine is not where `STZ_ENGINE_DIR` says; the engine refuses what Haro's court admitted |

## The file the two courts share

`libraries/stzlib/base/logic/logic_court_cases.txt` at stzlib b83048c26, 50 cases, kept by stzlib-logic. `court.py` carries each into a declaration: every
predicate a RELATION, every clause a FACT of the WORLD or a RULE. 42 are judged by Haro's court and by the engine, and the two agree on all. Eight are
counted apart by name: five are about the limits of a query (the next rung), three about the engine's own way of writing.

## How it is built

- `spike/rule_lib.haro`: how a rule is read and judged. The meta-court loads it, and so does the judge that stands between a program and a court, so a rule
  and a question are refused by the same lines.
- `spike/logic_lib.haro`: what asks the engine. A forged court loads it where its language declares a RELATION; every other court keeps its bytes. Since
  v0.109 the judge loads it for every language, and the engine itself only at the first question that needs it.
- `spike/judge_lib.haro`: `Ask`, `Holds` and `Why` of a sentence.
- It needs no new haro: the cases pass on v0.103, and on v0.108. v0.108 repairs one thing beside it (HF-239): a court that is kept from before is forged
  again when any library it was made by changes, and not three of them alone.

## What it leaves for later

- **A question of several conditions**, `way(fes, W) and town(name: W, people: P) and P > 500000`: built as v0.109.
- **A court that is asked on the command line** keeps the question grammar of `ASK`.
- **The browser build** of the engine holds no logic module, so a page is told `ENGINE_ABSENT` for a relation, and answers about declarations.
