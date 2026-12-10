# Haro's own parser -- a proposal

**HARO-PARSER-01. PROPOSED 2026-12-10; part (a) RULED the same day -- the parser is written in Zig (D103, the Principal: "Yes, in
Zig"); parts (b) to (d) RULED as proposed, P1 first, before DOORS.md's rungs 4 and 5 (the Principal: "Yes, start P1").** Asked by the Principal in this desk's chat on 2026-12-10:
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
- **haro.wasm**, the browser build: 4,221,119 bytes as built. The share that is the generated parser is not measured yet; it is
  the larger part, by the size of its source.
- **Build time**: a whole build of haro.exe takes about 85 s at `-j2`. The share of the generated parser was not measured: the
  machine's memory guard refused the separate compile today (6.0 GB free, 8 needed). It is measured first in rung P1.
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
generated C for those files; build time and haro.wasm's size cut by most of the generated parser's share once P3 drops it from
the browser build; a parse no slower than today's, which P1 measures.

## 5. What is asked

- **HARO-PARSER-01**, one row with parts, for the Principal: (a) the parser in Zig, as recommended, or in Rust; (b) `.haro` files
  first, the vendored grammar kept for `.ring` files until the last is moved; (c) the twin of P1 as the gate of the switch; (d) its
  place in the order -- before DOORS.md's rungs 4 and 5, or after.
