//! Calls: of a function the program defines, of a method by its name alone, of a built-in, and of a native found when the program runs.
use super::assign::letter;
use super::expr::marked;
use super::object::args_of;
use super::spell::basename;
use super::{CFN, Class, Compiler, Fixup, R, op_of};
use crate::builtin::{self, Builtin};
use crate::kind::K;
use crate::op::Op;
use crate::plan::trim;
use crate::plant::planted;
use crate::run::outside::{NAMED_WHY, doors};
use crate::run::roots::ASKED_WHY;
use crate::tree::{NONE, Node};
use crate::words;

const TOO_FEW: &[u8] = b"Error (R19) : Calling function with less number of parameters";
const TOO_MANY: &[u8] = b"Error (R20) : Calling function with extra number of parameters";
const WRONG_COUNT: &str = "a builtin called with the wrong number of arguments";
const NO_CLASS: &str = "@attribute outside a class";
const LINE_WHY: &str = "a command line is written at the call, or is an invocation of a declared COMMAND; written";
const RUN_WHY: &str = "a run is asked of its invocation -- hCall.Run(); written";
/// the tag of an object, a text, a list and a whole number, as `istag` holds it
const TAGS: [(&str, i32); 4] = [("isstring", 3), ("isobject", 5), ("isnumber", 1), ("islist", 4)];

/// how a command line reaches the system: written at the call, put together from what is not, or as some other value
#[derive(Clone, Copy, PartialEq, Eq)]
enum Line { Written, Built, Other }

fn line_form(a: Node) -> Line {
    let mut e = a;
    while e.is(K::ParenthesizedExpression) && e.named_count() == 1 {
        e = e.nth(0);
    }
    match e.kind() {
        K::String => Line::Written,
        K::BinaryExpression if e.named_count() >= 2 && op_of(e) == K::Plus => {
            if line_form(e.nth(0)) == Line::Written && line_form(e.nth(1)) == Line::Written { Line::Written } else { Line::Built }
        }
        K::Identifier if super::assign::letter(e.text()).is_some_and(|l| l.l == b't') => Line::Built,
        _ => Line::Other,
    }
}

/// in the proof profile, what a door of the files or of a variable takes, and the door of a command
const PLACE_WHY: &str = "takes a place, which sDoors.Place(root, text) judges; written";
const NAME_WHY: &str = "takes the name of a variable, written at the call; written";
const CALL_WHY: &str = "takes an invocation of a declared command, which sDoors.Invocation(command, arguments) judges; written";

/// the arguments of a call
#[derive(Clone, Copy)]
struct Args<'t> {
    node: Option<Node<'t>>,
    of: Node<'t>,
    count: u32,
}

impl<'t> Args<'t> {
    fn at(self, i: u32) -> Node<'t> {
        self.node.map_or(Node { id: NONE, ..self.of }, |a| a.nth(i))
    }
}

/// a list written into where it stands: the register that holds it, and whether it is borrowed
struct Held { reg: u8, lent: bool }

impl<'t> Compiler<'t> {
    pub fn declared_arity(&self, fi: usize) -> u32 {
        let f = &self.funcs[fi];
        let receiver = f.owner.is_some() && f.params.first() == Some(&&b"this"[..]);
        f.params.len() as u32 - receiver as u32
    }

    /// what stops a call with too few arguments, or too many
    fn wrong_count(&mut self, given: u32, wanted: u32) -> R {
        let r = self.tmp()?;
        self.load_text(r, if given < wanted { TOO_FEW } else { TOO_MANY });
        self.emit(Op::trap, r, 0, 0, 0);
        Ok(())
    }

    pub fn call_site(&mut self, win: u8, fi: usize) {
        let site = self.emit(Op::call, win, 0, 0, 0);
        self.fixups.push(Fixup { site, fidx: fi as u32, from: self.now as u32 });
    }

    /// a method of the object the code stands in, called by its name alone
    pub fn own_call(&mut self, n: Node<'t>, callee: &'t [u8], args: Option<Node<'t>>, known: Option<u32>, dst: u8) -> R {
        self.scoped(|c| {
            let win = c.tmp()?;
            c.emit(Op::r#move, win, 0, 1, 0);
            let argc = c.args_into(args)?;
            c.reg(win + argc + 8);
            c.at_start(n);
            let labels = c.label_word(args)?;
            let k = c.name_index(callee)?;
            let at = c.emit(Op::callm, win, argc, labels, i32::from(k));
            let under = c.cur().owner;
            c.known_method(at, known, under);
            c.emit(Op::r#move, dst, win, 1, 0);
            Ok(())
        })
    }

    pub fn call(&mut self, n: Node<'t>, dst: u8) -> R {
        let head = n.nth(0);
        let node = args_of(n);
        if self.eval.is_none()
            && head.is(K::Identifier)
            && self.haro_node(n)
            && let Some(record) = self.record_of(head.text())
        {
            return self.record_build(n, record, dst);
        }
        if head.is(K::MemberExpression) {
            return if head.nth(0).is(K::Super) { self.super_call(n, head, node, dst) } else { self.member_call(head, node, dst) };
        }
        let args = Args { node, of: n, count: node.map_or(0, Node::named_count) };
        let callee = head.text();
        if let Some(b) = self.braces.last().copied() {
            let method = b.cid.and_then(|cid| self.method_of(cid, callee));
            if b.cid.is_none() || method.is_some() {
                return self.scoped(|c| c.brace_call(n, callee, args, b.reg, method, dst));
            }
        }
        if callee.eq_ignore_ascii_case(b"haronamed") && self.haro_node(n) && !self.beside_places(n) {
            return self.refuse_word(callee, &format!("{NAMED_WHY}; written"), dst);
        }
        // where a root stands: the judge of places asks the run, which an older haro answers with that file's own function
        if callee.eq_ignore_ascii_case(b"harostandsin") && self.haro_node(n) {
            if !self.in_judge(n) {
                return self.refuse_word(callee, &format!("{ASKED_WHY}; written"), dst);
            }
            return self.scoped(|c| {
                let base = c.temp;
                let argc = c.args_into(args.node)?;
                c.at_node(n);
                c.emit(Op::bcall, dst, base, argc, Builtin::standsin1 as i32);
                Ok(())
            });
        }
        if self.eval.is_some() && self.eval_call(n, callee, node, dst)? {
            return Ok(());
        }
        if self.braces.is_empty()
            && let Some(m) = self.own_method(callee)
        {
            self.cur_mut().calls_static.push(m);
            return self.own_call(n, callee, node, Some(m), dst);
        }
        if self.eval.is_none() && callee.eq_ignore_ascii_case(b"eval") && args.count == 1 {
            self.predeclare_eval(args.at(0))?;
        }
        if let Some(f) = self.find_func(callee) {
            return self.user_call(n, f, args, dst);
        }
        if node.is_some_and(|a| self.has_names(a)) {
            let why = words!["UNKNOWN_NAMED_ARGUMENT -- `", callee, "` is a built-in, and a built-in's arguments are given by position; written"];
            return Err(self.nope_kind(n, why));
        }
        if callee.eq_ignore_ascii_case(b"eval") {
            self.cur_mut().late_calls += 1;
        }
        let mut called = callee;
        if self.spell.on {
            called = builtin::underscored(callee).map_or(callee, str::as_bytes);
            self.spell_native(callee, called);
        }
        self.built_in(n, called, args, dst)
    }

    /// `super.Name(...)`
    fn super_call(&mut self, n: Node<'t>, head: Node<'t>, node: Option<Node<'t>>, dst: u8) -> R {
        if self.eval.is_some() {
            return Err(self.nope_kind(n, "eval: super inside an eval string"));
        }
        let Some(cid) = self.cur().owner else { return Err(self.nope_kind(n, "super outside a class")) };
        let Some(parent) = self.classes[cid as usize].parent else { return Err(self.nope_kind(n, "super with no parent class")) };
        let Some(m) = self.method_of(parent, head.nth(1).text()) else {
            return Err(self.nope_kind(n, "super: no such method on the parent"));
        };
        let f = m as usize;
        if self.placed(f, node) {
            self.cur_mut().calls_static.push(m);
            return self.placed_call(n, f, node, Some(0), dst);
        }
        self.scoped(|c| {
            let win = c.tmp()?;
            c.emit(Op::r#move, win, 0, 1, 0);
            let argc = c.args_into(node)?;
            let want = c.declared_arity(f);
            if u32::from(argc) != want {
                return c.wrong_count(u32::from(argc), want);
            }
            c.reg(win + argc + 8);
            c.at_start(n);
            c.call_site(win, f);
            c.cur_mut().calls_static.push(m);
            c.emit(Op::r#move, dst, win, 1, 0);
            Ok(())
        })
    }

    /// A call by its name alone inside braces: a method of their object when it has one of that name, or else what the name is outside them.
    fn brace_call(&mut self, n: Node<'t>, callee: &'t [u8], args: Args<'t>, obj: u8, method: Option<u32>, dst: u8) -> R {
        let win = self.tmp()?;
        self.emit(Op::r#move, win, obj, 1, 0);
        let argc = self.args_into(args.node)?;
        self.reg(win + argc + 8);
        let k = self.name_index(callee)?;
        match method {
            Some(m) => self.cur_mut().calls_static.push(m),
            None => self.cur_mut().calls_named.push(k),
        }
        self.at_start(n);
        let fallback = if method.is_none() { self.find_func(callee) } else { None };
        let names = args.node.map_or(Ok(None), |a| self.label_text(a))?;
        let k = i32::from(k);
        if let Some(t) = &names {
            let at = self.konst_made(t.clone());
            self.emit(Op::labels, 0, 0, 0, at);
        }
        let labels = names.is_some() as u8;
        if method.is_none() && fallback.is_none() && self.eval.is_none() && names.is_none() {
            let listed = builtin::rows(callee).iter().rev().find(|r| r.1 == args.count).map(|r| r.0);
            let len = args.count == 1 && callee.eq_ignore_ascii_case(b"len");
            if listed.is_some() || len || args.count == 2 && callee.eq_ignore_ascii_case(b"add") {
                self.emit(Op::callmf, win, argc, 0, k);
                let hit = self.emit(Op::jmp, 0, 0, 0, 0);
                if let Some(b) = listed {
                    self.emit(Op::bcall, dst, win + 1, argc, b as i32);
                } else if len {
                    self.emit(Op::dlen, dst, win + 1, 0, CFN);
                } else {
                    if self.needs_copy(args.at(1)) {
                        self.emit(Op::copyv, win + 2, 0, 0, 0);
                    }
                    self.emit(Op::vpush, win + 1, win + 2, 1, CFN);
                }
                let done = self.emit(Op::jmp, 0, 0, 0, 0);
                self.land(hit);
                self.emit(Op::r#move, dst, win, 1, 0);
                self.land(done);
                return Ok(());
            }
        }
        if method.is_none() && (fallback.is_some() || builtin::rows(callee).is_empty() && names.is_none()) {
            self.emit(Op::callmf, win, argc, labels, k);
            let hit = self.emit(Op::jmp, 0, 0, 0, 0);
            if let Some(f) = fallback {
                let want = self.funcs[f].params.len() as u32;
                if names.is_some() || self.placed(f, args.node) {
                    self.scoped(|c| {
                        let at = c.place_window(n, f, win + 1, args.count, names.as_deref(), None)?;
                        c.call_site(at, f);
                        c.emit(Op::r#move, win, at, 1, 0);
                        Ok(())
                    })?;
                } else if args.count != want {
                    self.wrong_count(args.count, want)?;
                } else {
                    for i in 0..argc {
                        self.emit(Op::r#move, win + i, win + i + 1, 1, 0);
                    }
                    self.call_site(win, f);
                }
            } else {
                self.natives.push(k as u16);
                self.emit(Op::ncall, win, win + 1, argc, k);
            }
            self.land(hit);
            self.emit(Op::r#move, dst, win, 1, 0);
            return Ok(());
        }
        self.emit(Op::callm, win, argc, labels, k);
        self.emit(Op::r#move, dst, win, 1, 0);
        Ok(())
    }

    fn user_call(&mut self, n: Node<'t>, f: usize, args: Args<'t>, dst: u8) -> R {
        if self.placed(f, args.node) {
            return self.placed_call(n, f, args.node, None, dst);
        }
        self.scoped(|c| {
            let win = c.temp;
            c.args_into(args.node)?;
            let want = c.funcs[f].params.len() as u32;
            if args.count != want {
                return c.wrong_count(args.count, want);
            }
            c.reg(win);
            c.at_start(n);
            c.call_site(win, f);
            let boxed = c.funcs[f].ret.boxed() || c.resident;
            c.emit(Op::r#move, dst, win, boxed as u8, 0);
            Ok(())
        })
    }

    // ---- built-ins

    /// the list a call writes into; None when the name never had a value, which the run says
    fn held_list(&mut self, n: Node<'t>, outside: &str) -> R<Option<Held>> {
        let name = n.text();
        let fresh = |c: &mut Self| -> R<Option<Held>> {
            let reg = c.tmp()?;
            c.expr(n, reg)?;
            Ok(Some(Held { reg, lent: false }))
        };
        if !n.is(K::Identifier) {
            return fresh(self);
        }
        if marked(name, b'$') || (!marked(name, b'@') && self.top_global(name)) {
            let Some(g) = self.known_global(name) else {
                let k = self.name_index(name)?;
                self.emit(Op::r24, 0, 0, 0, i32::from(k));
                return Ok(None);
            };
            let reg = self.tmp()?;
            self.emit(Op::ggetw, reg, 0, 1, g);
            return Ok(Some(Held { reg, lent: true }));
        }
        if marked(name, b'@') {
            let Some(slot) = self.attr_slot(name) else { return Err(if outside.is_empty() { self.nope(n) } else { self.nope_kind(n, outside) }) };
            let reg = self.tmp()?;
            self.emit(Op::gattrw, reg, 0, 0, slot as i32);
            return Ok(Some(Held { reg, lent: true }));
        }
        match self.lookup(name) {
            Some(l) => Ok(Some(Held { reg: self.cur().locals[l].reg, lent: false })),
            None => Err(self.nope_name(n)),
        }
    }

    /// a value that goes into a list, its own copy when it must be
    fn item_value(&mut self, n: Node<'t>) -> R<u8> {
        let r = self.tmp()?;
        self.expr(n, r)?;
        if self.needs_copy(n) {
            self.emit(Op::copyv, r, 0, 0, 0);
        }
        Ok(r)
    }

    fn into_tmp(&mut self, n: Node<'t>) -> R<u8> {
        let r = self.tmp()?;
        self.expr(n, r)?;
        Ok(r)
    }

    /// Whether a value shows, where it is written, that a declaration judged it: a name lettered `h`, what `Place` or `Invocation` answers, or a
    /// function that says so after its header. The run asks what it is.
    fn shows(&mut self, n: Node<'t>, judged: &[u8]) -> bool {
        let handle = |t: &[u8], item: bool| letter(t).is_some_and(|p| if item { p.item == b'h' } else { p.l == b'h' });
        let last = |n: Node<'t>| n.nth(n.named_count().saturating_sub(1)).text();
        match n.kind() {
            K::ParenthesizedExpression if n.named_count() == 1 => self.shows(n.nth(0), judged),
            K::Identifier => handle(n.text(), false),
            K::MemberExpression => handle(last(n), false),
            K::SubscriptExpression => handle(if n.nth(0).is(K::MemberExpression) { last(n.nth(0)) } else { n.nth(0).text() }, true),
            K::CallExpression if n.nth(0).is(K::MemberExpression) => last(n.nth(0)).eq_ignore_ascii_case(judged),
            K::CallExpression => self.find_func_quiet(n.nth(0).text()).is_some_and(|f| self.funcs[f].answers.get(1..) == Some(judged)),
            K::BinaryExpression if self.is_else(n) => {
                let raises = n.nth(1).is(K::CallExpression) && n.nth(1).nth(0).text() == b"Raise";
                self.shows(n.nth(0), judged) && (raises || self.shows(n.nth(1), judged))
            }
            _ => false,
        }
    }

    /// in the proof profile, the first argument of a door that no declaration judged, and why it is refused
    fn unjudged(&mut self, door: &str, asked: &[(&str, u8)], args: Args<'t>) -> Option<(Node<'t>, String)> {
        for &(what, at) in asked {
            let n = args.at(u32::from(at));
            let (why, shown) = match what {
                "library" => continue,
                "name" => (NAME_WHY, n.is(K::String)),
                "command" => (CALL_WHY, self.shows(n, b"invocation")),
                _ => (PLACE_WHY, self.shows(n, b"place")),
            };
            if !shown && !planted("profile-place") {
                return Some((n, format!("UNJUDGED_DOOR -- in the proof profile `{door}` {why}")));
            }
        }
        None
    }

    fn built_in(&mut self, n: Node<'t>, callee: &'t [u8], args: Args<'t>, dst: u8) -> R {
        let mut b = [0; 256];
        let low = super::low(callee, &mut b).unwrap_or(b"");
        match (low, args.count) {
            (b"len", c) if c != 1 => return Err(self.nope_kind(n, WRONG_COUNT)),
            (b"add", 0 | 1) => return Err(self.nope_kind(n, WRONG_COUNT)),
            (b"len", _) => {
                return self.scoped(|c| {
                    let of = args.at(0);
                    let class = c.class_of(of);
                    let r = c.operand(of)?;
                    let (op, how) = match class { Class::List => (Op::vlen, 0), Class::Str => (Op::slen, 0), _ => (Op::dlen, CFN) };
                    c.emit(op, dst, r, 0, how);
                    Ok(())
                });
            }
            (b"floor", 1) if args.at(0).is(K::BinaryExpression) && op_of(args.at(0)) == K::Slash => {
                let (l, r) = (args.at(0).nth(0), args.at(0).nth(1));
                if self.class_of(l) == Class::Int && self.class_of(r) == Class::Int {
                    return self.scoped(|c| {
                        let t = c.tmp()?;
                        c.expr(l, dst)?;
                        c.expr(r, t)?;
                        c.emit(Op::idiv, dst, dst, t, 0);
                        Ok(())
                    });
                }
            }
            (b"add", _) => return self.scoped(|c| c.add(args)),
            (b"isglobal", 1) => return self.is_global(n, args.at(0), dst),
            (b"classname", 1) => {
                if self.eval.is_none()
                    && let Some(cid) = self.recv_class(args.at(0))
                {
                    let k = self.konst_made(self.classes[cid as usize].name.to_ascii_lowercase());
                    self.emit(Op::loadk, dst, 0, 0, k);
                    return Ok(());
                }
                return self.class_name(args.at(0), 0, dst);
            }
            (b"parentclassname", 1) => return self.class_name(args.at(0), 1, dst),
            (b"insert", 3) => {
                return self.scoped(|c| {
                    let Some(list) = c.held_list(args.at(0), NO_CLASS)? else { return Ok(()) };
                    let at = c.into_tmp(args.at(1))?;
                    let v = c.item_value(args.at(2))?;
                    c.emit(Op::vins, list.reg, at, v, 0);
                    if list.lent {
                        c.emit(Op::loadi, list.reg, 1, 0, 0);
                    }
                    c.load_text(dst, b"");
                    Ok(())
                });
            }
            (b"del", 2) => {
                return self.scoped(|c| {
                    let Some(list) = c.held_list(args.at(0), NO_CLASS)? else { return Ok(()) };
                    let at = c.into_tmp(args.at(1))?;
                    c.emit(Op::vdel, list.reg, at, 0, 0);
                    if list.lent {
                        c.emit(Op::loadi, list.reg, 1, 0, 0);
                    } else {
                        c.load_text(dst, b"");
                    }
                    Ok(())
                });
            }
            (b"raise", 1) => {
                return self.scoped(|c| {
                    let t = c.into_tmp(args.at(0))?;
                    c.at_node(n);
                    c.emit(Op::trap, t, 1, 0, 0);
                    c.emit(Op::loadi, dst, 0, 0, 0);
                    Ok(())
                });
            }
            (b"substr", count) => return self.scoped(|c| c.sub_str(args, count, dst)),
            (b"ascii", 1) => {
                let a = args.at(0);
                if a.is(K::SubscriptExpression) && a.named_count() == 2 && self.class_of(a.nth(0)) == Class::Str {
                    return self.scoped(|c| {
                        let t = c.borrow_operand(a.nth(0), dst)?;
                        let i = c.operand(a.nth(1))?;
                        c.emit(Op::sgetb, dst, t, i, 0);
                        Ok(())
                    });
                }
            }
            _ => {}
        }
        let haro = self.haro_node(n);
        if haro && matches!(low, b"fabs" | b"dec") {
            let why = if low == b"fabs" {
                "`FAbs` takes only a float: write Abs(x); written"
            } else {
                "`Dec` reads hex text, and its name says decimal: write FromHex(t); written"
            };
            return self.refuse_word(callee, why, dst);
        }
        let mut seen = false;
        for &(b, argc) in builtin::rows(callee) {
            if builtin::haro_only(b) && !haro {
                continue;
            }
            if argc != args.count {
                seen = true;
                continue;
            }
            let mut guard = false;
            if haro && self.proof_node(n) {
                let asked: Vec<_> = doors(b).iter().map(|d| (d.1, d.2)).collect();
                let (door, asked) = if b == Builtin::system { ("System", vec![("command", 0)]) } else { (doors(b).first().map_or("", |d| d.0), asked) };
                if let Some((word, why)) = self.unjudged(door, &asked, args) {
                    return self.refuse_word(word.text(), &why, dst);
                }
            }
            if b == Builtin::system && argc == 1 && haro {
                match line_form(args.at(0)) {
                    Line::Written => {}
                    Line::Built => return self.refuse_word(args.at(0).text(), LINE_WHY, dst),
                    Line::Other => guard = true,
                }
            }
            return self.scoped(|c| {
                let base = c.temp;
                let argc = c.args_into(args.node)?;
                c.at_node(n);
                if guard {
                    c.emit(Op::bcall, base, base, 1, Builtin::cmdguard1 as i32);
                }
                c.emit(Op::bcall, dst, base, argc, b as i32);
                Ok(())
            });
        }
        if seen {
            return Err(self.nope_kind(n, WRONG_COUNT));
        }
        if low == b"stzraise" && args.count == 1 {
            return self.scoped(|c| {
                let t = c.into_tmp(args.at(0))?;
                c.emit(Op::trap, t, 1, 0, 0);
                Ok(())
            });
        }
        if let Some(&(_, tag)) = TAGS.iter().find(|t| t.0.as_bytes() == low) {
            return self.scoped(|c| {
                let t = c.into_tmp(args.at(0))?;
                c.emit(Op::istag, dst, t, 0, tag);
                Ok(())
            });
        }
        if let Some(f) = self.find_func(callee) {
            return self.user_call(n, f, args, dst);
        }
        self.native_call(n, callee, low, args, haro, dst)
    }

    /// a word a `.haro` file may not write here: the refusal is said, and the statement is compiled to its end
    fn refuse_word(&mut self, used: &'t [u8], why: &str, dst: u8) -> R {
        if self.spells(used) {
            self.misspelled(used, why);
        }
        self.load_text(dst, b"");
        Ok(())
    }

    /// whether a call stands in one of Haro's own programs: in the folder that holds the library of places
    fn beside_places(&self, n: Node<'t>) -> bool {
        let folder = |p: &str| {
            let of = &p[..p.len() - basename(p).len()];
            let of = if of.is_empty() { "." } else { of };
            crate::kept::real(of)
        };
        let here = self.file_of(n.src()).and_then(|f| folder(self.files[f as usize].path));
        // a program may hold that library twice: beside a court that stands in a folder of its own, and in Haro's, where doors is
        let mut libraries = self.files.iter().filter(|f| basename(f.path).eq_ignore_ascii_case("place_lib.haro"));
        planted("own-place") || here.is_some() && libraries.any(|f| folder(f.path) == here)
    }

    /// whether a call stands in the judge of places, `judge_lib.haro`: Haro's own, or the copy that a program holds
    fn in_judge(&self, n: Node<'t>) -> bool {
        let here = self.file_of(n.src()).map(|f| basename(self.files[f as usize].path));
        planted("own-standin") || here.is_some_and(|f| f.eq_ignore_ascii_case("judge_lib.haro"))
    }

    fn native_call(&mut self, n: Node<'t>, callee: &'t [u8], low: &[u8], args: Args<'t>, haro: bool, dst: u8) -> R {
        if args.count > 16 {
            return Err(self.nope(n));
        }
        if self.eval.is_some() && self.name_index(callee).is_err() {
            self.fail = None;
            return self.eval_named_call(n, callee, args.node, dst);
        }
        let k = self.late_name(callee)?;
        if low == b"systemrun" && self.spells(n.text()) {
            let own = self.file_of(n.src()).is_some_and(|f| basename(&self.files[f as usize].path).eq_ignore_ascii_case("judge_lib.haro"));
            if !own {
                return self.refuse_word(n.text(), RUN_WHY, dst);
            }
        }
        let mut guard = false;
        if low == b"systemcmd" && args.count == 1 && haro && self.proof_node(n) && let Some((word, why)) = self.unjudged("SystemCmd", &[("command", 0)], args) {
            return self.refuse_word(word.text(), &why, dst);
        }
        if low == b"systemcmd" && args.count == 1 && haro {
            match line_form(args.at(0)) {
                Line::Written => {}
                Line::Built => return self.refuse_word(args.at(0).text(), LINE_WHY, dst),
                Line::Other => guard = true,
            }
        }
        self.natives.push(k);
        self.cur_mut().calls_late.push(k);
        self.stmts_native += 1;
        self.at_start(n);
        self.emit(Op::nchk, 0, 0, 0, i32::from(k));
        self.scoped(|c| {
            let base = c.temp;
            let argc = c.args_into(args.node)?;
            c.at_node(n);
            if guard {
                c.emit(Op::bcall, base, base, 1, Builtin::cmdguard1 as i32);
            }
            c.emit(Op::ncall, dst, base, argc, i32::from(k));
            Ok(())
        })
    }

    /// `Add(vList, xItem)`
    fn add(&mut self, args: Args<'t>) -> R {
        let to = args.at(0);
        let name = to.text();
        let list = if to.is(K::Identifier) && self.eval.is_some() && !marked(name, b'$') && self.lookup(name).is_none() {
            Held { reg: self.into_tmp(to)?, lent: false }
        } else {
            let Some(l) = self.held_list(to, "")? else { return Ok(()) };
            l
        };
        let v = self.item_value(args.at(1))?;
        self.emit(Op::vpush, list.reg, v, 1, CFN);
        if list.lent {
            self.emit(Op::loadi, list.reg, 1, 0, 0);
        }
        Ok(())
    }

    fn is_global(&mut self, n: Node<'t>, a: Node<'t>, dst: u8) -> R {
        let a = if a.is(K::Symbol) && a.named_count() > 0 { a.nth(0) } else { a };
        if !matches!(a.kind(), K::Identifier | K::String) {
            return Err(self.nope_kind(n, "isGlobal needs a literal name"));
        }
        match self.known_global(trim(a.text(), b"\"':")) {
            Some(g) => self.emit(Op::isglob, dst, 0, 0, g),
            None => self.emit(Op::loadi, dst, 0, 0, 0),
        };
        Ok(())
    }

    fn class_name(&mut self, of: Node<'t>, parent: u8, dst: u8) -> R {
        self.scoped(|c| {
            let r = c.into_tmp(of)?;
            let k = c.konst_bare(b"Bad parameter type!");
            c.emit(Op::clsname, dst, r, parent, k);
            Ok(())
        })
    }

    fn sub_str(&mut self, args: Args<'t>, count: u32, dst: u8) -> R {
        let base = self.temp;
        if !matches!(count, 2 | 3) {
            self.args_into(args.node)?;
            if count == 4 {
                self.emit(Op::bcall, dst, base, 4, Builtin::substr4 as i32);
                return Ok(());
            }
            let r = self.tmp()?;
            self.load_text(r, b"Bad parameters count!");
            self.emit(Op::trap, r, 0, 0, 0);
            return Ok(());
        }
        let (a, b) = (self.into_tmp(args.at(0))?, self.into_tmp(args.at(1))?);
        if count == 3 {
            self.into_tmp(args.at(2))?;
            self.emit(Op::bcall, dst, a, 3, Builtin::substr3 as i32);
            return Ok(());
        }
        match self.class_of(args.at(1)) {
            Class::Str => self.emit(Op::sfind, dst, a, b, 0),
            Class::Int => self.emit(Op::bcall, dst, a, 2, Builtin::substr2 as i32),
            _ => {
                let k = self.konst_bare(b"Bad parameter type!");
                self.emit(Op::substr2d, dst, a, b, k)
            }
        };
        Ok(())
    }
}
