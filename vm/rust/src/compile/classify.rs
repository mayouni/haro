//! What a register holds: the class of each local, of the items of each list and of what each function answers, joined over the whole program
//! until nothing changes. A register whose class is a plain number needs no counting, and its operations no question.
use super::object::args_of;
use super::reread::{misread_eq, misread_target, ret_value};
use super::stmt::for_is_in;
use super::{Class, Compiler, op_of};
use crate::builtin;
use crate::kind::K;
use crate::plant::planted;
use crate::tree::Node;

/// the built-ins that answer a text, and those that answer a whole number or yes and no
const TEXTS: [&str; 8] = ["char", "lower", "upper", "trim", "left", "right", "copy", "string"];
const WHOLES: [&str; 11] = ["fabs", "max", "min", "number", "islist", "isstring", "isnumber", "isnull", "ascii", "len", "floor"];

fn is_one(name: &[u8], words: &[&str]) -> bool {
    words.iter().any(|w| name.eq_ignore_ascii_case(w.as_bytes()))
}

/// widen what is known; true when that says something new
fn join(have: &mut Class, more: Class) -> bool {
    let new = have.join(more);
    std::mem::replace(have, new) != new
}

/// whether the code stands between the braces of an object, where a name may be a method of it
fn in_brace_body(n: Node) -> bool {
    let mut from = n;
    while let Some(p) = from.parent() {
        let head = p.nth(0);
        if p.is(K::BraceExpression) && !(p.named_count() > 0 && head.start() == from.start() && head.end() == from.end()) {
            return true;
        }
        from = p;
    }
    false
}

/// whether anything under a node, from its named child `from` on, gives a name a value
fn writes_name(n: Node, from: usize, name: &[u8]) -> bool {
    let is = |t: Node| t.is(K::Identifier) && t.text().eq_ignore_ascii_case(name);
    n.named_kids().skip(from).any(|k| {
        matches!(k.kind(), K::AssignmentExpression | K::PostfixExpression | K::GiveStatement) && is(k.nth(0))
            || misread_target(k).is_some_and(is)
            || writes_name(k, 0, name)
    })
}

impl<'t> Compiler<'t> {
    /// what `g` answers, asked as if the function `f` were being compiled
    fn within<T>(&mut self, f: usize, g: impl FnOnce(&mut Self) -> T) -> T {
        let now = std::mem::replace(&mut self.now, f);
        let r = g(self);
        self.now = now;
        r
    }

    fn local_in(&mut self, f: usize, name: &'t [u8]) -> Option<usize> {
        self.within(f, |c| c.lookup(name))
    }

    pub fn expr_class(&mut self, f: usize, n: Node<'t>) -> Class {
        match n.kind() {
            K::Number => if super::konst::int(super::expr::bare(n)).is_some() { Class::Int } else { Class::Unknown },
            K::Boolean => Class::Int,
            K::Null | K::String | K::Symbol => Class::Str,
            K::ListLiteral => Class::List,
            K::SubscriptExpression => {
                let base = n.nth(0);
                let Some(l) = (if base.is(K::Identifier) { self.local_in(f, base.text()) } else { None }) else { return Class::Ref };
                let by_int = n.named_count() > 1 && self.expr_class(f, n.nth(1)) == Class::Int;
                let l = &self.funcs[f].locals[l];
                match l.class {
                    Class::Str => Class::Str,
                    Class::List => if by_int { l.elem } else { l.elem.join(Class::Str) },
                    Class::Unknown => Class::Unknown,
                    _ => Class::Ref,
                }
            }
            K::ParenthesizedExpression => self.expr_class(f, n.nth(0)),
            K::BinaryExpression => self.operation_class(f, n),
            K::UnaryExpression => if n.named_count() > 0 && self.expr_class(f, n.nth(0)) == Class::Ref { Class::Ref } else { Class::Int },
            K::Identifier => self.local_in(f, n.text()).map_or(Class::Ref, |l| self.funcs[f].locals[l].class),
            K::CallExpression => {
                let callee = n.nth(0).text();
                if n.nth(0).is(K::Identifier) && in_brace_body(n) {
                    return Class::Ref;
                }
                if is_one(callee, &["list", "newlist"]) {
                    return Class::List;
                }
                if is_one(callee, &TEXTS) {
                    return Class::Str;
                }
                if is_one(callee, &WHOLES) {
                    return Class::Int;
                }
                match self.find_func(callee) {
                    Some(g) if !self.resident => self.funcs[g].ret,
                    _ => Class::Ref,
                }
            }
            _ => Class::Ref,
        }
    }

    fn operation_class(&mut self, f: usize, n: Node<'t>) -> Class {
        let op = op_of(n);
        if op == K::Colon || op == K::Assign && n.named_count() >= 2 && n.nth(0).is(K::Symbol) {
            return Class::List;
        }
        if op == K::Slash {
            return Class::Unknown;
        }
        let r = if n.named_count() > 1 { self.expr_class(f, n.nth(1)) } else { Class::Unknown };
        let l = self.expr_class(f, n.nth(0));
        if op != K::Plus {
            return if l == Class::Ref || r == Class::Ref { Class::Ref } else { Class::Int };
        }
        match (l, r) {
            (_, Class::Ref) => Class::Ref,
            (Class::Str, _) => Class::Str,
            (Class::List, _) => Class::List,
            (Class::Ref | Class::Unknown, _) | (_, Class::Str) => Class::Ref,
            _ => Class::Int,
        }
    }

    /// the class of the items of what a value is
    fn items_class(&mut self, f: usize, rhs: Node<'t>) -> Class {
        match rhs.kind() {
            K::ParenthesizedExpression if rhs.named_count() > 0 => self.items_class(f, rhs.nth(0)),
            K::ListLiteral => rhs.operands().fold(Class::Unknown, |c, e| c.join(self.expr_class(f, e))),
            K::CallExpression => {
                let callee = rhs.nth(0).text();
                if self.find_func(callee).is_some() {
                    return Class::Ref;
                }
                if is_one(callee, &["list"]) {
                    return if args_of(rhs).map_or(0, Node::named_count) >= 2 { Class::List } else { Class::Int };
                }
                if is_one(callee, &["newlist"]) { Class::List } else { Class::Ref }
            }
            K::Identifier => match self.local_in(f, rhs.text()).map(|l| (self.funcs[f].locals[l].class, self.funcs[f].locals[l].elem)) {
                Some((Class::List, elem)) => elem,
                Some((Class::Unknown, _)) => Class::Unknown,
                _ => Class::Ref,
            },
            _ => Class::Ref,
        }
    }

    // ---- lists whose items anything may change

    /// The items of a list that leaves its function's sight are of any class: one given to another function, held by a lambda, or read by `Eval`.
    pub fn open_items(&mut self, from: usize) {
        for f in from..self.funcs.len() {
            self.now = f;
            for i in 0..self.funcs[f].params.len() {
                self.open_local(self.funcs[f].params[i]);
            }
            for i in 0..self.funcs[f].stmts.len() {
                self.open_in(f, self.funcs[f].stmts[i], false, false);
            }
            for i in 0..self.absorbed.len() {
                if self.absorbed[i].owner == self.funcs[f].id {
                    self.open_names(self.absorbed[i].def);
                }
            }
        }
    }

    fn open_local(&mut self, name: &'t [u8]) {
        if let Some(l) = self.lookup(name) {
            let l = &mut self.cur_mut().locals[l];
            if !l.declared {
                l.elem = Class::Ref;
            }
        }
    }

    fn open_names(&mut self, n: Node<'t>) {
        if n.is(K::Identifier) {
            return self.open_local(n.text());
        }
        for k in n.named_kids() {
            self.open_names(k);
        }
    }

    fn open_in(&mut self, f: usize, n: Node<'t>, observed: bool, top_plus: bool) {
        let name_of = |n: Node<'t>| if n.is(K::Identifier) { Some(n.text()) } else { None };
        let observed = observed || n.is(K::ReturnStatement);
        match n.kind() {
            K::ExpressionStatement => {
                for (i, k) in n.named_kids().enumerate() {
                    self.open_in(f, k, true, i == 0);
                }
                return;
            }
            K::AnonymousFunction => return self.open_names(n),
            K::CallExpression if n.named_count() > 0 => {
                let callee = n.nth(0).text();
                let mut escapes = true;
                if self.find_func(callee).is_none() {
                    if is_one(callee, &["eval"]) {
                        for l in self.funcs[f].locals.iter_mut().filter(|l| !l.declared) {
                            (l.elem, l.class) = (Class::Ref, Class::Ref);
                        }
                        self.funcs[f].calls_eval = true;
                        escapes = false;
                    } else if is_one(callee, &["add", "insert"]) {
                        escapes = !observed;
                    } else if !is_one(callee, &["ref", "reference"]) && !builtin::rows(callee).is_empty() {
                        escapes = false;
                    }
                }
                if escapes {
                    for name in args_of(n).into_iter().flat_map(|a| a.named_kids()).filter_map(name_of) {
                        self.open_local(name);
                    }
                }
            }
            K::BinaryExpression if !top_plus && n.named_count() > 0 && op_of(n) == K::Plus => {
                if let Some(name) = name_of(n.nth(0)) {
                    self.open_local(name);
                }
            }
            K::ForStatement if for_is_in(n) && n.named_count() > 1 => {
                if let Some(name) = name_of(n.nth(1)).filter(|_| writes_name(n, 2, n.nth(0).text())) {
                    self.open_local(name);
                }
            }
            _ => {}
        }
        for k in n.named_kids() {
            self.open_in(f, k, observed, false);
        }
    }

    // ---- to a fixpoint

    /// The parameters of a function nothing here calls may be of any class; so may every parameter of a library, which any program calls.
    pub fn widen_entry_params(&mut self, from: usize) -> bool {
        let mut changed = false;
        for f in self.funcs[from..].iter_mut().filter(|f| !f.called || self.resident || self.wants.is_some() && !planted("widen")) {
            for l in f.locals.iter_mut().filter(|l| !l.declared && l.class != Class::Ref) {
                if f.params.iter().any(|p| p.eq_ignore_ascii_case(l.name)) {
                    l.class = Class::Ref;
                    changed = true;
                }
            }
        }
        changed
    }

    pub fn classify_round(&mut self, from: usize) -> bool {
        let mut changed = false;
        for f in from..self.funcs.len() {
            self.now = f;
            for i in 0..self.funcs[f].stmts.len() {
                changed |= self.classify(f, self.funcs[f].stmts[i]);
            }
            let returns = self.funcs[f].stmts.iter().rev().find(|s| !s.is(K::Comment)).is_some_and(|s| s.is(K::ReturnStatement));
            if !returns {
                changed |= join(&mut self.funcs[f].ret, Class::Str);
            }
        }
        changed
    }

    fn join_local(&mut self, f: usize, n: Node<'t>, class: Class) -> bool {
        let l = self.local_in(f, n.text());
        l.is_some_and(|l| join(&mut self.funcs[f].locals[l].class, class))
    }

    fn join_items(&mut self, f: usize, n: Node<'t>, class: Class) -> bool {
        let l = self.local_in(f, n.text());
        l.is_some_and(|l| join(&mut self.funcs[f].locals[l].elem, class))
    }

    fn classify(&mut self, f: usize, st: Node<'t>) -> bool {
        if misread_eq(st).is_some()
            && let Some(n) = self.reread_assign(st)
        {
            return self.classify(f, n);
        }
        let mut changed = false;
        match st.kind() {
            K::ForStatement => {
                if !for_is_in(st) {
                    changed = self.join_local(f, st.nth(0), Class::Int);
                } else if st.named_count() > 1 {
                    let items = self.items_class(f, st.nth(1));
                    changed = self.join_local(f, st.nth(0), items);
                }
            }
            K::ExpressionStatement => {
                let e = st.nth(0);
                let (l, r) = (e.nth(0), e.nth(1));
                match e.kind() {
                    K::PostfixExpression => changed = self.join_local(f, l, Class::Int),
                    K::BinaryExpression if e.named_count() > 1 && op_of(e) == K::Plus && l.is(K::Identifier) => {
                        let class = self.expr_class(f, r);
                        changed = self.join_items(f, l, class);
                    }
                    K::AssignmentExpression => changed = self.classify_assignment(f, e, l, r),
                    _ => {}
                }
                return self.promote_args(f, e) || changed;
            }
            K::ReturnStatement => {
                let class = match ret_value(st) {
                    Some(v) => self.expr_class(f, v),
                    None if self.ret_ext.contains_key(&super::place(st)) => Class::Ref,
                    None => Class::Str,
                };
                changed = join(&mut self.funcs[f].ret, class);
                return self.promote_args(f, st) || changed;
            }
            K::ListLiteral => return self.promote_args(f, st),
            k if k.name().ends_with("_expression") => return self.promote_args(f, st),
            _ => {}
        }
        for k in st.named_kids() {
            changed |= self.classify(f, k);
        }
        changed
    }

    fn classify_assignment(&mut self, f: usize, e: Node<'t>, to: Node<'t>, value: Node<'t>) -> bool {
        let mut changed = op_of(e) != K::Assign && to.is(K::Identifier) && self.join_local(f, to, Class::Int);
        let class = self.expr_class(f, value);
        if to.is(K::SubscriptExpression) {
            return to.nth(0).is(K::Identifier) && self.join_items(f, to.nth(0), class) || changed;
        }
        let Some(l) = (if to.is(K::Identifier) { self.lookup(to.text()) } else { None }) else { return changed };
        // the class of the object it holds, when every value it is given is of one class
        if !self.funcs[f].locals[l].cls_bad {
            let made = self.within(f, |c| c.recv_class(value));
            let l = &mut self.funcs[f].locals[l];
            match (made, l.cls) {
                (Some(g), None) => {
                    l.cls = Some(g);
                    changed = true;
                }
                (Some(g), Some(had)) if g == had => {}
                (None, None) if class != Class::Ref => {}
                _ => {
                    (l.cls_bad, l.cls) = (true, None);
                    changed = true;
                }
            }
        }
        changed |= join(&mut self.funcs[f].locals[l].class, class);
        let items = self.items_class(f, value);
        join(&mut self.funcs[f].locals[l].elem, items) || changed
    }

    /// The classes of a call's arguments, joined to those of the parameters they are given to.
    fn promote_args(&mut self, f: usize, n: Node<'t>) -> bool {
        let mut changed = false;
        if n.is(K::CallExpression) {
            let callee = n.nth(0).text();
            let args = args_of(n);
            let at = |i: usize| args.and_then(|a| a.operands().nth(i));
            let into = if is_one(callee, &["add"]) { 1 } else { 2 };
            if (into == 1 || is_one(callee, &["insert"]))
                && let (Some(list), Some(item)) = (at(0), at(into))
                && list.is(K::Identifier)
                && let Some(l) = self.local_in(f, list.text())
            {
                let class = self.expr_class(f, item);
                changed |= join(&mut self.funcs[f].locals[l].elem, class);
                changed |= join(&mut self.funcs[f].locals[l].class, Class::List);
            }
            if let Some(g) = self.find_func(callee) {
                self.funcs[g].called = true;
                let count = args.map_or(0, Node::named_count) as usize;
                let any = count < self.funcs[g].params.len() || args.is_some_and(|a| self.has_names(a));
                for i in 0..self.funcs[g].params.len() {
                    let class = match at(i) {
                        _ if any => Class::Ref,
                        Some(a) => self.expr_class(f, a),
                        None => break,
                    };
                    let g = &mut self.funcs[g];
                    for l in g.locals.iter_mut().filter(|l| l.name.eq_ignore_ascii_case(g.params[i])) {
                        changed |= join(&mut l.class, class);
                    }
                }
            }
        }
        for k in n.named_kids() {
            changed |= self.promote_args(f, k);
        }
        changed
    }
}
