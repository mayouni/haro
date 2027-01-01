# Haro v0.109 -- a question of several conditions

**HARO-QUESTIONS-01; D99, D155.** v0.108 lets a program ask a sentence about one fact. A question can now join several conditions, written as the `WHEN`
of a rule is. With the language `atlas` of `spike/v108/GRAMMAR.md`:

    load "atlas.haro"
    sMap = atlas.Judge(Read("morocco.atlas"))

    for vRow in sMap.Ask("way(fes, Where) and town(name: Where, people: P) and P > 900000")
        print vRow[1] + ": " + String(vRow[2])            # tangier: 950000
    end
    print sMap.Holds("way(fes, tangier) and not way(tangier, fes)")        # true
    print sMap.Why("way(fes, T) and town(name: T, people: P) and P > 900000") else "no such town"

The last line prints the reason of each condition, for the first answer there is:

    way(fes, tangier): a way goes on by one more road (rule a_way_goes_on)
      way(fes, rabat): a road joins two towns (rule a_road_is_a_way)
        road(from: fes, to: rabat): ROAD first, line 5
      road(from: rabat, to: tangier): ROAD second, line 6
    town(name: tangier, people: 950000): TOWN tangier, line 3
    950000 > 900000

## What is written

    question    premise { "and" premise }                      premise, fact and value as in a rule (spike/v108/GRAMMAR.md)

A condition is a fact, a fact that must not hold (`not way(W, _)`) or a comparison of two values. They stand in any order.

## The rule

| | what holds | cases |
|---|---|---|
| R1 | `Ask` answers a list for each way the conditions hold together: the values of the unknowns in the order the question first names them, each answer once. What is not wanted in the answer is written `_` | Q01 to Q11, Q37 |
| R2 | `Holds` says whether there are values for which all the conditions hold | Q12, Q13, Q15, Q37 |
| R3 | `Why` answers the reasons of the first such values: each fact in the question's order, then each comparison and each fact that must not hold. It is none when there are no such values | Q16 to Q19, Q34, Q37, Q39, Q40 |
| R4 | In `Holds` and `Why` an unknown joins two conditions. One that stands once is refused, because most often its name is a slip of the hand | Q14 |
| R5 | A question is judged as the `WHEN` of a rule is, and refused by the same codes. It is about one fact at least | Q20, Q21 |
| R6 | A question names 32 unknowns at most, as a relation takes 32 values | Q22 |
| R7 | One fact of a declaration is answered from the sentence alone. Several conditions are worked out by the logic engine, in any language, one that declares no RELATION included | Q04, Q23 |
| R8 | A question works out the rules and the facts it rests on, and no others. They count in the `BUDGET` of the WORLD, and its answers with them | Q24, Q32, Q33, Q35 |
| R9 | A question leaves nothing behind: what was asked before answers the same after, and the engine has its memory back | Q10, Q11, Q36, Q38 |
| R10 | A number of more than 15 digits is refused where the question, or a rule it rests on, puts it in order, and is nothing to it elsewhere | Q25 to Q31 |

## The refusals

They are v0.108's. Two are said of a question in words of its own:

| code | what is refused |
|---|---|
| `UNKNOWN_GIVEN` | an unknown that stands once in what `Holds` or `Why` is given |
| `ARITY_OVER_LIMIT` | a question of more than 32 unknowns |

A question has no `or`: each case is a question of its own, or a RULE of the language that names them together.

## How it is built

- The question is a rule without a name. It is given to the engine after the rules it rests on, and its conclusion holds the unknowns (`Question`,
  `spike/logic_lib.haro`). What it asks of a declaration is read from the sentence once, and kept with it.
- It is a rung of libraries alone: it needs no new haro. The cases pass on v0.103, which every desk runs, and on v0.108.

## Measured

On this machine at a fifth of its full speed, 2,000 towns and 1,999 roads laid as a tree: `way(t1, W) and town(name: W, people: P) and P > 190000` has
1,810 answers in 10 to 15 ms. The first question on a sentence also waits for its declarations to be read, 760 ms for these 3,999.

## What it leaves for later

- **A map where everything is joined to everything.** A question about ways works out every way there is, and 2,000 towns in one row have two million: that
  passes the million facts of a WORLD without a `BUDGET`, and is refused by name. The engine's second tier starts from what the question names, and answered
  the same kind of question over 20,000 towns in a row in 76 ms; some questions pass its own bound of steps instead. Using it is a rung of its own (D99):
  its bounds, steps and depth, are to be declared, and five of the shared cases are about them.
- **The question grammar of `ASK`**, which a court reads on its command line, keeps its one form, `SELECT`.
