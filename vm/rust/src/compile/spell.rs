//! One form for each construct of a `.haro` file, and one spelling for each name. A statement's words are looked over before it is compiled
//! (`one_form`, `absence_form`), its names while it is (`spell_at`, where each is found); the first fault refuses the statement, in the words
//! it is given here and at the line where it was written.
use super::onto::Want;
use super::{Compiler, R, Refusal, Stop, slot_of};
use crate::plant::planted;
use crate::hash::Map;
use crate::builtin;
use crate::kind::{F, K};
use crate::tree::Node;
use crate::words;

/// What is wrong with a name's spelling, and the name as it was used.
pub type Fault<'t> = (&'t [u8], &'t [u8]);

/// Whether names are looked over, in which text, and the first one found wrong.
#[derive(Clone, Copy, Default)]
pub struct Spelling<'t> {
    pub on: bool,
    pub src: &'t [u8],
    pub fault: Option<Fault<'t>>,
}

const END: &str = "a block ends with `end`; written";
const BRACE: &str = "a block has no braces -- it ends with `end`; written";
const METHOD: &str = "a method is defined with `def`; written";
const FUNCTION: &str = "a function is defined with `func`; written";
const NO_PARAMS: &str = "a definition without parameters has no parentheses; written";
const PARAMS: &str = "a definition's parameters stand in parentheses; written";
const PERIOD: &str = "a statement has no trailing period; written";
const NULL: &str = "`null` is no value of Haro -- the empty text is \"\", and absence is none; written";
const CHAIN: &str = "a chain across lines continues with its dot at the start of the next line; written";
const HASH: &str = "one spelling: `#`; written";
const NONE: &str = "`none` stands only where a maybe is declared; written";
const MAYBE: &str = "a maybe is resolved where it lands -- x = E else D; written";
const ELSE: &str = "else resolves a maybe, and this value is never none; written";
const ASKS_MAYBE: &str = "`absent` and `present` ask a maybe, and this value is never none; written";
const MAP_READ: &str = "a map's read may find nothing -- resolve it where it lands: x = E else D; written";

/// The line of `src` where `at`, a piece of it, was written; None for a piece of another text.
pub fn row_in(src: &[u8], at: &[u8]) -> Option<u32> {
    if src.is_empty() {
        return None;
    }
    let from = (at.as_ptr() as usize).checked_sub(src.as_ptr() as usize)?;
    (from + at.len() <= src.len()).then(|| src[..from].iter().filter(|&&b| b == b'\n').count() as u32 + 1)
}

/// the last part of a file's path
pub fn basename(path: &str) -> &str {
    let path = path.trim_end_matches(is_sep);
    path.rsplit(is_sep).next().unwrap_or(path)
}

pub fn is_sep(c: char) -> bool {
    c == '/' || (cfg!(windows) && c == '\\')
}

fn is_block(k: K) -> bool {
    matches!(k, K::IfStatement | K::WhileStatement | K::ForStatement | K::SwitchStatement | K::TryStatement)
}

/// the word to write in place of another word for the same thing
fn one_word(k: K, parent: K) -> Option<&'static str> {
    Some(match (k, parent) {
        (K::But, _) => "one spelling: `elseif`; written",
        (K::Other, _) => "one spelling: `else`; written",
        (K::On, K::CaseClause) => "one spelling: `case`; written",
        (K::Foreach, _) => "one spelling: `for`; written",
        (K::Put | K::See, K::SeeStatement) => "one spelling: `print`; written",
        (K::Get, K::GiveStatement) => "one spelling: `give`; written",
        (K::Break, _) => "one spelling: `exit`; written",
        (K::Continue, _) => "one spelling: `loop`; written",
        (K::AmpAmp, _) => "one spelling: `and`; written",
        (K::PipePipe, _) => "one spelling: `or`; written",
        (K::Bang, K::UnaryExpression) => "one spelling: `not`; written",
        _ => return None,
    })
}

/// the words that end a block in a `.ring` file
fn old_end(k: K) -> bool {
    matches!(k, K::Ok | K::Next | K::Off | K::Done | K::Endif | K::Endwhile | K::Endfor | K::Endswitch | K::Endtry)
}

/// the clause of a contract that a node stands in
fn clause_of(n: Node<'_>) -> Option<Node<'_>> {
    std::iter::successors(Some(n), |n| n.parent()).find(|n| n.is(K::ContractClause))
}

fn slash_comment(n: Node) -> bool {
    n.is(K::Comment) && n.text().starts_with(b"//")
}

/// What the program declares, by the names in lowercase, so that a use is looked at without going through the whole program: each spelling
/// once, in the order the program is read.
#[derive(Default)]
pub struct Uses<'t> {
    /// the functions outside a class
    funcs: Map<Vec<u8>, Vec<u32>>,
    funcs_read: usize,
    /// the methods and the attributes, each with the text of its file
    members: Map<Vec<u8>, Vec<(&'t [u8], &'t [u8])>>,
    members_read: (usize, usize),
    /// what `form_of` answered for a class or a package
    forms: Map<(usize, u32, u32), Form<'t>>,
}

/// why a definition's header is refused, and its word
pub type Form<'t> = Option<(&'static str, &'t [u8])>;

impl<'t> Compiler<'t> {
    /// whether this use of a name is still to be looked at
    pub fn spells(&self, used: &[u8]) -> bool {
        self.spell.on && self.spell.fault.is_none() && !used.is_empty()
    }

    pub fn misspelled(&mut self, used: &'t [u8], why: impl Into<Vec<u8>>) {
        self.spell.fault = Some((self.keep.text(why), used));
    }

    /// `used` names what was declared as `declared`, a piece of `declared_in`.
    pub fn spell_at(&mut self, used: &'t [u8], declared: &[u8], declared_in: &[u8]) {
        if !self.spells(used) || used == declared || planted("spelled") {
            return;
        }
        let mut why = words!["one spelling per name -- declared `", declared, "`"];
        if let Some(r) = row_in(self.spell.src, declared) {
            why.extend(words![" at line ", r]);
        } else if row_in(declared_in, declared).is_some()
            && let Some(f) = self.file_of(declared_in)
        {
            why.extend(words![" in ", basename(self.files[f as usize].path)]);
        }
        why.extend(b"; written");
        self.misspelled(used, why);
    }

    /// `used` calls function `fi`.
    pub fn spell_func(&mut self, used: &'t [u8], fi: usize) {
        if !self.spells(used) {
            return;
        }
        let f = &self.funcs[fi];
        let (name, src) = (f.name, f.node.src());
        if f.owner.is_none() {
            for (i, g) in self.funcs.iter().enumerate().skip(self.uses.funcs_read) {
                if g.owner.is_none() && g.lambda_at.is_none() {
                    let all = self.uses.funcs.entry(g.name.to_ascii_lowercase()).or_default();
                    if !all.iter().any(|&o| self.funcs[o as usize].name == g.name) {
                        all.push(i as u32);
                    }
                }
            }
            self.uses.funcs_read = self.funcs.len();
            let all = self.uses.funcs.get(&name.to_ascii_lowercase()).map_or(&[][..], |all| all);
            if let Some(g) = all.iter().map(|&o| &self.funcs[o as usize]).find(|g| g.name != name) {
                let rows = (row_in(src, name).unwrap_or(0), row_in(g.node.src(), g.name).unwrap_or(0));
                let why = words!["two functions differ only by case -- `", name, "` at line ", rows.0, " and `", g.name, "` at line ", rows.1, "; written"];
                return self.misspelled(used, why);
            }
        }
        self.spell_at(used, name, src);
    }

    pub fn spell_attr(&mut self, class: u16, used: &'t [u8]) {
        let c = &self.classes[class as usize];
        if let Some(a) = c.attrs.iter().find(|a| a.name.eq_ignore_ascii_case(used)) {
            let (name, src) = (a.name, c.node.src());
            self.spell_at(used, name, src);
        }
    }

    /// `used` names a method or an attribute of an object whose class is not known: it is spelled as one class at least declares it.
    pub fn spell_member(&mut self, used: &'t [u8]) {
        if !self.spells(used) {
            return;
        }
        let count = (self.classes.len(), self.classes.iter().map(|c| c.methods.len() + c.attrs.len()).sum());
        if self.uses.members_read != count {
            self.uses.members_read = count;
            self.uses.members.clear();
            for c in &self.classes {
                let methods = c.methods.iter().map(|&m| &self.funcs[m as usize]).map(|f| (f.name, f.node.src()));
                for (name, src) in methods.chain(c.attrs.iter().map(|a| (a.name, c.node.src()))) {
                    let all = self.uses.members.entry(name.to_ascii_lowercase()).or_default();
                    if !all.iter().any(|o| o.0 == name) {
                        all.push((name, src));
                    }
                }
            }
        }
        match self.uses.members.get(&used.to_ascii_lowercase()) {
            Some(all) if !all.iter().any(|o| o.0 == used) => {
                let (name, src) = all[0];
                self.spell_at(used, name, src);
            }
            Some(_) => {}
            None => self.looked(Want::Spelled, used),
        }
    }

    pub fn spell_native(&mut self, used: &'t [u8], registered: &[u8]) {
        if !self.spells(used) || registered.len() > 64 {
            return;
        }
        if let Some(want) = builtin::spelled(&registered.to_ascii_lowercase())
            && want.as_bytes() != used
        {
            self.misspelled(used, words!["a built-in is spelled `", want, "`; written"]);
        }
    }

    /// a name that is a keyword but for its case
    fn spell_keyword(&mut self, n: Node<'t>) {
        let t = n.text();
        if t.len() <= 32 && t.iter().any(u8::is_ascii_uppercase) {
            if let Some(k) = K::word_any_case(t).filter(|k| k.is_keyword()) {
                self.misspelled(t, words!["a keyword in another case is no name -- `", k.name(), "` is a keyword; written"]);
            }
        }
    }

    /// The first word or sign of a statement that has another form in a `.haro` file.
    pub fn one_form(&mut self, n: Node<'t>) {
        let k = n.kind();
        if self.spell.fault.is_some() || k == K::Symbol {
            return;
        }
        if k == K::Null {
            return self.misspelled(n.text(), NULL);
        }
        if k == K::CallExpression && n.nth(0).is(K::Identifier) && n.nth(0).text() == b"IsNull" {
            return self.misspelled(n.nth(0).text(), "one spelling: `IsEmpty`; written");
        }
        if n.named() {
            match k {
                K::Identifier => return self.spell_keyword(n),
                K::Comment => {
                    if slash_comment(n) {
                        self.misspelled(n.text(), HASH);
                    }
                    return;
                }
                K::SelfWord => {
                    if n.text() == b"self" && !self.brace_walk && self.braces.is_empty() {
                        self.misspelled(n.text(), "one spelling: `this`; written");
                    }
                    return;
                }
                _ => {}
            }
        }
        let block = is_block(k);
        let last = n.count().wrapping_sub(1);
        let mut brace = false;
        for (i, ch) in n.kids().enumerate() {
            let is_last = i as u32 == last;
            if ch.named() {
                let outside = self.brace_walk;
                self.brace_walk |= brace;
                self.one_form(ch);
                self.brace_walk = outside;
                if self.spell.fault.is_some() {
                    return;
                }
                continue;
            }
            let t = ch.kind();
            let why = if block && matches!(t, K::LBrace | K::RBrace) {
                Some(BRACE)
            } else if block && is_last && old_end(t) {
                Some(END)
            } else if let Some(why) = one_word(t, k) {
                Some(why)
            } else if k == K::ExpressionStatement && is_last && t == K::Dot {
                let mut next = n.next_named();
                while next.is_some_and(|x| x.is(K::Comment)) {
                    next = next.and_then(Node::next_named);
                }
                next.is_none_or(|x| x.row() != ch.row()).then_some(PERIOD)
            } else if k == K::MemberExpression && t == K::Dot {
                n.kid(i as u32 + 1).filter(|x| x.row() > ch.row()).map(|_| CHAIN)
            } else {
                None
            };
            if let Some(why) = why {
                return self.misspelled(ch.text(), why);
            }
            brace = t == K::LBrace || (brace && t != K::RBrace);
        }
    }

    /// Whether the statement resolves every maybe it reads, and writes `none` only where a maybe is declared.
    pub fn absence_form(&mut self, n: Node<'t>) {
        self.absence_in(n, n.parent());
    }

    fn absence_in(&mut self, n: Node<'t>, parent: Option<Node<'t>>) {
        if self.spell.fault.is_some() {
            return;
        }
        let pk = parent.map_or(K::Nothing, Node::kind);
        let returned = pk == K::ReturnStatement && self.cur().maybe;
        if n.is(K::Identifier) && n.text() == b"none" {
            let to_attr = pk == K::AssignmentExpression
                && parent.is_some_and(|p| p.named_count() >= 2 && p.nth(1).start() == n.start() && self.maybe_attrs.contains(p.nth(0).text()));
            if !returned && !to_attr {
                self.misspelled(n.text(), NONE);
            }
            return;
        }
        if self.is_else(n) {
            let left = n.nth(0);
            if self.maybe_name(left).is_none() && (!self.maybe_result(left) || planted("clause-else")) {
                return self.misspelled(left.text(), ELSE);
            }
            self.absence_in(n.nth(1), Some(n));
            for k in left.named_kids() {
                self.absence_in(k, Some(left));
            }
            return;
        }
        if n.is(K::StateCondition) && n.kids().last().is_some_and(|k| matches!(k.kind(), K::IsAbsent | K::IsPresent)) {
            let of = n.nth(0);
            if self.maybe_name(of).is_none() && !self.maybe_result(of) && !planted("clause-never-none") {
                return self.misspelled(of.text(), ASKS_MAYBE);
            }
            return of.named_kids().for_each(|k| self.absence_in(k, Some(of)));
        }
        if self.maybe_result(n) && !self.asked_absent(n) && !planted("clause-maybe") {
            return self.misspelled(n.text(), MAYBE);
        }
        if let Some(name) = self.maybe_name(n).filter(|_| !self.asked_absent(n)) {
            let assigned = pk == K::AssignmentExpression && parent.is_some_and(|p| p.nth(0).start() == n.start());
            if !assigned && !returned && pk != K::ExpressionStatement {
                if self.map_read(n) {
                    return self.misspelled(n.text(), MAP_READ);
                }
                let f = if n.is(K::CallExpression) { n.nth(0) } else { n };
                let used = if f.is(K::MemberExpression) { f.nth(f.named_count() - 1).text() } else { name };
                return self.misspelled(used, MAYBE);
            }
        }
        for k in n.named_kids() {
            self.absence_in(k, Some(n));
            if self.spell.fault.is_some() {
                return;
            }
        }
    }

    /// `result` in a function that may answer none
    fn maybe_result(&self, n: Node<'t>) -> bool {
        n.is(K::Identifier) && n.text() == b"result" && self.cur().maybe && clause_of(n).is_some()
    }

    /// whether the clause that reads this maybe asks it too whether it is there
    fn asked_absent(&self, n: Node<'t>) -> bool {
        fn asks(n: Node, of: &[u8]) -> bool {
            let is = n.is(K::StateCondition) && n.kids().last().is_some_and(|k| matches!(k.kind(), K::IsAbsent | K::IsPresent));
            is && n.nth(0).text() == of || n.named_kids().any(|k| asks(k, of))
        }
        clause_of(n).is_some_and(|c| asks(c, n.text())) && !planted("clause-absent")
    }

    /// The first word or sign of a definition's header, or of one it stands in, that has another form in a `.haro` file.
    pub fn def_form(&mut self, d: Node<'t>) -> Form<'t> {
        for n in std::iter::successors(Some(d), |n| n.parent()).take_while(|n| !n.is(K::SourceFile)) {
            let form = match n.kind() {
                K::FunctionDefinition => Self::form_of(n),
                K::ClassDefinition | K::PackageDefinition => {
                    *self.uses.forms.entry((super::slot_of(n.src()), n.start(), n.end())).or_insert_with(|| Self::form_of(n))
                }
                _ => None,
            };
            if form.is_some() {
                return form;
            }
        }
        None
    }

    fn form_of(n: Node<'t>) -> Form<'t> {
        let k = n.kind();
        let func = k == K::FunctionDefinition;
        let method = func && std::iter::successors(n.parent(), |p| p.parent()).any(|p| p.is(K::ClassDefinition));
        let mut rparen = None;
        for (i, ch) in n.kids().enumerate() {
            let t = ch.kind();
            if ch.named() {
                if slash_comment(ch) {
                    return Some((HASH, ch.text()));
                }
                if t == K::ClassParent
                    && let Some(m) = ch.kids().find(|m| !m.named() && matches!(m.kind(), K::Colon | K::Lt))
                {
                    return Some(("one spelling: `from`; written", m.text()));
                }
                continue;
            }
            if func && i == 0 {
                if method && t != K::Def {
                    return Some((METHOD, ch.text()));
                }
                if !method && t != K::Func {
                    return Some((FUNCTION, ch.text()));
                }
            }
            if let Some(why) = one_word(t, k) {
                return Some((why, ch.text()));
            }
            if func && t == K::RParen {
                rparen = Some(ch);
            }
        }
        if !func {
            return None;
        }
        match (n.field(F::Parameters), rparen) {
            (Some(p), None) => return Some((PARAMS, p.text())),
            (None, Some(r)) => {
                let (s, src) = (r.start() as usize, r.src());
                let from = s - (s > 0 && src[s - 1] == b'(') as usize;
                return Some((NO_PARAMS, &src[from..r.end() as usize]));
            }
            _ => {}
        }
        let mut comments = std::iter::successors(n.next_named(), |s| s.next_named()).take_while(|s| s.is(K::Comment));
        if let Some(c) = comments.find(|&s| slash_comment(s)) {
            return Some((HASH, c.text()));
        }
        None
    }

    /// Compile a statement, or the value a `return` answers, its words looked over first when its file is a `.haro` one.
    pub fn stmt_spelled(&mut self, st: Node<'t>, what: Node<'t>, as_return: bool) -> R {
        let outside = self.spell;
        self.spell.fault = None;
        self.spell.on = self.haro_node(st);
        let r = self.spelled(st, what, as_return);
        self.spell = outside;
        r
    }

    fn spelled(&mut self, st: Node<'t>, what: Node<'t>, as_return: bool) -> R {
        if self.spell.on {
            self.spell.src = st.src();
            if let Some(e) = self.entry_fault.take() {
                if let Some(src) = e.src {
                    self.spell.src = src;
                }
                self.spell.fault = Some((e.why, e.used));
                return Err(self.nope_spelled());
            }
            self.one_form(what);
            if self.spell.fault.is_none() {
                self.absence_form(what);
            }
            if self.spell.fault.is_some() {
                return Err(self.nope_spelled());
            }
        }
        if as_return { self.return_expr(what)? } else { self.stmt(what)? }
        if self.spell.fault.is_some() { Err(self.nope_spelled()) } else { Ok(()) }
    }

    fn nope_spelled(&mut self) -> Stop {
        let (why, used) = self.spell.fault.unwrap_or_default();
        let src = self.spell.src;
        let row = row_in(src, used).unwrap_or(if self.reread.is_some() { self.reread_at.1 } else { 0 });
        self.row = row;
        if let Some(f) = self.file_of(src) {
            self.file = f;
            self.last_file = Some((slot_of(src), f));
        }
        let byte = (used.as_ptr() as usize).wrapping_sub(src.as_ptr() as usize) as u32;
        self.refused(Refusal { kind: why, row, text: used, func: self.cur().name, byte, src }, false)
    }
}

/// What a header's names are refused for before the function's first statement is compiled.
#[derive(Clone, Copy)]
pub struct EntryFault<'t> {
    pub why: &'t [u8],
    pub used: &'t [u8],
    pub src: Option<&'t [u8]>,
}
