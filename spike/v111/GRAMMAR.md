# Haro v0.111 -- a question about a very large sentence, answered from what it names

**HARO-LARGEMAP-01; D99, D157.** The rules of a language may say millions of things about a large sentence: a map of 20,000 towns has hundreds of millions of
ways from a town to another. A question asks about a few of them. Haro answers it from the values that it names. Nothing new is written: the language, the
sentence and the question are those of `spike/v108/GRAMMAR.md` and `spike/v109/GRAMMAR.md`.

    load "atlas.haro"
    sMap = atlas.Judge(Read("country.atlas"))           # 20,000 towns, 60,000 roads

    print Len(sMap.Ask("way(t1, Where)"))               # the ways from t1
    print sMap.Holds("way(t1, t9)")
    print sMap.Why("way(t1, t9)") else "there is no way"

Before v0.111 each of these was refused, `BUDGET_EXCEEDED`, because every way of the map was worked out first.

## The rule

| | what holds | cases |
|---|---|---|
| 1 | All that the rules say of a sentence is worked out once, as before, where it fits the WORLD's `BUDGET`, or a million facts when it declares none. | L27, L28 |
| 2 | Where it does not fit, a question that names a value is answered from that value: the facts that the value leads to are worked out, and no others. The answer is the one that the whole would give. | L01 to L16, L36, L37, L41 to L43, L45, L47 |
| 3 | The value may stand at any place of the relation, and the rule may be written from either end. | L01, L02, L03, L05, L10, L14, L37 |
| 4 | It may be named in the question, by a condition of it, or in a rule that the question rests on. | L04, L06, L12, L45 |
| 5 | `Holds` and `Why` are answered so too. A reason is the one that the rules of the language give: it says nothing of how it was found. | L17 to L24, L38, L40, L46, L48 |
| 6 | A question that names no value is answered whole when what it rests on fits, whatever the other relations of the sentence come to. | L35 |
| 7 | The `BUDGET` bounds what a question leads to. Past it the question is refused, `BUDGET_EXCEEDED`; where it names no value, the refusal says that a question that names one is answered. | L25, L26 |
| 8 | What was decided in a solution (v0.110) is asked about in the same way. | L31, L39 |
| 9 | The last four parts are kept, so the ways from a town are worked out once for all the questions about that town. | L29, L30, L44 |
| 10 | What is refused of a question on a small sentence is refused on a large one, in the same words. | L32 |
| 11 | The court finds a name of a sentence in a map, and each refusal still tells the line of the first declaration of the name (HF-240). | L33, L34 |

## How it is made

`spike/part_lib.haro` writes the rules of the language again for the question, and Softanza's logic engine runs them. Haro works out no fact itself (D99).
The ways from `t1` are asked with these rules, where `r_way_C1_D` holds what is asked:

    r_way_C1(Here, There) :- road(Here, There), r_way_C1_D(Here).
    r_way_C1(Here, There) :- r_way_C1(Here, Between), road(Between, There), r_way_C1_D(Here).
    r_way_C1_D(t1).

Three readings of a rule keep what is asked small:

- **a place that the rule leaves as it is**, such as `Here` above: the relation is asked by that place alone;
- **a place that the rule changes**: to find the ways to `t60`, the steps are taken from `t60` back, each step once, and what begins a way is looked for after;
- **a rule that joins a relation to itself**, `way(A, B) and way(B, C)`: its second way is read from the other rules, which gives the same ways one step at a time.

What must not hold (`not`) is asked in the same way where nothing that rests on it asks for it. Where something does, it is worked out whole.

For a reason the rules are written without the second reading, because its steps are no facts of the language. So a reason about a relation that goes on at both
ends, one rule at each, leads to more facts than the answer does, and may pass the `BUDGET` where the answer fits (L38).

## The engine's second tier

Softanza's logic engine has a second way to work, which begins from the question (stzlib-logic, R4). It was measured first, on a row and on a network of 1,000
towns. It answers fast for one manner of writing the rule, asked from its first place: 6,969 steps. Asked from the second place the same rule took 3,003,506
steps on the row, and a rule that joins two ways passed 20,000,000. It gives no reason for what it finds. The rules written again, on the engine's first tier, are
fast for every manner of writing measured, from both places, and give reasons. Haro uses the first tier alone (D157).

## Speed

A map of 20,000 towns and 60,000 roads, with this machine at about a third of its full speed, the best of five runs. It is judged in 3.9 s. The first question
takes 6.9 s, 6 of them to read the 80,000 declarations, which is done once. From then on `Ask("way(t1, Where)")`, which finds 18,778 towns, costs about 0.3 s from
another town or to one; `Holds` 0.04 s about a town already asked about and 0.2 about another; a question of several conditions 0.3; `Why` 0.4, and 0.7 for
several conditions.

`python -I spike/v111/twin.py` asks random questions of random languages twice, of the whole and of the part. `spike/v111/plants.py` switches each protection off.
