//! Assignments and conditions; and the letter a name of a `.haro` file begins with, which says its type.
use super::konst;
use super::object::{is_new, new_name};
use super::reread::{compares_on_ring, may_assign_inside};
use super::{ACC_CHECK, ACC_RAW, Class, Compiler, NewEarly, R, compound, in_place, op_of, place};
use crate::builtin::Builtin;
use crate::kind::K;
use crate::op::Op;
use crate::plan::trim;
use crate::plant::planted;
use crate::tree::Node;
use crate::words;

const LETTERS: &[u8] = b"bidfntxkvmroehswa";
const CHECKED: &[u8] = b"bidntfvoherms";
const BLANKS: &[u8] = b" \t\r\n";

/// The letters a name begins with: whether `p` marks a parameter, the type's letter, and that of a vector's items (0 when none is written).
#[derive(Clone, Copy)]
pub struct Letter { pub marked: bool, pub l: u8, pub item: u8 }

fn core(name: &[u8]) -> &[u8] {
    if let [b'$' | b'@', rest @ ..] = name { rest } else { name }
}

pub fn letter(name: &[u8]) -> Option<Letter> {
    let mut c = core(name);
    let marked = matches!(c, [b'p', l, u, rest @ ..] if l.is_ascii_lowercase() && (LETTERS.contains(l) || *l == b'c')
        && (u.is_ascii_uppercase() || *l == b'v' && u.is_ascii_lowercase() && rest.first().is_some_and(u8::is_ascii_uppercase)));
    if marked { c = &c[1..]; }
    match c {
        [b'v', e, u, ..] if LETTERS.contains(e) && u.is_ascii_uppercase() => Some(Letter { marked, l: b'v', item: *e }),
        [l, u, ..] if l.is_ascii_lowercase() && u.is_ascii_uppercase() => Some(Letter { marked, l: *l, item: 0 }),
        _ => None,
    }
}

/// What is asked of a value given to a name that has a letter.
#[derive(Clone, Copy)]
pub struct Asked<'t> {
    pub l: u8,
    pub used: &'t [u8],
    /// the value is a literal of the letter's type, or none
    pub settled: bool,
    /// the name is an attribute's, and its class's to speak for: of an object that is not `this`, or in an `Eval`
    pub outside: bool,
}

/// the type a literal is of, by its letter; `0` for the empty text, which stands for every type
pub fn literal_letter(n: Node) -> Option<u8> {
    Some(match n.kind() {
        K::Number => {
            let t = konst::plain(trim(n.text(), BLANKS));
            if konst::float_literal(&t).is_some() { b'f' } else if konst::int(&t).is_some() { b'i' } else { b'd' }
        }
        K::UnaryExpression if n.named_count() == 1 && n.nth(0).is(K::Number) && trim(n.text(), b" \t").starts_with(b"-") => return literal_letter(n.nth(0)),
        K::String if trim(n.text(), BLANKS).len() > 2 => b't',
        K::String | K::Null => b'0',
        K::Boolean => b'b',
        K::ListLiteral => b'v',
        K::NewExpression | K::NewWithParens => b'o',
        _ => return None,
    })
}

fn mentions(n: Node, name: &[u8]) -> bool {
    if n.is(K::Identifier) { n.text().eq_ignore_ascii_case(name) } else { n.named_kids().any(|k| mentions(k, name)) }
}

/// whether the value reads the name it is given to after another part of it was computed
fn reads_target_late(rhs: Node, name: &[u8]) -> bool {
    let first = rhs.is(K::BinaryExpression) && rhs.named_count() >= 2 && rhs.nth(0).is(K::Identifier)
        && rhs.nth(0).text().eq_ignore_ascii_case(name) && !mentions(rhs.nth(1), name);
    mentions(rhs, name) && !first
}

impl<'t> Compiler<'t> {
    /// what is appended to a list is a copy, but a number and a text
    pub fn append_copy(&mut self, item: Node<'t>, val: u8) {
        if !matches!(self.class_of(item), Class::Int | Class::Str) { self.emit(Op::copyv, val, item.is(K::ListLiteral) as u8, 0, 0); }
    }

    // ---- letters
    pub fn letter_of(name: &[u8]) -> Option<u8> { letter(name).map(|p| p.l) }
    pub fn is_checked(l: u8) -> bool { CHECKED.contains(&l) }
    /// the letters a name is checked by, its own and its items': 0 for one that is not
    pub fn letters_of(name: &[u8]) -> (u8, u8) {
        let checked = |l: u8| if CHECKED.contains(&l) { l } else { 0 };
        letter(name).map_or((0, 0), |p| (checked(p.l), checked(p.item)))
    }
    pub fn letter_word(l: u8) -> &'static str {
        match l {
            b'b' => "a boolean", b'i' => "an integer", b'n' => "a number", b'd' => "a decimal", b'f' => "a float", b't' => "a text", b'v' => "a vector",
            b'o' => "an object", b'r' => "a record", b'm' => "a map", b'h' => "a handle", b's' => "a sentence", _ => "a value",
        }
    }
    pub fn letter_takes(l: u8, lit: u8) -> bool { lit == b'0' || lit == l || l == b'n' && matches!(lit, b'i' | b'd' | b'f') }

    /// what is wrong with the letters of a name; `single_ok`: one letter alone is a name here
    pub fn letter_fault(&self, used: &[u8], single_ok: bool) -> Option<Vec<u8>> {
        let c = core(used);
        if single_ok && c.len() == 1 && c[0].is_ascii_lowercase() { return None; }
        let Letter { marked, l, .. } = letter(used).unwrap_or(Letter { marked: false, l: 0, item: 0 });
        let (p, rest) = if marked { ("p", &c[2..]) } else { ("", c.get(1..).unwrap_or(b"")) };
        if l == b'c' { return Some(words!["`c` is Softanza's letter and no type's -- text is t: ", p, "t", rest, "; written"]); }
        if marked && !self.cur().params.contains(&used) {
            let f = self.cur().name;
            return Some(if f.starts_with(b"@@") { words!["the p mark names a parameter -- `", used, "` is no parameter; written"] }
                else { words!["the p mark names a parameter -- `", used, "` is none of ", f, "'s; written"] });
        }
        if l == b'a' { return Some(words!["`a` is no type's letter -- a vector is v, any value x: ", p, "v", rest, " or ", p, "x", rest, "; written"]); }
        (!LETTERS.contains(&l)).then(|| words!["a name begins with its type's letter -- `", used, "` has none; written"])
    }
    pub fn letter_shape(&mut self, used: &'t [u8], single_ok: bool) -> bool {
        if !self.spells(used) { return true; }
        let Some(why) = self.letter_fault(used, single_ok) else { return true };
        self.misspelled(used, why);
        false
    }
    /// Whether the literal given to a name settles its letter, so nothing is checked when it runs; one of another type is refused.
    fn letter_literal(&mut self, used: &'t [u8], l: u8, rhs: Node<'t>) -> bool {
        if is_new(rhs) && self.find_class_quiet(new_name(rhs).text()).is_some_and(|c| self.classes[c as usize].is_record) { return false; }
        let Some(lit) = (if rhs.is(K::ListLiteral) && self.map_at(rhs) { Some(b'm') } else { literal_letter(rhs) }) else { return false };
        if !Self::letter_takes(l, lit) && self.spells(used) {
            let what = if lit == b'n' { "an object" } else { Self::letter_word(lit) };
            self.misspelled(used, words![l as char, " is the letter of ", Self::letter_word(l), ", and this literal is ", what, "; written"]);
        }
        true
    }
    pub fn emit_letter_check(&mut self, r: u8, l: u8, used: &'t [u8]) {
        if planted("letter") { return; }
        let item = letter(used).map_or(0, |p| p.item);
        let k = self.konst_text(used);
        self.emit(Op::lchk, r, l, if CHECKED.contains(&item) { item } else { 0 }, k);
    }

    // ---- what an attribute is asked
    /// Before the value in `t` becomes an attribute of the object in `obj`: its letter, and, when the program runs and the object's class is
    /// known, what that class says the attribute holds (run/object.rs, `attribute_asked`).
    pub fn ask(&mut self, a: Option<Asked<'t>>, obj: u8, t: u8) -> R {
        let Some(a) = a.filter(|_| self.spell.fault.is_none()) else { return Ok(()) };
        let held = matches!(a.l, b's' | b'k' | b'h');
        if !a.outside && !a.settled && a.l != b'k' { self.emit_letter_check(t, a.l, a.used); }
        if (held || a.outside && !a.settled) && !planted("asks") {
            let k = i32::from(self.name_index(a.used)?);
            self.emit(Op::asks, obj, t, 0, k);
        }
        Ok(())
    }
    /// An attribute written from outside its class, or by the text of an `Eval`: what it is asked is the class's to say.
    fn assign_outside(&mut self, n: Node<'t>, of: Option<Node<'t>>, used: &'t [u8]) -> R {
        let (rhs, op) = (n.nth(1), op_of(n));
        let Some(l) = Self::letter_of(used).filter(|&l| Self::is_checked(l) || l == b'k') else { return self.assign_body(n) };
        let declared = of.and_then(|of| self.recv_class(of)).is_some_and(|c| self.hold_of(c, used).is_some()) && !planted("outsideliteral") && !planted("askcount");
        let lit = op == K::Assign && (if declared { self.letter_literal(used, l, rhs) } else { literal_letter(rhs).is_some_and(|lit| Self::letter_takes(l, lit)) });
        let settled = lit && letter(used).is_none_or(|p| p.item == 0);
        if l == b'b' && op == K::Assign && self.unproven_call(rhs) { self.bool_call = Some(place(rhs)); }
        self.asked = Some(Asked { l, used, settled, outside: true });
        let r = self.assign_body(n);
        (self.asked, self.bool_call) = (None, None);
        r
    }
    /// what a class, or the nearest of its parents that does, says of an attribute
    pub fn hold_of(&self, cid: u16, name: &[u8]) -> Option<super::Hold<'t>> {
        self.lineage(cid).take(self.classes.len()).find_map(|c| self.classes[c as usize].holds.iter().find(|h| h.name.eq_ignore_ascii_case(name)).copied())
    }

    // ---- an assignment
    pub fn assign(&mut self, n: Node<'t>) -> R {
        let (lhs, rhs) = (n.nth(0), n.nth(1));
        let haro = self.spell.on && self.eval.is_none();
        if haro && lhs.is(K::Identifier) && self.top_global(lhs.text()) {
            let name = lhs.text();
            if let Some(w) = ["nl", "tab", "cr", "stdin", "stdout", "stderr"].into_iter().find(|w| name.eq_ignore_ascii_case(w.as_bytes())) {
                return Err(self.nope_kind(n, words!["NAME_RESERVED -- `", name, "` is `", w, "`, which every older file of the program reads as built in; a top-level value of that name would replace it for all of them: name it otherwise"]));
            }
        }
        let in_eval = self.eval.as_ref().is_some_and(|ev| ev.haro) && !planted("askeval");
        let used = match lhs.kind() {
            K::Identifier if haro => lhs.text(),
            K::MemberExpression if haro && self.is_this(lhs.nth(0)) => lhs.nth(1).text(),
            K::Identifier if in_eval => return self.assign_outside(n, None, lhs.text()),
            K::MemberExpression if haro || in_eval => return self.assign_outside(n, Some(lhs.nth(0)), lhs.nth(1).text()),
            _ => return self.assign_body(n),
        };
        if self.spells(used) && let Some(why) = self.letter_fault(used, false) {
            self.assign_body(n)?;
            if self.spell.fault.is_none() { self.misspelled(used, why); }
            return Ok(());
        }
        let Some(l) = Self::letter_of(used).filter(|&l| Self::is_checked(l) || l == b'k') else { return self.assign_body(n) };
        let op = op_of(n);
        let settled = if l == b'k' {
            true
        } else if op == K::Assign {
            self.letter_literal(used, l, rhs) && (self.spell.fault.is_some() || letter(used).is_none_or(|p| p.item == 0))
        } else {
            matches!((l, literal_letter(rhs)), (b'i' | b'n' | b'f', Some(b'i')) | (b't', Some(b't')))
        };
        let none = rhs.is(K::Identifier) && rhs.text() == b"none";
        if l == b'b' && op == K::Assign && self.unproven_call(rhs) { self.bool_call = Some(place(rhs)); }
        self.asked = Some(Asked { l, used, settled: settled || none, outside: false });
        let r = self.assign_body(n);
        self.bool_call = None;
        // an attribute was asked before it was written, and keeps what it held when the value is refused
        let asked = self.asked.take().is_none();
        r?;
        if asked || settled || self.spell.fault.is_some() || !self.braces.is_empty() || none { return Ok(()); }
        self.at_start(n);
        let name = lhs.text();
        if lhs.is(K::Identifier) && !matches!(name.first(), None | Some(b'$' | b'@')) && let Some(i) = self.lookup(name) {
            let r = self.cur().locals[i].reg;
            self.emit_letter_check(r, l, used);
            return Ok(());
        }
        self.scoped(|c| { let t = c.tmp()?; c.expr(lhs, t)?; c.emit_letter_check(t, l, used); Ok(()) })
    }

    /// The value an assignment gives, in `t`: that of `rhs`, or the old one, which `read` fetches, put together with it.
    fn given(&mut self, n: Node<'t>, op: K, rhs: Node<'t>, t: u8, read: impl FnOnce(&mut Self, u8) -> R) -> R {
        if op == K::Assign { return self.value_into(rhs, t); }
        let old = self.tmp()?;
        read(self, old)?;
        self.expr(rhs, t)?;
        let o = compound(op).ok_or_else(|| self.nope(n))?;
        self.emit(o, t, old, t, in_place(o, 1));
        Ok(())
    }
    /// give an attribute of `this` a value, by its place
    fn assign_slot(&mut self, n: Node<'t>, op: K, rhs: Node<'t>, slot: u32) -> R {
        let a = self.asked.take();
        self.scoped(|c| {
            let t = c.tmp()?;
            c.given(n, op, rhs, t, |c, old| { c.emit(Op::gattr, old, 0, 0, slot as i32); Ok(()) })?;
            c.ask(a, 0, t)?;
            c.emit(Op::sattr, 0, t, 0, slot as i32);
            Ok(())
        })
    }

    fn assign_body(&mut self, n: Node<'t>) -> R {
        let (lhs, rhs, op) = (n.nth(0), n.nth(1), op_of(n));
        if self.eval.is_some() && self.eval_assign(n, lhs, rhs, op)? { return Ok(()); }
        match lhs.kind() {
            K::Identifier => self.assign_name(n, lhs, rhs, op),
            K::MemberExpression => self.assign_member(n, lhs, rhs, op),
            K::SubscriptExpression => self.assign_item(n, lhs, rhs, op),
            K::CallExpression if op == K::Assign => self.scoped(|c| c.assign_call(n, lhs, rhs)),
            _ if op == K::Assign && compares_on_ring(lhs) && !may_assign_inside(lhs) && !may_assign_inside(rhs) => self.scoped(|c| {
                let t = c.tmp()?;
                c.expr(lhs, t)?;
                let t2 = c.tmp()?;
                c.expr(rhs, t2)?;
                c.at_node(n);
                c.emit(Op::cmpv, t, t, t2, 0);
                Ok(())
            }),
            _ => Err(self.nope(n)),
        }
    }

    fn assign_name(&mut self, n: Node<'t>, lhs: Node<'t>, rhs: Node<'t>, op: K) -> R {
        let name = lhs.text();
        let bare = !matches!(name.first(), None | Some(b'$' | b'@'));
        if bare && !self.braces.is_empty() && self.lookup(name).is_none() && self.known_global(name).is_none() && self.brace_attr_write(name, op, rhs, n)? { return Ok(()); }
        if (name.len() > 1 && name[0] == b'$' || self.top_global(name)) && self.param_local(name).is_none() {
            let slot = self.global_slot(name)?;
            return self.scoped(|c| {
                let t = c.tmp()?;
                if op == K::Assign {
                    if is_new(rhs) { c.new_early = Some(NewEarly::Global(slot)); }
                    c.expr(rhs, t)?;
                    c.new_early = None;
                    if c.needs_copy_assign(rhs) { c.emit(Op::copyv, t, 0, 0, 0); }
                    c.emit(Op::gset, t, 0, 0, slot);
                } else {
                    let old = c.tmp()?;
                    c.emit(Op::gget, old, 0, 0, slot);
                    c.expr(rhs, t)?;
                    let o = compound(op).ok_or_else(|| c.nope(n))?;
                    c.emit(o, old, old, t, in_place(o, 2));
                    c.emit(Op::gset, old, 0, 0, slot);
                }
                Ok(())
            });
        }
        if bare && self.lookup(name).is_none() && self.braces.is_empty() && let Some(slot) = self.declared_attr(name) { return self.assign_slot(n, op, rhs, slot); }
        if name.len() > 1 && name[0] == b'@' {
            if !self.braces.is_empty() && self.brace_attr_write(name, op, rhs, n)? { return Ok(()); }
            let slot = self.attr_slot(name).ok_or_else(|| self.nope_kind(lhs, "@attribute outside a class"))?;
            return self.assign_slot(n, op, rhs, slot);
        }
        if !self.braces.is_empty() && self.lookup(name).is_none() && !(self.cur().is_main && self.known_global(name).is_some())
            && self.brace_attr_write(name, op, rhs, n)? { return Ok(()); }
        self.unretire(name);
        if self.cur().is_main && self.lookup(name).is_none() { return Err(self.nope_kind(lhs, "top-level assignment needs $ (Rule A)")); }
        let l = self.define(name)?;
        let (to, boxed) = (self.cur().locals[l].reg, self.cur().locals[l].class.boxed());
        self.count_written(to, name);
        if op != K::Assign {
            return self.scoped(|c| {
                c.da_read(l, name)?;
                let t = match c.local_operand(rhs, true)? { Some(r) => r, None => { let t = c.tmp()?; c.expr(rhs, t)?; t } };
                let o = compound(op).ok_or_else(|| c.nope(n))?;
                c.emit(o, to, to, t, in_place(o, 1));
                c.da_write(to);
                Ok(())
            });
        }
        if reads_target_late(rhs, name) {
            self.scoped(|c| {
                let t = c.tmp()?;
                if is_new(rhs) { c.new_early = Some(NewEarly::Local { reg: to, boxed }); }
                c.expr(rhs, t)?;
                c.new_early = None;
                if c.needs_copy_assign(rhs) { c.emit(Op::copyv, t, 0, 0, 0); }
                c.emit(Op::r#move, to, t, boxed as u8, 0);
                Ok(())
            })?;
        } else {
            self.value_into(rhs, to)?;
        }
        self.da_write(to);
        Ok(())
    }

    fn assign_member(&mut self, n: Node<'t>, lhs: Node<'t>, rhs: Node<'t>, op: K) -> R {
        let (of, name) = (lhs.nth(0), lhs.nth(1).text());
        let this = self.is_this(of);
        let a = self.asked.take();
        if this && self.eval.is_none() && let Some(slot) = self.attr_slot(name) {
            return self.scoped(|c| {
                let t = c.tmp()?;
                c.given(n, op, rhs, t, |c, old| { let k = c.name_index(name)?; c.emit(Op::gattrn, old, 0, ACC_CHECK, i32::from(k)); Ok(()) })?;
                c.ask(a, 0, t)?;
                c.emit(Op::sattr, 0, t, 0, slot as i32);
                Ok(())
            });
        }
        if let Some(cid) = self.recv_class(of) {
            let slot = self.attr_slot_of(cid, name);
            if slot.is_none() && self.classes[cid as usize].is_record { self.no_field(cid, name, lhs.text()); }
            if let Some(slot) = slot && !self.has_accessor(cid, name, false) && (op == K::Assign || !self.has_accessor(cid, name, true)) {
                return self.scoped(|c| {
                    let o = c.tmp()?;
                    c.expr(of, o)?;
                    let t = c.tmp()?;
                    c.given(n, op, rhs, t, |c, old| { c.emit(Op::gattr, old, o, 0, slot as i32); Ok(()) })?;
                    c.ask(a, o, t)?;
                    c.emit(Op::sattr, o, t, 0, slot as i32);
                    Ok(())
                });
            }
        }
        self.scoped(|c| {
            let mode = if this { ACC_RAW } else { c.acc_mode() };
            let o = c.tmp()?;
            c.expr(of, o)?;
            let k = i32::from(c.name_index(name)?);
            let t = c.tmp()?;
            c.given(n, op, rhs, t, |c, old| { c.emit(Op::gattrn, old, o, if mode == ACC_RAW { ACC_CHECK } else { mode }, k); Ok(()) })?;
            c.ask(a, o, t)?;
            c.emit(Op::sattrn, o, t, mode, k);
            Ok(())
        })
    }

    /// what a subscript is taken of, and its indexes, the last one first
    pub fn indexes(&mut self, n: Node<'t>) -> R<(Node<'t>, Vec<Node<'t>>)> {
        let (mut at, mut all) = (n, vec![]);
        while at.is(K::SubscriptExpression) {
            if all.len() == 8 { return Err(self.nope(at)); }
            all.push(at.nth(1));
            at = at.nth(0);
        }
        Ok((at, all))
    }
    /// The register of what a name holds, to be written into, and whether it is borrowed; None when the name never had a value, which the run
    /// says.
    pub fn place_root(&mut self, at: Node<'t>) -> R<Option<(u8, bool)>> {
        let name = at.text();
        if name.len() > 1 && name[0] == b'@' {
            let slot = self.attr_slot(name).ok_or_else(|| self.nope_kind(at, "@attribute outside a class"))?;
            let r = self.tmp()?;
            self.emit(Op::gattrw, r, 0, 0, slot as i32);
            return Ok(Some((r, true)));
        }
        if name.len() > 1 && name[0] == b'$' || self.top_global(name) {
            let Some(g) = self.known_global(name) else { self.emit(Op::r24, 0, 0, 0, -1); return Ok(None) };
            let r = self.tmp()?;
            self.emit(Op::ggetw, r, 0, 0, g);
            return Ok(Some((r, true)));
        }
        if let Some(l) = self.lookup(name) { return Ok(Some((self.cur().locals[l].reg, false))); }
        if let Some(slot) = self.declared_attr(name) {
            let r = self.tmp()?;
            self.emit(Op::gattrw, r, 0, 0, slot as i32);
            return Ok(Some((r, true)));
        }
        if self.known_global(name).is_none() { self.emit(Op::r24, 0, 0, 0, -1); return Ok(None); }
        Err(self.nope_kind(at, "bare name is not a local (Rule A)"))
    }
    pub fn give_back(&mut self, borrowed: &[u8]) { for &r in borrowed { self.emit(Op::loadi, r, 1, 0, 0); } }

    fn assign_item(&mut self, n: Node<'t>, lhs: Node<'t>, rhs: Node<'t>, op: K) -> R {
        let comp = if op == K::Assign { None } else { Some(compound(op).ok_or_else(|| self.nope(n))?) };
        let (base, idx) = self.indexes(lhs)?;
        self.scoped(|c| {
            let (root, lent) = if base.is(K::Identifier) {
                let Some(r) = c.place_root(base)? else { return Ok(()) };
                r
            } else {
                let r = c.tmp()?;
                c.expr(base, r)?;
                (r, false)
            };
            let (mut at, mut borrowed) = (root, if lent { vec![root] } else { vec![] });
            for &i in idx[1..].iter().rev() {
                let ir = c.index_reg(i)?;
                let t = c.tmp()?;
                c.emit(Op::vgetw, t, at, ir, 0);
                at = t;
                borrowed.push(t);
            }
            let local = if super::expr::may_write_local(rhs) { None } else { c.local_operand(idx[0], false)? };
            let i = match local { Some(r) => r, None => c.tmp()? };
            let val = c.tmp()?;
            if local.is_none() { c.expr(idx[0], i)?; }
            let mut src = val;
            if let Some(o) = comp {
                c.expr(rhs, val)?;
                src = c.tmp()?;
                c.emit(Op::vget, src, at, i, 1);
                c.emit(o, src, src, val, in_place(o, 1));
            } else {
                c.value_into(rhs, val)?;
            }
            if c.class_of(idx[0]) == Class::Str {
                c.emit(Op::hset, at, i, src, 1);
            } else {
                c.emit(Op::vset, at, i, src, if idx.len() == 1 && borrowed.is_empty() { 3 } else { 1 });
            }
            c.give_back(&borrowed);
            if idx.len() > 1 { c.emit(Op::loadi, at, 1, 0, 0); } // once more, as the Zig compiler writes it
            Ok(())
        })
    }

    /// `f(x) = v`: a list or an object is written into where it stands, and nothing else has a place
    fn assign_call(&mut self, n: Node<'t>, lhs: Node<'t>, rhs: Node<'t>) -> R {
        let t = self.tmp()?;
        self.expr(lhs, t)?;
        let t2 = self.tmp()?;
        self.expr(rhs, t2)?;
        let q = self.tmp()?;
        let mut done = vec![];
        for b in [Builtin::islist, Builtin::isobject] {
            self.emit(Op::bcall, q, t, 1, b as i32);
            let no = self.emit(Op::jfalsy, q, 0, 0, 0);
            done.push(self.emit(Op::jmp, 0, 0, 0, 0));
            self.land(no);
        }
        let k = self.konst_text(b"Error (R34) : Variable is required for the assignment operation");
        self.emit(Op::loadk, q, 0, 0, k); // Zig: at_node(n) comes between this and the trap
        self.at_node(n);
        self.emit(Op::trap, q, 0, 0, 0);
        for j in done { self.land(j); }
        Ok(())
    }

    /// an assignment the grammar read as a comparison
    pub fn misread_stmt(&mut self, n: Node<'t>) -> R {
        let Some(node) = self.reread_assign(n) else { return Err(self.nope_kind(n, "an assignment the grammar reads as a comparison (F-138)")) };
        if self.reread.is_some() { return self.stmt(node); }
        (self.reread, self.reread_at) = (Some(n.src()), (n.start(), n.row() + 1));
        let r = self.stmt(node);
        self.reread = None;
        r
    }
    pub fn return_expr(&mut self, e: Node<'t>) -> R {
        self.temp = self.floor.max(self.bottom());
        let t = self.tmp()?;
        self.expr(e, t)?;
        if self.eval.is_none() { self.answers_outside(t); }
        if self.eval.is_none() || !self.fin_regions.is_empty() { self.leave_all(t)?; }
        self.ask_ensures(t, self.row, None)?;
        self.emit(if self.eval.is_some() { Op::halt } else { Op::ret }, t, 0, 0, 0);
        Ok(())
    }
}
