//! What `haro check` can say beside a finding: each rule's name, how grave it is, and why. The words of each case are written where it is found
//! (shapes.rs, types.rs). A number in a text was measured, and names its finding.
use super::Severity::{self, Advice, Error, Note, Perf, Warn};

pub struct Rule {
    pub name: &'static str,
    pub severity: Severity,
    pub why: &'static str,
}

const fn rule(severity: Severity, name: &'static str, why: &'static str) -> Rule {
    Rule { name, severity, why }
}

pub const LAST_ERROR_READ: Rule = rule(Note, "haro/last-error-read",
    "cCatchError is one name for the whole process: every raise overwrites it, so outside its handler it holds whoever failed last, and inside it \
     is a name the handler did not choose. Haro binds the error (`catch e`, v0.37), which also answers Message(), Code(), Span() and Cause(). \
     Reported at note until stzlib's sweep reads 0, then at error (ruling 2 of SOFTANZA_ONE_HOUR.md; D52).");
pub const TEXT_RUN_AS_CODE: Rule = rule(Error, "haro/text-run-as-code",
    "Text built at run time and run as code is the injection shape stzlib closed at 7 sites on 2026-10-22 (R17). Pass the text through a validator \
     in this body -- name it to the checker with --validators=Name -- or judge it with something that does not run it. A validator in the CALLER \
     is not seen: the body that runs the text is the one that must have checked it (D52, A5).");
pub const LISTENER_BINDS_ALL: Rule = rule(Warn, "haro/listener-binds-all",
    "A listener whose address is every interface answers whoever can reach the machine. Bind 127.0.0.1 unless the caller asked for more, and let \
     the caller ask in a name. Only a literal given directly is seen; an address passed through a variable is not followed (D52, A5).");
pub const RESTORED_TWICE: Rule = rule(Warn, "haro/global-restored-by-hand",
    "The restore is written twice, once for a raise and once for the normal path, and a return between them skips both. `within $g = value ... \
     done` saves, sets and restores on every exit (D52, A2).");
pub const RESTORED_ONCE: Rule = rule(Warn, "haro/global-restored-by-hand",
    "PHP2Shell's shape: a raise or a return between the save and the restore leaves the global set for whoever runs next (8 sites in stzlib, 2 \
     with nothing on a raise; SECURITY-AMBIENT-01). `within $g = value ... done` restores it on every exit (D52, A2).");
pub const HANDLE_HELD: Rule = rule(Warn, "haro/handle-held-across-raise",
    "An engine handle is a number the engine keeps a resource behind; nothing frees it when the local goes out of scope. Release it in a `finally` \
     -- or hold it in an object with a Release() and open it with `using` (D52, A3) -- so a raise between cannot keep it (KERN-07).");
pub const METHOD_SHADOWS: Rule = rule(Warn, "haro/method-shadows-builtin",
    "Inside a class, an unqualified call finds a method before the builtin. This fails with Error (R20) 'Calling function with extra number of \
     parameters', naming neither the method nor the builtin. Rename the method, or qualify the call. See FINDINGS F-17.");
pub const NAMELESS_FUNCTION: Rule = rule(Note, "haro/nameless-function",
    "Nothing can call it: its name is a text and no word. Give it the name its callers write, or take it out. It is read and left alone today, and \
     is refused once no file writes one.");
pub const OLD_RANGE: Rule = rule(Note, "haro/old-range",
    "`:` is to mean one thing in a .haro file, a label and its value. It still runs, and is refused once no file writes it (HARO-SYMBOL-RETIRE-01, \
     S3). `to` takes whole expressions at its ends: `1 to n - 1`, where `1:n - 1` was (1:n) - 1. port/ranges.py converts a tree.");
pub const CHOICE_LEFT_OUT: Rule = rule(Warn, "haro/choice-left-out",
    "Every case is a value of one choice, so the values left out are known: one of them given here runs none of the cases, and nothing says so. \
     Name them, or write an else.");
pub const UNPARSED: Rule = rule(Note, "haro/unparsed",
    "Either the file is not valid Ring, or the vendored grammar is behind Ring. Run `ring <file> -norun` to find out which. If Ring accepts it, \
     that is a grammar bug for us to fix, not a problem with your code.");
pub const ESCAPE_IN_NAME: Rule = rule(Error, "haro/string-escape",
    "Ring has no escape sequences: measured on 1.27, the backslash in \"a\\nb\" is a literal backslash and the string is four characters. So \\\" \
     does not escape the quote -- the quote CLOSES the literal, and what follows is parsed as code. Write the quote with RppStr(\"say \\q hi \
     \\q\") from haro/str.ring, or switch the delimiter: Ring's single-quote and backtick literals both hold a double quote, and a backtick \
     literal spans lines. See FINDINGS F-55.");
pub const ESCAPED_QUOTES: Rule = rule(Error, "haro/string-escape",
    "Ring has no escape sequences (FINDINGS F-55). `\"a\\\" + \"b\\\"` was meant to be one string, a\" + \"b; it parses as the two literals a\\ \
     and b\\, concatenates to a\\b\\, and raises nothing. A SINGLE literal ending in a backslash is not reported -- \"C:\\GitHub\\\" is an \
     ordinary path. Build the string with RppStr() from haro/str.ring, which decodes \\q, \\n, \\t and \\xNN at run time and which `ringpp expand` \
     folds away.");
pub const KEYED_READ: Rule = rule(Note, "haro/keyed-read-inserts",
    "Reading a[:key] when the key is absent grows the list (len 1 -> 2), returns \"\", and makes the next read of the same wrong key succeed. \
     Ring++ does not insert: a read never writes (charter 6.7). This site is named so the change of meaning is known before it happens; guard with \
     HasKey() or find() where absence is possible. See FINDINGS F-49.");
pub const VARPTR_UNKNOWN: Rule = rule(Error, "haro/varptr-unknown-name",
    "varptr resolves the name in the current scope, then globals. An unknown name raises Error (R6), which a surrounding try/catch will swallow \
     silently — leaving a NULL pointer and a dead code path. See FINDINGS F-2.");
pub const VARPTR_IN_LOOP: Rule = rule(Perf, "haro/varptr-in-loop",
    "varptr costs ~790 ns per call — 12x an ordinary function call — because it does a name lookup and builds a C-pointer list. Take the pointer \
     once, outside the loop. See FINDINGS F-4.");
pub const CHAR_TRUNCATES: Rule = rule(Error, "haro/char-truncates",
    "char() is byte-wise on Ring 1.27 and says nothing when the value does not fit: char(256) is byte 0, char(0x4E2D) is byte 45 (an ASCII \
     hyphen), char(0x1F600) is byte 0 -- and a NUL is what F-14 turns into a process death at memcpy. Ring has no way to write a codepoint; a Ring \
     string is a byte string, and the literal CJK character is 3 bytes. Use RppStr(\"\\u4E2D\") from haro/str.ring, which encodes UTF-8 and which \
     `ringpp expand` folds to the character itself. See FINDINGS F-56.");
pub const MEMCPY_INTO_TEXT: Rule = rule(Error, "haro/memcpy-string-dest",
    "A string argument is copied onto the VM stack, so memcpy writes the copy and it is discarded. No error is raised. Write through a pointer \
     instead: memcpy(varptr(:name, \"char *\"), ...). See FINDINGS F-1.");
pub const MEMCPY_OF_ZERO: Rule = rule(Warn, "haro/memcpy-nul-source",
    "On Ring <= 1.27 this aborts the process with no message, and try/catch cannot trap it: strcmp() in ring_vm_api_ispointer mistakes \
     leading-zero binary data for a NULL pointer. Pass the source as a pointer instead. See FINDINGS F-14 and ring-lang/ring#1643.");
pub const GENARRAY_IN_LOOP: Rule = rule(Note, "haro/genarray-in-loop",
    "Worth it only when random reads outnumber mutations by roughly 10-20x; below that it costs up to 16x. One append frees the array, so it is \
     rebuilt every round. See FINDINGS F-9 and F-10.");
pub const LEN_IN_HEADER: Rule = rule(Perf, "haro/len-in-loop-header",
    "Ring evaluates the for-bound / while-condition on every pass, and a STRING argument is copied whole into each len() call: `for i = 1 to \
     len(s)` on a 1 MB string costs 35 us per iteration -- O(n^2) that reads as O(n). Hoist it: nLen = len(s) before the loop. Measured 9-47x on \
     real code. See FINDINGS F-41.");
pub const SUBSTR_IN_LOOP: Rule = rule(Perf, "haro/substr-in-loop",
    "substr copies the WHOLE string before taking the slice: 12.5 us per call on a 500 KB string, and it grows with the string. ptr2str() through \
     a cached pointer is ~0.09 us. See FINDINGS F-6.");
pub const FOR_IN: Rule = rule(Advice, "haro/advise-forin",
    "Measured on 200,000 elements: list read 24 -> 12 ms, list write 22 -> 10 ms, string read 28 -> 15 ms. Worth changing only where the loop is \
     hot. Note for-in's variable is a REFERENCE — `for x in aL x = 7` rewrites the list — so converting a WRITING loop needs aL[i] = ... on the \
     left. See FINDINGS F-43.");
pub const PATCH_REBUILDS: Rule = rule(Advice, "haro/advise-patch-rebuild",
    "left(s,o) + patch + substr(s,...) builds a WHOLE new string per patch: one 8-byte write into a 500 KB buffer copies 500 KB. RppBuffer.Poke is \
     O(patch): measured 12.9x on the desktop and 49x on a phone (examples/01, F-38/F-40). The output is asserted byte-identical in example 01.");
pub const EXIT_OUTSIDE: Rule = rule(Error, "haro/exit-outside-loop",
    "Ring only checks this at RUNTIME, so it ships silently inside a branch that tests never take. `exit` does not cross a call boundary either: a \
     function containing a bare exit raises R9 even when its caller is looping. See FINDINGS F-45.");
pub const LOOP_OUTSIDE: Rule = rule(Error, "haro/exit-outside-loop",
    "Ring only checks this at RUNTIME, so it ships silently inside a branch that tests never take. `loop` does not cross a call boundary either — \
     the loop context is the executing function's own. See FINDINGS F-45.");
pub const BAD_DEPTH: Rule = rule(Error, "haro/exit-bad-depth",
    "The number names how many enclosing loops to leave, and there are not that many here. Ring checks the range only at RUNTIME, so this ships \
     silently in an untaken branch. Counted lexically — `exit` cannot leave loops that live in a caller. See FINDINGS F-45.");
pub const EMPTY_CATCH: Rule = rule(Warn, "haro/empty-catch",
    "Ring pops the raised value only when something follows to consume it. About 1003 consecutive empty-catch raises abort with Error (R4) Stack \
     Overflow. Put any statement in the handler — even one assignment. See FINDINGS F-16.");
pub const NO_COERCION: Rule = rule(Error, "haro/no-coercion",
    "In a .haro file a value changes type only when asked: String(x) makes text of a number, Number(t) a number of a text. Both sides of this \
     expression show their type -- a literal, a type letter, or a call that answers one type -- so the run's refusal is certain here.");
pub const NUMBER_MIX: Rule = rule(Error, "haro/number-mix",
    "A float mixes with no other number: convert one side -- Float(x) for a float, Decimal(f, iPlaces) for a decimal. Both sides of this \
     expression show their type, so the run's refusal is certain here.");
pub const DECIMAL_INEXACT: Rule = rule(Error, "haro/decimal-inexact",
    "A quotient of two integers in a .haro file is an exact decimal or refused. Round it, Divide(a, b, iPlaces), or divide floats, Float(a) / \
     Float(b).");
pub const TYPE_LETTER: Rule = rule(Error, "haro/type-letter",
    "In a .haro file `/` answers a decimal (or refuses), whatever its two sides: give the quotient to a d name, or make it an integer when it is \
     whole, Integer(a / b).");
pub const INDEX_NOT_INTEGER: Rule = rule(Error, "haro/index-not-integer",
    "A list is indexed by an integer: Integer(x) makes one of a whole decimal or float.");
pub const BUILTIN_REPLACED: Rule = rule(Warn, "haro/builtin-replaced",
    "A call of the built-in, in this program or in a library it loads, reaches this function. Give the function another name, unless that is what \
     is meant.");
pub const DOOR_UNUSED: Rule = rule(Warn, "haro/door-unused",
    "The header names a door that no call of this function can open. Take the door's name out: what the line says is then what the function does.");
pub const BARE_NAME: Rule = rule(Warn, "haro/bare-name",
    "A name is read and nothing is done with it. Print it, give it a value, or take the line out.");
pub const BARE_WORD: Rule = rule(Error, "haro/bare-name",
    "A name needs no word before it: write vNames = [...] and the name is there. Its first letter says what it holds.");
pub const BARE_CALL: Rule = rule(Error, "haro/bare-name", "");
pub const INTEGER_EXPECTED: Rule = rule(Error, "haro/integer-expected",
    "In a .haro file this argument takes an integer, whatever the number's value: Floor(x) or Ceil(x) cut a fraction, Integer(x) takes a decimal \
     or a float that is whole.");
pub const UNJUDGED: Rule = rule(Error, "haro/unjudged",
    "In a .haro file a text that came from outside the program directs no door and runs as no code, and the run refuses it at this line. Declare \
     where such a text may lead (load \"doors.haro\", a ROOT) and give the door the place, or the language that judges it and use its sentence.");
pub const HINTS_IN_ANOTHER: Rule = rule(Note, "haro/type-hints-missing",
    "The return annotation is not parsed away like the parameter types are — it is an ordinary read of a global that typehints.ring defines. This \
     is only safe if the file is always loaded from one that has already loaded it. Another file in this run does load it, so this is advisory. \
     See FINDINGS F-24.");
pub const HINTS_MISSING: Rule = rule(Error, "haro/type-hints-missing",
    "Parameter annotations are parsed and discarded, so they need no library. A RETURN annotation is different: it is an ordinary expression \
     reading a global of that name, which only typehints.ring defines. load \"stdlib.ring\" does not supply it. Add load \"typehints.ring\", or \
     drop the return annotation. See FINDINGS F-24.");
pub const ASSIGNED_AGAINST: Rule = rule(Warn, "haro/type-declared-conflict",
    "The parameter's annotation and this assignment contradict each other, and Ring enforces neither — the code runs with the literal's real type \
     while every reader of the signature believes the annotation. Fix whichever is wrong. See FINDINGS F-24.");
pub const RETURN_MISMATCH: Rule = rule(Warn, "haro/type-return-mismatch",
    "Ring does not enforce the annotation, so this runs and returns the literal. The annotation is then a comment that disagrees with the code — \
     and the next reader believes the annotation. See DESIGN_TOOLCHAIN section 3, level 1.");
pub const ARITY_OF_METHOD: Rule = rule(Error, "haro/type-arity",
    "Inside a class body an unqualified call resolves to a method first — the class's own, then an inherited one — before any global of that name \
     (FINDINGS F-27). The whole chain was visible here, so this is the definition that runs.");
pub const ARITY_BEYOND_CLASS: Rule = rule(Error, "haro/type-arity",
    "No method of this name exists on the class or anywhere up its parent chain, so the call falls through to an ordinary function (FINDINGS \
     F-27), reached through this file's load graph.");
pub const ARITY: Rule = rule(Error, "haro/type-arity",
    "Ring checks arity even though it does not check types: R19 is 'Calling function with less number of parameters', R20 'with extra'. Ring has \
     no default parameters, so the count is exact. The definition is in this file and before the first class, so this call cannot be reaching a \
     different one.");
pub const ARITY_OF_LOADED: Rule = rule(Error, "haro/type-arity",
    "The definition is reached through this file's load graph, and it is the ONLY one: Ring rejects a second definition of the same name with \
     Error (C22) at load time, so no program containing this call can be running a different definition of it. See FINDINGS F-26.");
pub const ARGUMENT_MISMATCH: Rule = rule(Warn, "haro/type-arg-mismatch",
    "Ring accepts this: parameter annotations are parsed and thrown away, never checked. The call runs and the operators inside behave as the \
     value's real type — Sum(\"a\",\"b\") on 'int x, int y' returns \"ab\", not 3. See FINDINGS F-24 and DESIGN_TOOLCHAIN section 3.");
pub const RETURN_AGAINST: Rule = rule(Warn, "haro/type-declared-conflict",
    "Two declarations contradict each other: the parameter says one category, the return annotation of the call feeding it says another. One of \
     them is lying — and Ring will not say which, because it enforces neither. Fix whichever declaration is wrong. See FINDINGS F-24.");
pub const UNDEFINED_FUNCTION: Rule = rule(Error, "haro/undefined-function",
    "Ring resolves a bare call to a FUNCTION and nothing else: not a class name (that needs `new`), not a variable holding an anonymous function \
     (that needs `call f()`), not a method from outside its class, and not a `func` that slid behind a class definition (F-21 made it a method). \
     This name is defined in NONE of those forms anywhere in the checked set, every load resolved, nothing calls loadlib or eval — absence is \
     proof. With identifiers being case-insensitive (F-18), the usual cause is one typo. See FINDINGS F-46.");
pub const DEFAULT_OF_NONE: Rule = rule(Error, "haro/default-unknown-param",
    "A default has to belong to a parameter, and a typo here would otherwise be honoured as silence: the call sites would keep raising R19 while \
     the annotation looked like it was working.");
pub const DEFAULT_WITHOUT_VALUE: Rule = rule(Error, "haro/default-missing-value",
    "A default without a value cannot be filled in at a call site.");
pub const DEFAULT_NOT_LAST: Rule = rule(Error, "haro/default-not-trailing",
    "Arguments are positional. A caller can omit the LAST parameters, never one in the middle, so a default on b with none on c cannot be \
     honoured: F(a) has no way to say which of b or c it meant to skip.");
pub const ANCHOR_UNKNOWN: Rule = rule(Error, "haro/anchor-unknown",
    "An anchor Ring++ does not recognise is reported rather than ignored: a silently skipped annotation looks like a feature that is working. The \
     verbs this version knows: cache, default, named.");
pub const CACHE_READS_OBJECT: Rule = rule(Error, "haro/cache-reads-object",
    "A cache keys on the arguments. A method that reads the object depends on more than its arguments, and Ring offers nothing to put in the key: \
     list2str() on an object returns the EMPTY STRING, so every instance of the class would collapse onto one entry and the second object would be \
     handed the first one's answer. A method that reads NO object state is cacheable, because the receiver cannot change the answer; This.Method() \
     is a self-call and does not count as a read.");
pub const CACHE_IMPURE: Rule = rule(Error, "haro/cache-impure",
    "A cache replaces the second call with the first call's answer. That is only the same answer when the function is pure. Writing a global, \
     printing, or reading a clock all mean the second call was supposed to do something the cache will now skip -- and a stale cached answer never \
     raises, it just stays wrong. Remove the anchor, or move the impure part out of the function.");
pub const UNINITIALIZED: Rule = rule(Warn, "haro/uninitialized-variable",
    "A Ring local is born by assignment, and this function never assigns this name; no file main scope assigns it as a global either, no parameter \
     carries it, and it is not one of the fifteen variables ring.exe predefines. Verified on 1.27: the read raises R24, and it ships silently in \
     any branch tests skip. With case-insensitive identifiers (F-18) the usual cause is one typo. See FINDINGS F-47.");
pub const UNKNOWN_CLASS: Rule = rule(Error, "haro/unknown-class",
    "new accepts exactly one thing: a class. A FUNCTION of this name would still raise R11, and a VARIABLE holding a class name is looked up as \
     its own name -- both verified on Ring 1.27. Every load resolved and nothing here calls eval or loadlib, so a class this name could reach does \
     not exist. With case-insensitive identifiers (F-18) the usual cause is one typo. See FINDINGS F-48.");
pub const UNKNOWN_PARENT: Rule = rule(Error, "haro/unknown-class",
    "A missing PARENT is quieter than a missing class: the file loads and runs normally (verified on 1.27), and R15 fires only at the first new of \
     this class -- which may sit in the one branch tests never take. Every load resolved and nothing here calls eval or loadlib, so a class this \
     name could reach does not exist. See FINDINGS F-48.");
pub const UNKNOWN_PACKAGE: Rule = rule(Error, "haro/unknown-package",
    "Ring resolves the package name at RUNTIME, so a bad import ships silently in any branch tests skip -- verified on 1.27, inside functions too. \
     The import matches the FULL dotted name. Every load resolved and nothing here calls eval or loadlib, so a package this name could reach does \
     not exist. With case-insensitive identifiers (F-18) the usual cause is one typo. See FINDINGS F-48.");
pub const NOT_A_HINT: Rule = rule(Note, "haro/type-not-a-hint",
    "Ring's vocabulary is fixed by libraries/typehints/typehints.ring. As a parameter type an unknown name is harmless — it is parsed and \
     discarded. As a return type it is Error (R24). Names outside the list are not reported unless they are on this short near-miss list, because \
     typehints.ring also registers every class as a type.");
pub const NO_ANY_TYPE: Rule = rule(Note, "haro/type-not-a-hint",
    "Every Ring value is dynamically typed already; leaving the parameter unannotated says the same thing and is what Ring expects.");
pub const REFUSED_FORM: Rule = rule(Error, "haro/refused-form",
    "The compiler refuses this form and does not compile the statement: a run stops at this line, or raises when the function that holds it is \
     called. The run gives the same line and the same words.");
/// beside a refusal of a file that could not be read to its end
pub const NOT_READ_ON: &str =
    "The file could not be read past this form, so nothing of the program runs. The run gives the same line and the same words.";
/// under `--closed`, beside what is found nowhere
pub const CLOSED: &str =
    "Checked CLOSED (`haro check --closed`): eval, loadlib and admissions do not keep this rule silent, and a native counts only when --natives \
     names it. So this is a claim about what the unit DEFINES, not a proof of a run-time error on Ring, where a native or an eval could still \
     supply the name.";
