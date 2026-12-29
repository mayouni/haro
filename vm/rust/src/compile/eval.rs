//! What a statement compiled for an `Eval` does otherwise: the program is running, so what is not in the text is asked of it, and a name that
//! nothing declares is looked for when the statement runs. And the names a program's own `Eval` is seen to give, declared before it runs.
use super::konst::Konst;
use super::object::args_of;
use super::{ACC_CHECK, ACC_RAW, Class, Compiler, R, compound, in_place, op_of};
use crate::kind::K;
use crate::op::Op;
use crate::plan::Marks;
use crate::tree::Node;

/// what an `Eval`'s text may ask of the program that runs it
pub trait Running {
    /// whether a class, or one it comes from, has an attribute of this name
    fn has_attr(&self, class: u16, name: &[u8]) -> bool;
    fn has_method(&self, class: u16, name: &[u8]) -> bool;
    fn has_func(&self, name: &[u8]) -> bool;
    fn class(&self, name: &[u8]) -> Option<u16>;
    /// the function that gives a class's attributes their first values: its mask, its frame and where it begins
    fn prologue(&self, class: u16) -> Option<(u8, u8, i32)>;
}

/// where an `Eval` stands
pub struct Eval<'t> {
    pub running: &'t dyn Running,
    /// the class of the method it stands in
    pub owner: Option<u16>,
    pub haro: bool,
    pub is_main: bool,
    /// the registers of the function it stands in, and the first one free
    pub frame: u8,
    pub next_reg: u8,
    pub marks: Option<&'t Marks>,
    /// the constants of the program, and how many there are
    pub konst: &'t [Konst<'t>],
    pub konst_base: i32,
}

/// where a name is, for an assignment of an `Eval`
enum Place<'t> {
    Attr(&'t [u8]),
    Global(i32),
    /// found, or made, when the statement runs
    Unknown(&'t [u8]),
}

impl<'t> Compiler<'t> {
    fn asked(&self, f: impl FnOnce(&dyn Running, u16) -> bool) -> bool {
        self.eval.as_ref().is_some_and(|ev| ev.owner.is_some_and(|c| f(ev.running, c)))
    }

    pub fn eval_has_attr(&self, name: &[u8]) -> bool {
        self.asked(|r, c| r.has_attr(c, name))
    }

    /// a call that an `Eval`'s text makes of a method of its object, or of a function of the program; false when it is neither
    pub fn eval_call(&mut self, n: Node<'t>, callee: &'t [u8], args: Option<Node<'t>>, dst: u8) -> R<bool> {
        if self.asked(|r, c| r.has_method(c, callee)) {
            self.own_call(n, callee, args, dst)?;
            return Ok(true);
        }
        if self.eval.as_ref().is_some_and(|ev| ev.running.has_func(callee)) {
            self.eval_named_call(n, callee, args, dst)?;
            return Ok(true);
        }
        Ok(false)
    }

    /// a function called by its name, looked for when the statement runs
    pub fn eval_named_call(&mut self, n: Node<'t>, callee: &'t [u8], args: Option<Node<'t>>, dst: u8) -> R {
        self.scoped(|c| {
            let win = c.tmp()?;
            let k = c.konst_text(callee);
            c.emit(Op::loadk, win, 0, 0, k);
            let argc = c.args_into(args)?;
            c.reg(win + argc + 8);
            c.at_start(n);
            let labels = c.label_konst(args)?.map_or(0, |k| k + 1);
            c.emit(Op::calli, win, argc, 0, labels);
            c.emit(Op::r#move, dst, win, 1, 0);
            Ok(())
        })
    }

    /// a name nothing declares, read: an error when it runs, or, in an `Eval`, a name the program may hold by then
    pub fn unknown_read(&mut self, dst: u8, name: &'t [u8], method: bool) -> R {
        if self.eval.is_some() {
            let k = self.konst_text(name);
            self.emit(Op::dvget, dst, 0, method as u8, k);
            return Ok(());
        }
        let how = method as u8 | (self.cur().calls_eval as u8) << 1;
        let k = self.name_index(name)?;
        self.emit(Op::r24, dst, 0, how, i32::from(k));
        Ok(())
    }

    /// an assignment of an `Eval`'s text to a name that is not its own; false when it is one of those any program makes
    pub fn eval_assign(&mut self, n: Node<'t>, lhs: Node<'t>, rhs: Node<'t>, op: K) -> R<bool> {
        let through_this = lhs.is(K::MemberExpression);
        let to = if through_this && self.is_this(lhs.nth(0)) {
            Place::Attr(lhs.nth(1).text())
        } else if lhs.is(K::Identifier) {
            let name = lhs.text();
            if super::expr::marked(name, b'@') {
                if self.eval.as_ref().is_some_and(|ev| ev.owner.is_none()) {
                    return Err(self.nope_kind(lhs, "eval: @attribute outside a class"));
                }
                Place::Attr(name)
            } else if name.starts_with(b"$") || self.lookup(name).is_some() {
                return Ok(false);
            } else if self.eval_has_attr(name) {
                Place::Attr(name)
            } else {
                self.known_global(name).map_or(Place::Unknown(name), Place::Global)
            }
        } else {
            return Ok(false);
        };
        self.scoped(|c| {
            let t = c.tmp()?;
            let at = match to {
                Place::Attr(name) => i32::from(c.name_index(name)?),
                Place::Global(g) => g,
                Place::Unknown(name) => c.konst_text(name),
            };
            if op == K::Assign {
                c.value_into(rhs, t)?;
            } else {
                let old = c.tmp()?;
                match to {
                    Place::Attr(_) => c.emit(Op::gattrn, old, 0, if through_this { ACC_CHECK } else { ACC_RAW }, at),
                    Place::Global(_) => c.emit(Op::gget, old, 0, 0, at),
                    Place::Unknown(_) => c.emit(Op::dvget, old, 0, 0, at),
                };
                c.expr(rhs, t)?;
                let Some(o) = compound(op) else { return Err(c.nope(n)) };
                c.emit(o, t, old, t, in_place(o, 1));
            }
            match to {
                Place::Attr(_) => c.emit(Op::sattrn, 0, t, ACC_RAW, at),
                Place::Global(_) => c.emit(Op::gset, t, 0, 0, at),
                Place::Unknown(_) => {
                    let main = c.eval.as_ref().is_some_and(|ev| ev.is_main);
                    c.emit(Op::dvset, t, 0, main as u8, at)
                }
            };
            Ok(true)
        })
    }

    pub fn new_obj_eval(&mut self, n: Node<'t>, dst: u8) -> R {
        let named = super::object::new_name(n);
        let raw = named.text();
        if raw.len() > 256 {
            return Err(self.nope(named));
        }
        let Some(cid) = self.eval.as_ref().and_then(|ev| ev.running.class(raw)) else { return self.absent_class(named) };
        self.scoped(|c| {
            let obj = c.tmp()?;
            c.emit(Op::newobj, obj, 0, 0, i32::from(cid));
            let mut args = None;
            let mut called = n.is(K::NewWithParens) || n.text().contains(&b'(');
            for ch in n.named_kids() {
                match ch.kind() {
                    K::Arguments => args = Some(ch),
                    K::CallExpression => {
                        called = true;
                        args = args_of(ch).or(args);
                    }
                    K::QualifiedIdentifier | K::Identifier => {}
                    _ => return Err(c.nope_kind(ch, "eval: `new K { ... }` inside eval")),
                }
            }
            if let Some((mask, frame, entry)) = c.eval.as_ref().and_then(|ev| ev.running.prologue(cid)) {
                c.scoped(|c| {
                    let win = c.tmp()?;
                    c.emit(Op::r#move, win, obj, 1, 0);
                    c.reg(win + 8);
                    c.at_start(n);
                    c.emit(Op::call, win, frame, mask, entry);
                    Ok(())
                })?;
            }
            if args.is_some() || called {
                let win = c.tmp()?;
                c.emit(Op::r#move, win, obj, 1, 0);
                let argc = c.args_into(args)?;
                c.reg(win + argc + 8);
                let labels = c.label_word(args)?;
                let k = c.name_index(b"init")?;
                c.emit(Op::callmq, win, argc, labels, i32::from(k));
            }
            c.emit(Op::r#move, dst, obj, 1, 0);
            Ok(())
        })
    }

    // ---- the names a program's `Eval` gives a value, seen in the text it is given

    /// `Eval("x = " + ...)` gives `x` a value: it is declared before the call, so that what follows may read it.
    pub fn predeclare_eval(&mut self, arg: Node<'t>) -> R {
        let mut n = arg;
        while sum(n) {
            n = n.nth(0);
        }
        match n.kind() {
            K::Identifier => self.each_stmt(|c, st| c.from_assigns(st, n.text(), 0)),
            K::SubscriptExpression => {
                let root = root_of(n);
                if !root.is(K::Identifier) {
                    return Ok(());
                }
                self.each_stmt(|c, st| c.from_items(st, root.text(), 0))
            }
            K::String => self.predeclare(n.text()),
            _ => Ok(()),
        }
    }

    fn each_stmt(&mut self, mut f: impl FnMut(&mut Self, Node<'t>) -> R) -> R {
        for i in 0..self.cur().stmts.len() {
            let st = self.cur().stmts[i];
            f(self, st)?;
        }
        Ok(())
    }

    fn predeclare(&mut self, written: &'t [u8]) -> R {
        let t = match written {
            [b'"' | b'\'' | b'`', inner @ .., _] => inner,
            t => t,
        };
        let blank = |c: &u8| matches!(c, b' ' | b'\t');
        let t = &t[t.iter().take_while(|c| blank(c)).count()..];
        let (name, rest) = t.split_at(t.iter().take_while(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'@' | b'$')).count());
        let rest = &rest[rest.iter().take_while(|c| blank(c)).count()..];
        let first = name.first().copied().unwrap_or(b'@');
        if !(first.is_ascii_alphabetic() || matches!(first, b'_' | b'$')) || rest.first() != Some(&b'=') || rest.get(1) == Some(&b'=') {
            return Ok(());
        }
        if first == b'$' || self.cur().is_main {
            self.global_slot(name)?;
            return Ok(());
        }
        if self.lookup(name).is_some() || self.declared_attr(name).is_some() {
            return Ok(());
        }
        let l = self.define(name)?;
        let l = &mut self.cur_mut().locals[l];
        l.class = Class::Ref;
        l.declared = true;
        Ok(())
    }

    fn from_assigns(&mut self, n: Node<'t>, target: &'t [u8], depth: u32) -> R {
        if depth > 64 {
            return Ok(());
        }
        if n.is(K::AssignmentExpression) && n.named_count() >= 2 && op_of(n) == K::Assign && names(n.nth(0), target) && !n.nth(1).is(K::Identifier) {
            self.predeclare_eval(n.nth(1))?;
        }
        n.named_kids().try_for_each(|k| self.from_assigns(k, target, depth + 1))
    }

    /// the texts put into a list whose items are given to an `Eval`
    fn from_items(&mut self, n: Node<'t>, target: &'t [u8], depth: u32) -> R {
        if depth > 64 {
            return Ok(());
        }
        if sum(n) {
            let (mut head, mut items) = (n, vec![]);
            while sum(head) && items.len() < 16 {
                items.push(head.nth(1));
                head = head.nth(0);
            }
            if names(head, target) {
                items.into_iter().try_for_each(|v| self.item(v, target))?;
            }
        } else if n.is(K::CallExpression) && n.named_count() >= 2 {
            if names(n.nth(0), b"add") || names(n.nth(0), b"insert") {
                for args in n.named_kids().skip(1).filter(|a| a.is(K::Arguments) && a.named_count() >= 2) {
                    if names(args.nth(0), target) {
                        self.item(args.nth(args.named_count() - 1), target)?;
                    }
                }
            }
        } else if n.is(K::AssignmentExpression) && n.named_count() >= 2 && op_of(n) == K::Assign {
            let (lhs, rhs) = (n.nth(0), n.nth(1));
            if lhs.is(K::SubscriptExpression) {
                if names(root_of(lhs), target) {
                    self.item(rhs, target)?;
                }
            } else if names(lhs, target) && rhs.is(K::ListLiteral) {
                rhs.named_kids().try_for_each(|v| self.item(v, target))?;
            }
        }
        n.named_kids().try_for_each(|k| self.from_items(k, target, depth + 1))
    }

    fn item(&mut self, v: Node<'t>, target: &[u8]) -> R {
        if names(v, target) || v.is(K::SubscriptExpression) { Ok(()) } else { self.predeclare_eval(v) }
    }
}

fn names(n: Node, name: &[u8]) -> bool {
    n.is(K::Identifier) && n.text().eq_ignore_ascii_case(name)
}

fn sum(n: Node) -> bool {
    n.is(K::BinaryExpression) && n.named_count() >= 2 && op_of(n) == K::Plus
}

/// what the first subscript is taken of
fn root_of(n: Node) -> Node {
    let mut n = n;
    while n.is(K::SubscriptExpression) && n.named_count() > 0 {
        n = n.nth(0);
    }
    n
}
