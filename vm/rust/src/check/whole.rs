//! What the files of a program declare together, and which names may be said to be nowhere: only those of a program whose every file was read,
//! that runs something, and that makes no name while it runs.
use super::types::{Sig, top_sigs};
use crate::compile::load::File;
use crate::kind::{F, K};
use crate::plant::planted;
use crate::tree::Node;
use std::collections::{HashMap, HashSet};

type Names = HashSet<Vec<u8>>;

/// the names a call, a `new` and an `import` may reach
#[derive(Default)]
pub struct Reach {
    pub defined: Names,
    pub classes: Names,
    pub packages: Names,
}

/// the names a function may read
#[derive(Default)]
pub struct Reads {
    pub defined: Names,
    pub globals: Names,
}

pub struct Whole<'t> {
    /// None when a name found nowhere may still be somewhere
    pub reach: Option<Reach>,
    pub reads: Option<Reads>,
    /// why one of the two is None
    pub reason: &'static str,
    /// whether a name made while the program runs counts as nowhere
    pub closed: bool,
    pub hints_loaded: bool,
    /// each function a file defines once, with the path of that file, when the names are closed; None for one that two files define
    pub others: HashMap<Vec<u8>, Option<(&'t str, Sig<'t>)>>,
    /// the functions and the classes, which a call by a bare name reaches outside a class; a method is none
    pub bare: Names,
}

const NOT_READ: &str = "a loaded file could not be read";
const A_LIBRARY: &str = "nothing in this unit runs -- no top level and no Main, so it is a library, and a library's calls resolve through whoever loads it; \
                         check the program that does";
const NOT_PARSED: &str = "a loaded file did not parse";
const ADMITS: &str = "the unit admits code while it runs (admitfile, admitcode, replacefile, replacecode)";
const LOADS_OR_EVALS: &str = "the unit calls loadlib() or eval()";

impl<'t> Whole<'t> {
    pub fn of(files: &[File<'t>], missing: u32, closed: bool) -> Whole<'t> {
        let (mut reach, mut reads, mut reason) = (true, true, "");
        let mut not = |why: &'static str| {
            (reach, reads) = (false, false);
            if reason.is_empty() {
                reason = why;
            }
        };
        if missing > 0 && !planted("missing") {
            not(NOT_READ);
        }
        if !files.is_empty() && !closed && !planted("a-library") && !files.iter().any(|f| runs(f.root)) {
            not(A_LIBRARY);
        }
        for f in files {
            let src = f.root.src();
            let parsed = !f.root.has_error();
            if !parsed {
                (reach, reads) = (false, false);
                reason = if reason.is_empty() { NOT_PARSED } else { reason };
            }
            if closed {
                continue;
            }
            for (names, why) in [(&ADMITTING[..], ADMITS), (&MAKING[..], LOADS_OR_EVALS)] {
                if reach && names.iter().any(|w| calls(src, w)) && !planted("open-world") {
                    reach = false;
                    reason = if reason.is_empty() { why } else { reason };
                }
            }
            reads &= !parsed || !evals(src).1 || planted("hidden-eval");
        }
        let (mut r, mut v) = (Reach::default(), Reads::default());
        for f in files {
            declared(f.root, &mut r);
            globals(f.root, &mut v.globals);
            v.globals.extend(evals(f.root.src()).0);
        }
        v.defined.clone_from(&r.defined);
        let mut bare = r.classes.clone();
        for n in files.iter().flat_map(|f| f.root.named_kids()).filter(|n| n.is(K::FunctionDefinition)) {
            bare.extend(n.field(F::Name).map(|x| x.text().to_ascii_lowercase()));
        }
        let mut others = HashMap::new();
        for f in files.iter().filter(|f| closed && !f.root.has_error()) {
            for s in top_sigs(f) {
                let twice = others.contains_key(&s.low);
                others.insert(s.low.clone(), (!twice).then_some((f.path, s)));
            }
        }
        let hints_loaded = files.iter().any(|f| names_hints(f.root.src()));
        Whole { reach: reach.then_some(r), reads: reads.then_some(v), reason, closed, hints_loaded, others, bare }
    }

    /// The program stands on a kept library, whose files are not read again: what they do that keeps a rule from looking counts as the program's own.
    pub fn stands_on(&mut self, library: u8) {
        if self.closed || planted("library-opens") {
            return;
        }
        for (bit, why) in [(ADMITS_CODE, ADMITS), (MAKES_NAMES, LOADS_OR_EVALS)] {
            if self.reach.is_some() && library & bit != 0 {
                self.reach = None;
                self.reason = if self.reason.is_empty() { why } else { self.reason };
            }
        }
        if library & HIDES_WRITES != 0 {
            self.reads = None;
        }
    }

    /// names that stand beside the program's files: a kept library's, or those of a list
    pub fn add<'n>(&mut self, names: impl Iterator<Item = &'n [u8]>) {
        for n in names {
            let low = n.to_ascii_lowercase();
            if let Some(r) = &mut self.reads {
                r.defined.insert(low.clone());
            }
            if let Some(r) = &mut self.reach {
                r.defined.insert(low);
            }
        }
    }

    pub fn add_classes<'n>(&mut self, names: impl Iterator<Item = &'n [u8]>) {
        if let Some(r) = &mut self.reach {
            r.classes.extend(names.map(<[u8]>::to_ascii_lowercase));
        }
    }

    /// why a read of a name is not looked at
    pub fn no_reads(&self) -> Option<&'static str> {
        self.reads.is_none().then_some(self.reason)
    }
}

const ADMITTING: [&str; 7] = ["admitfile", "admitcode", "replacefile", "replacecode", "admitapp", "replaceapp", "admitstart"];
const MAKING: [&str; 3] = ["loadlib", "loadlibfile", "eval"];

const ADMITS_CODE: u8 = 1;
const MAKES_NAMES: u8 = 2;
const HIDES_WRITES: u8 = 4;

/// What a file's text does that keeps a rule from looking: it admits code, it makes names that no file shows, or an `Eval` of it gives values to names
/// that cannot be read here. A kept library says it of its files, which a check of a program on it does not read again.
pub fn opens(src: &[u8]) -> u8 {
    let says = |names: &[&str], bit| if names.iter().any(|w| calls(src, w)) { bit } else { 0 };
    says(&ADMITTING, ADMITS_CODE) | says(&MAKING, MAKES_NAMES) | if evals(src).1 { HIDES_WRITES } else { 0 }
}

/// whether a text speaks of the library of type hints
pub fn names_hints(src: &[u8]) -> bool {
    memchr_word(src, b"typehints")
}

fn memchr_word(src: &[u8], w: &[u8]) -> bool {
    src.windows(w.len()).any(|x| x == w)
}

/// Whether a file runs something: a statement before its definitions, or a function called main before its classes.
fn runs(root: Node) -> bool {
    let (mut definition, mut class) = (false, false);
    for c in root.named_kids() {
        match c.kind() {
            K::Comment | K::LoadStatement => {}
            K::FunctionDefinition => {
                if !class && c.field(F::Name).is_some_and(|n| n.text().eq_ignore_ascii_case(b"main")) {
                    return true;
                }
                definition |= !c.closed_by_end();
            }
            K::ClassDefinition | K::PackageDefinition => {
                definition |= !c.closed_by_end();
                class |= !c.closed_by_end();
            }
            _ if !definition => return true,
            _ => {}
        }
    }
    false
}

fn past_blanks(src: &[u8], i: usize) -> usize {
    i + src[i..].iter().take_while(|b| matches!(b, b' ' | b'\t')).count()
}

/// Whether a text holds this word before a `(`, wherever it stands: what a comment or a text says counts, so nothing is missed.
fn calls(src: &[u8], word: &str) -> bool {
    let mut i = 0;
    while i + word.len() < src.len() {
        if src[i..i + word.len()].eq_ignore_ascii_case(word.as_bytes()) {
            i = past_blanks(src, i + word.len());
            if src.get(i) == Some(&b'(') {
                return true;
            }
        }
        i += 1;
    }
    false
}

/// The names that the `Eval`s of a text give a value to, and whether one of them does what cannot be read here.
fn evals(src: &[u8]) -> (Vec<Vec<u8>>, bool) {
    let (mut names, mut hidden, mut i) = (vec![], false, 0);
    while i + 4 < src.len() {
        let word = src[i..i + 4].eq_ignore_ascii_case(b"eval") && !(i > 0 && (src[i - 1].is_ascii_alphanumeric() || src[i - 1] == b'_'));
        let at = if word { past_blanks(src, i + 4) } else { 0 };
        if word && src.get(at) == Some(&b'(') {
            i = at + 1;
            match given_to(src[i..].split(|b| *b == b'\n').next().unwrap_or_default()) {
                Some(n) => names.push(n.to_ascii_lowercase()),
                None => hidden = true,
            }
        }
        i += 1;
    }
    (names, hidden)
}

/// the name that a literal text begins by giving a value to: `"name = ...`
fn given_to(t: &[u8]) -> Option<&[u8]> {
    let from = past_blanks(t, 0);
    t.get(from).filter(|b| matches!(b, b'"' | b'\''))?;
    let from = past_blanks(t, from + 1);
    let mark = usize::from(matches!(t.get(from), Some(b'$' | b'@')));
    let letter = |b: &&u8| b.is_ascii_alphanumeric() || **b == b'_';
    t.get(from + mark).filter(|b| b.is_ascii_alphabetic() || **b == b'_')?;
    let end = from + mark + t[from + mark..].iter().take_while(letter).count();
    let at = past_blanks(t, end);
    (t.get(at) == Some(&b'=') && t.get(at + 1) != Some(&b'=')).then_some(&t[from..end])
}

fn declared(root: Node, to: &mut Reach) {
    for n in root.walk() {
        let name = || n.field(F::Name).map(|x| x.text().to_ascii_lowercase());
        match n.kind() {
            K::FunctionDefinition => to.defined.extend(name()),
            K::ClassDefinition => {
                to.defined.extend(name());
                to.classes.extend(name());
            }
            K::PackageDefinition => to.packages.extend(n.named_kids().find(|k| k.is(K::QualifiedIdentifier)).and_then(dotted)),
            _ => {}
        }
    }
}

/// the whole name of a package, in lowercase
pub fn dotted(q: Node) -> Option<Vec<u8>> {
    let parts: Option<Vec<_>> = q.named_kids().map(|p| p.is(K::Identifier).then(|| p.text().to_ascii_lowercase())).collect();
    parts.map(|p| p.join(&b"."[..])).filter(|n| !n.is_empty())
}

/// the names given a value outside every function
fn globals(n: Node, to: &mut Names) {
    match n.kind() {
        K::FunctionDefinition | K::ClassDefinition | K::AnonymousFunction | K::BraceExpression => return,
        K::AssignmentExpression | K::ForStatement | K::GiveStatement => {
            to.extend(n.named_kid(0).filter(|c| c.is(K::Identifier)).map(|c| c.text().to_ascii_lowercase()));
        }
        _ => {}
    }
    n.kids().for_each(|k| globals(k, to));
}
