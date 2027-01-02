//! What a name, a call or an argument is: what a run would refuse and the file already shows, and the calls and names that nothing answers.
use super::outside::{self, Called, Flow};
use super::rules::{self, Rule};
use super::whole::{Whole, dotted, names_hints};
use super::{Found, above, argument, argument_count, callee, defines, whole_number};
use crate::compile::assign::literal_letter;
use crate::compile::load::File;
use crate::compile::{Compiler, op_of};
use crate::kind::{F, K};
use crate::plan::trim;
use crate::plant::planted;
use crate::tree::Node;
use crate::{builtin, lift, words};
use std::collections::{HashMap, HashSet};

const BLANKS: &[u8] = b" \t";

/// a function's parameter, with the hint of its type when a `.ring` file gives one
#[derive(Clone)]
pub struct Param<'t> {
    pub hint: &'t [u8],
    pub name: &'t [u8],
    pub optional: bool,
}

/// a function as its callers see it
#[derive(Clone)]
pub struct Sig<'t> {
    pub name: &'t [u8],
    pub low: Vec<u8>,
    pub params: Vec<Param<'t>>,
    /// the hint of what it answers
    pub answers: &'t [u8],
    /// its header ends with `unjudged`
    pub unjudged: bool,
}

impl<'t> Sig<'t> {
    fn of(file: &File<'t>, f: Node<'t>) -> Option<Sig<'t>> {
        let name = f.field(F::Name)?.text();
        Some(Sig { name, low: name.to_ascii_lowercase(), params: params_of(file, f), answers: answer_hint(f).map_or(b"", Node::text), unjudged: unjudged(file, f) })
    }

    fn some_optional(&self) -> bool {
        self.params.iter().any(|p| p.optional)
    }
}

fn unjudged(file: &File, f: Node) -> bool {
    file.marks.is_some_and(|m| m.unjudged_rows.contains(&f.row()))
}

pub fn params_of<'t>(file: &File<'t>, f: Node<'t>) -> Vec<Param<'t>> {
    let one = |p: Node<'t>| {
        let text = |f| p.field(f).map_or(&b""[..], Node::text);
        let optional = file.marks.is_some_and(|m| m.defaults.binary_search_by_key(&p.start(), |d| d.pos).is_ok());
        let (hint, name) = if p.is(K::TypedParameter) { (text(F::Type), text(F::Name)) } else { (&b""[..], p.text()) };
        Param { hint, name, optional }
    };
    f.field(F::Parameters).map_or(vec![], |l| l.named_kids().map(one).collect())
}

/// the functions a file defines before its first class
pub fn top_sigs<'t>(file: &File<'t>) -> Vec<Sig<'t>> {
    let class = first_class(file.root);
    let tops = file.root.named_kids().filter(|n| n.is(K::FunctionDefinition) && n.row() <= class);
    tops.filter_map(|f| Sig::of(file, f)).collect()
}

/// the row where the first class begins
fn first_class(root: Node) -> u32 {
    root.named_kids().filter(|n| n.is(K::ClassDefinition)).map(Node::row).min().unwrap_or(u32::MAX)
}

struct Class<'t> {
    parent: Vec<u8>,
    methods: Vec<Sig<'t>>,
}

fn classes<'t>(file: &File<'t>) -> HashMap<Vec<u8>, Class<'t>> {
    let mut all = HashMap::new();
    for c in file.root.walk().filter(|n| n.is(K::ClassDefinition)) {
        let Some(name) = c.field(F::Name) else { continue };
        let parent = c.field(F::Parent).map_or(vec![], |mut p| {
            while let Some(k) = p.named_kid(0) {
                p = k;
            }
            p.text().to_ascii_lowercase()
        });
        let own = c.named_kids().take_while(|k| !k.is(K::ClassDefinition)).filter(|k| k.is(K::FunctionDefinition));
        let methods = own.filter_map(|m| Sig::of(file, m)).collect();
        all.entry(name.text().to_ascii_lowercase()).or_insert(Class { parent, methods });
    }
    all
}

// ---- the hints of a .ring file

const HINTS: [&str; 20] = [
    "char", "unsigned", "signed", "int", "short", "long", "float", "double", "void", "byte", "boolean", "string", "list", "number", "object", "public",
    "static", "abstract", "protected", "override",
];

/// what is written for a hint, and the hint that was meant; none when no hint says it
const NEAR_HINTS: [(&str, &str); 17] = [
    ("bool", "boolean"), ("integer", "int"), ("str", "string"), ("text", "string"), ("real", "double"), ("float64", "double"), ("f64", "double"),
    ("i32", "int"), ("i64", "long"), ("uint", "unsigned"), ("num", "number"), ("obj", "object"), ("array", "list"), ("dict", "list"), ("map", "list"),
    ("any", ""), ("var", ""),
];

fn one_of(t: &[u8], all: &[&str]) -> bool {
    all.iter().any(|w| w.as_bytes().eq_ignore_ascii_case(t))
}

fn meant(t: &[u8]) -> Option<&'static str> {
    NEAR_HINTS.iter().find(|m| m.0.as_bytes().eq_ignore_ascii_case(t)).map(|m| m.1)
}

#[derive(Clone, Copy, PartialEq)]
enum Group {
    Number,
    Text,
    Many,
}

impl Group {
    fn word(self) -> &'static str {
        if self == Group::Number { "number" } else { "string" }
    }
}

fn group(hint: &[u8]) -> Option<Group> {
    if one_of(hint, &["int", "short", "long", "float", "double", "byte", "number", "signed", "unsigned"]) {
        Some(Group::Number)
    } else if one_of(hint, &["string"]) {
        Some(Group::Text)
    } else {
        one_of(hint, &["list", "object"]).then_some(Group::Many)
    }
}

/// the group of a literal that a hint says it cannot be
fn against(n: Node, hint: &[u8]) -> Option<Group> {
    let own = match n.kind() {
        K::Number => Group::Number,
        K::String => Group::Text,
        _ => return None,
    };
    match (own, group(hint)?) {
        (Group::Number, Group::Text | Group::Many) | (Group::Text, Group::Number) => Some(own),
        _ => None,
    }
}

/// `int func Sum(...)`: the hint stands alone before the word, on its line
fn answer_hint(f: Node) -> Option<Node> {
    let stands = |n: Node<'_>| n.is(K::ExpressionStatement) && n.named_count() == 1 && n.nth(0).is(K::Identifier) && n.nth(0).row() == f.row();
    let prev = f.prev_named().filter(|p| stands(*p))?;
    let id = prev.nth(0);
    let hint = one_of(id.text(), &HINTS) || meant(id.text()).is_some();
    (hint && !prev.prev_named().is_some_and(stands)).then_some(id)
}

// ---- what a built-in answers and takes

/// The built-ins that answer one type each. The first of a row converts to that type: it counts even when the program's names are not known.
const ONE_ANSWER: [(u8, &[&str]); 6] = [
    (b'i', &["Integer", "Len", "Find", "Floor", "Ceil", "Ascii", "Clock", "IntegerPart", "Random", "Sign"]),
    (b'd', &["Decimal"]),
    (b'n', &["Abs", "Round", "Divide", "Pow"]),
    (b'f', &["Float", "Sqrt", "Sin", "Cos", "Tan", "ASin", "ACos", "ATan", "ATan2", "SinH", "CosH", "TanH", "Exp", "Log", "Log10"]),
    (b't', &["String", "Upper", "Lower", "Trim", "Left", "Right", "Char", "Copy", "Type", "Date", "Time", "Hex", "Text", "CurrentDir"]),
    (b'b', &["FExists", "DirExists", "IsEmpty", "HasKey", "Near"]),
];

/// An argument of a built-in that takes an integer: the built-in, the argument's place, what it is called, and how many arguments the call
/// has when that matters.
const WHOLE: [(&str, u32, &str, u32); 28] = [
    ("Left", 1, "count", 0), ("Right", 1, "count", 0), ("Copy", 1, "count", 0), ("SubStr", 1, "start", 3), ("SubStr", 2, "count", 3),
    ("FRead", 1, "count", 0), ("FGets", 1, "count", 0), ("FSeek", 1, "offset", 0), ("FSeek", 2, "origin", 0), ("Char", 0, "code", 0),
    ("Hex", 0, "number", 0), ("List", 0, "size", 1), ("List", 0, "rows", 2), ("List", 1, "columns", 2), ("NewList", 0, "size", 1),
    ("NewList", 0, "rows", 2), ("NewList", 1, "columns", 2), ("Insert", 1, "index", 0), ("Del", 1, "index", 0), ("Find", 2, "column", 0),
    ("Sort", 1, "column", 0), ("List2Str", 1, "start", 0), ("List2Str", 2, "end", 0), ("Random", 0, "limit", 0), ("SRandom", 0, "seed", 0),
    ("AddDays", 1, "days", 0), ("Int2Bytes", 0, "number", 0), ("SysSleep", 0, "milliseconds", 0),
];

/// the built-ins that a program's own function of the same name takes the place of, beside those of the compiler's table
const REPLACED: [&str; 33] = [
    "add", "ascii", "char", "classname", "copy", "dec", "del", "eval", "fabs", "floor", "insert", "isglobal", "islist", "isnull", "isnumber",
    "isstring", "left", "len", "list", "lower", "max", "min", "newlist", "number", "parentclassname", "raise", "ref", "reference", "right", "string",
    "substr", "trim", "upper",
];

fn type_word(l: u8) -> &'static str {
    match l {
        b't' => "text",
        b'i' => "integer",
        b'd' => "decimal",
        b'f' => "float",
        b'b' => "boolean",
        _ => "number",
    }
}

fn is_number(l: u8) -> bool {
    matches!(l, b'i' | b'd' | b'f' | b'n')
}

fn out_of_parentheses(mut n: Node) -> Node {
    while n.is(K::ParenthesizedExpression) && n.named_count() == 1 {
        n = n.nth(0);
    }
    n
}

/// a quotient of two whole numbers that no decimal says exactly
fn has_no_decimal(a: Node, b: Node) -> bool {
    let whole = |n: Node| n.is(K::Number).then(|| whole_number(n.text())).flatten();
    let (Some(x), Some(y)) = (whole(a), whole(b)) else { return false };
    let (mut p, mut q) = (x.unsigned_abs(), y.unsigned_abs());
    while q != 0 {
        (p, q) = (q, p % q);
    }
    let mut left = if y == 0 { 1 } else { y.unsigned_abs() / p };
    for f in [2, 5] {
        while left % f == 0 {
            left /= f;
        }
    }
    left != 1
}

// ---- what a `#haro:` line promises

/// what makes the second call of a function do more, or answer otherwise, than its first
pub fn impure<'t>(n: Node<'t>) -> Option<(Vec<u8>, Node<'t>)> {
    const MOVES: [&str; 16] = [
        "random", "clock", "date", "time", "epochtime", "read", "write", "fopen", "fwrite", "fread", "remove", "system", "eval", "loadlib", "loadlibfile",
        "input",
    ];
    let first = n.kid(0).filter(|k| k.is(K::Identifier)).map(Node::text);
    let why = match (n.kind(), first) {
        (K::SeeStatement, _) => words!["prints"],
        (K::AssignmentExpression, Some([b'$', ..])) => words!["writes a global"],
        (K::CallExpression, Some(f)) if one_of(f, &MOVES) => words!["calls ", f, "()"],
        _ => return None,
    };
    Some((why, n))
}

/// where the next definition begins after a place, or `limit`
pub fn next_definition(root: Node, after: u32, limit: u32) -> u32 {
    root.walk().filter(|n| defines(*n) && n.start() > after).map(Node::start).min().unwrap_or(limit).min(limit)
}

/// the first answer among the nodes that begin in `from..to`, and those under them
pub fn first_in<'t, T>(n: Node<'t>, from: u32, to: u32, ask: &impl Fn(Node<'t>) -> Option<T>) -> Option<T> {
    if (from..to).contains(&n.start()) { n.walk().find_map(ask) } else { n.kids().find_map(|k| first_in(k, from, to, ask)) }
}

/// the names of a class's attributes, in lowercase, those before its first method
pub fn attributes(class: Node) -> HashSet<Vec<u8>> {
    let own = class.kids().take_while(|k| !defines(*k)).filter(|k| k.is(K::ExpressionStatement));
    let target = |s: Node| {
        let inner = s.named_kid(0)?;
        let t = if inner.is(K::AssignmentExpression) { inner.kid(0).unwrap_or(inner) } else { inner };
        let name = t.is(K::Identifier).then(|| t.text())?;
        Some(match name {
            [b'@', rest @ ..] if !rest.is_empty() => rest,
            _ => name,
        }
        .to_ascii_lowercase())
    };
    own.filter_map(target).collect()
}

/// what a node reads of the object it stands in
pub fn reads_object<'t>(n: Node<'t>, attributes: &HashSet<Vec<u8>>) -> Option<&'t [u8]> {
    match n.kind() {
        K::SelfWord => {
            let member = n.parent().filter(|p| p.is(K::MemberExpression));
            let called = member.and_then(Node::parent).is_some_and(|p| p.is(K::CallExpression));
            match member {
                None => Some(b"This"),
                Some(_) if called => None,
                Some(_) => Some(b"This.<attribute>"),
            }
        }
        K::Identifier => {
            let t = n.text();
            (matches!(t, [b'@', _, ..]) || attributes.contains(&t.to_ascii_lowercase())).then_some(t)
        }
        _ => None,
    }
}

/// `name = value, name = value`: a value may be empty, and one in brackets or in quotes holds its commas
fn defaults(body: &[u8]) -> Vec<(&[u8], &[u8])> {
    let (mut depth, mut quote, mut from, mut all) = (0i32, 0u8, 0, vec![]);
    for i in 0..=body.len() {
        let c = body.get(i).copied();
        match c {
            Some(q) if quote != 0 => {
                if q == quote {
                    quote = 0;
                }
                continue;
            }
            Some(q @ (b'\'' | b'"')) => {
                quote = q;
                continue;
            }
            Some(b'[' | b'(') => depth += 1,
            Some(b']' | b')') => depth -= 1,
            _ => {}
        }
        if c.is_none_or(|c| c == b',') && depth <= 0 {
            let piece = trim(&body[from..i], BLANKS);
            if !piece.is_empty() {
                let at = piece.iter().position(|b| *b == b'=');
                all.push(at.map_or((piece, &b""[..]), |at| (trim(&piece[..at], BLANKS), trim(&piece[at + 1..], BLANKS))));
            }
            from = i + 1;
        }
    }
    all
}

// ---- the pass

/// which function a call reaches
enum Reached<'a, 't> {
    /// one of this file
    Here(&'a Sig<'t>),
    /// one of another file of the program
    There(&'t str, &'a Sig<'t>),
    /// two files define it
    Either,
    Nothing,
}

pub struct Types<'a, 't> {
    file: &'a File<'t>,
    whole: &'a Whole<'t>,
    found: &'a mut Found,
    sigs: HashMap<Vec<u8>, Sig<'t>>,
    classes: HashMap<Vec<u8>, Class<'t>>,
    /// the `#haro:` line of each row
    anchors: HashMap<u32, &'t [u8]>,
    first_class: u32,
    names_hints: bool,
}

/// where the walk stands
#[derive(Clone, Default)]
struct In {
    class: bool,
    name: Option<Vec<u8>>,
}

impl<'a, 't> Types<'a, 't> {
    pub fn new(file: &'a File<'t>, whole: &'a Whole<'t>, found: &'a mut Found) -> Types<'a, 't> {
        let mut sigs = HashMap::new();
        for s in top_sigs(file) {
            sigs.entry(s.low.clone()).or_insert(s);
        }
        let notes = file.root.walk().filter(|n| n.is(K::Comment));
        let anchors = notes.filter_map(|n| Some((n.row(), trim(n.text().strip_prefix(b"#haro:")?, BLANKS)))).collect();
        let (first_class, names_hints) = (first_class(file.root), names_hints(file.written));
        Types { file, whole, found, sigs, classes: classes(file), anchors, first_class, names_hints }
    }

    fn say(&mut self, n: Node<'t>, rule: &'static Rule, words: Vec<u8>) {
        self.found.say(n, rule, words);
    }

    /// what is nowhere: a run's error, or only a claim about what the program defines when the reader closed its names
    fn say_nowhere(&mut self, n: Node<'t>, rule: &'static Rule, closed: Vec<u8>, open: Vec<u8>) {
        if self.whole.closed { self.found.say_why(n, rule, closed, rules::CLOSED.as_bytes()) } else { self.found.say(n, rule, open) }
    }

    pub fn visit(&mut self) {
        self.at(self.file.root, &In::default());
        if self.file.haro && !planted("check-outside") {
            self.outside();
        }
    }

    fn at(&mut self, n: Node<'t>, outer: &In) {
        let mut here = outer.clone();
        here.class |= n.is(K::ClassDefinition);
        match n.kind() {
            K::FunctionDefinition => {
                if !outer.class && n.row() < self.first_class {
                    self.never_given(n, std::iter::once(n), false);
                }
                self.anchor(n);
            }
            K::ClassDefinition => {
                self.methods_never_given(n);
                if let Some(name) = n.field(F::Name) {
                    here.name = Some(name.text().to_ascii_lowercase());
                }
                self.parent_nowhere(n);
            }
            K::BraceExpression => {
                for (i, k) in n.named_kids().enumerate() {
                    here.class |= i > 0;
                    self.at(k, &here);
                }
                return;
            }
            K::ImportStatement => self.package_nowhere(n),
            K::NewExpression => {
                self.class_nowhere(n);
                for k in n.named_kids() {
                    let head = matches!(k.kind(), K::QualifiedIdentifier | K::Identifier | K::Arguments);
                    self.at(k, &In { class: here.class || !head, name: here.name.clone() });
                }
                return;
            }
            _ => {}
        }
        if self.file.haro {
            self.haro(n);
        }
        match n.kind() {
            K::FunctionDefinition => self.function(n),
            K::CallExpression => self.call(n, &here),
            _ => {}
        }
        for k in n.kids() {
            self.at(k, &here);
        }
    }

    // ---- a text from outside at a door

    /// each definition, each class's attributes and the program's own statements, apart: the names of one are not another's
    fn outside(&mut self) {
        let root = self.file.root;
        let mut said = self.flow(None, root.named_kids());
        for n in root.named_kids().filter(|n| defines(*n)) {
            if n.is(K::FunctionDefinition) {
                said.extend(self.flow(None, outside::body(n)));
                continue;
            }
            let class = n.field(F::Name).map(|c| c.text().to_ascii_lowercase()).unwrap_or_default();
            said.extend(self.flow(Some(&class), n.named_kids()));
            for m in n.named_kids().filter(|k| k.is(K::FunctionDefinition)) {
                said.extend(self.flow(Some(&class), outside::body(m)));
            }
        }
        said.into_iter().for_each(|(n, rule, words)| self.say(n, rule, words));
    }

    fn flow(&self, class: Option<&[u8]>, of: impl Iterator<Item = Node<'t>>) -> Vec<(Node<'t>, &'static Rule, Vec<u8>)> {
        let reaches = |name: &'t [u8]| self.called(class, name);
        let mut flow = Flow { reaches: &reaches, class: class.is_some(), said: vec![] };
        flow.all(of, &mut HashMap::new());
        flow.said
    }

    fn called(&self, class: Option<&[u8]>, name: &[u8]) -> Called {
        // a call of what an expression answers, a method's for one
        if name.is_empty() {
            return Called::Other;
        }
        let low = name.to_ascii_lowercase();
        let reached = class.map_or_else(|| Some(self.function_of(&low)), |c| self.method_of(c, &low));
        let here = || self.file.root.named_kids().find(|f| f.is(K::FunctionDefinition) && f.field(F::Name).is_some_and(|n| n.text() == name));
        match reached {
            Some(Reached::Here(s) | Reached::There(_, s)) => if s.unjudged { Called::Unjudged } else { Called::Other },
            Some(Reached::Nothing) => match here() {
                Some(f) if unjudged(self.file, f) => Called::Unjudged,
                Some(_) => Called::Other,
                None if self.whole.bare.contains(&low) || planted("check-method") && self.defined(name) == Some(true) => Called::Other,
                None => Called::Builtin,
            },
            _ => Called::Other,
        }
    }

    // ---- a .haro file shows the types of what it writes

    /// whether the program defines a function, a method or a class of this name; None when that is not known
    fn defined(&self, name: &[u8]) -> Option<bool> {
        let names = self.whole.reads.as_ref().map(|r| &r.defined).or(self.whole.reach.as_ref().map(|r| &r.defined))?;
        Some(names.contains(&name.to_ascii_lowercase()))
    }

    /// the letter of the type a node shows: of its name, of its literal, or of the one type its call answers
    fn shown(&self, n: Node<'t>) -> Option<u8> {
        let n = out_of_parentheses(n);
        match n.kind() {
            K::Identifier => Compiler::letter_of(n.text()).filter(|l| b"tidfnb".contains(l)),
            K::CallExpression => {
                let name = n.named_kid(0).filter(|c| c.is(K::Identifier))?.text();
                let (l, first) = ONE_ANSWER.iter().find_map(|(l, all)| Some((*l, one_of_at(name, all)? == 0)))?;
                let converts = first && b"idft".contains(&l);
                // a method takes the built-in's place in its class and in braces alone
                let here = above(n).any(|k| matches!(k.kind(), K::ClassDefinition | K::BraceExpression)) || planted("check-method");
                let replaced = self.whole.bare.contains(&name.to_ascii_lowercase());
                (!replaced && self.defined(name).map_or(converts, |d| !d || !here)).then_some(l)
            }
            _ => literal_letter(n).filter(|l| b"tidfb".contains(l)),
        }
    }

    /// `d` or `f` when a node shows it is a decimal or a float
    fn fraction(&self, n: Node<'t>) -> Option<u8> {
        let n = out_of_parentheses(n);
        if n.is(K::BinaryExpression) && n.named_count() == 2 && op_of(n) == K::Slash {
            let float = [n.nth(0), n.nth(1)].iter().any(|s| self.shown(*s) == Some(b'f'));
            return Some(if float { b'f' } else { b'd' });
        }
        self.shown(n).filter(|l| matches!(l, b'd' | b'f'))
    }

    fn haro(&mut self, n: Node<'t>) {
        match n.kind() {
            K::BinaryExpression if n.named_count() == 2 => self.sum(n),
            K::AssignmentExpression if n.named_count() >= 2 && op_of(n) == K::Assign => {
                let (to, value) = (n.nth(0), out_of_parentheses(n.nth(1)));
                if to.is(K::Identifier) && value.is(K::BinaryExpression) && Compiler::letter_of(to.text()) == Some(b'i') && op_of(value) == K::Slash {
                    let said = "` is lettered i, an integer, and is given a quotient, which is a decimal — Error (TYPE_LETTER) the moment this line runs";
                    self.say(value, &rules::TYPE_LETTER, words!["`", to.text(), said]);
                }
            }
            K::SubscriptExpression if n.named_count() >= 2 => {
                let index = n.nth(1);
                if let Some(l @ (b'd' | b'f')) = self.shown(index) {
                    let said = words!["the index `", index.text(), "` is a ", type_word(l), " — Error (INDEX_NOT_INTEGER) the moment this line runs"];
                    self.say(index, &rules::INDEX_NOT_INTEGER, said);
                }
            }
            K::FunctionDefinition => self.takes_a_builtin(n),
            K::ExpressionStatement if n.named_count() == 1 => self.bare_name(n),
            K::CallExpression => self.whole_arguments(n),
            _ => {}
        }
    }

    /// `+`, `-`, `*` and `/` of two sides that a run refuses whatever they hold
    fn sum(&mut self, n: Node<'t>) {
        let sign = match op_of(n) {
            K::Plus => " + ",
            K::Minus => " - ",
            K::Star => " * ",
            K::Slash => " / ",
            _ => return,
        };
        let (a, b) = (n.nth(0), n.nth(1));
        if let (Some(x), Some(y)) = (self.shown(a), self.shown(b)) {
            let text_and = |t: u8, o: u8| t == b't' && (is_number(o) || o == b'b');
            let float_and = |f: u8, o: u8| f == b'f' && matches!(o, b'd' | b'i');
            let both = |name: &str| words![type_word(x), sign, type_word(y), " — Error (", name, ") the moment this line runs"];
            if text_and(x, y) || text_and(y, x) {
                return self.say(n, &rules::NO_COERCION, both("NO_COERCION"));
            }
            if (float_and(x, y) || float_and(y, x)) && !planted("number-mix") {
                return self.say(n, &rules::NUMBER_MIX, both("NUMBER_MIX"));
            }
        }
        if sign == " / " && has_no_decimal(a, b) {
            self.say(n, &rules::DECIMAL_INEXACT, words![n.text(), " has no exact decimal — Error (DECIMAL_INEXACT) the moment this line runs"]);
        }
    }

    /// a function that carries a built-in's name
    fn takes_a_builtin(&mut self, n: Node<'t>) {
        let Some(name) = n.field(F::Name).filter(|_| n.kid(0).is_some_and(|k| k.text() == b"func")) else { return };
        let low = name.text().to_ascii_lowercase();
        if builtin::rows(&low).is_empty() && !one_of(&low, &REPLACED) && !builtin::serves(&low) {
            return;
        }
        let spelled = builtin::spelled(&low).map_or(name.text(), str::as_bytes);
        let said = "` in every file of the program, the libraries it loads included";
        self.say(name, &rules::BUILTIN_REPLACED, words!["the function `", name.text(), "` takes the place of the built-in `", spelled, said]);
    }

    /// a name alone on its line
    fn bare_name(&mut self, n: Node<'t>) {
        let id = n.nth(0);
        if !id.is(K::Identifier) || n.parent().is_some_and(|p| p.is(K::ClassDefinition)) || crate::lift::begins_block(n) && !planted("block-word") {
            return;
        }
        let name = id.text();
        let holds = one_of(name, &["nl", "tab", "cr", "stdin", "stdout", "stderr", "sysargv", "this", "self", "super"]);
        if name.len() < 2 || name[0] == b'$' || Compiler::letter_of(name).is_some() || holds {
            return self.say(id, &rules::BARE_NAME, words!["`", name, "` alone on its line does nothing"]);
        }
        if ["let", "var", "const", "local", "dim", "auto"].iter().any(|w| w.as_bytes() == name) {
            let said = "` is no word of Haro, and is read as a name that holds nothing — Error (R24) the moment this line runs";
            return self.say(id, &rules::BARE_WORD, words!["`", name, said]);
        }
        let why = words!["A call takes its parentheses, with nothing between them when the function takes nothing: ", name, "()."];
        let said = words!["`", name, "` alone on its line is a name that holds nothing — Error (R24) the moment this line runs"];
        self.found.say_why(id, &rules::BARE_CALL, said, why);
    }

    /// an argument of a built-in that takes an integer and is given a decimal or a float
    fn whole_arguments(&mut self, n: Node<'t>) {
        let (name, count) = (callee(n), argument_count(n));
        for (_, at, what, asked) in WHOLE.iter().filter(|w| w.0.as_bytes() == name) {
            let of_a_map = !planted("map-del") && name == b"Del" && argument(n, 0).is_some_and(|m| m.is(K::Identifier) && Compiler::letter_of(m.text()) == Some(b'm'));
            if *asked != 0 && *asked != count || of_a_map {
                continue;
            }
            if let Some(a) = argument(n, *at)
                && let Some(l) = self.fraction(a)
            {
                let said = " takes an integer — Error (INTEGER_EXPECTED) the moment this line runs";
                self.say(a, &rules::INTEGER_EXPECTED, words!["`", a.text(), "` is a ", type_word(l), ", and ", name, "'s ", *what, said]);
            }
        }
    }

    // ---- the hints of a definition

    fn no_hint(&mut self, at: Node<'t>, t: &[u8]) {
        if one_of(t, &HINTS) {
            return;
        }
        match meant(t) {
            Some("") => self.say(at, &rules::NO_ANY_TYPE, words!["'", t, "' is not one of Ring's type hints, and Ring has no 'any'"]),
            Some(m) => self.say(at, &rules::NOT_A_HINT, words!["'", t, "' is not one of Ring's type hints — did you mean '", m, "'?"]),
            None => {}
        }
    }

    fn function(&mut self, n: Node<'t>) {
        let mut params = params_of(self.file, n);
        params.retain(|p| !p.hint.is_empty());
        for p in &params {
            self.no_hint(n, p.hint);
        }
        if let Some(a) = answer_hint(n) {
            let t = a.text();
            self.no_hint(a, t);
            if !self.names_hints && self.whole.hints_loaded {
                self.say(a, &rules::HINTS_IN_ANOTHER, words!["'", t, " func' needs typehints.ring, which this file does not load"]);
            } else if !self.names_hints {
                self.say(a, &rules::HINTS_MISSING, words!["'", t, " func' raises Error (R24) — nothing here loads typehints.ring"]);
            }
            n.kids().for_each(|k| self.returns(k, t));
        }
        for p in params.iter().filter(|p| group(p.hint).is_some()) {
            n.kids().for_each(|k| self.assigns(k, p));
        }
    }

    fn assigns(&mut self, n: Node<'t>, p: &Param<'t>) {
        if defines(n) || matches!(n.kind(), K::BraceExpression | K::NewExpression) {
            return;
        }
        if n.is(K::AssignmentExpression)
            && n.named_count() >= 2
            && n.nth(0).is(K::Identifier)
            && n.nth(0).text().eq_ignore_ascii_case(p.name)
            && let Some(l) = against(n.nth(1), p.hint)
        {
            let said = words!["'", p.name, "' is declared '", p.hint, " ", p.name, "' and reassigned here to a literal ", l.word()];
            self.say(n, &rules::ASSIGNED_AGAINST, said);
        }
        n.kids().for_each(|k| self.assigns(k, p));
    }

    fn returns(&mut self, n: Node<'t>, hint: &'t [u8]) {
        if defines(n) {
            return;
        }
        if n.is(K::ReturnStatement)
            && let Some(v) = n.named_kid(0)
            && let Some(l) = against(v, hint)
        {
            self.say(v, &rules::RETURN_MISMATCH, words!["declared '", hint, "', returns a literal ", l.word()]);
        }
        n.kids().for_each(|k| self.returns(k, hint));
    }

    // ---- what a call reaches

    fn function_of(&self, low: &[u8]) -> Reached<'_, 't> {
        let other = self.whole.others.get(low);
        match (other, self.sigs.get(low)) {
            (Some(None), _) => Reached::Either,
            (_, Some(s)) => Reached::Here(s),
            (Some(Some((path, s))), None) => Reached::There(path, s),
            (None, None) => Reached::Nothing,
        }
    }

    /// A method of the class or of its parents, and a function when none has the name; None when a parent stands in another file.
    fn method_of(&self, class: &[u8], low: &[u8]) -> Option<Reached<'_, 't>> {
        let mut c = self.classes.get(class)?;
        for _ in 0..32 {
            if let Some(m) = c.methods.iter().find(|m| m.low == low) {
                return Some(Reached::Here(m));
            }
            if c.parent.is_empty() {
                return Some(self.function_of(low));
            }
            c = self.classes.get(&c.parent)?;
        }
        None
    }

    fn call(&mut self, n: Node<'t>, here: &In) {
        let name = callee(n);
        let goes_on = |p: Node<'t>| p.is(K::ExpressionStatement) && continues(p) && !planted("goes-on");
        if name.is_empty() || n.parent().is_some_and(|p| p.is(K::CallKeywordExpression) || goes_on(p)) {
            return;
        }
        let low = name.to_ascii_lowercase();
        let reached = if here.class {
            let Some(r) = here.name.as_ref().and_then(|c| self.method_of(c, &low)) else { return };
            r
        } else {
            self.function_of(&low)
        };
        let (path, sig) = match reached {
            Reached::Nothing => return self.nowhere(n, name, &low),
            Reached::Either => return,
            Reached::Here(s) => (None, s.clone()),
            Reached::There(path, s) => (Some(path), s.clone()),
        };
        let (given, takes) = (argument_count(n), sig.params.len() as u32);
        if given < takes && sig.some_optional() {
            return;
        }
        if given != takes {
            let rule = match (here.class, path) {
                (true, None) => &rules::ARITY_OF_METHOD,
                (true, _) => &rules::ARITY_BEYOND_CLASS,
                (false, None) => &rules::ARITY,
                _ => &rules::ARITY_OF_LOADED,
            };
            let code = if given < takes { "R19" } else { "R20" };
            let mut said = words![sig.name, "() takes ", takes, " argument(s), called with ", given, " — Error (", code, ") at run time"];
            if let Some(p) = path {
                said.extend(words![" (defined in ", p, ")"]);
            }
            return self.say(n, rule, said);
        }
        if !here.class {
            self.arguments(n, &sig);
        }
    }

    /// the literals and the calls given to parameters whose hints say something else
    fn arguments(&mut self, n: Node<'t>, sig: &Sig<'t>) {
        for (i, p) in sig.params.iter().enumerate().filter(|(_, p)| !p.hint.is_empty()) {
            let Some(a) = argument(n, i as u32) else { continue };
            if let Some(l) = against(a, p.hint) {
                let said = words![sig.name, "() declares '", p.hint, " ", p.name, "', called here with a literal ", l.word()];
                self.say(a, &rules::ARGUMENT_MISMATCH, said);
            }
            if !a.is(K::CallExpression) || callee(a).is_empty() {
                continue;
            }
            let answers = match self.function_of(&callee(a).to_ascii_lowercase()) {
                Reached::Here(s) | Reached::There(_, s) => s.answers,
                _ => continue,
            };
            if let (Some(x), Some(y)) = (group(answers), group(p.hint))
                && x != y
            {
                let but = words!["', but ", callee(a), "() declares that it returns ", answers];
                self.say(a, &rules::RETURN_AGAINST, words![sig.name, "() declares '", p.hint, " ", p.name, but]);
            }
        }
    }

    fn nowhere(&mut self, n: Node<'t>, name: &[u8], low: &[u8]) {
        let brace = inside_brace(n) && !planted("brace");
        if self.whole.reach.as_ref().is_none_or(|r| r.defined.contains(low)) || builtin::known(low) || brace {
            return;
        }
        let closed = "() is not defined anywhere this file can reach -- checked closed: a name only eval, loadlib or an admission could make counts as absent";
        let open = "() is not defined anywhere this file can reach — Error (R3) the moment this line runs";
        self.say_nowhere(n, &rules::UNDEFINED_FUNCTION, words![name, closed], words![name, open]);
    }

    // ---- a class, a parent, a package

    /// the one word of a name that says no package, when no class of the program has it
    fn class_missing(&self, q: Node<'t>) -> Option<Node<'t>> {
        let id = q.named_kid(0).filter(|id| q.named_count() == 1 && id.is(K::Identifier))?;
        (!self.whole.reach.as_ref()?.classes.contains(&id.text().to_ascii_lowercase())).then_some(id)
    }

    fn class_nowhere(&mut self, n: Node<'t>) {
        let head = n.named_kids().find(|k| k.is(K::QualifiedIdentifier));
        let Some(id) = head.and_then(|q| self.class_missing(q)).filter(|_| !inside_brace(n)) else { return };
        let said = words!["new ", id.text(), " -- no class of that name exists anywhere this program can load"];
        let run = ": Error (R11) the moment this line runs";
        self.say_nowhere(id, &rules::UNKNOWN_CLASS, words![&said, " -- checked closed"], words![&said, run]);
    }

    fn parent_nowhere(&mut self, n: Node<'t>) {
        let parent = n.named_kids().find(|k| k.is(K::ClassParent)).filter(|p| p.named_count() == 1).map(|p| p.nth(0));
        let Some(id) = parent.filter(|q| q.is(K::QualifiedIdentifier)).and_then(|q| self.class_missing(q)) else { return };
        let said = words!["from ", id.text(), " -- no class of that name exists anywhere this program can load"];
        let run = ": Error (R15) when this class is first instantiated";
        self.say_nowhere(id, &rules::UNKNOWN_PARENT, words![&said, " -- checked closed"], words![&said, run]);
    }

    fn package_nowhere(&mut self, n: Node<'t>) {
        let (Some(reach), Some(q)) = (&self.whole.reach, n.named_kids().find(|k| k.is(K::QualifiedIdentifier))) else { return };
        if dotted(q).is_none_or(|name| reach.packages.contains(&name)) {
            return;
        }
        let said = words!["import ", q.text(), " -- no package of that name exists anywhere this program can load"];
        let run = ": Error (R25) the moment this line runs";
        self.say_nowhere(q, &rules::UNKNOWN_PACKAGE, words![&said, " -- checked closed"], words![&said, run]);
    }

    // ---- a name read that nothing gives a value to

    /// a method holds what follows its header, up to the next
    fn methods_never_given(&mut self, class: Node<'t>) {
        let kids: Vec<_> = class.kids().collect();
        let heads = kids.iter().enumerate().filter(|(_, k)| k.is(K::FunctionDefinition));
        for (i, head) in heads {
            let end = kids[i + 1..].iter().position(|k| defines(*k)).map_or(kids.len(), |n| i + 1 + n);
            self.never_given(*head, kids[i..end].iter().copied(), true);
        }
    }

    /// The reads of a function of a name that it never gives a value to, and no file does; in a method, of a global alone.
    fn never_given(&mut self, f: Node<'t>, parts: impl Iterator<Item = Node<'t>> + Clone, global_only: bool) {
        if self.whole.reads.is_none() {
            return;
        }
        let mut given: HashSet<Vec<u8>> = params_of(self.file, f).iter().map(|p| p.name.to_ascii_lowercase()).collect();
        parts.clone().for_each(|p| writes(p, &mut given));
        let mut reads = vec![];
        parts.for_each(|p| p.kids().for_each(|k| read_by(k, &mut reads)));
        for n in reads {
            let low = n.text().to_ascii_lowercase();
            if global_only && !low.starts_with(b"$") || given.contains(&low) || self.whole.reads.as_ref().is_some_and(|r| r.globals.contains(&low)) {
                continue;
            }
            if is_no_read(n) && !planted("no-read") || one_of(&low, &BORN) || of_clause(n) && !planted("clause-check") {
                continue;
            }
            let said = words![n.text(), " is read here, and nothing anywhere assigns it"];
            let run = " -- Error (R24) the moment this line runs";
            self.say_nowhere(n, &rules::UNINITIALIZED, words![&said, " -- checked closed"], words![&said, run]);
            given.insert(low);
        }
    }

    // ---- a `#haro:` line

    fn anchor(&mut self, f: Node<'t>) {
        let row = f.row();
        let Some(verb) = self.anchors.get(&row).or_else(|| self.anchors.get(&row.checked_sub(1)?)).copied() else { return };
        if let Some(body) = verb.strip_prefix(b"default") {
            return self.default_line(f, trim(body, BLANKS));
        }
        if verb.starts_with(b"named") {
            return;
        }
        if verb != b"cache" {
            return self.say(f, &rules::ANCHOR_UNKNOWN, words!["#haro: ", verb, " is not a verb this version knows"]);
        }
        let root = self.file.root;
        if row >= self.first_class {
            let class = root.kids().filter(|k| k.is(K::ClassDefinition) && k.row() <= row).last();
            let own = class.map(attributes).unwrap_or_default();
            let end = next_definition(root, f.start(), root.text().len() as u32);
            if let Some(what) = first_in(root, f.start(), end, &|n| reads_object(n, &own)) {
                let said = words!["#haro: cache on a method that reads ", what, " -- an object cannot be part of a cache key"];
                return self.say(f, &rules::CACHE_READS_OBJECT, said);
            }
        }
        if let Some((why, at)) = f.walk().find_map(impure) {
            let said = words!["#haro: cache on a function that ", why, " -- its answer does not depend on its arguments alone"];
            self.say(at, &rules::CACHE_IMPURE, said);
        }
    }

    fn default_line(&mut self, f: Node<'t>, body: &'t [u8]) {
        let (all, params) = (defaults(body), params_of(self.file, f));
        for (name, value) in &all {
            if !params.iter().any(|p| p.name.eq_ignore_ascii_case(name)) {
                let said = words!["#haro: default names ", *name, ", which is not a parameter of this function"];
                return self.say(f, &rules::DEFAULT_OF_NONE, said);
            }
            if value.is_empty() {
                let said = words!["#haro: default ", *name, " has no value -- write ", *name, " = <expr>"];
                return self.say(f, &rules::DEFAULT_WITHOUT_VALUE, said);
            }
        }
        let has = |p: &Param| all.iter().any(|d| d.0.eq_ignore_ascii_case(p.name));
        if let Some(p) = params.iter().skip_while(|p| !has(p)).find(|p| !has(p)) {
            let said = " without one after a parameter that has one -- defaults must run to the end of the list";
            self.say(f, &rules::DEFAULT_NOT_LAST, words!["#haro: default leaves ", p.name, said]);
        }
    }
}

fn one_of_at(name: &[u8], all: &[&str]) -> Option<usize> {
    all.iter().position(|w| w.as_bytes().eq_ignore_ascii_case(name))
}

/// whether the statement goes on from a dot that ended the line above
fn continues(statement: Node) -> bool {
    let mut last = statement.prev();
    while let Some(k) = last.and_then(Node::last_kid) {
        last = Some(k);
    }
    last.is_some_and(|k| k.is(K::Dot))
}

fn inside_brace(n: Node) -> bool {
    let near = above(n).take(128).find(|k| defines(*k) || matches!(k.kind(), K::BraceExpression | K::SourceFile));
    near.is_some_and(|k| k.is(K::BraceExpression))
}

/// the names a program holds before it gives them a value
const BORN: [&str; 15] = [
    "this", "true", "false", "nl", "null", "sysargv", "stdin", "stdout", "stderr", "tab", "cr", "ccatcherror", "ring_gettemp_var", "ring_settemp_var",
    "ringoptionalfunctions",
];

/// an identifier that is a word of the form it stands in, and reads nothing
fn is_no_read(n: Node) -> bool {
    let Some(up) = n.parent() else { return false };
    let block = lift::block_word(up).is_some() && up.parent().is_some_and(|p| p.is(K::TryStatement));
    // a function in braces may be read as a call of its own name
    let braced = |f: Node| {
        f.is(K::FunctionDefinition) && f.kids().any(|k| k.is(K::LBrace)) && f.field(F::Name).is_some_and(|m| m.text().eq_ignore_ascii_case(n.text()))
    };
    defines(up) || block || above(n).take(256).any(braced)
}

/// a scope of its own: what it reads and gives a value to is not the function's
fn apart(n: Node) -> bool {
    defines(n) || matches!(n.kind(), K::AnonymousFunction | K::BraceExpression)
}

/// whether a name has its value from the contract it stands in: an item of `all` or `some`, or `result`
fn of_clause(n: Node) -> bool {
    for p in above(n).take_while(|p| !apart(*p)) {
        match p.kind() {
            K::QuantifiedCondition if p.named_kid(0).is_some_and(|k| k.text().eq_ignore_ascii_case(n.text())) => return true,
            K::ContractClause => return n.text() == b"result" && p.kid(0).is_some_and(|k| k.is(K::Ensures)),
            _ => {}
        }
    }
    false
}

fn gives_a_value(n: Node) -> bool {
    matches!(n.kind(), K::AssignmentExpression | K::ForStatement | K::GiveStatement | K::PostfixExpression)
}

pub fn writes(n: Node, to: &mut HashSet<Vec<u8>>) {
    for k in n.kids().filter(|k| !apart(*k)) {
        if gives_a_value(k) || k.is(K::CatchClause) {
            to.extend(k.named_kid(0).filter(|t| t.is(K::Identifier)).map(|t| t.text().to_ascii_lowercase()));
        }
        writes(k, to);
    }
}

/// the names a node reads, in the order they stand
fn read_by<'t>(n: Node<'t>, to: &mut Vec<Node<'t>>) {
    if apart(n) {
        return;
    }
    match n.kind() {
        K::ParamList | K::QualifiedIdentifier | K::Symbol => {}
        K::Identifier => to.push(n),
        K::CallExpression => n.kids().skip(1).flat_map(Node::kids).for_each(|k| read_by(k, to)),
        K::NewExpression => n.named_kids().filter(|k| k.is(K::Arguments)).flat_map(Node::kids).for_each(|k| read_by(k, to)),
        K::MemberExpression => match n.kid(0) {
            Some(head) if head.is(K::Identifier) => to.push(head),
            Some(head) => head.kids().for_each(|k| read_by(k, to)),
            None => {}
        },
        _ if gives_a_value(n) => {
            let target = n.kids().position(|k| matches!(k.kind(), K::Identifier | K::MemberExpression | K::SubscriptExpression));
            for (i, k) in n.kids().enumerate() {
                if Some(i) != target {
                    read_by(k, to);
                } else if !k.is(K::Identifier) {
                    read_by(k, to);
                    // a list written into is read first
                    to.extend(k.kid(0).filter(|base| k.is(K::SubscriptExpression) && base.is(K::Identifier)));
                }
            }
        }
        _ => n.kids().for_each(|k| read_by(k, to)),
    }
}
