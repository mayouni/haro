//! Contracts (D62, D162): what a function asks for and what it gives back, the first lines of its body, and what a loop keeps, the first lines
//! of its own. A clause is looked over where it stands, and refused there when it cannot be one; then it is a condition, asked where the function
//! begins, where it answers, or where a turn of the loop begins, and raised when it does not hold (run/contract.rs).
use super::spell::basename;
use super::{Class, Compiler, Local, PROLOGUE, R, op_of, place};
use crate::kind::{F, K};
use crate::op::Op;
use crate::plant::planted;
use crate::tree::Node;
use crate::words;

/// A clause that the compiler took, for the facts of a check: its kind, its condition, and its line.
#[derive(Clone, Copy)]
pub struct Clause<'t> {
    pub kind: K,
    pub text: &'t [u8],
    pub row: u32,
}

// what an instruction `clause` does, by its `c`
pub const BEGINS: u8 = 0;
pub const ENDS: u8 = 1;
pub const BROKEN: u8 = 2;
pub const CONTAINS: u8 = 3;
pub const EMPTY: u8 = 4;
pub const NONEMPTY: u8 = 5;
pub const ABSENT: u8 = 6;
pub const PRESENT: u8 = 7;
/// before the name of each value that a broken clause shows
pub const NAME: u8 = 1;
/// how many values a broken clause shows
pub const SHOWN: usize = 6;

const FIRST: &str = "CONTRACT_PLACE -- `requires` and `ensures` stand first in a function's body, before its statements; written";
const IN_LOOP: &str = "CONTRACT_PLACE -- `invariant` stands first in a loop's body, before its statements; written";
const IN_PLACE: &str = "CONTRACT_PLACE -- a function written in place has no contract: give it a name; written";
const CALLS: &str = "CONTRACT_ASKS -- a contract runs no function of the program: it asks with a condition; written";
const READS: &str = "CONTRACT_ASKS -- a contract calls a built-in that reads what it is given and changes nothing; written";
const GIVES: &str = "CONTRACT_ASKS -- a contract gives no name a value; written";
const MAKES: &str = "CONTRACT_ASKS -- a contract makes no object; written";
const HOLDS: &str = "CONTRACT_ASKS -- a contract holds no function; written";
const EARLY: &str = "CONTRACT_NAMES -- `result` is what a function answers, and an `ensures` alone reads it; written";
const NO_RESULT: &str = "CONTRACT_NAMES -- this function gives nothing back with a `return`, so there is no `result`; written";
const KNOWN: &str = "CONTRACT_NAMES -- a contract reads the parameters, the attributes and the globals, and this is none of them; written";
const TAKEN: &str = "CONTRACT_NAMES -- `all` and `some` name each item with a new name, and this one is taken; written";
const GIVEN: &str = "CONTRACT_NAMES -- an `ensures` reads what the parameter was given: another value takes another name; written";
const NOTHING: &str = "EMPTY_CONTRACT -- this clause speaks of nothing that a call gives or the function answers; written";

/// The built-ins that a contract calls: each answers from what it is given, opens no door and changes nothing.
const READERS: [&str; 82] = [
    "abs", "acos", "adddays", "ascii", "asin", "atan", "atan2", "bytes2double", "bytes2float", "bytes2int", "ceil", "char", "clamp", "copy", "cos",
    "cosh", "dec", "decimal", "decimalpart", "decimals", "diffdays", "digits", "divide", "double2bytes", "exp", "fabs", "find", "float", "float2bytes",
    "floor", "fromhex", "haskey", "hex", "hex2str", "int2bytes", "integer", "integerpart", "isalnum", "isalpha", "iscntrl", "isdigit", "isempty",
    "isgraph", "islist", "islower", "isnumber", "isobject", "isprint", "ispunct", "isspace", "isstring", "isupper", "isxdigit", "keys", "left", "len",
    "list2str", "log", "log10", "lower", "max", "min", "near", "number", "pow", "reverse", "right", "round", "sign", "sin", "sinh", "sort", "sqrt",
    "str2list", "string", "substr", "tan", "tanh", "text", "trim", "type", "upper",
];

/// a word and why the clause it stands in is refused
type Fault<'t> = (&'t [u8], &'static str);

/// What is known of a clause while it is looked over.
struct Look<'t> {
    kind: K,
    /// the items that `all` and `some` named, outside in
    items: Vec<&'t [u8]>,
    /// whether it speaks of something that a call gives, the object holds or the function answers
    speaks: bool,
}

fn named(n: Node, name: &[u8]) -> bool {
    n.is(K::Identifier) && n.text().eq_ignore_ascii_case(name)
}

fn condition(n: Node<'_>) -> Node<'_> {
    n.field(F::Condition).unwrap_or(n.nth(0))
}

fn logic(n: Node) -> bool {
    n.is(K::BinaryExpression) && matches!(op_of(n), K::And | K::Or)
}

fn is_loop(k: K) -> bool {
    matches!(k, K::WhileStatement | K::ForStatement | K::DoAgainStatement)
}

pub fn is_keep(n: Node) -> bool {
    n.is(K::ContractClause) && n.kid(0).is_some_and(|k| k.is(K::Invariant))
}

/// The name that gives a parameter another value, somewhere in a body.
fn given<'t>(n: Node<'t>, name: &[u8]) -> Option<Node<'t>> {
    let to = match n.kind() {
        K::AssignmentExpression | K::PostfixExpression | K::ForStatement | K::GiveStatement | K::CatchClause => Some(n.nth(0)),
        K::AnonymousFunction => return None,
        _ => None,
    };
    to.filter(|t| named(*t, name)).or_else(|| n.named_kids().find_map(|k| given(k, name)))
}

/// whether a statement of a function gives an answer, outside the functions it writes in place
fn answers(n: Node) -> bool {
    n.is(K::ReturnStatement) && n.named_count() > 0 || !n.is(K::AnonymousFunction) && n.named_kids().any(answers)
}

/// The quantifiers `all` that must each hold for the whole to hold: the item that one of them stopped at says why it does not.
fn must_hold<'t>(n: Node<'t>, out: &mut Vec<Node<'t>>) {
    match n.kind() {
        K::ParenthesizedExpression => must_hold(n.nth(0), out),
        K::BinaryExpression if op_of(n) == K::And => n.named_kids().for_each(|k| must_hold(k, out)),
        K::QuantifiedCondition if n.kid(0).is_some_and(|k| k.is(K::EachAll)) => {
            out.push(n);
            must_hold(condition(n), out);
        }
        _ => {}
    }
}

impl<'t> Compiler<'t> {
    fn clause_refused(&mut self, (used, why): Fault<'t>) {
        if self.spells(used) {
            self.misspelled(used, why);
        }
    }

    /// A clause met among the statements: one at the head of a function's body, or one out of its place.
    pub(super) fn clause_stmt(&mut self, n: Node<'t>) -> R {
        let Some(word) = n.kid(0) else { return Err(self.nope(n)) };
        let why = match (word.kind(), n.parent()) {
            (K::Invariant, _) => Some(IN_LOOP),
            (_, Some(p)) if p.is(K::AnonymousFunction) => Some(IN_PLACE),
            (_, Some(p)) if p.is(K::FunctionDefinition) && self.eval.is_none() => {
                let mut before = p.named_kids().skip(1).take_while(|k| k.start() < n.start());
                (!before.all(|k| matches!(k.kind(), K::ParamList | K::Comment | K::ContractClause) && !is_keep(k))).then_some(FIRST)
            }
            _ => Some(FIRST),
        };
        if let Some(why) = why.filter(|_| !planted("clause-place")) {
            self.clause_refused((word.text(), why));
            return Ok(());
        }
        if !self.takes(n, word.kind()) {
            return Ok(());
        }
        if word.is(K::Ensures) {
            self.cur_mut().ensures.push(n);
            return Ok(());
        }
        self.ask_one(n, None)
    }

    /// The clauses at the head of a loop's body, those that are refused left out.
    pub(super) fn keeps(&mut self, n: Node<'t>) -> Vec<Node<'t>> {
        let head: Vec<_> = n.named_kids().skip_while(|k| !is_keep(*k)).take_while(|k| is_keep(*k) || k.is(K::Comment)).filter(|k| is_keep(*k)).collect();
        let body = self.head_of(n);
        head.into_iter().filter(|k| body.contains(&k.start()) && self.takes(*k, K::Invariant)).collect()
    }

    /// where the clauses at the head of a loop's body begin: those that no statement stands before
    fn head_of(&self, n: Node<'t>) -> Vec<u32> {
        // what its header holds: a condition, or a name, its bounds and its step
        let header = match n.kind() {
            K::WhileStatement => 1,
            K::ForStatement => n.kids().filter(|k| matches!(k.kind(), K::Assign | K::In | K::To | K::Step)).count() as u32 + 1,
            _ => 0,
        };
        (header..n.named_count()).map(|i| n.nth(i)).filter(|k| !k.is(K::Comment)).take_while(|k| is_keep(*k)).map(Node::start).collect()
    }

    /// a list of statements without the clauses at its head, when it is a loop's
    pub(super) fn after_keeps(&self, n: Node<'t>, all: &mut Vec<Node<'t>>) {
        if is_loop(n.kind()) {
            let head = all.iter().take_while(|k| is_keep(**k)).count();
            all.drain(..head);
        }
    }

    /// Ask each clause of a loop where a turn begins; `counter` names what no turn is left to give a value, and the clauses that read it are left.
    pub(super) fn ask_keeps(&mut self, keeps: &[Node<'t>], counter: Option<&[u8]>) -> R {
        let at = (self.row, self.file);
        for &k in keeps {
            if counter.is_some_and(|c| reads(condition(k), c)) && !planted("clause-counter") {
                continue;
            }
            self.row = k.row() + 1;
            self.file = self.file_of(k.src()).unwrap_or(self.file);
            self.ask_one(k, None)?;
        }
        (self.row, self.file) = at;
        Ok(())
    }

    /// What a function ensures, asked of its answer in the register `r`, where it leaves.
    pub(super) fn ask_ensures(&mut self, r: u8, row: u32, file: Option<u16>) -> R {
        if self.cur().ensures.is_empty() || planted("clause-ensures") {
            return Ok(());
        }
        let at = (self.row, self.file);
        for n in self.cur().ensures.clone() {
            (self.row, self.file) = (row, file.unwrap_or(at.1));
            self.ask_one(n, Some(r))?;
        }
        (self.row, self.file) = at;
        Ok(())
    }

    // ---- what a clause may hold

    /// Whether the clause can be one; a check lists it then.
    fn takes(&mut self, n: Node<'t>, kind: K) -> bool {
        let c = condition(n);
        let mut look = Look { kind, items: vec![], speaks: false };
        let fault = self.look(c, &mut look).err().or_else(|| (!look.speaks && !planted("clause-nothing")).then(|| (c.text(), NOTHING)));
        if let Some(fault) = fault {
            self.clause_refused(fault);
            return false;
        }
        self.cur_mut().contracts.push(Clause { kind, text: c.text(), row: n.row() + 1 });
        true
    }

    fn look(&mut self, n: Node<'t>, l: &mut Look<'t>) -> Result<(), Fault<'t>> {
        match n.kind() {
            K::QuantifiedCondition => {
                let name = n.nth(0).text();
                if self.taken(name, l) && !planted("clause-taken") {
                    return Err((name, TAKEN));
                }
                self.look(n.nth(1), l)?;
                l.items.push(name);
                let r = self.look(condition(n), l);
                l.items.pop();
                return r;
            }
            K::Identifier => return self.look_name(n, l),
            K::SelfWord | K::This => l.speaks = true,
            K::MemberExpression => {
                return if self.choice_at(n.nth(0)).is_some() { Ok(()) } else { self.look(n.nth(0), l) };
            }
            K::CallExpression => {
                let f = n.nth(0);
                let own = f.is(K::MemberExpression);
                let of_choice = own && self.choice_at(f.nth(0)).is_some();
                if !of_choice {
                    let name = if own { f.nth(f.named_count() - 1).text() } else { f.text() };
                    let low = name.to_ascii_lowercase();
                    let here = own || self.find_func_quiet(name).is_some() || self.find_class_quiet(name).is_some() || !crate::builtin::known(name);
                    if here && !planted("clause-calls") {
                        return Err((name, CALLS));
                    }
                    if !READERS.iter().any(|r| r.as_bytes() == low) && !here && !planted("clause-readers") {
                        return Err((name, READS));
                    }
                }
                return n.named_kids().skip(1).try_for_each(|k| self.look(k, l));
            }
            K::AssignmentExpression | K::PostfixExpression if !planted("clause-gives") => return Err((n.text(), GIVES)),
            K::AnonymousFunction if !planted("clause-holds") => return Err((n.text(), HOLDS)),
            K::CallKeywordExpression | K::BraceExpression | K::BraceBlock => return Err((n.text(), CALLS)),
            _ if super::object::is_new(n) && !planted("clause-makes") => return Err((n.text(), MAKES)),
            _ => {}
        }
        n.named_kids().try_for_each(|k| self.look(k, l))
    }

    /// whether a quantifier's name has another meaning where it stands
    fn taken(&mut self, name: &'t [u8], l: &Look<'t>) -> bool {
        let same = |other: &&[u8]| other.eq_ignore_ascii_case(name);
        l.items.iter().any(same) || self.cur().params.iter().any(same) || name == b"result" || self.attribute(name) || (l.kind == K::Invariant && self.lookup(name).is_some())
    }

    fn attribute(&mut self, name: &'t [u8]) -> bool {
        if name.first() == Some(&b'@') { self.attr_slot(name).is_some() } else { self.declared_attr(name).is_some() }
    }

    fn look_name(&mut self, n: Node<'t>, l: &mut Look<'t>) -> Result<(), Fault<'t>> {
        let name = n.text();
        if l.items.iter().any(|i| i.eq_ignore_ascii_case(name)) || matches!(name, b"none" | b"nl" | b"tab" | b"cr") || self.choice_at(n).is_some() {
            return Ok(());
        }
        if name == b"result" && l.kind != K::Invariant {
            if l.kind == K::Requires && !planted("clause-early") {
                return Err((name, EARLY));
            }
            if !self.cur().stmts.iter().any(|s| answers(*s)) && !planted("clause-no-result") {
                return Err((name, NO_RESULT));
            }
            l.speaks = true;
            return Ok(());
        }
        let param = self.cur().params.iter().any(|p| p.eq_ignore_ascii_case(name));
        if l.kind == K::Invariant || param || name.first() == Some(&b'$') || self.attribute(name) || planted("clause-known") {
            l.speaks = true;
            if param && l.kind == K::Ensures && !planted("clause-given") {
                let to = self.cur().stmts.iter().filter(|s| !s.is(K::ContractClause)).find_map(|s| given(*s, name));
                return to.map_or(Ok(()), |to| Err((to.text(), GIVEN)));
            }
            return Ok(());
        }
        Err((name, KNOWN))
    }

    // ---- what it becomes

    /// Ask one clause here; `result` is the register of what the function answers.
    fn ask_one(&mut self, n: Node<'t>, result: Option<u8>) -> R {
        let (names, items) = (self.cur().locals.len(), self.items.len());
        let held = std::mem::replace(&mut self.row_held, !planted("clause-line"));
        let spells = std::mem::replace(&mut self.spell.on, true);
        let r = self.scoped(|c| {
            if let Some(r) = result {
                c.name_for(b"result", r);
            }
            let r = c.asked_clause(n);
            if let Some(r) = result {
                c.unname(r);
            }
            r
        });
        (self.row_held, self.spell.on) = (held, spells);
        self.items.truncate(items);
        self.cur_mut().locals.truncate(names);
        r
    }

    /// a name that one clause alone reads, in the register `r`
    fn name_for(&mut self, name: &'t [u8], r: u8) {
        self.cur_mut().locals.push(Local { name, reg: r, class: Class::Unknown, declared: true, cls: None, cls_bad: false, elem: Class::Unknown });
        self.da_write(r);
    }

    fn unname(&mut self, r: u8) {
        self.cur_mut().locals.pop();
        if self.da_on {
            self.da.set.del(r);
        }
    }

    fn asked_clause(&mut self, n: Node<'t>) -> R {
        let c = condition(n);
        self.emit(Op::clause, 0, 0, BEGINS, 0);
        let mut all = vec![];
        must_hold(c, &mut all);
        let from = self.items.len();
        for q in all {
            let r = self.tmp()?;
            self.emit(Op::ldnone, r, 1, 0, 0);
            self.items.push((place(q), q.nth(0).text(), r));
        }
        let mut no = vec![];
        self.cond(c, &mut no)?;
        self.emit(Op::clause, 0, 0, ENDS, 0);
        let over = self.emit(Op::jmp, 0, 0, 0, 0);
        self.land_all(&no);
        self.broken(n, c, from)?;
        self.land(over);
        Ok(())
    }

    /// The raise of a clause that does not hold: what it asks, where it is written, and the values it reads.
    fn broken(&mut self, n: Node<'t>, c: Node<'t>, from: usize) -> R {
        let mut shown = vec![];
        self.shown(c, true, &mut vec![], &mut shown);
        shown.truncate(SHOWN);
        let items: Vec<_> = self.items[from..].iter().map(|i| (i.1, i.2)).collect();
        let f = self.now as u32;
        let who = if self.cur().lambda_at.is_some() {
            b"a function written in place".to_vec()
        } else if self.cur().is_main || self.eval.is_some() {
            b"the program".to_vec()
        } else if self.cur().name == PROLOGUE {
            words!["the first values of `", &self.titled(f)[..], "`"]
        } else {
            words!["`", &self.titled(f)[..], "`"]
        };
        let (word, first) = match n.kid(0).map_or(K::Nothing, |k| k.kind()) {
            K::Requires => ("requires", b'R'),
            K::Ensures => ("ensures", b'E'),
            _ => ("keeps", b'I'),
        };
        let of = if first == b'I' { "a loop of " } else { "" };
        let file = self.file_of(n.src()).map_or("the text", |f| basename(self.files[usize::from(f)].path));
        let mut text = words![&[first][..], of, &who[..], " ", word, " `", &one_line(c.text())[..], "` (line ", n.row() + 1, " of ", file, ")"];
        let (count, at) = (shown.len() + items.len(), self.temp);
        for _ in 0..count.max(1) {
            self.tmp()?;
        }
        let asked = std::mem::replace(&mut self.da_on, false);
        let mut r = at;
        for (s, sure) in shown {
            text.push(NAME);
            text.extend(one_line(s.text()));
            if sure || planted("clause-sure") { self.expr(s, r)? } else { self.read_if_set(s, r, asked)? }
            r += 1;
        }
        for (name, x) in items {
            text.push(NAME);
            text.extend_from_slice(name);
            self.emit(Op::r#move, r, x, 1, 0);
            r += 1;
        }
        self.da_on = asked;
        let k = self.konst_made(text);
        self.emit(Op::clause, at, count as u8, BROKEN, k);
        Ok(())
    }

    /// Read a name that the clause may not have come to: nothing where it has no value yet, and no error.
    fn read_if_set(&mut self, n: Node<'t>, r: u8, asked: bool) -> R {
        let name = n.text();
        if let Some(l) = self.lookup(name) {
            let of = self.cur().locals[l].reg;
            if asked && !self.da.has(of) {
                self.da_flag.add(of);
            }
            self.emit(Op::r#move, r, of, 1, 0);
            return Ok(());
        }
        let Some(g) = self.known_global(name).filter(|_| n.is(K::Identifier) && !self.was_loop_var(name)) else { return self.expr(n, r) };
        self.emit(Op::isglob, r, 0, 0, g);
        let unset = self.emit(Op::jfalsy, r, 0, 0, 0);
        self.expr(n, r)?;
        let over = self.emit(Op::jmp, 0, 0, 0, 0);
        self.land(unset);
        self.emit(Op::ldnone, r, 1, 0, 0);
        self.land(over);
        Ok(())
    }

    /// The names that a condition reads, each once, in the order it writes them. `sure` is whether this part was asked each time: what follows an
    /// `and` or an `or` may not have been, and there a name is shown in place of what is read of it.
    fn shown(&self, n: Node<'t>, sure: bool, items: &mut Vec<&'t [u8]>, out: &mut Vec<(Node<'t>, bool)>) {
        let mut add = |n: Node<'t>| {
            if !out.iter().any(|o| o.0.text().eq_ignore_ascii_case(n.text())) {
                out.push((n, sure));
            }
        };
        match n.kind() {
            K::QuantifiedCondition => {
                self.shown(n.nth(1), sure, items, out);
                items.push(n.nth(0).text());
                self.shown(condition(n), false, items, out);
                items.pop();
            }
            K::Identifier => {
                let t = n.text();
                if !items.contains(&t) && !matches!(t, b"none" | b"nl" | b"tab" | b"cr") && self.choice_at(n).is_none() {
                    add(n);
                }
            }
            K::MemberExpression if self.choice_at(n.nth(0)).is_some() => {}
            K::MemberExpression if matches!(n.nth(0).kind(), K::SelfWord | K::This) => add(n),
            K::MemberExpression => {
                let mut of = n;
                while of.is(K::MemberExpression) {
                    of = of.nth(0);
                }
                if sure && of.is(K::Identifier) && !items.contains(&of.text()) {
                    return add(n);
                }
                // the thing itself, unless a part of it is shown already; never the name of its part, which is no name here
                let part = [of.text(), b"."].concat();
                if !out.iter().any(|o| o.0.text().starts_with(&part)) || planted("clause-part") {
                    self.shown(if planted("clause-part") { n.nth(1) } else { of }, sure, items, out);
                }
            }
            K::CallExpression => n.named_kids().skip(1).for_each(|k| self.shown(k, sure, items, out)),
            _ if logic(n) => {
                self.shown(n.nth(0), sure, items, out);
                self.shown(n.nth(1), false, items, out);
            }
            _ => n.named_kids().for_each(|k| self.shown(k, sure, items, out)),
        }
    }

    // ---- the conditions that only a clause writes

    /// `X empty`, `X absent`: true or false in `dst`
    pub(super) fn state(&mut self, n: Node<'t>, dst: u8) -> R {
        let how = match n.kids().last().map_or(K::Nothing, |k| k.kind()) {
            K::IsEmpty => EMPTY,
            K::IsNonempty => NONEMPTY,
            K::IsAbsent => ABSENT,
            K::IsPresent => PRESENT,
            _ => return Err(self.nope(n)),
        };
        self.scoped(|c| {
            let v = c.operand(n.nth(0))?;
            c.emit(Op::clause, dst, v, how, 0);
            Ok(())
        })
    }

    /// `X contains Y`: true or false in `dst`
    pub(super) fn holds_item(&mut self, l: Node<'t>, r: Node<'t>, dst: u8) -> R {
        let a = self.operand(l)?;
        let b = self.operand(r)?;
        self.emit(Op::clause, dst, a, CONTAINS, i32::from(b));
        Ok(())
    }

    /// `all N in LIST where C` and `some N in LIST where C`: the jumps of one that does not hold, each added to `out`.
    pub(super) fn quantified(&mut self, n: Node<'t>, out: &mut Vec<u32>) -> R {
        let all = n.kid(0).is_some_and(|k| k.is(K::EachAll));
        let (name, list, when) = (n.nth(0).text(), n.nth(1), condition(n));
        let range = list.is(K::BinaryExpression) && op_of(list) == K::Colon && !planted("clause-range");
        let kept = self.items.iter().find(|i| i.0 == place(n)).map(|i| i.2);
        self.scoped(|c| {
            let x = if let Some(x) = kept { x } else { c.tmp()? };
            let lettered = c.letter_shape(name, true);
            let (from, limit, count);
            if range {
                // counted as a `for` is: no turn when its end is under its start
                (from, count) = (x, x);
                limit = c.tmp()?;
                c.expr(list.nth(0), x)?;
                c.expr(list.nth(1), limit)?;
                c.counted(x, limit, 0, false);
                c.emit(Op::forprep, x, limit, 0, 0);
            } else {
                let holder = c.tmp()?;
                from = c.borrow_operand(list, holder)?;
                (count, limit) = (c.tmp()?, c.tmp()?);
                c.emit(Op::loadi, count, 0, 0, 0);
            }
            let first = c.emit(Op::jmp, 0, 0, 0, 0);
            let top = c.here();
            if !range {
                c.emit(Op::iget, x, from, count, 0);
                if let Some(l) = Self::letter_of(name).filter(|l| lettered && Self::is_checked(*l) && !planted("clause-letter")) {
                    c.emit_letter_check(x, l, name);
                }
            }
            let gone = c.was_loop_var(name);
            if gone {
                c.unretire(name);
            }
            c.name_for(name, x);
            let mut no = vec![];
            let asked = c.cond(when, &mut no);
            c.unname(x);
            if gone {
                c.retire(name);
            }
            asked?;
            let found = if all {
                out.append(&mut no);
                None
            } else {
                let found = c.emit(Op::jmp, 0, 0, 0, 0);
                c.land_all(&no);
                Some(found)
            };
            c.land(first);
            if !range {
                c.emit(Op::dlen, limit, from, 0, 2);
            }
            c.emit(Op::forloop, count, limit, 0, top as i32);
            if kept.is_some() && !planted("clause-item") {
                // none of its items broke it
                c.emit(Op::ldnone, x, 1, 0, 0);
            }
            if let Some(found) = found {
                out.push(c.emit(Op::jmp, 0, 0, 0, 0));
                c.land(found);
            }
            Ok(())
        })
    }
}

/// whether a condition reads a name
fn reads(n: Node, name: &[u8]) -> bool {
    named(n, name) || n.named_kids().any(|k| reads(k, name))
}

/// a text of the program on one line, its blanks single
fn one_line(t: &[u8]) -> Vec<u8> {
    let words: Vec<&[u8]> = t.split(|b| b.is_ascii_whitespace()).filter(|w| !w.is_empty()).collect();
    if t.contains(&b'\n') { words.join(&b' ') } else { t.to_vec() }
}
