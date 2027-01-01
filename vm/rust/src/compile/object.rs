//! Objects and names: `new`, a method's call, an object's braces and its attributes by name; and which function, class, method, attribute or
//! global a name names.
use super::promise::FRESH;
use super::reread::misread_eq;
use super::onto::Want;
use super::{ACC_BRACE, ACC_CHECK, ACC_NOT_THIS, Brace, Compiler, Fixup, NewEarly, R, Refusal, Stop, compound, in_place, low, op_of};
use crate::kind::K;
use crate::op::Op;
use crate::plant::planted;
use crate::tree::Node;
use crate::words;

/// The classes a program may not make itself: what is made, and how.
const MADE: [(&str, &str); 5] = [
    ("harofile", "a place is made by its judge -- <doors>.Place(root, text); written"),
    ("haroplace", "a place is made by its judge -- <doors>.Place(root, text); written"),
    ("haroinvocation", "an invocation is made by its judge -- <doors>.Invocation(command, arguments); written"),
    ("haroendpoint", "an endpoint is made by its judge -- <doors>.Endpoint(peer, text); written"),
    ("harosentence", "a sentence is made by its court -- <language>.Judge(text); written"),
];

/// the class's name in `new Name`, `new Name(...)`
pub fn new_name(n: Node) -> Node {
    let c = n.nth(0);
    if c.is(K::CallExpression) { c.nth(0) } else { c }
}

pub fn is_new(n: Node) -> bool {
    matches!(n.kind(), K::NewExpression | K::NewWithParens)
}

/// the arguments of a call, and those of a `new`, wherever its tree holds them
pub fn args_of(n: Node) -> Option<Node> {
    n.named_kids().rev().find(|k| k.is(K::Arguments))
}

pub(super) fn new_args(n: Node) -> Option<Node> {
    n.named_kids().rev().find_map(|k| match k.kind() {
        K::Arguments => Some(k),
        K::CallExpression => args_of(k),
        _ => None,
    })
}

impl<'t> Compiler<'t> {
    // ---- an object's braces

    pub fn brace_expr(&mut self, n: Node<'t>, dst: u8) -> R {
        self.scoped(|c| {
            let obj = c.tmp()?;
            let mut of = n.nth(0);
            if of.is(K::AssignmentExpression) {
                c.assign(of)?;
                of = of.nth(0);
            }
            c.expr(of, obj)?;
            let class = c.recv_class(of);
            c.brace_block(obj, class, false, n, 1)?;
            c.emit(Op::r#move, dst, obj, 1, 0);
            Ok(())
        })
    }

    /// The statements of `holder` from its named child `from`, run in the object of register `obj`.
    pub(super) fn brace_block(&mut self, obj: u8, cid: Option<u16>, late: bool, holder: Node<'t>, from: u32) -> R {
        let floor = self.floor;
        self.floor = floor.max(obj + 1);
        self.braces.push(Brace { reg: obj, cid, late });
        let r = self.brace_body(obj, holder, from);
        self.braces.pop();
        self.floor = floor;
        r
    }

    fn brace_body(&mut self, obj: u8, holder: Node<'t>, from: u32) -> R {
        self.brace_hook(obj, b"bracestart")?;
        for s in holder.named_kids().skip(from as usize) {
            self.stmt(s)?;
        }
        self.brace_hook(obj, b"braceend")
    }

    /// a method an object answers when its braces open and when they close, if it has one
    fn brace_hook(&mut self, obj: u8, name: &'static [u8]) -> R {
        self.scoped(|c| {
            let w = c.tmp()?;
            c.emit(Op::r#move, w, obj, 1, 0);
            let k = c.name_index(name)?;
            c.emit(Op::callmq, w, 0, 0, i32::from(k));
            Ok(())
        })
    }

    pub fn acc_mode(&self) -> u8 {
        if self.cur().owner.is_some() { ACC_NOT_THIS } else { ACC_CHECK }
    }

    fn acc_mode_brace(&self) -> u8 {
        if self.cur().owner.is_some() { ACC_BRACE } else { ACC_CHECK }
    }

    /// whether a class has a method that reads (`get`) or writes (`set`) an attribute
    pub fn has_accessor(&mut self, cid: u16, name: &[u8], get: bool) -> bool {
        self.method_of(cid, &words![if get { "get" } else { "set" }, name]).is_some()
    }

    fn any_class_declares(&self, name: &[u8]) -> bool {
        let known = name.is_empty() || name[0] == b'@' || self.eval.is_some() || (0..self.classes.len()).any(|i| self.attr_slot_of(i as u16, name).is_some());
        if !known {
            self.looked(Want::Attribute, name);
        }
        known
    }

    fn brace_attr_slot(&self, cid: u16, name: &[u8]) -> Option<u32> {
        if self.eval.is_some() {
            return None;
        }
        self.lineage(cid).find_map(|c| self.attr_slot_of(c, name))
    }

    /// Read a name inside braces as an attribute of their object; false when it is none.
    pub fn brace_attr_read(&mut self, name: &'t [u8], dst: u8) -> R<bool> {
        let b = self.braces[self.braces.len() - 1];
        if b.cid.is_none() && !b.late && !self.any_class_declares(name) {
            return Ok(false);
        }
        if let Some(cid) = b.cid {
            match self.brace_attr_slot(cid, name) {
                Some(slot) if !self.has_accessor(cid, name, true) => {
                    self.emit(Op::gattr, dst, b.reg, 0, slot as i32);
                    return Ok(true);
                }
                None if name[0] != b'@' => return Ok(false),
                _ => {}
            }
        }
        let k = self.name_index(name)?;
        self.emit(Op::gattrn, dst, b.reg, self.acc_mode_brace(), i32::from(k));
        Ok(true)
    }

    pub fn brace_attr_write(&mut self, name: &'t [u8], op: K, rhs: Node<'t>, n: Node<'t>) -> R<bool> {
        let b = self.braces[self.braces.len() - 1];
        if b.cid.is_none() && !b.late && !self.any_class_declares(name) {
            return Ok(false);
        }
        let (mut write, mut read) = (None, None);
        if let Some(cid) = b.cid {
            let slot = self.brace_attr_slot(cid, name);
            if slot.is_none() && name[0] != b'@' {
                return Ok(false);
            }
            write = slot.filter(|_| !self.has_accessor(cid, name, false));
            read = slot.filter(|_| !self.has_accessor(cid, name, true));
        }
        let mode = self.acc_mode_brace();
        let k = i32::from(self.name_index(name)?);
        let a = self.asked.take().map(|a| super::assign::Asked { outside: true, ..a });
        self.scoped(|c| {
            let t = c.tmp()?;
            if op == K::Assign {
                c.value_into(rhs, t)?;
            } else {
                let old = c.tmp()?;
                match read {
                    Some(slot) => c.emit(Op::gattr, old, b.reg, 0, slot as i32),
                    None => c.emit(Op::gattrn, old, b.reg, mode, k),
                };
                c.expr(rhs, t)?;
                let o = compound(op).ok_or_else(|| c.nope(n))?;
                c.emit(o, t, old, t, in_place(o, 1));
            }
            c.ask(a, b.reg, t)?;
            match write {
                Some(slot) => c.emit(Op::sattr, b.reg, t, 0, slot as i32),
                None => c.emit(Op::sattrn, b.reg, t, mode, k),
            };
            Ok(true)
        })
    }

    // ---- new

    pub fn absent_class(&mut self, name: Node<'t>) -> R {
        let raw = name.text();
        if self.census {
            let (byte, row) = if self.reread.is_some() { self.reread_at } else { (name.start(), name.row() + 1) };
            let kind = b"new: a class the unit does not define -- R11 when the line runs";
            let text = &raw[..raw.len().min(50)];
            self.absent_classes.push(Refusal { kind, row, text, func: self.cur().name, byte, src: self.reread_src(name) });
        }
        self.scoped(|c| {
            let t = c.tmp()?;
            c.at_node(name);
            let lower = raw[..raw.len().min(200)].to_ascii_lowercase();
            let k = c.konst_made(words!["Error (R11) : Error in class name, class not found: ", lower]);
            c.emit(Op::loadk, t, 0, 0, k);
            c.emit(Op::trap, t, 0, 0, 0);
            Ok(())
        })
    }

    pub fn new_obj(&mut self, n: Node<'t>, dst: u8) -> R {
        let early = self.new_early.take();
        if self.eval.is_some() {
            return self.new_obj_eval(n, dst);
        }
        let named = new_name(n);
        let Some(cid) = self.find_class(named.text()) else {
            return if self.resident { self.new_late(n, named, early, dst) } else { self.absent_class(named) };
        };
        let class = &self.classes[cid as usize];
        let (name, prologue) = (class.name, class.attrs_fn);
        let mut why = class.is_record.then(|| words!["a record is built by its name, with its values: ", name, "(...); written"]);
        if let Some(&(_, w)) = MADE.iter().find(|m| name.eq_ignore_ascii_case(m.0.as_bytes())) {
            let maker = if name.eq_ignore_ascii_case(b"harofile") { "place_lib.haro" } else { "judge_lib.haro" };
            let own = self.file_of(n.src()).is_some_and(|f| super::spell::basename(self.files[f as usize].path).eq_ignore_ascii_case(maker));
            if why.is_none() && !own {
                why = Some(w.into());
            }
        }
        if let Some(why) = why {
            if self.spells(n.text()) {
                self.misspelled(n.text(), why);
            }
            let k = self.konst_text(b"\"\"");
            self.emit(Op::loadk, dst, 0, 0, k);
            return Ok(());
        }
        self.scoped(|c| {
            let obj = c.tmp()?;
            c.emit(Op::newobj, obj, 0, 0, i32::from(cid));
            if let Some(fidx) = prologue {
                c.scoped(|c| {
                    let win = c.tmp()?;
                    c.emit(Op::r#move, win, obj, 1, 0);
                    c.reg(win + 8);
                    c.at_start(n);
                    let site = c.emit(Op::call, win, 0, 0, 0);
                    c.fixups.push(Fixup { site, fidx, from: c.now as u32 });
                    Ok(())
                })?;
            }
            // the object is in its name before its `init` runs
            match early {
                Some(NewEarly::Global(slot)) => {
                    c.emit(Op::gset, obj, 0, 0, slot);
                }
                Some(NewEarly::Local { reg, boxed }) => {
                    c.emit(Op::r#move, reg, obj, boxed as u8, 0);
                    c.da_write(reg);
                }
                None => {}
            }
            let args = new_args(n);
            let parens = args.is_some() || n.is(K::NewWithParens) || n.text().contains(&b'(') || n.named_kids().any(|k| k.is(K::CallExpression));
            if parens && let Some(init) = c.method_of(cid, b"init") {
                let win = c.tmp()?;
                c.emit(Op::r#move, win, obj, 1, 0);
                let argc = c.args_into(args)?;
                c.reg(win + argc + 8);
                let labels = c.label_word(args)?;
                let k = c.name_index(b"init")?;
                let at = c.emit(Op::callm, win, argc, labels, i32::from(k));
                c.known_method(at, Some(init | FRESH), Some(cid));
            }
            let header = |k: &Node| matches!(k.kind(), K::QualifiedIdentifier | K::Identifier | K::Arguments | K::CallExpression);
            if let Some(from) = n.named_kids().position(|k| !header(&k)) {
                c.brace_block(obj, Some(cid), false, n, from as u32)?;
            }
            c.emit(Op::r#move, dst, obj, 1, 0);
            Ok(())
        })
    }

    /// the arguments of a call, each in a register of its own, one after the other
    pub fn args_into(&mut self, args: Option<Node<'t>>) -> R<u8> {
        let mut n = 0;
        for a in args.iter().flat_map(|a| a.named_kids()) {
            let r = self.tmp()?;
            self.expr(a, r)?;
            n += 1;
        }
        Ok(n)
    }

    // ---- a method's call

    pub fn member_call(&mut self, callee: Node<'t>, args: Option<Node<'t>>, dst: u8) -> R {
        let of = callee.nth(0);
        if let Some(head) = self.choice_at(of) {
            return self.choice_call(callee, args, head, dst);
        }
        if self.app_ref(of) {
            return self.app_call(callee, args, dst);
        }
        let name = callee.nth(1).text();
        self.spell_member(name);
        self.scoped(|c| {
            let win = c.tmp()?;
            c.expr(of, win)?;
            let argc = c.args_into(args)?;
            c.reg(win + argc + 8);
            let k = c.name_index(name)?;
            let known = c.recv_class(of).and_then(|cid| c.method_of(cid, name));
            match known {
                Some(m) if !c.cur().calls_static.contains(&m) => c.cur_mut().calls_static.push(m),
                None if !c.cur().calls_named.contains(&k) => c.cur_mut().calls_named.push(k),
                _ => {}
            }
            c.at_start(callee);
            let labels = c.label_word(args)?;
            let at = c.emit(Op::callm, win, argc, labels, i32::from(k));
            let under = c.cur().owner.filter(|_| c.is_this(of));
            c.known_method(at, known.filter(|_| under.is_some()), under);
            c.emit(Op::r#move, dst, win, 1, 0);
            Ok(())
        })
    }

    // ---- what class a value is of, where the program says it

    pub fn recv_class(&mut self, n: Node<'t>) -> Option<u16> {
        if self.eval.is_some() {
            return None;
        }
        if self.is_this(n) {
            return self.cur().owner;
        }
        match n.kind() {
            K::NewExpression | K::NewWithParens => self.find_class(new_name(n).text()),
            K::CallExpression if n.nth(0).is(K::Identifier) => self.record_of(n.nth(0).text()),
            K::Identifier => match self.lookup(n.text()) {
                Some(l) => {
                    let l = &self.cur().locals[l];
                    l.cls.filter(|_| !l.cls_bad)
                }
                None if self.cur().is_main && self.top_global(n.text()) => self.global_class(n.text()),
                None => None,
            },
            _ => None,
        }
    }

    /// the one class every assignment to a global at the program's top gives it
    fn global_class(&mut self, name: &'t [u8]) -> Option<u16> {
        if self.resident || name.len() > 256 {
            return None;
        }
        let key = name.to_ascii_lowercase();
        if let Some(&c) = self.global_cls.get(&key) {
            return c;
        }
        let main = self.main_fn? as usize;
        let (mut found, mut bad) = (None, false);
        for i in 0..self.funcs[main].stmts.len() {
            self.scan_assigns(self.funcs[main].stmts[i], name, &mut found, &mut bad);
        }
        let c = found.filter(|_| !bad);
        self.global_cls.insert(key, c);
        c
    }

    fn scan_assigns(&mut self, n: Node<'t>, name: &[u8], found: &mut Option<u16>, bad: &mut bool) {
        let given = if n.is(K::AssignmentExpression) && n.named_count() >= 2 {
            Some((n.nth(0), n.nth(n.named_count() - 1)))
        } else {
            misread_eq(n).map(|eq| (eq.nth(0), if eq.end() == n.nth(0).end() { eq.nth(1) } else { n.nth(0) }))
        };
        if let Some((to, v)) = given
            && to.is(K::Identifier)
            && to.text().eq_ignore_ascii_case(name)
        {
            let class = if is_new(v) {
                self.find_class(new_name(v).text())
            } else if v.is(K::CallExpression) && v.nth(0).is(K::Identifier) && !planted("recordclass") {
                self.record_of(v.nth(0).text())
            } else {
                None
            };
            match class {
                Some(c) => *bad |= *found.get_or_insert(c) != c,
                None => *bad = true,
            }
        }
        for k in n.named_kids() {
            self.scan_assigns(k, name, found, bad);
        }
    }

    // ---- what a name names

    /// a class and the classes it comes from, the nearest first
    pub fn lineage(&self, cid: u16) -> impl Iterator<Item = u16> {
        std::iter::successors(Some(cid), |&c| self.classes[c as usize].parent)
    }

    pub fn method_of(&mut self, cid: u16, name: &[u8]) -> Option<u32> {
        if self.eval.is_some() {
            return None;
        }
        let mut b = [0; 256];
        let key = low(name, &mut b)?;
        let cid = cid as usize;
        if self.method_maps.len() < self.classes.len() {
            self.method_maps.resize_with(self.classes.len(), || None);
        }
        if self.method_maps[cid].is_none() {
            let mut all = crate::hash::Map::default();
            for c in self.lineage(cid as u16) {
                for &m in &self.classes[c as usize].methods {
                    all.entry(self.funcs[m as usize].name.to_ascii_lowercase()).or_insert(m);
                }
            }
            self.method_maps[cid] = Some(all);
        }
        self.method_maps[cid].as_ref()?.get(key).copied()
    }

    /// the method of the class a method stands in
    pub fn own_method(&mut self, name: &[u8]) -> Option<u32> {
        self.method_of(self.cur().owner?, name)
    }

    pub fn find_func(&mut self, name: &'t [u8]) -> Option<usize> {
        let f = self.find_func_quiet(name)?;
        self.spell_func(name, f);
        Some(f)
    }

    /// the function of a name, its spelling not looked at
    pub fn find_func_quiet(&mut self, name: &[u8]) -> Option<usize> {
        let own = self.app_name(name);
        own.and_then(|n| self.find_func_plain(&n)).or_else(|| self.find_func_plain(name))
    }

    pub fn find_func_plain(&mut self, name: &[u8]) -> Option<usize> {
        let f = self.func_names.find(name, self.funcs.len(), |i| Some(self.funcs[i].name).filter(|_| self.funcs[i].owner.is_none()));
        if f.is_none() {
            self.looked(Want::Named, name);
        }
        f
    }

    pub fn find_class(&mut self, name: &'t [u8]) -> Option<u16> {
        let c = self.find_class_quiet(name)?;
        let (declared, src) = (self.classes[c as usize].name, self.classes[c as usize].node.src());
        self.spell_at(name, declared, src);
        Some(c)
    }

    pub fn find_class_quiet(&mut self, name: &[u8]) -> Option<u16> {
        let own = self.app_name(name);
        own.and_then(|n| self.find_class_plain(&n)).or_else(|| self.find_class_plain(name))
    }

    pub fn find_class_plain(&mut self, name: &[u8]) -> Option<u16> {
        let c = self.class_names.find(name, self.classes.len(), |i| Some(self.classes[i].name)).map(|c| c as u16);
        if c.is_none() {
            self.looked(Want::Named, name);
        }
        c
    }

    pub fn attr_slot_of(&self, cid: u16, name: &[u8]) -> Option<u32> {
        self.classes[cid as usize].attrs.iter().find(|a| a.name.eq_ignore_ascii_case(name)).map(|a| a.slot)
    }

    /// the place of an attribute of the class a method stands in
    pub fn attr_slot(&mut self, name: &'t [u8]) -> Option<u32> {
        if self.eval.is_some() {
            return None;
        }
        let cid = self.cur().owner?;
        let slot = self.attr_slot_of(cid, name)?;
        self.spell_attr(cid, name);
        Some(slot)
    }

    /// the same for a name written without a mark, looked for in the class's parents too
    pub fn declared_attr(&mut self, name: &'t [u8]) -> Option<u32> {
        if self.eval.is_some() || matches!(name.first(), None | Some(b'@' | b'$' | b':')) {
            return None;
        }
        let (cid, slot) = self.lineage(self.cur().owner?).find_map(|c| Some((c, self.attr_slot_of(c, name)?)))?;
        self.spell_attr(cid, name);
        Some(slot)
    }

    /// Whether a name written without a mark is a global where it stands: at the program's top, and in a function written there.
    pub fn top_global(&mut self, name: &'t [u8]) -> bool {
        if matches!(name.first(), None | Some(b'@' | b'$' | b':')) {
            return false;
        }
        if self.cur().is_main {
            return self.lookup(name).is_none();
        }
        self.cur().lambda_at.is_some()
            && self.lambda_of_main()
            && self.lookup(name).is_none()
            && !self.is_capture(name)
            && self.known_global(name).is_some()
    }

    pub fn known_global(&mut self, name: &'t [u8]) -> Option<i32> {
        let own = self.app_name(name).filter(|_| self.eval.is_none());
        let i = own.and_then(|n| self.find_global(&n)).or_else(|| self.find_global(name))?;
        let declared = match &self.eval {
            Some(ev) => ev.running.global(name)?.1,
            None => self.globals[i],
        };
        self.spell_at(name, declared, b"");
        Some(i as i32)
    }

    pub fn find_global(&mut self, name: &[u8]) -> Option<usize> {
        if let Some(ev) = &self.eval {
            return ev.running.global(name).map(|g| g.0);
        }
        self.global_names.find(name, self.globals.len(), |i| Some(self.globals[i]))
    }

    pub fn global_slot(&mut self, name: &'t [u8]) -> R<i32> {
        // an app gives a value to its own names alone
        if let Some(own) = self.app_name(name).filter(|_| self.eval.is_none()) {
            if let Some(i) = self.find_global(&own) {
                return Ok(i as i32);
            }
            let own = self.keep.text(own);
            self.globals.push(own);
            return Ok(self.globals.len() as i32 - 1);
        }
        if let Some(i) = self.known_global(name) {
            return Ok(i);
        }
        if self.eval.is_some() {
            return Err(self.eval_refused("eval: a new global", name));
        }
        self.globals.push(name);
        Ok(self.globals.len() as i32 - 1)
    }

    /// the number of a name that is looked for while the program runs
    pub fn name_index(&mut self, name: &'t [u8]) -> R<u16> {
        if let Some(ev) = &self.eval {
            let known = ev.running.name(name);
            return known.ok_or_else(|| self.eval_refused("eval: a name the program never mentions", name));
        }
        let mut b = [0; 256];
        let known = match low(name, &mut b) {
            Some(key) => self.name_map.get(key),
            None => self.name_map.get(&name.to_ascii_lowercase()),
        };
        if let Some(&i) = known {
            return Ok(i);
        }
        self.names.push(name);
        let i = self.names.len() as u16 - 1;
        self.name_map.insert(name.to_ascii_lowercase(), i);
        Ok(i)
    }

    /// what an `Eval`'s text may not do
    pub fn eval_refused(&mut self, kind: &'static str, text: &'t [u8]) -> Stop {
        self.fail = Some(Refusal { kind: kind.as_bytes(), row: 0, text, func: b"", byte: 0, src: b"" });
        Stop::Unsupported
    }

    /// inside braces, `self` is their object
    pub fn self_is_brace(&self, n: Node<'t>) -> Option<u8> {
        self.braces.last().filter(|_| n.text().eq_ignore_ascii_case(b"self")).map(|b| b.reg)
    }

    pub fn is_this(&self, n: Node<'t>) -> bool {
        if self.self_is_brace(n).is_some() {
            return false;
        }
        match n.kind() {
            K::SelfWord | K::This => true,
            K::Identifier => n.text().eq_ignore_ascii_case(b"this") || n.text().eq_ignore_ascii_case(b"self"),
            _ => false,
        }
    }

    /// In a `.haro` file, which side of `=` or `!=` is a symbol: it is compared with a text by its letters, case ignored.
    pub fn symbol_side(&self, n: Node<'t>) -> Option<u32> {
        if n.named_count() != 2 || !matches!(op_of(n), K::Assign | K::NotEq) || !self.haro_node(n) {
            return None;
        }
        [1, 0].into_iter().find(|&i| n.nth(i).is(K::Symbol))
    }
}
