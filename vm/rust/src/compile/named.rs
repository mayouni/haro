//! What a `.haro` file says beside its tree, and the token pass keeps in marks (plan.rs): choices and their values, the names a call gives its
//! arguments by, a parameter's default and its `of`, records, and where a maybe or a map stands.
use super::assign::Asked;
use super::konst::{self, Konst};
use super::onto::Want;
use super::{Compiler, R, Stop};
use crate::plant::planted;
use crate::builtin::Builtin;
use crate::kind::K;
use crate::op::Op;
use crate::plan::{Marks, trim};
use crate::promise::{PROOF, SILENT, USES};
use crate::sig::{self, Sig};
use crate::tree::Node;
use crate::words;

/// Which marks are asked for.
#[derive(Clone, Copy)]
pub enum Which {
    Labels,
    Defaults,
    Ofs,
}

/// What a default is, told by how it is written: a letter of a type, or `0` for the empty text, which stands for every type.
fn default_kind(lit: &[u8]) -> u8 {
    match lit[0] {
        b'"' | b'\'' | b'`' if lit.len() == 2 => b'0',
        b'"' | b'\'' | b'`' => b't',
        b'A'..=b'Z' => b'k',
        b'[' if lit.contains(&b':') => b'm',
        b'[' => b'v',
        _ if lit == b"true" || lit == b"false" => b'b',
        _ => match konst::plain(unsigned(lit)) {
            n if konst::float_literal(&n).is_some() => b'f',
            n if konst::int(&n).is_some() => b'i',
            _ => b'd',
        },
    }
}

/// the digits of a default, without its sign
fn unsigned(lit: &[u8]) -> &[u8] {
    trim(lit.strip_prefix(b"-").unwrap_or(lit), b" ")
}

const NO_NAMES: &str = "UNKNOWN_NAMED_ARGUMENT -- this function names no parameter to a caller: its arguments are given by position; written";
const POSITIONAL: &str = "POSITIONAL_AFTER_NAMED -- an argument given by its position stands before the named ones; written";
const CHOICE_CALL: &str = "a choice answers Named(tText), the value a text names, and Values(), all of them; written";

impl<'t> Compiler<'t> {
    /// the marks of the file a node was written in
    fn marks_of(&self, n: Node<'t>) -> Option<&'t Marks> {
        if let Some(ev) = &self.eval {
            return ev.marks;
        }
        self.files[self.file_of(self.reread_src(n))? as usize].marks
    }

    fn mark_on(&self, n: Node<'t>, which: Which) -> Option<&'t [u8]> {
        let (src, at) = self.origin(n.src(), n.start())?;
        let marks = match &self.eval {
            Some(ev) => ev.marks?,
            None => self.files[self.file_of(src)? as usize].marks?,
        };
        let list = match which {
            Which::Labels => &marks.labels,
            Which::Defaults => &marks.defaults,
            Which::Ofs => &marks.ofs,
        };
        list.binary_search_by_key(&at, |m| m.pos).ok().map(|i| &list[i].text[..])
    }

    // ---- choices

    /// The choices of the files read since the last time, each a constant for its name and one for each value, beside the texts of the same
    /// letters.
    pub fn intern_choices(&mut self) {
        if self.eval.is_some() {
            return;
        }
        let mut next = self.konst.iter().filter(|k| k.choice_mark() & konst::HEAD != 0).count() as u32;
        while let Some(f) = self.files.get(self.choice_files) {
            self.choice_files += 1;
            let Some(marks) = f.marks else { continue };
            for ch in &marks.choices {
                if konst::choice_head(&self.konst, &ch.name).is_some() {
                    continue;
                }
                next += 1;
                self.konst.push(Konst::Text(&ch.name, konst::CHOICE | konst::HEAD | next));
                for v in &ch.values {
                    if planted("mark") {
                        self.konst_map.insert(v, self.konst.len() as i32);
                    }
                    self.konst.push(Konst::Text(v, konst::CHOICE | next));
                }
            }
        }
    }

    /// the constants a name of this program or, in an `Eval`, of the program that runs it, stands in
    fn table(&self) -> &[Konst<'t>] {
        self.eval.as_ref().map_or(&self.konst, |ev| ev.konst)
    }

    /// the choice a name names
    pub fn choice_at(&self, n: Node<'t>) -> Option<u32> {
        let t = n.text();
        if !n.is(K::Identifier) || !t.first()?.is_ascii_uppercase() || !self.haro_node(n) {
            return None;
        }
        let head = konst::choice_head(self.table(), t);
        if head.is_none() {
            self.looked(Want::Named, t);
        }
        head
    }

    /// the constant of a choice's value
    pub fn choice_value(&self, head: u32, v: &[u8]) -> Option<u32> {
        let i = konst::choice_values(self.table(), head).iter().position(|k| k.text() == v)?;
        Some(head + 1 + i as u32)
    }

    pub fn no_value(&mut self, n: Node<'t>, head: u32, v: &[u8]) -> Stop {
        let t = self.table();
        let values: Vec<_> = konst::choice_values(t, head).iter().map(Konst::text).collect();
        let why = words![
            "CHOICE_VALUE_UNKNOWN -- `", t[head as usize].text(), "` has no value ", v, " -- its values are ", values.join(&b", "[..]), "; written"
        ];
        self.nope_kind(n, why)
    }

    /// `Direction.Named(tText)`, `Direction.Values()`
    pub fn choice_call(&mut self, callee: Node<'t>, args: Option<Node<'t>>, head: u32, dst: u8) -> R {
        match (callee.nth(1).text(), args.map_or(0, Node::named_count)) {
            (b"Named", 1) => {
                self.expr(args.expect("one argument").nth(0), dst)?;
                self.emit(Op::choice, dst, 1, 0, head as i32);
            }
            (b"Values", 0) => {
                self.emit(Op::choice, dst, 2, 0, head as i32);
            }
            _ => return Err(self.nope_kind(callee, CHOICE_CALL)),
        }
        Ok(())
    }

    /// what `of` says of the name at `n`, and the fault of a choice that no file declares
    pub fn of_at(&self, n: Node<'t>) -> (&'t [u8], Option<Vec<u8>>) {
        let Some(of) = self.mark_on(n, Which::Ofs).filter(|_| self.haro_node(n)) else { return (b"", None) };
        let fault = (of[0] == b'k' && !planted("undeclared") && konst::choice_head(&self.konst, &of[1..]).is_none()).then(|| {
            self.looked(Want::Named, &of[1..]);
            words!["CHOICE_UNDECLARED -- no file of the program declares the choice `", &of[1..], "`; written"]
        });
        (of, fault)
    }

    /// The check of what `of` says of the value in `r`: `answer` for what the definition `name` answers, else for what the parameter `name` is
    /// given.
    pub fn of_check(&mut self, r: u8, of: &'t [u8], name: &'t [u8], answer: bool) {
        let what = match of[0] {
            b'k' => konst::choice_head(&self.konst, &of[1..]).map(|h| h as i32),
            _ => Some(self.konst_text(&of[1..])),
        };
        let Some(what) = what else { return };
        if of[0] == b'k' && !answer {
            self.emit(Op::choice, r, 0, 0, what);
        } else {
            self.emit(Op::ofck, r, of[0], u8::from(answer), what);
        }
        let k = self.konst_text(name);
        self.emit(Op::labels, 0, 0, 0, k);
    }

    // ---- arguments given by name

    pub fn has_names(&self, args: Node<'t>) -> bool {
        args.named_kids().any(|a| self.mark_on(a, Which::Labels).is_some())
    }

    /// The names a call gives its arguments by, as one text, or None for a call by position.
    pub fn label_text(&mut self, args: Node<'t>) -> R<Option<Vec<u8>>> {
        if !self.has_names(args) {
            return Ok(None);
        }
        let mut out = vec![];
        let mut named = false;
        for (i, a) in args.named_kids().enumerate() {
            if i > 0 {
                out.push(sig::SEP);
            }
            match self.mark_on(a, Which::Labels) {
                Some(l) => {
                    named = true;
                    out.extend_from_slice(l);
                }
                None if named => return Err(self.nope_kind(a, POSITIONAL)),
                None => {}
            }
        }
        Ok(Some(out))
    }

    /// The word before a call found when the program runs: the names it gives its arguments by. 1 when there is one.
    pub fn label_word(&mut self, args: Option<Node<'t>>) -> R<u8> {
        let Some(k) = self.label_konst(args)? else { return Ok(0) };
        self.emit(Op::labels, 0, 0, 0, k);
        Ok(1)
    }

    pub fn label_konst(&mut self, args: Option<Node<'t>>) -> R<Option<i32>> {
        let Some(t) = args.map_or(Ok(None), |a| self.label_text(a))? else { return Ok(None) };
        let t = self.keep.text(t);
        Ok(Some(self.konst_text(t)))
    }

    /// what a function says of its parameters
    fn sig_of(&self, fi: usize) -> Option<&'t [u8]> {
        // a library may hold a function that it could not compile
        self.funcs[fi].sig.filter(|_| fi >= self.base.funcs || self.funcs[fi].emitted)
    }

    fn place_fault(&mut self, n: Node<'t>, f: sig::Fault) -> Stop {
        self.nope_kind(n, words![f.code, " -- ", f.words, "; written"])
    }

    /// whether a call's arguments must be placed: one is given by its name, or one is left out that has a default
    pub fn placed(&self, fi: usize, args: Option<Node<'t>>) -> bool {
        if args.is_some_and(|a| self.has_names(a)) {
            return true;
        }
        args.map_or(0, Node::named_count) < self.declared_arity(fi) && self.sig_of(fi).is_some_and(|s| Sig::read(s).has_defaults())
    }

    /// The window of a call whose arguments stand in the registers from `from`: each moved to its parameter's place, a default where none was
    /// given. `receiver` is the object of a method's call.
    pub fn place_window(&mut self, n: Node<'t>, fi: usize, from: u8, argc: u32, names: Option<&[u8]>, receiver: Option<u8>) -> R<u8> {
        let Some(text) = self.sig_of(fi) else { return Err(self.nope_kind(n, NO_NAMES)) };
        let s = Sig::read(text);
        let slots = sig::place(&s, argc as usize, names.filter(|_| !planted("named"))).map_err(|f| self.place_fault(n, f))?;
        let win = self.temp;
        if let Some(r) = receiver {
            let t = self.tmp()?;
            self.emit(Op::r#move, t, r, 1, 0);
        }
        for (p, slot) in s.params.iter().zip(slots) {
            let r = self.tmp()?;
            match slot {
                Some(a) => {
                    self.emit(Op::r#move, r, from + a as u8, 1, 0);
                }
                None if planted("default") => {}
                None => self.default_into(r, p.default.unwrap_or_default())?,
            }
        }
        self.reg(self.temp);
        Ok(win)
    }

    fn default_into(&mut self, r: u8, spec: &[u8]) -> R {
        let number = || konst::int(&spec[1..]).unwrap_or(0) as i32;
        match spec[0] {
            b'i' => self.emit(Op::loadi, r, 0, 0, number()),
            b'k' => self.emit(Op::loadk, r, 0, 0, number()),
            b'v' => self.emit(Op::vnew, r, 0, 1, 0),
            _ => {
                let flat = self.tmp()?;
                self.emit(Op::vnew, flat, 0, 1, 0);
                self.temp -= 1;
                self.emit(Op::bcall, r, flat, 1, Builtin::mapof1 as i32)
            }
        };
        Ok(())
    }

    /// A call of a known function whose arguments are placed by name.
    pub fn placed_call(&mut self, n: Node<'t>, fi: usize, args: Option<Node<'t>>, receiver: Option<u8>, dst: u8) -> R {
        self.scoped(|c| {
            let names = args.map_or(Ok(None), |a| c.label_text(a))?;
            let from = c.temp;
            for a in args.iter().flat_map(|a| a.named_kids()) {
                let r = c.tmp()?;
                c.expr(a, r)?;
            }
            let argc = args.map_or(0, Node::named_count);
            let win = c.place_window(n, fi, from, argc, names.as_deref(), receiver)?;
            c.at_start(n);
            c.call_site(win, fi);
            let counted = receiver.is_some() || c.funcs[fi].ret.boxed() || c.resident;
            c.emit(Op::r#move, dst, win, counted as u8, 0);
            Ok(())
        })
    }

    // ---- what a definition says of its parameters

    /// The signature of a definition of a `.haro` file, and in `fault` the first default that does not fit its parameter.
    pub fn signature(&mut self, name: &[u8], params: Node<'t>, fault: &mut Option<(Vec<u8>, &'t [u8])>) -> Option<Vec<u8>> {
        if params.named_count() == 0 || !self.haro_node(params) {
            return None;
        }
        let mut out = name.to_vec();
        for p in params.operands() {
            let pname = if p.is(K::TypedParameter) { p.nth(1).text() } else { p.text() };
            out.push(sig::SEP);
            out.extend_from_slice(sig::label(pname));
            let Some(lit) = self.mark_on(p, Which::Defaults) else { continue };
            out.push(sig::DEF);
            let k = default_kind(lit);
            if let Some(l) = Self::letter_of(pname)
                && !default_fits(l, k)
                && fault.is_none()
            {
                let what = match k {
                    b'i' => "an integer",
                    b'd' => "a decimal",
                    b'f' => "a float",
                    b't' | b'0' => "a text",
                    b'b' => "a boolean",
                    b'v' => "a vector",
                    b'k' => "a choice's value",
                    _ => "a map",
                };
                *fault = Some((words![l as char, " is the letter of ", Self::letter_word(l), ", and this default is ", what, "; written"], pname));
            }
            let of = self.mark_on(p, Which::Ofs).filter(|of| of[0] == b'k').map(|of| &of[1..]);
            if k == b'k' {
                let dot = lit.iter().position(|&b| b == b'.').unwrap_or(lit.len());
                let (choice, value) = (&lit[..dot], lit.get(dot + 1..).unwrap_or_default());
                let at = konst::choice_head(&self.konst, choice).and_then(|h| self.choice_value(h, value));
                if fault.is_none() && at.is_none() {
                    *fault = Some((words!["CHOICE_VALUE_UNKNOWN -- the default `", lit, "` is no value of a choice; written"], pname));
                }
                if fault.is_none()
                    && let Some(of) = of.filter(|&of| of != choice)
                {
                    *fault = Some((words!["CHOICE_OF_ANOTHER -- `", pname, "` is of ", of, ", and its default is `", lit, "`; written"], pname));
                }
                out.extend(words!["k", at.unwrap_or(0)]);
                continue;
            }
            if fault.is_none()
                && let Some(of) = of
            {
                *fault = Some((words!["CHOICE_EXPECTED -- `", pname, "` is of ", of, ", and its default is no value of it; written"], pname));
            }
            self.default_spec(&mut out, lit, k);
        }
        Some(out)
    }

    /// what each parameter's `of` names, or nothing when no parameter has one
    pub fn param_ofs(&mut self, params: Node<'t>, fault: &mut Option<(Vec<u8>, &'t [u8])>) -> Vec<&'t [u8]> {
        let mut out = vec![];
        for p in params.named_kids() {
            let (of, bad) = self.of_at(p);
            *fault = fault.take().or(bad.map(|why| (why, p.text())));
            out.push(of);
        }
        if out.iter().all(|of| of.is_empty()) { vec![] } else { out }
    }

    /// a default, as a signature carries it
    fn default_spec(&mut self, out: &mut Vec<u8>, lit: &'t [u8], k: u8) {
        let value = match k {
            b'v' | b'm' => return out.push(k),
            b'b' => konst::Is::At(self.konst_bool(lit == b"true")),
            b't' | b'0' => {
                let t = self.literal_text(lit);
                konst::Is::At(self.konst_text(t))
            }
            _ => self.konst_number(unsigned(lit), lit[0] == b'-', true).unwrap_or(konst::Is::Int(0)),
        };
        out.extend(match value {
            konst::Is::Int(v) => words!["i", v],
            konst::Is::At(k) => words!["k", k],
        });
    }

    // ---- records

    pub fn record_row(&self, n: Node<'t>) -> bool {
        self.marks_of(n).is_some_and(|m| m.record_rows.contains(&n.row()))
    }

    /// the class of the record a name names
    pub fn record_of(&mut self, name: &'t [u8]) -> Option<u16> {
        let id = self.find_class_quiet(name)?;
        let c = &self.classes[id as usize];
        if !c.is_record {
            return None;
        }
        let (declared, src) = (c.name, c.node.src());
        if self.spell.on {
            self.spell_at(name, declared, src);
        }
        Some(id)
    }

    /// `used` reads or writes a field the record does not have.
    pub fn no_field(&mut self, record: u16, field: &[u8], used: &'t [u8]) {
        if !self.spells(used) {
            return;
        }
        let c = &self.classes[record as usize];
        let mut why = words!["`", c.name, "` has no field `", field, "`"];
        let near = c.attrs.iter().map(|a| (distance(field, a.name), a.name)).filter(|x| x.0 < 3).min_by_key(|x| x.0);
        if let Some((_, name)) = near {
            why.extend(words![" -- did you mean ", name]);
        }
        why.extend(b"; written");
        self.misspelled(used, why);
    }

    /// `User("ada", 36)`: an object that carries its record's name, each field checked by its letter.
    pub fn record_build(&mut self, n: Node<'t>, record: u16, dst: u8) -> R {
        let args = n.named_kids().filter(|k| k.is(K::Arguments)).last();
        let argc = args.map_or(0, Node::named_count) as usize;
        let c = &self.classes[record as usize];
        let (name, fields) = (c.name, c.attrs.iter().map(|a| a.name).collect::<Vec<_>>());
        let names = args.map_or(Ok(None), |a| self.label_text(a))?;
        let mut places: Vec<usize> = (0..argc).collect();
        if let Some(names) = &names {
            let mut text = name.to_vec();
            for f in &fields {
                text.push(sig::SEP);
                text.extend_from_slice(sig::label(f));
            }
            let slots = sig::place(&Sig::read(&text), argc, Some(names)).map_err(|f| self.place_fault(n, f))?;
            for (field, slot) in slots.iter().enumerate() {
                if let Some(a) = *slot {
                    places[a] = field;
                }
            }
        }
        if argc != fields.len() {
            if self.spells(n.text()) {
                let list = fields.join(&b", "[..]);
                self.misspelled(n.text(), words!["`", name, "` is built from ", fields.len(), " values, in this order: ", list, "; written"]);
            }
            let k = self.konst_text(b"\"\"");
            self.emit(Op::loadk, dst, 0, 0, k);
            return Ok(());
        }
        let mark = u32::from(self.name_index(name)?) + 1;
        self.scoped(|c| {
            let obj = c.tmp()?;
            c.emit(Op::newobj, obj, mark as u8, (mark >> 8) as u8, i32::from(record));
            for (a, arg) in args.iter().flat_map(|a| a.named_kids()).enumerate() {
                let f = fields[places[a]];
                c.scoped(|c| {
                    let t = c.tmp()?;
                    c.expr(arg, t)?;
                    if c.needs_copy_assign(arg) {
                        c.emit(Op::copyv, t, 0, 0, 0);
                    }
                    if let Some(l) = Self::letter_of(f).filter(|&l| Self::is_checked(l) || l == b'k') {
                        c.ask(Some(Asked { l, used: f, settled: false, outside: false }), obj, t)?;
                    }
                    if let Some(slot) = c.attr_slot_of(record, f) {
                        c.emit(Op::sattr, obj, t, 0, slot as i32);
                    }
                    Ok(())
                })?;
            }
            c.emit(Op::r#move, dst, obj, 1, 0);
            Ok(())
        })
    }

    // ---- where a maybe or a map stands

    /// whether a definition's header ends with `unjudged`
    pub fn unjudged_row(&self, n: Node<'t>) -> bool {
        self.marks_of(n).is_some_and(|m| m.unjudged_rows.contains(&n.row()))
    }

    /// What a definition says of its promises, in the file it stands in: in one of the proof profile, a header that says no `uses` says none
    pub fn in_profile(&self, n: Node<'t>, said: u16) -> u16 {
        match said & USES {
            _ if !self.proof_node(n) || planted("by-default") => said,
            0 => said | PROOF | USES | SILENT,
            _ => said | PROOF,
        }
    }

    /// whether a file in the proof profile holds this
    pub fn proof_node(&self, n: Node<'t>) -> bool {
        self.eval.is_none() && self.file_of(self.reread_src(n)).is_some_and(|f| self.files[usize::from(f)].profile.is_some())
    }

    /// what a definition's header promises
    pub fn promise_row(&self, n: Node<'t>) -> u16 {
        self.marks_of(n).and_then(|m| m.promises.iter().find(|p| p.0 == n.row())).map_or(0, |p| p.1)
    }

    pub fn maybe_row(&self, n: Node<'t>) -> bool {
        self.marks_of(n).is_some_and(|m| m.maybe_rows.contains(&n.row()))
    }

    /// whether this is `E else D`, which the tree holds as an `or`
    pub fn is_else(&self, n: Node<'t>) -> bool {
        if !n.is(K::BinaryExpression) {
            return false;
        }
        let Some(or) = n.kids().find(|k| !k.named() && k.is(K::Or)) else { return false };
        let at = or.data().sp;
        self.marks_of(n).is_some_and(|m| m.else_at.contains(&(at.row, at.col)))
    }

    /// The name of a value that may be none: a call of a function declared `maybe`, an attribute given one, a map's read.
    pub fn maybe_name(&self, n: Node<'t>) -> Option<&'t [u8]> {
        if n.is(K::CallExpression) {
            let f = n.nth(0);
            let method = f.is(K::MemberExpression);
            let name = if method { f.nth(f.named_count() - 1).text() } else { f.text() };
            if method && name == b"Named" && self.choice_at(f.nth(0)).is_some() {
                return Some(b"Named");
            }
            let kinds = self.maybe_funcs.get(name).map_or(0, |k| *k);
            if kinds & if method { 2 } else { 1 } != 0 {
                return Some(name);
            }
            self.looked(Want::Maybe, name);
            return None;
        }
        let attr = n.is(K::Identifier) && self.cur().owner.is_some() && self.maybe_attrs.contains(n.text());
        if n.is(K::Identifier) && self.cur().owner.is_some() && !attr {
            self.looked(Want::Maybe, n.text());
        }
        (attr || self.map_read(n)).then(|| n.text())
    }

    /// `mAges["eve"]`
    pub fn map_read(&self, n: Node<'t>) -> bool {
        n.is(K::SubscriptExpression)
            && n.named_count() >= 2
            && n.nth(0).is(K::Identifier)
            && Self::letter_of(n.nth(0).text()) == Some(b'm')
            && self.haro_node(n)
    }

    /// whether the list that begins here is a map
    pub fn map_at(&self, n: Node<'t>) -> bool {
        let at = n.data().sp;
        self.marks_of(n).is_some_and(|m| m.map_at.contains(&(at.row, at.col)))
    }
}

/// whether a parameter of letter `l` takes a default of kind `k`
fn default_fits(l: u8, k: u8) -> bool {
    match (l, k) {
        (b'x', _) => true,
        // a parameter lettered k is any value's until its `of` says which
        (b'k', _) => true,
        (b't', b'0') => true,
        _ => Compiler::letter_takes(l, if k == b'0' { b't' } else { k }),
    }
}

/// How many letters part two names, their case aside: 3 for three or more.
fn distance(a: &[u8], b: &[u8]) -> u32 {
    if a.len() > 64 || b.len() > 64 {
        return 3;
    }
    let mut prev: Vec<u32> = (0..=b.len() as u32).collect();
    for (i, ca) in a.iter().enumerate() {
        let mut row = vec![i as u32 + 1];
        for (j, cb) in b.iter().enumerate() {
            let other = !ca.eq_ignore_ascii_case(cb) as u32;
            row.push((prev[j + 1] + 1).min(row[j] + 1).min(prev[j] + other));
        }
        prev = row;
    }
    prev[b.len()].min(3)
}
