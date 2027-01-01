//! A text from outside that a file shows going to a door or to `Eval` (`run/outside.rs` is the rule as a run applies it). The walk goes through
//! the statements in the order they run, and keeps the names that hold such a text whatever path led there. What only some paths give is not said.
use super::rules;
use super::rules::Rule;
use super::types::writes;
use super::{argument, argument_count, arguments, callee, defines, whole_number};
use crate::builtin::{self, Builtin as B};
use crate::compile::{Compiler, op_of};
use crate::kind::{F, K};
use crate::plant::planted;
use crate::run::outside::{carries, code_words, door_words, doors, name_words};
use crate::tree::Node;
use crate::value::Outside;
use std::collections::{HashMap, HashSet};

/// what a call reaches
#[derive(Clone, Copy, PartialEq)]
pub enum Called {
    Builtin,
    /// a function of the program whose header ends with `unjudged`
    Unjudged,
    Other,
}

/// where a text came from, in how many lists it stands
type Came = (Outside, u8);
type Names = HashMap<Vec<u8>, Came>;

pub struct Flow<'a, 't> {
    pub reaches: &'a dyn Fn(&'t [u8]) -> Called,
    /// inside a class a call may give another value to a name, which an attribute may be
    pub class: bool,
    pub said: Vec<(Node<'t>, &'static Rule, Vec<u8>)>,
}

impl<'t> Flow<'_, 't> {
    /// Statements one after the other; false when none that stands after them is reached.
    pub fn all(&mut self, of: impl Iterator<Item = Node<'t>>, names: &mut Names) -> bool {
        let mut goes_on = true;
        for n in of {
            goes_on &= self.one(n, names);
        }
        goes_on
    }

    fn one(&mut self, n: Node<'t>, names: &mut Names) -> bool {
        match n.kind() {
            _ if defines(n) => true,
            K::AnonymousFunction => {
                self.all(n.named_kids(), &mut Names::new());
                true
            }
            K::BraceExpression => {
                for to in n.walk().filter(|k| k.is(K::AssignmentExpression)).filter_map(|k| k.named_kid(0)) {
                    names.remove(to.text());
                }
                n.named_kid(0).is_none_or(|k| self.one(k, names))
            }
            K::IfStatement | K::SwitchStatement => self.branches(n, names),
            K::ForStatement | K::WhileStatement | K::DoAgainStatement => {
                self.turns(n, names);
                true
            }
            K::TryStatement => self.tried(n, names),
            K::ReturnStatement | K::ExitStatement | K::LoopStatement => {
                self.all(n.named_kids(), names);
                false
            }
            K::GiveStatement => {
                let to = n.named_kid(0).filter(|t| t.is(K::Identifier));
                if let Some(t) = to {
                    names.insert(low(t), (Outside::Input, 0));
                }
                true
            }
            K::AssignmentExpression if n.named_count() >= 2 => {
                self.gives(n, names);
                true
            }
            K::CallKeywordExpression => {
                let call = n.named_kid(0).filter(|c| c.is(K::CallExpression));
                if let Some(&(from, 0)) = call.and_then(|c| names.get(callee(c)))
                    && !planted("check-call")
                {
                    self.said.push((n, &rules::UNJUDGED, name_words(from)));
                }
                call.and_then(arguments).is_none_or(|a| self.all(a.named_kids(), names))
            }
            K::CallExpression => {
                self.all(n.named_kids(), names);
                self.call(n, names);
                true
            }
            _ => self.all(n.named_kids(), names),
        }
    }

    /// a door, or `Eval`; and what a call may give another value
    fn call(&mut self, n: Node<'t>, names: &mut Names) {
        let name = callee(n);
        if (self.reaches)(name) != Called::Builtin {
            if self.class && !planted("check-class") {
                names.clear();
            }
        } else if name == b"Eval" {
            if let Some((from, 0)) = argument(n, 0).and_then(|a| self.came(a, names)) {
                self.said.push((n, &rules::UNJUDGED, code_words(from)));
            }
            return names.clear();
        } else if let Some(b) = named(name, argument_count(n)) {
            for (door, what, slot) in doors(b) {
                if let Some((a, (from, 0))) = argument(n, u32::from(*slot)).and_then(|a| Some((a, self.came(a, names)?))) {
                    self.said.push((a, &rules::UNJUDGED, door_words(door, what, from)));
                }
            }
            if matches!(b, B::ascii | B::isstring | B::islist) {
                return;
            }
        }
        // a list may be written into by what it is given to
        let given = arguments(n).into_iter().flat_map(Node::named_kids).filter(|a| a.is(K::Identifier) && name != b"Len");
        for a in given {
            if names.get(a.text()).is_some_and(|c| c.1 > 0) {
                names.remove(a.text());
            }
        }
    }

    fn gives(&mut self, n: Node<'t>, names: &mut Names) {
        let (to, value) = (n.nth(0), n.nth(1));
        self.one(value, names);
        if !to.is(K::Identifier) {
            let mut base = to;
            while let Some(k) = base.named_kid(0) {
                base = k;
            }
            names.remove(base.text());
            return;
        }
        let many = Compiler::letter_of(to.text()) == Some(b'v');
        let given = self.came(value, names);
        let before = names.get(to.text()).copied();
        if !planted("check-again") {
            names.remove(to.text());
        }
        let now = match op_of(n) {
            K::Assign => given.filter(|c| many == (c.1 > 0)),
            K::PlusEq if !many => before.or(given).filter(|c| c.1 == 0),
            _ => None,
        };
        if let Some(c) = now.filter(|_| !to.text().starts_with(b"$")) {
            names.insert(low(to), c);
        }
    }

    /// each branch begins with what the names held before them all; what every one that goes on agrees on holds after
    fn branches(&mut self, n: Node<'t>, names: &mut Names) -> bool {
        let clause = |k: &Node| matches!(k.kind(), K::ElseifClause | K::ElseClause | K::CaseClause | K::OtherClause);
        n.named_kid(0).map(|asked| self.one(asked, names));
        let mut ends = vec![];
        let mut first = names.clone();
        if self.all(n.named_kids().skip(1).take_while(|k| !clause(k)), &mut first) && n.is(K::IfStatement) {
            ends.push(first);
        }
        let mut whole = false;
        for c in n.named_kids().filter(clause) {
            whole |= matches!(c.kind(), K::ElseClause | K::OtherClause);
            let mut own = names.clone();
            if self.all(c.named_kids(), &mut own) {
                ends.push(own);
            }
        }
        if !whole {
            ends.push(names.clone());
        }
        meet(names, ends)
    }

    /// a loop runs no time or many: a name it gives a value holds nothing that is sure
    fn turns(&mut self, n: Node<'t>, names: &mut Names) {
        let many = n.kids().position(|k| k.is(K::In)).and_then(|at| n.kids().skip(at + 1).find(|k| k.named())).and_then(|v| self.came(v, names));
        forget(names, n.kids());
        let mut own = names.clone();
        if let (Some((from, depth @ 1..)), Some(item)) = (many, n.named_kid(0)) {
            own.insert(low(item), (from, depth - 1));
        }
        self.all(n.named_kids(), &mut own);
    }

    /// a raise may end the block at any of its statements
    fn tried(&mut self, n: Node<'t>, names: &mut Names) -> bool {
        let clause = |k: &Node| matches!(k.kind(), K::CatchClause | K::FinallyClause);
        let mut ends = vec![];
        let mut own = names.clone();
        if self.all(n.named_kids().take_while(|k| !clause(k)), &mut own) {
            ends.push(own);
        }
        forget(names, n.kids().take_while(|k| !clause(k)));
        for c in n.named_kids().filter(|k| k.is(K::CatchClause)) {
            let mut own = names.clone();
            forget(&mut own, std::iter::once(c));
            if self.all(c.named_kids(), &mut own) {
                ends.push(own);
            }
        }
        let goes_on = meet(names, ends);
        n.named_kids().filter(|k| k.is(K::FinallyClause)).fold(goes_on, |on, c| self.all(c.named_kids(), names) && on)
    }

    // ---- where what an expression answers came from, when that is sure

    fn came(&self, n: Node<'t>, names: &Names) -> Option<Came> {
        match n.kind() {
            K::ParenthesizedExpression if n.named_count() == 1 => self.came(n.nth(0), names),
            K::Identifier => names.get(n.text()).copied(),
            K::SubscriptExpression if n.named_count() >= 2 => {
                let (of, index) = (n.nth(0), n.nth(1));
                let at = index.is(K::Number).then(|| whole_number(index.text())).flatten();
                if of.is(K::Identifier) && of.text().eq_ignore_ascii_case(b"sysargv") {
                    return at.filter(|i| *i > 2).map(|_| (Outside::Line, 0));
                }
                match self.came(of, names)? {
                    // an entry of a folder is its name and its kind
                    (Outside::Folder, 1) if at != Some(1) => None,
                    (from, depth) => Some((from, depth.saturating_sub(1))),
                }
            }
            K::BinaryExpression if n.named_count() == 2 => {
                let (a, b) = (n.nth(0), n.nth(1));
                let (x, y) = (self.came(a, names), self.came(b, names));
                match op_of(n) {
                    K::Plus if !is_many(a) => x.or(y).filter(|c| c.1 == 0 && x.is_none_or(|x| x.1 == 0)),
                    // `E else D` answers one of the two
                    K::Or => x.filter(|c| y.is_some_and(|y| y.1 == c.1)),
                    _ => None,
                }
            }
            K::CallExpression => self.answers(n, names),
            _ => None,
        }
    }

    fn answers(&self, n: Node<'t>, names: &Names) -> Option<Came> {
        let (name, count) = (callee(n), argument_count(n));
        match (self.reaches)(name) {
            Called::Other => return None,
            Called::Unjudged => return Some((Outside::Func, 0)),
            Called::Builtin => {}
        }
        if name == b"SystemCmd" {
            return Some((Outside::Child, 0));
        }
        if matches!(name.strip_prefix(b"rpp_http_"), Some(b"method" | b"path" | b"query" | b"header" | b"body")) {
            return Some((Outside::Web, 0));
        }
        let b = named(name, count)?;
        let first = argument(n, 0);
        Some(match b {
            B::readf => (Outside::File, 0),
            B::fgets | B::fread | B::fgetc if first.is_some_and(|f| f.text().eq_ignore_ascii_case(b"stdin")) => (Outside::Input, 0),
            B::fgets | B::fread | B::fgetc => (Outside::File, 0),
            B::sysget => (Outside::Env, 0),
            B::dir => (Outside::Folder, 2),
            B::web_wait => (Outside::Web, 2),
            B::tui_key => (Outside::Input, 0),
            _ if !carries(b) => return None,
            // with two arguments it finds a text, or cuts from an index
            B::substr2 if !argument(n, 1).is_some_and(|i| i.is(K::Number) || i.is(K::Identifier) && Compiler::letter_of(i.text()) == Some(b'i')) => return None,
            _ => {
                let from = (0..count).find_map(|i| self.came(argument(n, i)?, names))?;
                match b {
                    B::str2list => (from.0, 1),
                    B::reverse => from,
                    _ => (from.0, 0),
                }
            }
        })
    }
}

fn low(n: Node) -> Vec<u8> {
    n.text().to_vec()
}

/// the built-in that a `.haro` file names so, with this many arguments
fn named(name: &[u8], count: u32) -> Option<B> {
    let low = builtin::underscored(name).map_or_else(|| name.to_ascii_lowercase(), |l| l.as_bytes().to_vec());
    builtin::spelled(&low).filter(|s| s.as_bytes() == name)?;
    match (low.as_slice(), count) {
        // the compiler writes these two without the table of calls
        (b"loadlib", 1) => Some(B::loadlib),
        (b"substr", 2..=4) => [B::substr2, B::substr3, B::substr4].get(count as usize - 2).copied(),
        _ => builtin::rows(&low).iter().find(|r| r.1 == count).map(|r| r.0),
    }
}

/// what `+` adds to as to a list
fn is_many(n: Node) -> bool {
    n.is(K::ListLiteral) || n.is(K::Identifier) && Compiler::letter_of(n.text()).is_some_and(|l| b"vx".contains(&l))
}

fn forget<'t>(names: &mut Names, of: impl Iterator<Item = Node<'t>>) {
    let mut given = HashSet::new();
    of.for_each(|k| writes(k, &mut given));
    if !planted("check-turn") {
        names.retain(|n, _| !given.contains(&n.to_ascii_lowercase()));
    }
}

fn meet(names: &mut Names, ends: Vec<Names>) -> bool {
    let mut ends = ends.into_iter();
    let Some(mut all) = ends.next() else { return false };
    if planted("check-path") {
        ends.for_each(|e| all.extend(e));
    } else {
        ends.for_each(|e| all.retain(|n, c| e.get(n).is_some_and(|o| o.1 == c.1)));
    }
    *names = all;
    true
}

/// the statements of a definition: what stands after its header
pub fn body<'t>(f: Node<'t>) -> impl Iterator<Item = Node<'t>> {
    let head = [f.field(F::Name), f.field(F::Parameters)];
    f.named_kids().filter(move |k| head.iter().flatten().all(|h| h.start() != k.start()))
}
