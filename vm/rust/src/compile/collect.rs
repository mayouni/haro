//! What a program declares: its functions, classes and globals, the statements each function runs, what a lambda holds of the names around it,
//! and where each class's attributes stand.
use crate::order::InOrder;
use super::reread::{braced_def_end, is_braced_def, misread_target, ret_value};
use super::spell::EntryFault;
use super::stmt::for_is_in;
use super::onto::Want;
use super::{Attr, Class, ClassInfo, Compiler, Func, Hold, MAIN, PROLOGUE, R, Stop, place};
use crate::kind::K;
use crate::plant::planted;
use crate::tree::Node;
use crate::words;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Is { Func, Class, Stmt }
/// a definition or a statement of a file, in the order they are written
struct Piece<'t> { off: u32, is: Is, node: Node<'t> }
/// a `return` whose value the grammar read as the definition after it
pub struct Absorbed<'t> { pub ret: Node<'t>, pub def: Node<'t>, pub owner: u32 }

/// a word of a row of the text, where it stands
fn word_at<'t>(src: &'t [u8], row: u32, word: &'t [u8]) -> &'t [u8] {
    let line = src.split(|&b| b == b'\n').nth(row as usize).unwrap_or(b"");
    let at = if word.is_empty() { Some(0) } else { line.windows(word.len()).position(|w| w == word) };
    at.map_or(word, |i| &line[i..i + word.len()])
}

fn declare<'t>(attrs: &mut Vec<Attr<'t>>, name: &'t [u8]) {
    if !name.is_empty() && !attrs.iter().any(|a| a.name.eq_ignore_ascii_case(name)) { attrs.push(Attr { name, slot: 0 }); }
}

/// the names a statement of a class's region gives a value, each an attribute
fn region_names<'t>(attrs: &mut Vec<Attr<'t>>, n: Node<'t>) {
    let k = n.kind();
    if matches!(k, K::NewExpression | K::BraceExpression | K::AnonymousFunction | K::FunctionDefinition | K::ClassDefinition | K::PrivateSection) { return; }
    let to = if k == K::AssignmentExpression && n.named_count() > 0 { Some(n.nth(0)) } else { misread_target(n) };
    let mut name: &[u8] = b"";
    if let Some(t) = to {
        let of = t.nth(0).text();
        if t.is(K::Identifier) { name = t.text(); }
        if t.is(K::MemberExpression) && t.named_count() == 2 && (of.eq_ignore_ascii_case(b"this") || of.eq_ignore_ascii_case(b"self")) && t.nth(1).is(K::Identifier) { name = t.nth(1).text(); }
    }
    if k == K::ForStatement && !for_is_in(n) && n.nth(0).is(K::Identifier) { name = n.nth(0).text(); }
    if !name.starts_with(b"$") { declare(attrs, name); }
    for c in n.named_kids() { region_names(attrs, c); }
}

fn type_class(t: &[u8]) -> Class {
    match t.to_ascii_lowercase().as_slice() { b"int" | b"number" => Class::Int, b"list" => Class::List, b"string" => Class::Str, _ => Class::Unknown }
}

/// every name a lambda's statement gives a value
fn assigned<'t>(out: &mut Vec<&'t [u8]>, n: Node<'t>) {
    let to = [(n.is(K::AssignmentExpression) || n.is(K::ForStatement)).then(|| n.nth(0)), misread_target(n)];
    out.extend(to.into_iter().flatten().filter(|t| t.is(K::Identifier)).map(|t| t.text()));
    for k in n.named_kids() { assigned(out, k); }
}

/// the definitions and statements under a node, those inside a definition too
fn gather<'t>(n: Node<'t>, out: &mut Vec<Piece<'t>>) {
    for k in n.named_kids() {
        let is = match k.kind() {
            K::Comment | K::Identifier | K::QualifiedIdentifier | K::ParamList | K::ClassParent => continue,
            K::FunctionDefinition => Is::Func,
            K::ClassDefinition => Is::Class,
            _ => Is::Stmt,
        };
        if is == Is::Stmt && !k.is(K::PrivateSection) && inert_closer(k) { continue; }
        out.push(Piece { off: k.start(), is, node: k });
        if is != Is::Stmt || k.is(K::PrivateSection) { gather(k, out); }
    }
}
fn word_alone<'t>(n: Node<'t>) -> &'t [u8] {
    if n.is(K::ExpressionStatement) && n.named_count() == 1 && n.nth(0).is(K::Identifier) { n.nth(0).text() } else { b"" }
}
/// a definition's end, which the grammar reads as a name
fn inert_closer(n: Node) -> bool {
    ["end", "endfunc", "endfunction", "endclass", "endpackage"].iter().any(|w| word_alone(n).eq_ignore_ascii_case(w.as_bytes()))
}
pub(super) fn is_private_marker(n: Node) -> bool { n.is(K::PrivateSection) || word_alone(n).eq_ignore_ascii_case(b"private") }

impl<'t> Compiler<'t> {
    pub fn collect(&mut self, root: Node<'t>) -> R {
        self.intern_choices();
        if self.file_fault.is_none() && self.eval.is_none() && self.haro_node(root) && let Some(f) = self.file_of(root.src()).and_then(|i| self.files[i as usize].fault) {
            let why = self.keep.text(f.why.as_bytes());
            self.file_fault = Some(EntryFault { why, used: word_at(root.src(), f.row, &f.word), src: Some(root.src()) });
        }
        let first = self.funcs.len();
        let mut found = vec![];
        gather(root, &mut found);
        found.in_order(|p| p.off);
        let absorbed_from = self.absorbed.len();
        let mut pieces: Vec<Piece<'t>> = vec![];
        let mut it = found.into_iter().peekable();
        while let Some(p) = it.next() {
            let bare = p.is == Is::Stmt && p.node.is(K::ReturnStatement) && ret_value(p.node).is_none();
            if let Some(d) = it.next_if(|d| bare && d.is == Is::Func && is_braced_def(d.node) && d.node.row() == p.node.end_row()) {
                let end = braced_def_end(d.node);
                self.ret_ext.insert(place(p.node), end);
                self.absorbed.push(Absorbed { ret: p.node, def: d.node, owner: u32::MAX });
                while it.next_if(|x| x.off < end).is_some() {}
            }
            pieces.push(p);
        }
        for p in pieces.iter().filter(|p| p.is == Is::Class) { self.class_of_piece(root, p.node); }
        for c in 0..self.classes.len() { if !self.frozen(c) { self.resolve_parent(c); } }
        let main_from = self.main_fn.map_or(0, |m| self.funcs[m as usize].stmts.len());
        let (mut func, mut class): (Option<usize>, Option<u16>) = (None, None);
        for p in &pieces {
            if p.is != Is::Class && self.haro_node(p.node) {
                let o = self.owner_of(p.node);
                (func, class) = (o.0.filter(|_| p.is == Is::Stmt), o.1);
            }
            match p.is {
                Is::Class => (func, class) = (None, self.classes.iter().rposition(|c| place(c.node) == place(p.node)).map(|c| c as u16)),
                Is::Func => {
                    self.start_func(p.node, class)?;
                    func = Some(self.funcs.len() - 1);
                    if let Some(c) = class { self.classes[c as usize].methods.push(self.funcs.len() as u32 - 1); }
                }
                Is::Stmt => match (func, class) {
                    (_, Some(_)) if is_private_marker(p.node) => func = None,
                    (Some(f), _) => self.funcs[f].stmts.push(p.node),
                    (None, None) => {
                        if self.main_fn.is_none() {
                            let id = self.add_func(Func { body_from: u32::MAX, called: true, is_main: true, ..Func::new(MAIN, p.node) })?;
                            self.main_fn = Some(id);
                        }
                        let m = self.main_fn.unwrap_or(0) as usize;
                        self.funcs[m].stmts.push(p.node);
                    }
                    (None, Some(c)) => self.region_stmt(c, p.node)?,
                },
            }
        }
        self.lower_all(first, main_from, absorbed_from)?;
        for f in first..self.funcs.len() {
            for i in 0..self.funcs[f].stmts.len() { self.rule_a(f, self.funcs[f].stmts[i]); }
        }
        self.resolve_all_slots()
    }

    /// numbered and named in the order they are met
    fn add_func(&mut self, mut f: Func<'t>) -> R<u32> {
        f.id = self.funcs.len() as u32;
        f.name_idx = self.name_index(f.name)?;
        self.funcs.push(f);
        Ok(self.funcs.len() as u32 - 1)
    }

    fn class_of_piece(&mut self, root: Node<'t>, node: Node<'t>) {
        let mut ci = ClassInfo::new(node.nth(0).text(), node, self.classes.len() as u16); // the other fields empty
        ci.is_record = self.record_row(node);
        if self.eval.is_none() && self.file_fault.is_none() && self.haro_node(node)
            && let Some(m) = node.kids().filter(|c| c.is(K::ClassParent)).filter_map(|c| c.kid(0)).filter(|m| matches!(m.kind(), K::Colon | K::Lt)).last() {
            self.file_fault = Some(EntryFault { why: b"one spelling: `from`; written", used: m.text(), src: Some(root.src()) });
        }
        let mut region = true;
        let inside = |c: Node<'t>| if c.is(K::PrivateSection) { c.named_count() } else { 0 };
        for ch in node.named_kids().skip(1).flat_map(|c| std::iter::once(c).chain((0..inside(c)).map(move |i| c.nth(i)))) {
            match ch.kind() {
                K::ClassDefinition | K::FunctionDefinition => region = false,
                K::ClassParent => ci.parent_name = ch.nth(0).text(),
                _ if is_private_marker(ch) => region = true,
                _ if !region => {}
                K::ExpressionStatement => {
                    let e = ch.nth(0);
                    let e = if e.is(K::AssignmentExpression) { e.nth(0) } else { e };
                    if e.is(K::Identifier) && !e.text().is_empty() { ci.attrs.push(Attr { name: e.text(), slot: 0 }); }
                }
                _ => region_names(&mut ci.attrs, ch),
            }
        }
        self.class_joins(ci);
    }

    /// a statement of a class's region: its attributes, and the prologue that runs it when an object is made
    fn region_stmt(&mut self, cid: u16, st: Node<'t>) -> R {
        region_names(&mut self.classes[cid as usize].attrs, st);
        let e = if st.is(K::ExpressionStatement) { st.nth(0) } else { Node { id: u32::MAX, ..st } }; // u32::MAX: tree.rs's NONE
        let e = if e.is(K::AssignmentExpression) { e.nth(0) } else { e };
        if e.is(K::Identifier) && !e.text().is_empty() {
            if self.haro_node(st) && self.maybe_row(st) && self.maybe_attrs.insert(e.text()) { self.maybe_new.push(e.text()); }
            declare(&mut self.classes[cid as usize].attrs, e.text());
            if self.eval.is_none() && (self.haro_node(st) || planted("ringletters")) {
                let (of, bad) = self.of_at(e);
                self.classes[cid as usize].holds.push(Hold { name: e.text(), of });
                if let Some(why) = bad.filter(|_| self.file_fault.is_none()) {
                    self.file_fault = Some(EntryFault { why: self.keep.text(why), used: e.text(), src: Some(st.src()) });
                }
            }
        }
        let f = self.prologue(cid)?;
        self.funcs[f as usize].stmts.push(st);
        Ok(())
    }
    fn prologue(&mut self, cid: u16) -> R<u32> {
        if let Some(f) = self.classes[cid as usize].attrs_fn { return Ok(f); }
        let node = self.classes[cid as usize].node;
        let head = node.row() + 1;
        let f = self.add_func(Func { head, params: vec![b"this"], hints: vec![Class::Ref], body_from: u32::MAX, owner: Some(cid), called: true, ..Func::new(PROLOGUE, node) })?;
        self.classes[cid as usize].attrs_fn = Some(f);
        Ok(f)
    }

    fn start_func(&mut self, n: Node<'t>, owner: Option<u16>) -> R {
        let name = if owner.is_none() { self.named_in_app(n.nth(0).text()) } else { n.nth(0).text() };
        let mut f = Func { owner, body_from: 1, ..Func::new(name, n) };
        if owner.is_some() { f.params.push(b"this"); f.hints.push(Class::Ref); }
        if n.nth(1).is(K::ParamList) {
            for p in n.nth(1).named_kids() {
                let typed = p.is(K::TypedParameter);
                f.params.push(if typed { p.nth(1).text() } else { p.text() });
                f.hints.push(if typed { type_class(p.nth(0).text()) } else { Class::Unknown });
            }
            f.body_from = 2;
            self.sign(&mut f, n.nth(1), name);
        }
        let (of, bad) = self.of_at(n.nth(0));
        f.answers = of;
        if let Some(why) = bad.filter(|_| f.sig_fault.is_none()) { f.sig_fault = Some((self.keep.text(why), n.nth(0).text())); }
        f.maybe = self.haro_node(n) && self.maybe_row(n);
        (f.promise, f.head) = (self.in_profile(n, self.promise_row(n)), n.row() + 1);
        if f.maybe { *self.maybe_funcs.entry(f.name).or_default() |= if owner.is_some() { 2 } else { 1 }; }
        self.add_func(f)?;
        Ok(())
    }
    /// what a definition's parameters say of themselves: their names to a caller, their defaults, their `of`
    fn sign(&mut self, f: &mut Func<'t>, params: Node<'t>, name: &[u8]) {
        let mut fault = None;
        if let Some(s) = self.signature(name, params, &mut fault) {
            f.sig = Some(self.keep.text(s));
            f.ofs = self.param_ofs(params, &mut fault);
        }
        f.sig_fault = fault.map(|(why, used)| (self.keep.text(why), used));
    }

    /// In a `.haro` file a statement belongs to the definition it stands in: the function, and the class.
    fn owner_of(&self, n: Node<'t>) -> (Option<usize>, Option<u16>) {
        for a in std::iter::successors(n.parent(), |a| a.parent()) {
            if a.is(K::FunctionDefinition) {
                let f = self.funcs.iter().rposition(|g| !g.is_main && place(g.node) == place(a));
                return (f, f.and_then(|f| self.funcs[f].owner));
            }
            if a.is(K::ClassDefinition) { return (None, self.classes.iter().position(|c| place(c.node) == place(a)).map(|c| c as u16)); }
        }
        (None, None)
    }

    // ---- lambdas
    fn lower_all(&mut self, first: usize, main_from: usize, absorbed_from: usize) -> R {
        let mut f = first;
        while f < self.funcs.len() {
            for i in 0..self.funcs[f].stmts.len() { self.lower(f as u32, self.funcs[f].stmts[i])?; }
            f += 1;
        }
        if let Some(m) = self.main_fn.map(|m| m as usize).filter(|&m| m < first) {
            for i in main_from..self.funcs[m].stmts.len() { self.lower(m as u32, self.funcs[m].stmts[i])?; }
        }
        for a in absorbed_from..self.absorbed.len() {
            let (ret, def) = (self.absorbed[a].ret, self.absorbed[a].def);
            let from = self.main_fn.map_or(first, |m| first.min(m as usize));
            let holds = |f: &Func| f.stmts.iter().any(|s| s.is(K::ReturnStatement) && place(*s) == place(ret));
            let owner = (from..self.funcs.len()).find(|&f| holds(&self.funcs[f])).ok_or(Stop::Unsupported)? as u32;
            self.absorbed[a].owner = owner;
            self.lower_one(owner, def)?;
        }
        Ok(())
    }
    fn lower(&mut self, owner: u32, n: Node<'t>) -> R {
        if n.is(K::AnonymousFunction) { return self.lower_one(owner, n); }
        for k in n.named_kids() { self.lower(owner, k)?; }
        Ok(())
    }
    /// A lambda becomes a function whose first parameter holds the values it took from around it.
    fn lower_one(&mut self, owner: u32, n: Node<'t>) -> R {
        if self.funcs.iter().any(|f| f.lambda_at == Some(n.start()) && place(f.node) == place(n)) { return Ok(()); }
        let name = self.keep.text(words!["@@lambda", n.start()]);
        let mut f = Func { params: vec![b"@@clos"], hints: vec![Class::List], called: true, lambda_at: Some(n.start()), encl: Some(owner), body_from: u32::MAX, ..Func::new(name, n) };
        let mut from = 0;
        if n.is(K::FunctionDefinition) {
            f.params.push(n.nth(0).text());
            f.hints.push(Class::Unknown);
            from = 1;
        } else if let Some(i) = n.named_kids().position(|c| c.is(K::ParamList)) {
            for p in n.nth(i as u32).named_kids() { f.params.push(p.text()); f.hints.push(Class::Unknown); }
            from = i as u32 + 1;
            self.sign(&mut f, n.nth(i as u32), b"the function");
        }
        f.stmts = n.named_kids().skip(from as usize).collect();
        (f.promise, f.head) = (self.in_profile(n, 0), n.row() + 1);
        let at = self.add_func(f)? as usize;
        let stmts = self.funcs[at].stmts.clone();
        let mut own = vec![];
        for &s in &stmts { assigned(&mut own, s); }
        if !planted("capture") { for &s in &stmts { self.captures(&own, at, s); } }
        for &s in &stmts { self.lower(at as u32, s)?; }
        Ok(())
    }
    fn captures(&mut self, own: &[&'t [u8]], at: usize, n: Node<'t>) {
        match n.kind() {
            K::CallExpression if n.named_count() > 0 => {
                for k in n.named_kids().skip(n.nth(0).is(K::Identifier) as usize) { self.captures(own, at, k); }
            }
            K::MemberExpression if n.named_count() > 0 => self.captures(own, at, n.nth(0)),
            K::Identifier => {
                let (t, f) = (n.text(), &mut self.funcs[at]);
                let known = |all: &[&[u8]]| all.iter().any(|x| x.eq_ignore_ascii_case(t));
                if !matches!(t.first(), None | Some(b'@' | b'$')) && !known(&f.params) && !known(own) && !known(&f.captures) { f.captures.push(t); }
            }
            _ => for k in n.named_kids() { self.captures(own, at, k); },
        }
    }
    /// every `$name` is a global, and every `@name` in a method an attribute of its class
    fn rule_a(&mut self, f: usize, n: Node<'t>) {
        if !n.is(K::Identifier) { for k in n.named_kids() { self.rule_a(f, k); } return; }
        let t = n.text();
        if t.len() < 2 { return; }
        if t[0] == b'@' && let Some(c) = self.funcs[f].owner { declare(&mut self.classes[c as usize].attrs, t); }
        if t[0] == b'$' && self.find_global(t).is_none() { self.globals.push(t); }
    }

    // ---- where attributes stand
    fn resolve_parent(&mut self, c: usize) {
        let name = self.classes[c].parent_name;
        if name.is_empty() { return; }
        match self.classes.iter().rposition(|p| p.name.eq_ignore_ascii_case(name)) {
            Some(p) => self.classes[c].parent = Some(p as u16),
            None if self.classes[c].parent.is_none() => self.looked(Want::Named, name),
            None => {}
        }
        self.parent_in_app(c);
        // a class that is its own ancestor has no parent, so every walk from parent to parent ends
        if self.lineage(c as u16).skip(1).any(|p| p == c as u16) && !planted("own-ancestor") { self.classes[c].parent = None; }
    }
    pub fn resolve_all_slots(&mut self) -> R {
        for c in 0..self.classes.len() { if !self.frozen(c) { self.resolve_parent(c); } }
        self.resolve_pass += 1;
        for c in 0..self.classes.len() { self.resolve_slots(c); }
        for c in 0..self.classes.len() { self.graft(c as u16)?; }
        for c in 0..self.classes.len() { if !self.frozen(c) && self.file_fault.is_none() { self.held_anew(c as u16); } }
        Ok(())
    }
    /// A class may say again what an attribute it has from its parent holds, and no other thing: the parent's methods write it too.
    fn held_anew(&mut self, c: u16) {
        for h in self.classes[c as usize].holds.clone() {
            let of = |p: u16| self.classes[p as usize].holds.iter().find(|q| !q.of.is_empty() && q.name.eq_ignore_ascii_case(h.name)).map(|q| (p, q.of));
            let Some((p, was)) = self.lineage(c).take(self.classes.len()).skip(1).find_map(of) else { continue };
            if h.of.is_empty() || h.of == was || planted("heldanew") { continue; }
            let why = words!["`", h.name, "` is of ", &was[1..], " in ", self.classes[p as usize].name, ", and a class that comes from it holds the same; written"];
            self.file_fault = Some(EntryFault { why: self.keep.text(why), used: h.name, src: Some(self.classes[c as usize].node.src()) });
            return;
        }
    }
    /// a class's attributes: those of its parent, then its own
    fn resolve_slots(&mut self, c: usize) {
        if self.frozen(c) { return; }
        let ci = &mut self.classes[c];
        if ci.pass == self.resolve_pass || ci.resolving { return; }
        (ci.resolving, ci.pass) = (true, self.resolve_pass);
        let own = ci.attrs.split_off(ci.inherited as usize);
        let mut all = vec![];
        if let Some(p) = ci.parent {
            self.resolve_slots(p as usize);
            all = self.classes[p as usize].attrs.clone();
        }
        let ci = &mut self.classes[c];
        ci.inherited = all.len() as u32;
        for a in own { declare(&mut all, a.name); }
        for (i, a) in all.iter_mut().enumerate() { a.slot = i as u32; }
        (ci.attrs, ci.resolving) = (all, false);
    }
    /// a class's prologue begins with its parent's: the statements themselves, or a call when the parent's is compiled already
    fn graft(&mut self, cid: u16) -> R {
        if self.frozen(usize::from(cid)) { return Ok(()); }
        let ci = &mut self.classes[cid as usize];
        if ci.graft_pass == self.resolve_pass || ci.grafting || planted("graft") { return Ok(()); }
        (ci.grafting, ci.graft_pass, ci.parent_prologue) = (true, self.resolve_pass, None);
        let r = self.graft_parent(cid);
        self.classes[cid as usize].grafting = false;
        r
    }
    fn graft_parent(&mut self, cid: u16) -> R {
        let Some(p) = self.classes[cid as usize].parent else { return Ok(()) };
        self.graft(p)?;
        let Some(pf) = self.classes[p as usize].attrs_fn else { return Ok(()) };
        if self.funcs[pf as usize].stmts.is_empty() {
            if self.funcs[pf as usize].emitted { self.prologue(cid)?; self.classes[cid as usize].parent_prologue = Some(pf); }
            return Ok(());
        }
        let f = self.prologue(cid)? as usize;
        let mut all = self.funcs[pf as usize].stmts.clone();
        let n = all.len() as u32;
        all.extend_from_slice(&self.funcs[f].stmts[self.classes[cid as usize].grafted as usize..]);
        self.funcs[f].stmts = all;
        self.classes[cid as usize].grafted = n;
        Ok(())
    }
}
