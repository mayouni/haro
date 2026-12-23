# Haro's own parser -- a proposal

**HARO-PARSER-01. PROPOSED 2026-12-10; part (a) RULED the same day -- the parser is written in Zig (D103, the Principal: "Yes, in
Zig"); parts (b) to (d) RULED as proposed, P1 first, before DOORS.md's rungs 4 and 5 (the Principal: "Yes, start P1"). P1 BUILT 2026-12-15 (D104): `vm/src/parse.zig` behind `HARO_PARSER=own`, the twin clean on every `.haro` file of this machine; section 7. P2 and the first half of P3 BUILT 2026-12-23 (D116, v0.93): Haro's own parser reads every `.haro` file; section 8.** Asked by the Principal in this desk's chat on 2026-12-10:
"why should we depend of an external tree-sitter library? I think it's a main feature that should be internalised in written in
Rust, as native part of the languge? What you think?", then "Push, then write the PARSER.md proposal".

A **parser** reads a program's text and builds its **tree**: the statements, expressions and names, nested as the program nests
them. Haro's compiler, its checker (`haro check`), its formatter and its graph all read that tree. This memo proposes that Haro
build its tree with a parser of its own, written for Haro's surface, and says what that costs, in what order, and how it is judged.

## 1. What reads Haro's code today

Three parts, all compiled into haro.exe and haro.wasm:

| part | what it is | size |
|---|---|---|
| the parsing runtime | a general parsing library in C (tree-sitter, MIT), vendored in `vm/vendor/tree-sitter/` | 713,584 bytes of C |
| the generated parser | a parser generated from a grammar, in `vm/vendor/tree-sitter-ring/src/` | 19,375,277 bytes of C (`parser.c`), and a 366-line hand-written scanner |
| the grammar | `grammar.js`, 1,057 lines, 93 rules: a grammar of the language Softanza was first written in, adapted twice by this desk (one spelling per keyword, v0.41; the exponent literal, v0.84) | -- |

Changing the grammar needs the generator, an outside program (tree-sitter 0.25.10, a 5.4 MB download, used for the first time in
v0.84). The generated parser is the program's largest single part.

Between the grammar and Haro's compiler stands **the lift** (`vm/src/lift.zig`, 1,186 lines). It rewrites what the grammar cannot
read as Haro means it: a `.haro` file's definitions are put in braces before the parse, the keywords of a `.ring` file are lowered,
a leading `not` is rewritten, `catch e`, `within` and `using` are rewritten onto forms the grammar knows. Much of the lift exists
because the grammar describes another language.

## 2. What it costs, measured

Measured 2026-12-10 on the installed v0.84 (haro 714b81a), the machine fit to measure, one run:

- **Load of stzlib's library**: `haro census` on a test that loads it (stzlib 0103ce7b3, 740 files): load 27.10 s, of it
  **parse 4.86 s**, read 0.12 s, the rest 22.12 s; the lift 1.54 s, of it **0.88 s parsing again** the files it rewrote. The
  arena held 1,528 MB, and the parse trees live outside it, in the C library's own memory, which the census cannot see.
- **haro.wasm**, the browser build: 4,221,119 bytes as built. Compiled alone for wasm32 (measured at P1's start, 2026-12-10), the
  generated parser is 2,596,252 bytes of object code and the parsing library 778,974: together 3.4 MB of objects, most of the
  module. What the module loses without them is measured at P3, where the browser build drops them.
- **Build time**: a whole build of haro.exe takes about 85 s at `-j2`, and the generated parser is little of it: compiled alone,
  2.5 s natively and 2.0 s for wasm32 (`-O1`, its cache bypassed). The build time is the Zig compile's, and this proposal does not
  buy it back. (Said otherwise in this desk's chat before it was measured; corrected here.)
- **Refusals**: a program the grammar cannot read comes back as an "error node" where the grammar gave up, not as a refusal that
  names the form. Haro's charter asks that every refusal name what it refuses.

## 3. The proposal

**Haro reads its own `.haro` files with a parser of its own, hand-written, in the VM, producing the tree the compiler reads today.**

- **Hand-written, recursive descent**: one function per form of the language (a statement, an expression at each precedence, a
  definition, a literal). A new form is a function, a refusal is a line at the place the form goes wrong, and no outside generator
  is needed.
- **The same tree**: the compiler reaches the tree through `vm/src/ts.zig`'s `Node` (`kind`, `text`, `child`, `namedChild`,
  `field`, `parent` and their kin): 233 uses in `compile.zig` and the rest of the VM. The new parser builds nodes that answer the
  same calls, with the same kind names (46 the VM tests for). The compiler, 15,155 lines, does not change. Twenty direct calls to
  the C library remain in `facts`, `fmt`, `lift`, `check` and `compile`; each moves to `Node`.
- **`.haro` files first**: a `.ring` file is still read by the vendored grammar while any remains. stzlib's main holds 6,773
  `.ring` files and 821 `.haro` files today (539044efe), so the two parsers stand side by side for a long while. The vendored
  grammar leaves when the last `.ring` file is moved.
- **The lift shrinks**: what it does only so that the grammar can read a `.haro` file (the braces, a `.haro` file's `not`, `catch
  e`, `within`, `using`) is read directly by the new parser.

### (a) In which language

The Principal's question names Rust. Two answers, with what each costs:

- **Zig (recommended).** The VM, the compiler, the checker and the browser build are Zig (D39), and the parser builds the
  compiler's own nodes: written in the same language, it is one build, one toolchain, and no boundary between the parser and the
  15,155 lines that walk its tree. The browser build stays one `zig build`. This follows the Principal's own line on Harobanda's
  kernel (LEDGER 472, "harb STAYS ZIG"): the language's core stays in one language.
- **Rust.** The Principal ruled on 2026-12-02 that the engine's native code moves to Rust (LEDGER 464), and Rust carries the
  engine's next work. A parser in Rust would be built by a second compiler (cargo beside zig), cross a C boundary to reach the
  compiler's nodes on every node it makes, and make the browser build two toolchains linked together. It fits a parser that
  stands on its own; Haro's parser does not, because its output IS the compiler's input.

### (b) Later, a parser declared in Haro

Haro is the language of languages: its forge already reads a declaration and emits a court and a grammar for it. The last step,
once the hand-written parser stands, is to declare Haro's own surface as a Haro declaration and let the forge give the parser,
so that Haro is read by what Haro declares. It is named here so that the hand-written parser is shaped to be replaced by it; it is
no part of this proposal's rungs.

## 4. The rungs

| rung | what it builds | judged by |
|---|---|---|
| P1 | the parser for `.haro` files, behind a switch (`HARO_PARSER=own`); the share of the generated parser in build time and in haro.wasm measured first | **the twin**: every `.haro` file on this machine (Haro's 684, stzlib's 821, the other desks') parsed by both, the same tree node by node -- any difference is a finding, as D41 asks of two builds |
| P2 | its refusals: every form it cannot read refused by name, at its line, in Haro's words | fixtures of malformed programs, each with its refusal, written first |
| P3 | the switch's default turned for `.haro` files; the lift's `.haro` bridges retired; haro.wasm built without the generated parser, if the browser reads `.haro` alone (Aicha's does) | the guard whole, on both builds and haro.wasm; cold compile, build time and haro.wasm's size measured against today's |
| P4 | the vendored grammar and parsing library removed, when no `.ring` file remains on stzlib's main | the guard whole |

**What to expect, estimated, not measured**: the parser for `.haro` some 3,000 to 4,000 lines of Zig, in place of 19 MB of
generated C for those files; haro.wasm's size cut by most of the 3.4 MB of objects once P3 drops them from the browser build; a
parse no slower than today's, which P1 measures.

## 5. P1's plan, as it started (2026-12-10)

**What the new parser must give.** The compiler reads the tree AFTER the lift, so that tree is the twin's target, not the grammar's
raw parse (`haro dump` prints the raw one). For a `.haro` file the lift does, besides putting definitions in braces (v0.56): `print`
given as `?` (v0.57); `maybe` at a line's end and `else` resolving it (v0.58); a `record` header given as `class` (v0.64); a map
literal's `:` given as `,` (v0.67); a header's line ending at its signature (v0.77); a leading `not` rewritten (C-32); `catch e`
bound (v0.37); `within` and `using` rewritten onto `try ... finally` (v0.38); and, in `haro.zig`'s `languageSugar`, `load` of a
declaration, a judged literal `signal'...'` and `of` in a header (v0.70, v0.71). Each is a form the new parser reads directly and
gives as the nodes the compiler expects -- the twin shows where it does not.

**The instrument.** `haro twin <file>`: the file parsed both ways in one process, the two trees walked together -- kind, named
children, field names, and each node's span read back as the FILE's bytes (the lift's inserts mapped away, as `lift.fileByte`
does) -- printing the first difference with its line. The court runs it over every `.haro` file on this machine and fails on any
difference; the fixtures are small programs, one per form above, each written first with the tree the current pipeline gives.

**The order inside P1.** The tokens; expressions at every precedence; statements and blocks; definitions (func, def, class,
record); then the bridges above one by one, each turned on in the twin as it lands. The switch `HARO_PARSER=own` stays off for
every desk until the twin is clean on the whole corpus.

## 6. What is asked

- **HARO-PARSER-01**, one row with parts, for the Principal: (a) the parser in Zig, as recommended, or in Rust; (b) `.haro` files
  first, the vendored grammar kept for `.ring` files until the last is moved; (c) the twin of P1 as the gate of the switch; (d) its
  place in the order -- before DOORS.md's rungs 4 and 5, or after.

## 7. P1, built (2026-12-15, D104)

- **The parser**: `vm/src/parse.zig`, 1,700 lines of Zig, read only when `HARO_PARSER=own` is set (the loader, `haro check --facts` and `haro fmt` take its tree). It shares the lift's token pass (`lift.haroPlan`) and reads every later lift form directly.
- **The twin**: `haro twin [--old|--own] <file>...`, `--list <file>`, `--quiet`; `spike/p1/court.py` runs it over the fixtures and every `.haro` file of this machine, on both builds; `spike/p1/plants.py` switches each protection off; stage 90 of the guard runs both.
- **The count**: 1,662 files in 13 repositories; 1,569 the same tree, 0 differing; 65 the old grammar reads with an error (51 of them declarations, 14 refusal cases) and 28 the token pass refuses -- no tree to compare, P2's ground.
- **Where the twin reads two trees as one**: the old grammar's GLR cuts a long statement and the compiler mends it -- a bare `return` and the chain after it on its row (62), a `+` or `-` tail or a call chain cut at a dot (70). The own parser gives the statement whole, the reading the compiler's repair restores; the twin compares a return and its value node for node, the rest by kind and span.
- **Parse time**, over stzlib's 825 `.haro` files, one run each on a shared machine: 6.1 s old (the grammar and the lift), 1.0 s own.
- **The switch runs programs**: v84's court 19 of 19 and v83's 12 of 12 with `HARO_PARSER=own`. The whole guard on the switch is P3's gate.

## 8. P2, and P3's first half, built (2026-12-23, D116, v0.93)

- **P2, the refusals**: the first form the parser cannot read refuses the file, at its line, in Haro's words, and nothing runs; `haro check` says the same as one error. 64 refusals and 17 programs that run (`spike/p2/`), 10 plants; stage 99 of the guard.
- **P3, the default**: a run, an `Eval`, `haro check`, `haro fmt`, `haro prefix` and haro.wasm read `.haro` files with `vm/src/parse.zig`. `HARO_PARSER=old` reads them through the grammar and the lift, for comparing, and uses no kept image.
- **Measured**: 1,973 distinct texts parsed in 3.4 s, against 17.2 s by the grammar and the lift, one run on a shared machine; haro.wasm 1,711,103 bytes against 4,221,119 (compressed 632,172 against 825,066), v0.83's court 12 of 12 on it. Softanza's library loaded cold (769 files, nearly half of them `.haro`): 3.44 s and 3.52 s, against 4.95 s and 5.47 s; `haro census` over it 47.5 s and 41.7 s, against 88.4 s and 89.7 s, two runs each in turn. A build takes 99 s, as before: the grammar stays in the native build until P4.
- **P3, what is left**: the lift's `.haro` half (the definitions put in braces, the checks `of` asks for) leaves when its last caller does: an `Eval`'s text the parser refuses is still tried on the grammar, so that old forms run there (HARO-EVAL-RULES-01). `HARO_PARSER=old` and that half stay together until the desks have worked on v0.93 (installed 2026-12-23) for some days with no report against it, since its notice gives the switch as their way back; the removal then has a notice of its own, before its install (the Haro desk, 2026-12-23). `haro fmt` reads with Haro's own parser already; its old parse leaves with the switch.
- **P4 waits**: stzlib's main (f6c43374b) holds 6,651 `.ring` files and 1,052 `.haro` files. Four tools still read a `.haro` file with the grammar and move then: `haro dump`, `migrate`, `attrs`, `shadows`.
