//! What the shape of the code shows, whatever its names hold.
use super::rules::{self, Rule};
use super::{Found, above, after, argument, argument_count, before, callee, defines, whole_number};
use crate::compile::load::File;
use crate::kind::{F, K};
use crate::plan::Choices;
use crate::plant::planted;
use crate::tree::Node;
use crate::words;
use std::cell::OnceCell;
use std::collections::{HashMap, HashSet};
use std::iter::successors;

/// the functions a reader names to the checker: those that open a listener, and those that judge a text before it runs
#[derive(Default)]
pub struct Named {
    pub listeners: Vec<Vec<u8>>,
    pub validators: Vec<Vec<u8>>,
}

fn is_in(name: &[u8], all: &[impl AsRef<[u8]>]) -> bool {
    all.iter().any(|x| x.as_ref().eq_ignore_ascii_case(name))
}

pub struct Shapes<'a, 't> {
    pub file: &'a File<'t>,
    pub named: &'a Named,
    pub choices: &'a Choices,
    pub found: &'a mut Found,
    names: OnceCell<Names>,
    unparsed: bool,
}

/// `target = value`, where the target is a name
struct Assign<'t> {
    at: Node<'t>,
    target: &'t [u8],
    value: Node<'t>,
}

impl<'a, 't> Shapes<'a, 't> {
    pub fn new(file: &'a File<'t>, named: &'a Named, choices: &'a Choices, found: &'a mut Found) -> Shapes<'a, 't> {
        Shapes { file, named, choices, found, names: OnceCell::new(), unparsed: false }
    }

    fn say(&mut self, n: Node<'t>, rule: &'static Rule, words: Vec<u8>) {
        self.found.say(n, rule, words);
    }

    pub fn visit(&mut self, n: Node<'t>) {
        // what Haro's own parser cannot read is refused by name; a declaration, and a .ring file, are read by another
        if n.is_error() && self.file.marks.is_none() && !self.unparsed {
            self.unparsed = true;
            self.say(n, &rules::UNPARSED, words!["could not parse from here — no rules were applied to this file"]);
        }
        match n.kind() {
            K::SwitchStatement => self.choice_left_out(n),
            K::BinaryExpression => {
                self.old_range(n);
                self.escaped_quotes(n);
                if inside_loop(n) && rebuilds(n) {
                    self.say(n, &rules::PATCH_REBUILDS, words!["rebuilding a string to patch it — RppBuffer.Poke writes in place"]);
                }
            }
            K::Identifier => {
                self.last_error_read(n);
                if n.text().contains(&b'\\') {
                    let said = words!["`", n.text(), "` is an identifier holding a backslash — a string literal above it ended early"];
                    self.say(n, &rules::ESCAPE_IN_NAME, said);
                }
            }
            K::CallExpression => {
                self.text_run_as_code(n);
                self.listener_binds_all(n);
                self.call(n);
            }
            K::FunctionDefinition => {
                self.nameless_function(n);
                self.kept_in(n);
            }
            K::SubscriptExpression => self.keyed_read(n),
            K::ForStatement if goes_through(n) => {
                self.say(n, &rules::FOR_IN, words!["for-in loop — an indexed for is ~2x faster"]);
            }
            K::ExitStatement | K::LoopStatement => self.leaves(n),
            K::TryStatement => {
                if let Some(c) = empty_catch(n) {
                    self.say(c, &rules::EMPTY_CATCH, words!["empty catch — this leaks a VM stack slot per caught error"]);
                }
            }
            K::ClassDefinition => self.shadowed(n),
            _ => {}
        }
        for k in n.kids() {
            self.visit(k);
        }
    }

    // ---- errors, and what a function keeps while one may be raised

    fn last_error_read(&mut self, n: Node<'t>) {
        if !n.text().eq_ignore_ascii_case(b"cCatchError") {
            return;
        }
        if let Some(up) = n.parent() {
            let first = up.named_kid(0).map(|k| k.start() == n.start());
            match up.kind() {
                K::CatchClause => return,
                K::MemberExpression if first == Some(false) => return,
                K::AssignmentExpression if first == Some(true) => return,
                _ => {}
            }
        }
        let said = if is_under(n, K::CatchClause) {
            "cCatchError read in its handler -- bind the error instead (`catch e`) and read e"
        } else {
            "cCatchError read outside a handler -- it is the last error of whoever raised, not this code's"
        };
        self.say(n, &rules::LAST_ERROR_READ, words![said]);
    }

    fn text_run_as_code(&mut self, n: Node<'t>) {
        if !callee(n).eq_ignore_ascii_case(b"eval") || argument(n, 0).is_none_or(is_literal_text) {
            return;
        }
        let judged = |b: Node| calls_one_of(b, &self.named.validators);
        if !self.named.validators.is_empty() {
            let seen = match owner(n) {
                Some(f) => body(f).any(judged),
                None => above(n).last().is_some_and(|top| top.named_kids().filter(|k| !defines(*k)).any(judged)),
            };
            if seen {
                return;
            }
        }
        let said = "eval() runs text that is not a literal, and nothing in this body passed it to a validator";
        self.say(n, &rules::TEXT_RUN_AS_CODE, words![said]);
    }

    fn listener_binds_all(&mut self, n: Node<'t>) {
        let name = callee(n);
        if name.is_empty() || !is_in(name, &self.named.listeners) {
            return;
        }
        for a in super::arguments(n).into_iter().flat_map(Node::named_kids).filter(|a| a.is(K::String)) {
            if let [_, address @ .., _] = a.text()
                && matches!(address, b"" | b"0.0.0.0" | b"::")
            {
                self.say(a, &rules::LISTENER_BINDS_ALL, words![name, "() given \"", address, "\" -- a listener bound to every interface"]);
            }
        }
    }

    fn kept_in(&mut self, f: Node<'t>) {
        let body: Vec<_> = body(f).collect();
        let mut all = vec![];
        for &b in &body {
            assigns(b, &mut all);
        }
        for s in all.iter().filter(|s| s.value.is(K::Identifier)) {
            self.restored_by_hand(s, &all);
        }
        for s in all.iter().filter(|s| s.value.is(K::CallExpression)) {
            self.handle_held(s, f, &body);
        }
    }

    fn restored_by_hand(&mut self, s: &Assign<'t>, all: &[Assign<'t>]) {
        let (local, global) = (s.target, s.value.text());
        if matches!(local, [] | [b'$' | b'@', ..]) || !matches!(global, [b'$', _, ..]) {
            return;
        }
        let back = |b: &&Assign| {
            b.at.start() > s.at.start() && b.target.eq_ignore_ascii_case(global) && b.value.text().eq_ignore_ascii_case(local)
        };
        let backs: Vec<_> = all.iter().filter(back).map(|b| b.at).collect();
        let Some(first) = backs.first() else { return };
        if backs.iter().any(|b| is_under(*b, K::FinallyClause)) {
            return;
        }
        let saved = words![global, " is saved in ", local, " here and written back by hand at line ", first.row() + 1];
        if backs.iter().any(|b| is_under(*b, K::CatchClause)) {
            let said = words![saved, ", in a catch too -- `within ", global, " = ...` is this shape, written once"];
            self.say(s.at, &rules::RESTORED_TWICE, said);
        } else {
            let said = words![saved, ", and a raise between leaves it set -- write `within ", global, " = ...`"];
            self.say(s.at, &rules::RESTORED_ONCE, said);
        }
    }

    fn handle_held(&mut self, s: &Assign<'t>, f: Node<'t>, body: &[Node<'t>]) {
        let (local, made) = (s.target, callee(s.value).to_ascii_lowercase());
        let is_handle = made.len() > 9 && made.starts_with(b"stzengine") && (made.ends_with(b"create") || made.ends_with(b"hold"));
        if !is_handle || matches!(local, [] | [b'$' | b'@', ..]) || is_of_class(f, local) {
            return;
        }
        if body.iter().any(|b| b.walk().any(|n| returns(n, local) || releases(n, local))) {
            return;
        }
        let from = callee(s.value);
        let said = words![local, " holds an engine handle from ", from, "() and no finally releases it -- a raise between leaves it held"];
        self.say(s.at, &rules::HANDLE_HELD, said);
    }

    // ---- forms of a .haro file

    fn nameless_function(&mut self, n: Node<'t>) {
        if let Some(name) = n.field(F::Name).filter(|_| self.file.haro).map(Node::text)
            && matches!(name, [b'"' | b'\'' | b'`', ..])
        {
            self.say(n, &rules::NAMELESS_FUNCTION, words!["a function has a name; written `func ", name, "`"]);
        }
    }

    fn old_range(&mut self, n: Node<'t>) {
        if self.file.haro && n.named_count() >= 2 && super::sign(n) == Some(K::Colon) {
            let (from, to) = (n.nth(0).text(), n.nth(1).text());
            self.say(n, &rules::OLD_RANGE, words!["a range is written `", from, " to ", to, "`; written `", n.text(), "`"]);
        }
    }

    fn choice_left_out(&mut self, n: Node<'t>) {
        if !self.file.haro {
            return;
        }
        let (mut of, mut given) = (None, vec![]);
        for c in n.named_kids() {
            match c.kind() {
                K::OtherClause => return,
                K::CaseClause => {}
                _ => continue,
            }
            let Some(values) = c.field(F::Values) else { return };
            for v in values.named_kids() {
                let name = v.nth(0).text();
                if !v.is(K::MemberExpression) || *of.get_or_insert(name) != name {
                    return;
                }
                given.push(v.nth(1).text());
            }
        }
        let Some((name, (_, choice))) = of.and_then(|n| Some((n, self.choices.get(n)?))) else { return };
        let left: Vec<_> = choice.values.iter().filter(|v| !given.contains(&&v[..])).map(|v| &v[..]).collect();
        if !left.is_empty() {
            let said = words!["this switch on ", name, " has no case for ", left.join(&b", "[..]), ", and no else"];
            self.say(n, &rules::CHOICE_LEFT_OUT, said);
        }
    }

    // ---- forms that run otherwise than they read

    fn escaped_quotes(&mut self, n: Node<'t>) {
        let mut odd = n.named_kids().filter(|k| k.is(K::String) && ends_in_odd_backslash(k.text()));
        if let (Some(first), Some(_)) = (odd.next(), odd.next()) {
            let said = "two string literals in a row, each ending in a backslash — these are escaped quotes that did not escape";
            self.say(first, &rules::ESCAPED_QUOTES, words![said]);
        }
    }

    fn keyed_read(&mut self, n: Node<'t>) {
        let Some(key) = n.named_kid(1).and_then(name_given) else { return };
        let given = |p: Node| p.is(K::AssignmentExpression) && p.kid(0).is_some_and(|k| k.start() == n.start());
        if !n.parent().is_some_and(given) {
            self.say(n, &rules::KEYED_READ, words!["keyed read of '", key, "' -- on Ring 1.27 a MISSING key is inserted by this read"]);
        }
    }

    fn names(&self) -> &Names {
        self.names.get_or_init(|| {
            let mut names = Names::default();
            names.read(self.file.root);
            names
        })
    }

    fn call(&mut self, n: Node<'t>) {
        match &callee(n).to_ascii_lowercase()[..] {
            b"varptr" => {
                if let Some(a) = argument(n, 0)
                    && let Some(name) = name_given(a)
                    && !self.names().known.contains(&name.to_ascii_lowercase())
                {
                    let said = words!["varptr(:", name, ") — no variable '", name, "' is assigned anywhere in this file"];
                    self.say(a, &rules::VARPTR_UNKNOWN, said);
                }
                if inside_loop(n) {
                    self.say(n, &rules::VARPTR_IN_LOOP, words!["varptr() inside a loop"]);
                }
            }
            b"char" => {
                if let Some(a) = argument(n, 0)
                    && let Some(v) = literal_code(a).filter(|v| !(0..=255).contains(v))
                {
                    let (given, byte) = (a.text(), v.rem_euclid(256));
                    let said = words!["char(", given, ") is byte ", byte, ", not that codepoint — char() takes its argument modulo 256"];
                    self.say(a, &rules::CHAR_TRUNCATES, said);
                }
            }
            b"memcpy" => {
                if let Some(to) = argument(n, 0).filter(|a| a.is(K::Identifier)) {
                    let name = to.text().to_ascii_lowercase();
                    if self.names().texts.contains(&name) && !self.names().pointers.contains(&name) {
                        let said = words!["memcpy() into '", to.text(), "' does nothing — it holds a string, not a pointer"];
                        self.say(to, &rules::MEMCPY_INTO_TEXT, said);
                    }
                }
                if let Some(from) = argument(n, 1).filter(|a| a.is(K::CallExpression) && is_in(callee(*a), &BINARY)) {
                    let said = words!["memcpy() source ", callee(from), "() may start with a zero byte"];
                    self.say(from, &rules::MEMCPY_OF_ZERO, said);
                }
            }
            b"ringvm_genarray" if inside_loop(n) => self.say(n, &rules::GENARRAY_IN_LOOP, words!["ringvm_genarray() inside a loop"]),
            b"len" if in_loop_header(n) => {
                self.say(n, &rules::LEN_IN_HEADER, words!["len() in a loop header is re-evaluated every iteration"]);
            }
            b"substr" if inside_loop(n) => self.say(n, &rules::SUBSTR_IN_LOOP, words!["substr() inside a loop"]),
            _ => {}
        }
    }

    /// an `exit` or a `loop`, and the loops it leaves
    fn leaves(&mut self, n: Node<'t>) {
        let exit = n.is(K::ExitStatement);
        let depth = loops_around(n);
        if depth == 0 {
            let said = if exit { "exit outside any loop — Error (R9)" } else { "loop outside any loop — Error (R22)" };
            let rule = if exit { &rules::EXIT_OUTSIDE } else { &rules::LOOP_OUTSIDE };
            return self.say(n, rule, words![said, " the moment this line runs"]);
        }
        let Some(number) = n.kids().find(|k| k.is(K::Number)) else { return };
        if let Some(v) = whole_number(number.text()).filter(|v| !(1..=depth).contains(v)) {
            let (word, code) = if exit { ("exit", "R10") } else { ("loop", "R23") };
            let said = words![word, " ", v, " inside ", depth, " loop(s) — Error (", code, ") the moment this line runs"];
            self.say(number, &rules::BAD_DEPTH, said);
        }
    }

    /// calls of a built-in that find a method of the class, which takes another number of values
    fn shadowed(&mut self, class: Node<'t>) {
        let mut methods = HashMap::new();
        for f in class.walk().filter(|n| n.is(K::FunctionDefinition)) {
            if let Some(name) = f.field(F::Name).map(Node::text).filter(|t| is_in(t, &SHADOWED)) {
                methods.entry(name.to_ascii_lowercase()).or_insert_with(|| f.field(F::Parameters).map_or(0, Node::named_count));
            }
        }
        if methods.is_empty() {
            return;
        }
        for n in class.walk().filter(|n| n.is(K::CallExpression)) {
            let (name, given) = (callee(n), argument_count(n));
            if let Some(&takes) = methods.get(&name.to_ascii_lowercase()).filter(|&&takes| takes != given) {
                let to = words![name, "() here resolves to this class's own method '", name, "' (", takes, " parameter(s))"];
                self.say(n, &rules::METHOD_SHADOWS, words![to, ", not the builtin — called with ", given]);
            }
        }
    }
}

const SHADOWED: [&str; 24] = [
    "len", "copy", "left", "right", "find", "sort", "type", "space", "read", "write", "list", "add", "del", "insert", "lower", "upper", "trim",
    "substr", "number", "string", "reverse", "max", "min", "sum",
];
/// what answers bytes that may begin with a zero
const BINARY: [&str; 5] = ["double2bytes", "int2bytes", "float2bytes", "hex2str", "char"];
const POINTERS: [&str; 7] = ["varptr", "nullptr", "obj2ptr", "ptr2obj", "getpointer", "fopen", "tempfile"];
const TEXTS: [&str; 14] =
    ["space", "copy", "char", "str2hex", "hex2str", "ptr2str", "left", "right", "substr", "read", "string", "lower", "upper", "trim"];

/// The names a file gives a value to, and those given a text or a pointer, in lowercase.
#[derive(Default)]
struct Names {
    known: HashSet<Vec<u8>>,
    texts: HashSet<Vec<u8>>,
    pointers: HashSet<Vec<u8>>,
}

impl Names {
    fn read(&mut self, root: Node) {
        self.known.extend(["self", "this", "true", "false", "null", "nl"].map(|w| w.as_bytes().to_vec()));
        for n in root.walk() {
            let named: Option<Node> = match n.kind() {
                K::AssignmentExpression => {
                    self.given(n);
                    n.kid(0)
                }
                K::ParamList => {
                    self.known.extend(n.named_kids().filter(|p| p.is(K::Identifier)).map(|p| p.text().to_ascii_lowercase()));
                    None
                }
                K::ExpressionStatement if n.named_count() == 1 => n.named_kid(0),
                K::TypedParameter => n.field(F::Name),
                K::ForStatement => n.field(F::Variable),
                _ => None,
            };
            let any = matches!(n.kind(), K::TypedParameter | K::ForStatement);
            self.known.extend(named.filter(|k| any || k.is(K::Identifier)).map(|k| k.text().to_ascii_lowercase()));
        }
    }

    fn given(&mut self, n: Node) {
        let (Some(to), Some(value)) = (n.kid(0), n.last_kid()) else { return };
        if n.count() < 3 || !matches!(to.kind(), K::Identifier | K::MemberExpression) {
            return;
        }
        let by_call = |makers: &[&str]| value.is(K::CallExpression) && is_in(callee(value), makers);
        if by_call(&POINTERS) {
            self.pointers.insert(to.text().to_ascii_lowercase());
        }
        if matches!(value.kind(), K::String | K::BinaryExpression) || by_call(&TEXTS) {
            self.texts.insert(to.text().to_ascii_lowercase());
        }
    }
}

// ---- where a node stands

fn is_loop(n: Node) -> bool {
    matches!(n.kind(), K::ForStatement | K::WhileStatement | K::DoAgainStatement)
}

fn inside_loop(n: Node) -> bool {
    above(n).take(64).take_while(|p| !p.is(K::SourceFile)).any(is_loop)
}

/// how many loops hold a node in its own function
fn loops_around(n: Node) -> i64 {
    let own = |p: &Node| !defines(*p) && !matches!(p.kind(), K::AnonymousFunction | K::SourceFile);
    above(n).take(128).take_while(own).filter(|p| is_loop(*p)).count() as i64
}

/// Whether a loop works a node out again at every turn: its condition, or a `for`'s end. Where a `for` begins is worked out once.
fn in_loop_header(n: Node) -> bool {
    let Some(up) = above(n).take(64).find(|p| matches!(p.kind(), K::SourceFile | K::ContractClause) || p.kind().name().ends_with("_statement")) else { return false };
    match up.kind() {
        K::WhileStatement | K::DoAgainStatement => true,
        K::ForStatement => up.kids().find(|k| k.is(K::To)).is_some_and(|to| n.start() > to.start()),
        _ => false,
    }
}

/// `for x in ...`
fn goes_through(n: Node) -> bool {
    n.kids().find(|k| matches!(k.kind(), K::In | K::Assign | K::To)).is_some_and(|k| k.is(K::In))
}

/// whether a node stands in a clause of this kind, in its own function
fn is_under(n: Node, clause: K) -> bool {
    above(n).find(|p| p.is(clause) || p.is(K::FunctionDefinition)).is_some_and(|p| p.is(clause))
}

/// The function a statement is of. A `.ring` file's function may hold its header alone: what follows it, up to the next definition, is its body.
fn owner(n: Node) -> Option<Node> {
    for at in successors(Some(n), |a| a.parent()) {
        if at.is(K::FunctionDefinition) {
            return Some(at);
        }
        if matches!(at.parent()?.kind(), K::SourceFile | K::ClassDefinition) {
            return before(at).find(|s| defines(*s)).filter(|s| s.is(K::FunctionDefinition));
        }
    }
    None
}

fn body(f: Node) -> impl Iterator<Item = Node> {
    std::iter::once(f).chain(after(f).take_while(|s| !defines(*s)))
}

fn assigns<'t>(n: Node<'t>, out: &mut Vec<Assign<'t>>) {
    if n.is(K::AssignmentExpression)
        && let (Some(to), Some(value)) = (n.named_kid(0).filter(|k| k.is(K::Identifier)), n.named_kid(1))
        && n.kids().any(|k| k.is(K::Assign))
    {
        out.push(Assign { at: n, target: to.text(), value });
    }
    for k in n.named_kids() {
        assigns(k, out);
    }
}

/// whether the class of a method declares this name
fn is_of_class(f: Node, name: &[u8]) -> bool {
    let declares = |s: Node| {
        let a = s.nth(0);
        let to = a.nth(0);
        s.is(K::ExpressionStatement) && a.is(K::AssignmentExpression) && to.is(K::Identifier) && to.text().eq_ignore_ascii_case(name)
    };
    let Some(class) = f.parent().filter(|p| p.is(K::ClassDefinition)).or_else(|| before(f).find(|s| s.is(K::ClassDefinition))) else {
        return false;
    };
    match class.named_kids().find(|k| k.is(K::FunctionDefinition) || declares(*k)) {
        Some(k) => !k.is(K::FunctionDefinition),
        None => after(class).take_while(|s| !defines(*s)).any(declares),
    }
}

fn returns(n: Node, name: &[u8]) -> bool {
    n.is(K::ReturnStatement) && n.nth(0).is(K::Identifier) && n.nth(0).text().eq_ignore_ascii_case(name)
}

/// a call in a `finally` that lets a handle go
fn releases(n: Node, name: &[u8]) -> bool {
    let lets_go = || {
        let by = callee(n).to_ascii_lowercase();
        ["release", "destroy", "close"].iter().any(|w| by.windows(w.len()).any(|x| x == w.as_bytes()))
    };
    let given = |a: Node| a.is(K::Identifier) && a.text().eq_ignore_ascii_case(name);
    n.is(K::CallExpression) && is_under(n, K::FinallyClause) && lets_go() && super::arguments(n).is_some_and(|a| a.named_kids().any(given))
}

fn calls_one_of(n: Node, names: &[Vec<u8>]) -> bool {
    n.walk().any(|k| k.is(K::CallExpression) && !callee(k).is_empty() && is_in(callee(k), names))
}

/// a text written whole, or such texts joined
fn is_literal_text(n: Node) -> bool {
    let joined = |k: Node| if k.named() { k.is(K::Comment) || is_literal_text(k) } else { k.is(K::Plus) };
    n.is(K::String) || n.is(K::BinaryExpression) && n.kids().any(|k| k.is(K::Plus)) && n.kids().all(joined)
}

/// a text made again from its two ends to change what is between them
fn rebuilds(n: Node) -> bool {
    if n.parent().is_some_and(|p| p.is(K::BinaryExpression)) {
        return false;
    }
    let (mut left, mut rest) = (false, false);
    let mut stack = vec![n];
    while let Some(at) = stack.pop() {
        if at.is(K::CallExpression) {
            left |= callee(at).eq_ignore_ascii_case(b"left");
            rest |= callee(at).eq_ignore_ascii_case(b"substr");
        }
        let room = 64 - stack.len();
        stack.extend(at.kids().take(room));
    }
    left && rest
}

/// the `catch` of a `try` that nothing follows
fn empty_catch(n: Node) -> Option<Node> {
    let is = |k: &Node, words: [&str; 2]| is_in(k.text(), &words);
    let mut kids = n.kids();
    let c = kids.find(|k| is(k, ["catch", "but"]))?;
    let holds = kids.take_while(|k| !is(k, ["done", "off"])).any(Node::named);
    (!holds && !planted("empty-catch")).then_some(c)
}

// ---- what is written

/// the name that `:name` or a text gives
fn name_given<'t>(n: Node<'t>) -> Option<&'t [u8]> {
    match (n.kind(), n.text()) {
        (K::Symbol, _) if n.named_count() > 0 => Some(n.nth(0).text()),
        (K::Symbol, [b':', name @ ..]) if !name.is_empty() => Some(name),
        (K::String, [_, inside @ .., _]) => Some(inside),
        _ => None,
    }
}

/// a whole number as it is written, below zero or not: a name, a sum and a number with a point say nothing of a code
fn literal_code(n: Node) -> Option<i64> {
    let below = n.is(K::UnaryExpression) && n.text().starts_with(b"-") && n.named_count() == 1;
    let n = if below { n.nth(0) } else { n };
    let t = std::str::from_utf8(n.text()).ok().filter(|_| n.is(K::Number))?;
    let v = match t.strip_prefix("0x").or(t.strip_prefix("0X")) {
        Some(h) if h.bytes().all(|b| b.is_ascii_hexdigit()) => i64::from_str_radix(h, 16),
        _ if t.bytes().all(|b| b.is_ascii_digit()) => t.parse(),
        _ => return None,
    };
    v.ok().filter(|v| *v <= 0x7FFF_FFFF).map(|v| if below { -v } else { v })
}

/// A text whose letters end in an odd number of backslashes: the sign of a `\"` that closed it. Two together are a pair that is meant.
fn ends_in_odd_backslash(t: &[u8]) -> bool {
    matches!(t, [_, inside @ .., _] if inside.iter().rev().take_while(|b| **b == b'\\').count() % 2 == 1)
}
