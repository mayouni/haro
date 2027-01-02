//! Expressions: a value computed into a register, an operation, a condition's jumps, and which register an operand is already in.
use super::konst::Is;
use super::object::is_new;
use super::{ACC_CHECK, ACC_RAW, CLOSURE_BIAS, Class, Compiler, MAX_DEPTH, PROLOGUE, R, op_of};
use crate::builtin::Builtin;
use crate::kind::K;
use crate::op::Op;
use crate::plan::trim;
use crate::plant::planted;
use crate::tree::Node;
use crate::{numlit, words};

const R_PAIR: &str = "`:key = value` is no pair in a .haro file: write [\"key\": value] for a map, [:key, value] for a pair, or declare a record for named fields (HARO-SURFACE-01)";
const NO_BARE_MAIN: &str = "top-level bare name needs $ (Rule A)";
const NO_BARE: &str = "bare name is not a local (Rule A)";

/// `&&` is `and`, `||` is `or`
pub fn logic(op: K) -> K {
    match op {
        K::AmpAmp => K::And,
        K::PipePipe => K::Or,
        o => o,
    }
}

/// the number of a comparison, as `cmpv` holds it
pub fn comparison(op: K) -> Option<u8> {
    [K::Assign, K::NotEq, K::Lt, K::Le, K::Gt, K::Ge].iter().position(|&k| k == op).map(|i| i as u8)
}

pub fn arithmetic(op: K) -> Option<Op> {
    Some(match op {
        K::Plus => Op::add,
        K::Minus => Op::sub,
        K::Star => Op::mul,
        K::Slash => Op::div,
        K::Percent => Op::r#mod,
        _ => return None,
    })
}

fn bitwise(op: K) -> Option<Op> {
    Some(match op {
        K::Amp => Op::band,
        K::Pipe => Op::bor,
        K::Caret => Op::bxor,
        K::Shl => Op::shl,
        K::Shr => Op::shr,
        _ => return None,
    })
}

pub fn bare<'t>(n: Node<'t>) -> &'t [u8] {
    trim(n.text(), b" \t\r\n")
}

/// a whole number an instruction can hold
fn small(n: Node) -> Option<i32> {
    if n.is(K::Number) { i32::try_from(super::konst::int(bare(n))?).ok() } else { None }
}

/// whether an expression may change a local before its value is used
pub fn may_write_local(n: Node) -> bool {
    match n.kind() {
        K::PostfixExpression | K::BraceExpression | K::NewExpression => true,
        K::Identifier if n.text().eq_ignore_ascii_case(b"eval") => true,
        _ => n.kids().any(may_write_local),
    }
}

/// a name with its mark: `$name`, `@name`
pub fn marked(name: &[u8], mark: u8) -> bool {
    name.len() > 1 && name[0] == mark
}

fn stream(name: &[u8], haro: bool) -> Option<Builtin> {
    let all = [("stdin", Builtin::stdinv), ("stdout", Builtin::stdoutv), ("stderr", Builtin::stderrv)];
    all.into_iter().find(|(w, _)| if haro { name == w.as_bytes() } else { name.eq_ignore_ascii_case(w.as_bytes()) }).map(|x| x.1)
}

/// the built-ins whose answer is yes or no: in a `.haro` file, a boolean
const YES_NO: &[&str] = &[
    "isalnum", "isalpha", "isandroid", "isattribute", "iscfunction", "isclass", "iscntrl", "isdigit", "isfreebsd", "isfunction", "isglobal", "isgraph",
    "islinux", "islist", "islocal", "islower", "ismacosx", "ismethod", "ismsdos", "isnull", "isnumber", "isobject", "ispackage", "ispackageclass",
    "ispointer", "isprint", "isprivateattribute", "isprivatemethod", "ispunct", "isspace", "isstring", "isunix", "isupper", "iswindows", "iswindows64",
    "isxdigit", "fexists", "direxists", "feof", "near", "isempty", "haskey",
];

impl<'t> Compiler<'t> {
    // ---- operands

    /// the register a name's value is in, when it is a local
    pub fn operand_reg(&mut self, n: Node<'t>) -> R<Option<u8>> {
        if !n.is(K::Identifier) {
            return Ok(None);
        }
        let Some(l) = self.lookup(n.text()) else { return Ok(None) };
        self.da_read(l, n.text())?;
        Ok(Some(self.cur().locals[l].reg))
    }

    /// a value in the register of the local it names, or in a new one
    pub fn operand(&mut self, n: Node<'t>) -> R<u8> {
        if let Some(r) = self.operand_reg(n)? {
            return Ok(r);
        }
        let t = self.tmp()?;
        self.expr(n, t)?;
        Ok(t)
    }

    /// the same, `fallback` standing for the new one
    pub fn borrow_operand(&mut self, n: Node<'t>, fallback: u8) -> R<u8> {
        if let Some(r) = self.operand_reg(n)? {
            return Ok(r);
        }
        self.expr(n, fallback)?;
        Ok(fallback)
    }

    /// the register of a local that no other meaning of its name hides; `unboxed` asks for one that holds a plain number
    pub fn local_operand(&mut self, n: Node<'t>, unboxed: bool) -> R<Option<u8>> {
        if !n.is(K::Identifier) || self.eval.is_some() {
            return Ok(None);
        }
        let name = n.text();
        let special = [&b"cCatchError"[..], b"this", b"self"].iter().any(|w| name.eq_ignore_ascii_case(w));
        if matches!(name.first(), None | Some(b'@' | b'$')) || special {
            return Ok(None);
        }
        if self.top_global(name) && self.known_global(name).is_some() || self.was_loop_var(name) {
            return Ok(None);
        }
        let Some(l) = self.lookup(name) else { return Ok(None) };
        if unboxed && self.cur().locals[l].class.boxed() {
            return Ok(None);
        }
        self.da_read(l, name)?;
        Ok(Some(self.cur().locals[l].reg))
    }

    pub fn index_reg(&mut self, n: Node<'t>) -> R<u8> {
        if let Some(r) = self.local_operand(n, false)? {
            return Ok(r);
        }
        let t = self.tmp()?;
        self.expr(n, t)?;
        Ok(t)
    }

    pub fn class_of(&mut self, n: Node<'t>) -> Class {
        self.expr_class(self.now, n)
    }

    fn elem_of(&mut self, n: Node<'t>) -> Class {
        if !n.is(K::Identifier) {
            return Class::Unknown;
        }
        self.lookup(n.text()).map_or(Class::Unknown, |l| self.cur().locals[l].elem)
    }

    fn may_be_shared(&mut self, n: Node<'t>) -> bool {
        !matches!(self.class_of(n), Class::Int | Class::Str)
    }

    /// whether a value read from a place must be copied before it goes into another
    pub fn needs_copy(&mut self, n: Node<'t>) -> bool {
        matches!(n.kind(), K::Identifier | K::MemberExpression | K::SubscriptExpression) && self.may_be_shared(n)
    }

    pub fn needs_copy_assign(&mut self, n: Node<'t>) -> bool {
        match n.kind() {
            K::SelfWord | K::This => true,
            K::CallExpression => {
                let f = n.nth(0);
                let refers = f.is(K::Identifier) && [&b"ref"[..], b"reference"].iter().any(|w| f.text().eq_ignore_ascii_case(w));
                if refers && self.find_func(f.text()).is_none() {
                    return false;
                }
                self.may_be_shared(n)
            }
            K::BinaryExpression => self.may_be_shared(n),
            _ => self.needs_copy(n),
        }
    }

    /// the value an assignment gives, its own copy when it must be
    pub fn value_into(&mut self, n: Node<'t>, r: u8) -> R {
        self.expr(n, r)?;
        if self.needs_copy_assign(n) {
            self.emit(Op::copyv, r, 0, 0, 0);
        }
        Ok(())
    }

    // ---- expressions

    pub fn expr_body(&mut self, n: Node<'t>, dst: u8) -> R {
        if n.missing() {
            let own = self.own(n);
            let mut at = n;
            while let Some(p) = at.parent().filter(|p| p.is(K::BinaryExpression) || (own && p.is(K::AssignmentExpression))) {
                at = p;
            }
            let why = if at.text().windows(2).any(|w| w == b"==") {
                "`==` is no operator: equality is `=`; written"
            } else {
                "the parser found something missing here; written"
            };
            return Err(self.nope_kind(at, why));
        }
        if self.depth > MAX_DEPTH {
            return Err(self.nope(n));
        }
        self.depth += 1;
        let r = self.expr_in(n, dst);
        self.depth -= 1;
        r
    }

    fn expr_in(&mut self, n: Node<'t>, dst: u8) -> R {
        self.at_node(n);
        match n.kind() {
            K::Number => return self.number(n, dst),
            K::Boolean => {
                let yes = bare(n).eq_ignore_ascii_case(b"true");
                self.emit(Op::loadi, dst, 0, 0, yes as i32);
                if self.haro_node(n) {
                    self.emit(Op::truth, dst, dst, 2, 0);
                }
            }
            K::Null => self.load_text(dst, b""),
            K::CallKeywordExpression => return self.call_keyword(n, dst),
            K::This | K::SelfWord => {
                self.emit(Op::r#move, dst, self.self_is_brace(n).unwrap_or(0), 1, 0);
            }
            K::String => {
                let t = self.literal_text(n.text());
                let k = self.konst_text(t);
                self.emit(Op::loadk, dst, 0, 0, k);
            }
            K::Symbol => {
                let k = self.konst_symbol(n.text(), self.haro_node(n));
                self.emit(Op::loadk, dst, 0, 0, k);
            }
            K::Identifier => return self.name(n, dst),
            K::BraceExpression => return self.brace_expr(n, dst),
            _ if is_new(n) => return self.new_obj(n, dst),
            K::MemberExpression => return self.member(n, dst),
            // `Bye()` in a `.ring` file is `Bye`, then `()`
            K::ParenthesizedExpression if n.named_count() == 0 => return Err(self.nope(n)),
            K::ParenthesizedExpression => return self.expr(n.nth(0), dst),
            K::PostfixExpression => return self.stepped(n, dst),
            K::AnonymousFunction => return self.lambda(n, dst),
            K::ListLiteral => return self.list(n, dst),
            K::SubscriptExpression => return self.subscript(n, dst),
            K::BinaryExpression | K::AssignmentExpression if n.named_count() >= 2 && op_of(n) == K::Assign && n.nth(0).is(K::Symbol) => {
                if self.haro_node(n) {
                    return Err(self.nope_kind(n, R_PAIR));
                }
                return self.scoped(|c| c.pair(n, dst));
            }
            K::BinaryExpression => return self.binary(n, dst),
            K::AssignmentExpression if n.named_count() >= 2 => return self.binary(n, dst),
            K::UnaryExpression => return self.scoped(|c| c.unary(n, dst)),
            K::StateCondition => return self.state(n, dst),
            K::QuantifiedCondition => {
                let mut no = vec![];
                self.quantified(n, &mut no)?;
                self.emit(Op::loadi, dst, 0, 0, 1);
                let done = self.emit(Op::jmp, 0, 0, 0, 0);
                self.land_all(&no);
                self.emit(Op::loadi, dst, 0, 0, 0);
                self.land(done);
                self.emit(Op::truth, dst, dst, 2, 0);
            }
            K::CallExpression => {
                self.call(n, dst)?;
                if self.bool_call == Some(super::place(n)) {
                    self.bool_call = None;
                    self.emit(Op::truth, dst, dst, 4, 0);
                }
                if self.yes_no(n) && self.haro_node(n) {
                    self.emit(Op::truth, dst, dst, 2, 0);
                }
            }
            _ => return Err(self.nope(n)),
        }
        Ok(())
    }

    /// a text the compiler writes itself
    pub fn load_text(&mut self, dst: u8, t: &'static [u8]) {
        let k = self.konst_bare(t);
        self.emit(Op::loadk, dst, 0, 0, k);
    }

    fn number(&mut self, n: Node<'t>, dst: u8) -> R {
        let (t, haro) = (bare(n), self.haro_node(n));
        let written = std::str::from_utf8(t).unwrap_or("");
        if numlit::is_exponent(written) && !haro {
            return Err(self.nope_kind(n, "an exponent literal is read in a .haro file only: Ring never read one as a number"));
        }
        match self.konst_number(t, false, haro) {
            Some(Is::Int(v)) => self.emit(Op::loadi, dst, 0, 0, v),
            Some(Is::At(k)) => self.emit(Op::loadk, dst, 0, 0, k),
            None if !haro => return Err(self.nope(n)),
            None if numlit::is_exponent(written) && super::konst::float_literal(t).is_none() => {
                let why = words![
                    "an exact number holds 64 bits of digits, and a decimal 18 after its point: this literal is past them -- written as a float it is ", t, "f"
                ];
                return Err(self.nope_kind(n, why));
            }
            None if super::konst::plain(t).contains(&b'.') => {
                return Err(self.nope_kind(n, "a decimal holds 18 digits after its point and 64 bits of digits"));
            }
            None => return Err(self.nope_kind(n, "an integer holds 64 bits: this literal is past them")),
        };
        Ok(())
    }

    /// The value of a name. What a name means is looked for from the nearest: a local, an attribute, a global.
    fn name(&mut self, n: Node<'t>, dst: u8) -> R {
        let name = n.text();
        let haro = self.haro_node(n);
        if name == b"none" && haro {
            self.emit(Op::ldnone, dst, 0, 0, 0);
            return Ok(());
        }
        if self.choice_at(n).is_some() {
            return Err(self.nope_kind(n, "a choice is no value: write one of its values with its name, as Direction.Up; written"));
        }
        let letters: [(&[u8], &[u8]); 3] = [(b"nl", b"\n"), (b"tab", b"\t"), (b"cr", b"\r")];
        if let Some((_, one)) = letters.into_iter().find(|l| name.eq_ignore_ascii_case(l.0))
            && self.lookup(name).is_none()
        {
            self.load_text(dst, one);
            self.or_global(name, dst);
            return Ok(());
        }
        if name.eq_ignore_ascii_case(b"cCatchError") {
            match self.catch_regs.last() {
                Some(&r) => self.emit(Op::r#move, dst, r, 1, 0),
                None => self.emit(Op::bcall, dst, dst, 0, Builtin::catchlast as i32),
            };
            return Ok(());
        }
        if marked(name, b'@') {
            if !self.braces.is_empty() && self.brace_attr_read(name, dst)? {
                return Ok(());
            }
            if let Some(ev) = &self.eval {
                if ev.owner.is_none() {
                    return Err(self.nope_kind(n, "eval: @attribute outside a class"));
                }
                let k = self.name_index(name)?;
                self.emit(Op::gattrn, dst, 0, ACC_RAW, i32::from(k));
                return Ok(());
            }
            let Some(slot) = self.attr_slot(name) else { return Err(self.nope_kind(n, "@attribute outside a class")) };
            self.emit(Op::gattr, dst, 0, 0, slot as i32);
            return Ok(());
        }
        if let Some(l) = self.param_local(name) {
            return self.read_local(l, name, dst);
        }
        if marked(name, b'$') || (self.top_global(name) && self.known_global(name).is_some()) {
            return self.global(n, dst);
        }
        if name.eq_ignore_ascii_case(b"this") || name.eq_ignore_ascii_case(b"self") {
            self.emit(Op::r#move, dst, self.self_is_brace(n).unwrap_or(0), 1, 0);
            return Ok(());
        }
        if self.was_loop_var(name) {
            return Err(self.nope_kind(n, "loop variable read after its loop (C-11: it is scoped to the loop)"));
        }
        if let Some(l) = self.lookup(name) {
            return self.read_local(l, name, dst);
        }
        if self.cur().lambda_at.is_some() {
            if let Some(i) = self.cur().captures.iter().position(|c| c.eq_ignore_ascii_case(name)) {
                return self.scoped(|c| {
                    let at = c.tmp()?;
                    c.emit(Op::loadi, at, 0, 0, i as i32 + 2);
                    c.emit(Op::vget, dst, 0, at, 0);
                    Ok(())
                });
            }
            if let Some(g) = self.known_global(name) {
                self.emit(Op::gget, dst, 0, 0, g);
                return Ok(());
            }
        }
        if name.eq_ignore_ascii_case(b"sysargv") {
            self.emit(Op::bcall, dst, dst, 0, Builtin::sysargv as i32);
            return Ok(());
        }
        if let Some(which) = stream(name, haro) {
            self.emit(Op::bcall, dst, dst, 0, which as i32);
            self.or_global(name, dst);
            return Ok(());
        }
        if !self.braces.is_empty() && self.brace_attr_read(name, dst)? {
            return Ok(());
        }
        if self.eval.is_some() {
            if self.eval_has_attr(name) {
                let k = self.name_index(name)?;
                self.emit(Op::gattrn, dst, 0, ACC_RAW, i32::from(k));
                return Ok(());
            }
            if let Some(g) = self.known_global(name) {
                self.emit(Op::gget, dst, 0, self.in_method() as u8, g);
                return Ok(());
            }
        }
        if self.braces.is_empty()
            && let Some(slot) = self.declared_attr(name)
        {
            self.emit(Op::gattr, dst, 0, 0, slot as i32);
            return Ok(());
        }
        if self.known_global(name).is_none() {
            let method = !self.cur().is_main && self.in_method();
            return self.unknown_read(dst, name, method);
        }
        Err(self.nope_kind(n, if self.cur().is_main { NO_BARE_MAIN } else { NO_BARE }))
    }

    /// whether what is compiled stands in a class
    fn in_method(&self) -> bool {
        self.eval.as_ref().map_or(self.cur().owner, |ev| ev.owner).is_some()
    }

    fn read_local(&mut self, l: usize, name: &'t [u8], dst: u8) -> R {
        self.da_read(l, name)?;
        let (reg, boxed) = (self.cur().locals[l].reg, self.cur().locals[l].class.boxed());
        if self.eval.as_ref().is_some_and(|ev| reg < ev.frame) {
            let k = self.konst_text(name);
            self.emit(Op::chkl, reg, 0, 1, k);
        }
        self.emit(Op::r#move, dst, reg, boxed as u8, 0);
        Ok(())
    }

    /// a word that is built in, unless the program has a global of its name
    fn or_global(&mut self, name: &'t [u8], dst: u8) {
        if let Some(g) = self.known_global(name) {
            self.emit(Op::gorc, dst, 0, 0, g);
        }
    }

    fn global(&mut self, n: Node<'t>, dst: u8) -> R {
        let name = n.text();
        let slot = self.known_global(name);
        if self.cur().name == PROLOGUE {
            match slot {
                Some(g) => self.emit(Op::ggeta, dst, 0, 0, g),
                None => {
                    let k = self.name_index(name)?;
                    self.emit(Op::ggeta, dst, 0, 1, i32::from(k))
                }
            };
            return Ok(());
        }
        match slot {
            Some(g) => {
                self.emit(Op::gget, dst, 0, self.cur().owner.is_some() as u8, g);
                Ok(())
            }
            None if self.eval.is_some() => self.unknown_read(dst, name, false),
            None => Err(self.nope_kind(n, "$global never assigned")),
        }
    }

    fn member(&mut self, n: Node<'t>, dst: u8) -> R {
        let (of, name) = (n.nth(0), n.nth(1).text());
        if let Some(head) = self.choice_at(of) {
            let Some(k) = self.choice_value(head, name) else { return Err(self.no_value(n, head, name)) };
            self.emit(Op::loadk, dst, 0, 0, k as i32);
            return Ok(());
        }
        if self.is_this(of) {
            if self.eval.is_some() {
                let k = self.name_index(name)?;
                self.emit(Op::gattrn, dst, 0, ACC_RAW, i32::from(k));
                return Ok(());
            }
            if let Some(slot) = self.attr_slot(name) {
                self.emit(Op::gattr, dst, 0, 0, slot as i32);
                return Ok(());
            }
        }
        if let Some(cid) = self.recv_class(of) {
            let slot = self.attr_slot_of(cid, name);
            if slot.is_none() && self.classes[cid as usize].is_record {
                self.no_field(cid, name, n.text());
            }
            if let Some(slot) = slot
                && !self.has_accessor(cid, name, true)
            {
                return self.scoped(|c| {
                    let o = c.tmp()?;
                    c.expr(of, o)?;
                    c.emit(Op::gattr, dst, o, 0, slot as i32);
                    Ok(())
                });
            }
        }
        self.scoped(|c| {
            let o = c.tmp()?;
            c.expr(of, o)?;
            let k = c.name_index(name)?;
            c.emit(Op::gattrn, dst, o, c.acc_mode(), i32::from(k));
            Ok(())
        })
    }

    /// `x++` and `x--` as a value
    fn stepped(&mut self, n: Node<'t>, dst: u8) -> R {
        let to = n.nth(0);
        if !to.is(K::Identifier) {
            return Err(self.nope_kind(n, "++ as a VALUE needs a plain name"));
        }
        let one = match op_of(n) {
            K::PlusPlus => 1,
            K::MinusMinus => -1,
            _ => return Err(self.nope(n)),
        };
        let name = to.text();
        self.unretire(name);
        if marked(name, b'$') || self.top_global(name) {
            let Some(g) = self.known_global(name) else { return Err(self.nope_kind(to, "$global never assigned")) };
            self.emit(Op::gget, dst, 0, 0, g);
            self.emit(Op::addi, dst, dst, 1, one);
            self.emit(Op::gset, dst, 0, 0, g);
            return Ok(());
        }
        if let Some(l) = self.lookup(name) {
            let r = self.cur().locals[l].reg;
            self.count_written(r, name);
            self.emit(Op::addi, r, r, 1, one);
            self.emit(Op::r#move, dst, r, 0, 0);
            self.da_write(r);
            return Ok(());
        }
        if let Some(slot) = self.attr_slot(name).or_else(|| self.declared_attr(name)) {
            self.emit(Op::gattr, dst, 0, 0, slot as i32);
            self.emit(Op::addi, dst, dst, 1, one);
            self.emit(Op::sattr, 0, dst, 0, slot as i32);
            return Ok(());
        }
        Err(self.nope_kind(to, if self.cur().is_main { NO_BARE_MAIN } else { NO_BARE }))
    }

    /// A function without a name: the vector of its number and of the values it holds from where it stands.
    fn lambda(&mut self, n: Node<'t>, dst: u8) -> R {
        let made = self.origin(n.src(), n.start()).and_then(|(src, at)| {
            self.funcs.iter().rposition(|f| f.lambda_at == Some(at) && super::slot_of(f.node.src()) == super::slot_of(src))
        });
        let Some(li) = made else { return Err(self.nope_kind(n, "lambda was not lowered")) };
        self.scoped(|c| {
            let mut held = std::mem::take(&mut c.funcs[li].captures);
            held.retain(|x| c.lookup(x).is_some() && !planted("capture"));
            c.emit(Op::vnew, dst, 1, 1, held.len() as i32 + 1);
            let t = c.tmp()?;
            c.emit(Op::loadi, t, 0, 0, c.funcs[li].id as i32 + CLOSURE_BIAS);
            c.emit(Op::vpush, dst, t, 0, 0);
            for x in &held {
                let l = c.lookup(x).expect("a name just found");
                c.emit(Op::vpush, dst, c.cur().locals[l].reg, 1, 0);
            }
            c.funcs[li].captures = held;
            Ok(())
        })
    }

    /// `:key = value` in a `.ring` file: the vector of the two
    fn pair(&mut self, n: Node<'t>, dst: u8) -> R {
        self.emit(Op::vnew, dst, 0, 1, 2);
        for i in 0..2 {
            let t = self.tmp()?;
            self.expr(n.nth(i), t)?;
            self.emit(Op::vpush, dst, t, 1, 0);
        }
        Ok(())
    }

    fn list(&mut self, n: Node<'t>, dst: u8) -> R {
        let map = self.haro_node(n) && self.map_at(n);
        self.emit(Op::vnew, dst, 0, 1, n.named_count() as i32);
        for el in n.named_kids().filter(|e| !e.is(K::Comment)) {
            self.scoped(|c| {
                let t = c.tmp()?;
                if !el.is(K::HashPair) {
                    c.expr(el, t)?;
                    if c.needs_copy(el) {
                        c.emit(Op::copyv, t, 0, 0, 0);
                    }
                } else if el.nth(0).is(K::Symbol) {
                    if c.haro_node(el) {
                        return Err(c.nope_kind(el, R_PAIR));
                    }
                    c.pair(el, t)?;
                } else {
                    // what looks like a pair is a comparison
                    let a = c.tmp()?;
                    c.expr(el.nth(0), a)?;
                    let b = c.tmp()?;
                    c.expr(el.nth(1), b)?;
                    c.emit(Op::cmpv, t, a, b, 0);
                }
                c.emit(Op::vpush, dst, t, 1, 0);
                Ok(())
            })?;
        }
        if map {
            self.scoped(|c| {
                let flat = c.tmp()?;
                c.emit(Op::r#move, flat, dst, 1, 0);
                c.emit(Op::bcall, dst, flat, 1, Builtin::mapof1 as i32);
                Ok(())
            })?;
        }
        Ok(())
    }

    fn subscript(&mut self, n: Node<'t>, dst: u8) -> R {
        self.scoped(|c| {
            let (of, at) = (n.nth(0), n.nth(1));
            let base = c.operand(of)?;
            let idx = c.index_reg(at)?;
            let (class, elem) = (c.class_of(of), c.elem_of(of));
            let by = c.class_of(at);
            let (op, how) = match class {
                _ if by == Class::Str && class != Class::Str => (Op::hget, 1),
                Class::List => (Op::vget, (elem.boxed() || by != Class::Int) as i32),
                Class::Str => (Op::sgets, 0),
                _ => (Op::dget, 1),
            };
            c.emit(op, dst, base, idx, how);
            Ok(())
        })
    }

    fn unary(&mut self, n: Node<'t>, dst: u8) -> R {
        let of = n.nth(0);
        match op_of(n) {
            K::Not | K::Bang => {
                let t = self.tmp()?;
                self.bool_expr(of, t)?;
                self.emit(Op::lnot, dst, t, self.haro_node(n) as u8, 0);
            }
            K::Plus => return self.expr(of, dst),
            K::Tilde => {
                let t = self.tmp()?;
                self.expr(of, t)?;
                let all = self.tmp()?;
                self.emit(Op::loadi, all, 0, 0, -1);
                self.emit(Op::bxor, dst, t, all, 0);
            }
            K::Minus => {
                let t = self.tmp()?;
                self.expr(of, t)?;
                self.emit(Op::loadi, dst, 0, 0, 0);
                self.emit(Op::sub, dst, dst, t, 1);
            }
            _ => return Err(self.nope(n)),
        }
        Ok(())
    }

    // ---- booleans

    /// whether a call is of a built-in that answers yes or no
    fn yes_no(&mut self, n: Node<'t>) -> bool {
        let f = n.nth(0);
        f.is(K::Identifier) && YES_NO.iter().any(|w| f.text().eq_ignore_ascii_case(w.as_bytes())) && self.find_func(f.text()).is_none()
    }

    /// Whether a call's answer may be a 1 or a 0 of a `.ring` function, which a `.haro` file reads as true or false.
    pub fn unproven_call(&mut self, n: Node<'t>) -> bool {
        let mut n = n;
        while n.is(K::ParenthesizedExpression) && n.named_count() == 1 {
            n = n.nth(0);
        }
        if !n.is(K::CallExpression) {
            return false;
        }
        let f = n.nth(0);
        match f.kind() {
            K::Identifier => match self.find_func(f.text()) {
                Some(g) => !self.haro_node(self.funcs[g].node),
                None => !crate::builtin::known(f.text()),
            },
            K::MemberExpression => !self.is_this(f.nth(0)),
            _ => false,
        }
    }

    pub fn bool_expr(&mut self, n: Node<'t>, dst: u8) -> R {
        self.expr(n, dst)?;
        if self.haro_node(n) && self.unproven_call(n) {
            self.emit(Op::truth, dst, dst, 4, 0);
        }
        Ok(())
    }

    // ---- operations

    fn binary(&mut self, n: Node<'t>, dst: u8) -> R {
        let (l, r) = (n.nth(0), n.nth(1));
        let haro = self.haro_node(n);
        if haro && self.is_else(n) {
            self.expr(l, dst)?;
            let none = self.emit(Op::jnone, dst, 0, 0, 0);
            let over = self.emit(Op::jmp, 0, 0, 0, 0);
            self.land(none);
            self.expr(r, dst)?;
            self.land(over);
            return Ok(());
        }
        self.scoped(|c| c.operation(n, l, r, haro, dst))
    }

    fn operation(&mut self, n: Node<'t>, l: Node<'t>, r: Node<'t>, haro: bool, dst: u8) -> R {
        let op = logic(op_of(n));
        if let K::And | K::Or = op {
            let and = op == K::And;
            let t = self.tmp()?;
            self.bool_expr(l, t)?;
            let settled = self.emit(if and { Op::jfalsy } else { Op::jtruthy }, t, 0, haro as u8, 0);
            let t2 = self.tmp()?;
            self.bool_expr(r, t2)?;
            self.emit(Op::truth, dst, t2, haro as u8, 0);
            let done = self.emit(Op::jmp, 0, 0, 0, 0);
            self.land(settled);
            self.emit(Op::loadi, dst, 0, 0, !and as i32);
            if haro {
                self.emit(Op::truth, dst, dst, 2, 0);
            }
            self.land(done);
            return Ok(());
        }
        if op == K::Colon {
            if haro && [l, r].iter().any(|&x| x.is(K::BinaryExpression) && op_of(x) == K::Colon) {
                return Err(self.nope_kind(n, "a range has two ends; written"));
            }
            let (lo, hi) = (self.tmp()?, self.tmp()?);
            self.expr(l, lo)?;
            self.expr(r, hi)?;
            self.emit(Op::range, dst, lo, hi, 0);
            return Ok(());
        }
        if op == K::Contains {
            return self.holds_item(l, r, dst);
        }
        if let Some(cmp) = comparison(op) {
            if (self.class_of(l) == Class::Ref || self.class_of(r) == Class::Ref) && self.symbol_side(n).is_none() {
                let a = self.borrow_operand(l, dst)?;
                let b = self.operand(r)?;
                self.emit(Op::cmpv, dst, a, b, i32::from(cmp));
                return Ok(());
            }
            let mut no = vec![];
            self.cond(n, &mut no)?;
            self.emit(Op::loadi, dst, 0, 0, 1);
            let done = self.emit(Op::jmp, 0, 0, 0, 0);
            self.land_all(&no);
            self.emit(Op::loadi, dst, 0, 0, 0);
            self.land(done);
            if haro {
                self.emit(Op::truth, dst, dst, 2, 0);
            }
            return Ok(());
        }
        if let Some(o) = bitwise(op) {
            let a = self.borrow_operand(l, dst)?;
            let b = self.operand(r)?;
            self.emit(o, dst, a, b, 0);
            return Ok(());
        }
        let Some(o) = arithmetic(op) else { return Err(self.nope(n)) };
        let (l_object, r_object) = (self.class_of(l) == Class::Ref, self.class_of(r) == Class::Ref);
        if let Some(k) = small(r)
            && o != Op::div
            && !(o == Op::sub && l_object)
            && !(haro && self.class_of(l) != Class::Int)
        {
            let a = self.borrow_operand(l, dst)?;
            let with = match o {
                Op::add => Some((Op::addi, k)),
                Op::sub => Some((Op::addi, k.wrapping_neg())),
                Op::mul => Some((Op::muli, k)),
                _ if k != 0 => Some((Op::modi, k)),
                _ => None,
            };
            if let Some((o, k)) = with {
                self.emit(o, dst, a, 0, k);
                return Ok(());
            }
        }
        if ((o == Op::add && self.class_of(r) == Class::Int) || o == Op::mul)
            && let Some(k) = small(l)
            && !r_object
            && !(haro && self.class_of(r) != Class::Int)
        {
            let b = self.borrow_operand(r, dst)?;
            self.emit(if o == Op::add { Op::addi } else { Op::muli }, dst, b, 0, k);
            return Ok(());
        }
        let a = self.borrow_operand(l, dst)?;
        let b = self.operand(r)?;
        self.emit(o, dst, a, b, if o == Op::add && r.is(K::ListLiteral) { 4 } else { 0 });
        Ok(())
    }

    // ---- conditions

    pub fn land_all(&mut self, at: &[u32]) {
        for &p in at {
            self.land(p);
        }
    }

    /// The jumps a condition makes when it does not hold, each added to `out`.
    pub fn cond(&mut self, n: Node<'t>, out: &mut Vec<u32>) -> R {
        if n.is(K::ParenthesizedExpression) {
            return self.cond(n.nth(0), out);
        }
        if n.is(K::QuantifiedCondition) {
            return self.quantified(n, out);
        }
        let haro = self.haro_node(n);
        if n.is(K::BinaryExpression) || (n.is(K::AssignmentExpression) && n.named_count() >= 2) {
            let (l, r) = (n.nth(0), n.nth(1));
            let op = logic(op_of(n));
            let not = match op {
                K::Assign if l.is(K::Symbol) => None,
                K::And => {
                    self.cond(l, out)?;
                    return self.cond(r, out);
                }
                K::Or => {
                    let mut no = vec![];
                    self.cond(l, &mut no)?;
                    let taken = self.emit(Op::jmp, 0, 0, 0, 0);
                    self.land_all(&no);
                    self.cond(r, out)?;
                    self.land(taken);
                    return Ok(());
                }
                K::Assign => Some(Op::jne),
                K::NotEq => Some(Op::jeq),
                K::Lt => Some(Op::jge),
                K::Le => Some(Op::jgt),
                K::Gt => Some(Op::jle),
                K::Ge => Some(Op::jlt),
                _ => None,
            };
            return self.scoped(|c| {
                let Some(not) = not else {
                    let t = c.tmp()?;
                    c.expr(n, t)?;
                    out.push(c.emit(Op::jfalsy, t, 0, haro as u8, 0));
                    return Ok(());
                };
                if let Some(side) = c.symbol_side(n) {
                    return c.cond_symbol(n.nth(side), n.nth(1 - side), op == K::Assign, out);
                }
                let a = c.operand(l)?;
                let b = c.operand(r)?;
                out.push(c.emit(not, a, b, 1, 0));
                Ok(())
            });
        }
        if haro && self.spells(n.text()) {
            let what = match n.kind() {
                K::Number => match super::konst::plain(bare(n)) {
                    t if super::konst::float_literal(&t).is_some() => "a float",
                    t if t.contains(&b'.') => "a decimal",
                    _ => "an integer",
                },
                K::String | K::Null => "a text",
                K::ListLiteral => "a vector",
                _ => "",
            };
            if !what.is_empty() {
                self.misspelled(bare(n), words!["a condition takes a boolean -- this literal is ", what, "; written"]);
            }
        }
        self.scoped(|c| {
            let t = c.tmp()?;
            c.bool_expr(n, t)?;
            out.push(c.emit(Op::jfalsy, t, 0, (haro && !planted("boolean")) as u8, 0));
            Ok(())
        })
    }

    /// A symbol compared with another value: the same when that value is a text of the same letters, case ignored.
    fn cond_symbol(&mut self, symbol: Node<'t>, other: Node<'t>, equal: bool, out: &mut Vec<u32>) -> R {
        let t = self.tmp()?;
        self.expr(other, t)?;
        let is_text = self.tmp()?;
        self.emit(Op::bcall, is_text, t, 1, Builtin::isstring as i32);
        let name = trim(symbol.text().strip_prefix(b":").unwrap_or(symbol.text()), b" \t");
        let k = self.tmp()?;
        let at = self.konst_made(name.to_ascii_lowercase());
        self.emit(Op::loadk, k, 0, 0, at);
        let not_text = self.emit(Op::jfalsy, is_text, 0, 0, 0);
        self.emit(Op::bcall, t, t, 1, Builtin::lower as i32);
        if equal {
            out.push(not_text);
            out.push(self.emit(Op::jne, t, k, 0, 0));
        } else {
            out.push(self.emit(Op::jeq, t, k, 0, 0));
            self.land(not_text);
        }
        Ok(())
    }

    /// the mode a method reads its own attribute in before it changes it
    pub fn read_mode(mode: u8) -> u8 {
        if mode == ACC_RAW { ACC_CHECK } else { mode }
    }
}
