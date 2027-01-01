//! Numbers and texts under an operator, and two values compared: everything past the two integers that the loop answers itself.
use super::words::{DEC_INEXACT, R1, R21, R24, R41};
use super::{At, Got, Machine, Next, Operator, Raised};
use crate::plant::planted;
use crate::decimal::{self, Dec, Fail};
use crate::number;
use crate::op::{Instr, Op};
use crate::value::{Mark, P, Text, Value, truncated};
use crate::words;
use std::cmp::Ordering;

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Sum {
    Add,
    Sub,
    Mul,
    Div,
    Mod,
    Band,
    Bor,
    Bxor,
    Shl,
    Shr,
}

impl Sum {
    fn sign(self) -> &'static str {
        match self {
            Sum::Add => "+",
            Sum::Sub => "-",
            Sum::Mul => "*",
            Sum::Div => "/",
            Sum::Mod => "%",
            Sum::Band => "&",
            Sum::Bor => "|",
            Sum::Bxor => "^",
            Sum::Shl => "<<",
            Sum::Shr => ">>",
        }
    }

    /// the name an operator of the object on the right is asked by
    fn right(self) -> &'static str {
        match self {
            Sum::Add => "r+",
            Sum::Sub => "r-",
            Sum::Mul => "r*",
            Sum::Div => "r/",
            Sum::Mod => "r%",
            Sum::Band => "r&",
            Sum::Bor => "r|",
            Sum::Bxor => "r^",
            Sum::Shl => "r<<",
            Sum::Shr => "r>>",
        }
    }

    fn of(op: Op) -> Sum {
        match op {
            Op::add | Op::add_u | Op::addi | Op::addi_u => Sum::Add,
            Op::sub | Op::sub_u => Sum::Sub,
            Op::mul | Op::mul_u | Op::muli | Op::muli_u => Sum::Mul,
            Op::div => Sum::Div,
            Op::band => Sum::Band,
            Op::bor => Sum::Bor,
            Op::bxor => Sum::Bxor,
            Op::shl => Sum::Shl,
            Op::shr => Sum::Shr,
            _ => Sum::Mod,
        }
    }
}

/// an integer is written as an integer while a float holds it exactly; past that a `.haro` file keeps it to 64 bits
#[inline(always)]
pub fn in_exact(r: i64) -> bool {
    r.wrapping_add(number::EXACT).cast_unsigned() <= 2 * number::EXACT.cast_unsigned()
}

/// Ring's number: a whole float goes back to an integer
#[inline(always)]
pub fn narrow(f: f64) -> Value {
    if f == f.trunc() && f.abs() < 9.007199254740992e15 { Value::Int(f as i64) } else { Value::Num(f) }
}

/// The number a text writes, as `.ring` code reads it; an empty text is 0
pub fn number_in(t: &[u8]) -> Option<f64> {
    if t.is_empty() {
        return Some(0.0);
    }
    let from = t.iter().position(|b| !matches!(b, b' ' | 9..=13))?;
    let to = t.iter().rposition(|b| !matches!(b, b' ' | b'\t' | b'\n' | b'\r'))? + 1;
    let t = t.get(from..to)?;
    if t.is_empty() || t.contains(&b'_') { None } else { number::parse_float(t) }
}

fn bits(op: Sum, a: i64, b: i64) -> i64 {
    let by = (b & 63) as u32;
    match op {
        Sum::Band => a & b,
        Sum::Bor => a | b,
        Sum::Bxor => a ^ b,
        Sum::Shl => a.wrapping_shl(by),
        _ => a.wrapping_shr(by),
    }
}

fn floats(op: Sum, a: f64, b: f64) -> f64 {
    match op {
        Sum::Add => a + b,
        Sum::Sub => a - b,
        Sum::Mul => a * b,
        Sum::Div => a / b,
        _ => a % b,
    }
}

fn is_float(v: Value) -> bool {
    matches!(v, Value::Num(_))
}

fn no_order(v: Value) -> bool {
    matches!(v, Value::Num(f) if f.is_nan())
}

/// How two values stand when `Machine::has_order` found that they do; a NaN stands level with everything
pub fn order(a: Value, b: Value) -> Ordering {
    let (a, b) = (a.unboolean(), b.unboolean());
    if let (Value::Str(x), Value::Str(y)) = (a, b) {
        return x.bytes.cmp(&y.bytes);
    }
    if let (Some(x), Some(y)) = (a.exact(), b.exact()) {
        return decimal::cmp(x, y);
    }
    let of = |v: Value| v.float().or_else(|| number_in(v.bytes()?)).unwrap_or(0.0);
    of(a).partial_cmp(&of(b)).unwrap_or(Ordering::Equal)
}

/// whether two values are the same one, as `=` asks in `.ring` code: a text that writes a number is that number
pub fn equal(a: Value, b: Value, same_pointer: &dyn Fn(i64, i64) -> bool) -> bool {
    match (a.unboolean(), b.unboolean()) {
        (Value::Int(a), Value::Int(b)) => a == b,
        (Value::Str(a), Value::Str(b)) => a.bytes == b.bytes,
        (Value::Str(t), n) | (n, Value::Str(t)) if n.is_number() => number_in(&t.bytes) == n.float(),
        (Value::Vec(a), Value::Vec(b)) => match (a.items.first(), b.items.first()) {
            (Some(x), Some(y)) if a.closure && b.closure => equal(*x, *y, same_pointer),
            _ => a == b,
        },
        (Value::Obj(a), Value::Obj(b)) => a == b,
        (Value::Ptr(a), Value::Ptr(b)) => same_pointer(a, b),
        (a, b) if a.is_number() && b.is_number() => match (a.exact(), b.exact()) {
            (Some(a), Some(b)) => decimal::cmp(a, b).is_eq(),
            _ => a.float() == b.float(),
        },
        _ => false,
    }
}

impl Machine {
    /// a number as a program prints it: `.ring` code's with the places `Decimals` set
    pub(super) fn num_text(&self, v: Value) -> Vec<u8> {
        let mut out = Vec::new();
        match v {
            Value::Int(i) => number::write_int(i, &mut out),
            Value::Dec { s, c } => decimal::write(Dec { c, s }, &mut out),
            v => {
                let f = v.float().unwrap_or(0.0);
                if f == f.floor() && f.abs() <= number::EXACT as f64 {
                    number::write_int(f as i64, &mut out);
                } else {
                    number::places(f, self.decimals, 128, &mut out);
                }
            }
        }
        out
    }

    /// Two numbers of a `.haro` file, one of them a decimal or a float: exact, or both floats
    pub(super) fn exactly(&mut self, op: Sum, x: Value, y: Value) -> Got<Value> {
        if is_float(x) || is_float(y) {
            let (x, y) = if planted("mix") { (Value::Num(x.float().unwrap_or(0.0)), Value::Num(y.float().unwrap_or(0.0))) } else { (x, y) };
            let (Value::Num(a), Value::Num(b)) = (x, y) else { return self.mixed(op.sign(), x, y) };
            if matches!(op, Sum::Div | Sum::Mod) && b == 0.0 {
                return self.fail(R1);
            }
            return Ok(Value::Num(floats(op, a, b)));
        }
        let (Some(a), Some(b)) = (x.exact(), y.exact()) else { return self.fail(R21) };
        let r = match op {
            Sum::Add => decimal::add(a, b),
            Sum::Sub => decimal::sub(a, b),
            Sum::Mul => decimal::mul(a, b),
            Sum::Div => decimal::div(a, b),
            _ => decimal::rem(a, b),
        };
        match r {
            Ok(d) => Ok(d.into()),
            Err(Fail::Zero) => self.fail(R1),
            Err(Fail::Inexact) => self.fail(DEC_INEXACT),
            Err(Fail::Overflow) => {
                self.fail(words!["Error (DECIMAL_OVERFLOW) : ", super::words::type_word(x), " ", op.sign(), " ", super::words::type_word(y), " leaves 64 bits of digits"])
            }
        }
    }

    /// Two numbers in one operation, whatever file they stand in
    fn numbers(&mut self, pc: u32, op: Sum, x: Value, y: Value) -> Got<Value> {
        let whole = matches!(op, Sum::Band | Sum::Bor | Sum::Bxor | Sum::Shl | Sum::Shr);
        if whole {
            return Ok(Value::Int(bits(op, self.bit_arg(x, pc), self.bit_arg(y, pc))));
        }
        let strict = self.strict_at(pc);
        if let (Value::Int(a), Value::Int(b)) = (x, y)
            && op != Sum::Div
        {
            let r = match op {
                Sum::Add => a.checked_add(b),
                Sum::Sub => a.checked_sub(b),
                Sum::Mul => a.checked_mul(b),
                _ if b == 0 => return self.fail(R1),
                _ => return Ok(Value::Int(a.wrapping_rem(b))),
            };
            return match r {
                Some(r) if strict || in_exact(r) => Ok(Value::Int(r)),
                Some(r) => Ok(Value::Num(r as f64)),
                None if strict && !planted("overflow") => self.fail(words!["Error (INTEGER_OVERFLOW) : integer ", op.sign(), " integer leaves 64 bits"]),
                None => Ok(Value::Num(floats(op, a as f64, b as f64))),
            };
        }
        if strict {
            return self.exactly(op, x, y);
        }
        let (a, b) = (x.float().unwrap_or(0.0), y.float().unwrap_or(0.0));
        if matches!(op, Sum::Div | Sum::Mod) && b == 0.0 {
            return self.fail(R1);
        }
        Ok(narrow(floats(op, a, b)))
    }

    fn bit_arg(&self, v: Value, pc: u32) -> i64 {
        match v {
            Value::Dec { s, c } if self.strict_at(pc) => c / 10i64.pow(s),
            v => v.whole(),
        }
    }

    /// A value of `.ring` code as a number: a text that writes one is that number
    fn as_number(&mut self, v: Value) -> Got<f64> {
        let n = match v {
            Value::Int(_) | Value::Num(_) => v.float(),
            Value::Str(t) => number_in(&t.bytes),
            _ => None,
        };
        n.map_or_else(|| self.fail(R41), Ok)
    }

    /// Two values of which one is no number, under any operator but `+`
    fn uneven(&mut self, pc: u32, op: Sum, x: Value, y: Value) -> Got<Value> {
        let list = |v: Value| matches!(v, Value::Vec(_) | Value::Obj(_));
        let odd = |v: Value| matches!(v, Value::Bool(_) | Value::Str(_));
        if !list(x) && !list(y) && (odd(x) || odd(y)) && self.strict_at(pc) {
            return self.coerce(op.sign(), x, y);
        }
        if matches!(x, Value::Nil(_)) || matches!(y, Value::Nil(_)) {
            return self.fail(R24);
        }
        if list(x) || list(y) {
            return self.fail(R21);
        }
        let (a, b) = (self.as_number(x.unboolean())?, self.as_number(y.unboolean())?);
        if matches!(op, Sum::Band | Sum::Bor | Sum::Bxor | Sum::Shl | Sum::Shr) {
            return Ok(Value::Int(bits(op, truncated(a), truncated(b))));
        }
        if matches!(op, Sum::Div | Sum::Mod) && b == 0.0 {
            return self.fail(R1);
        }
        Ok(narrow(floats(op, a, b)))
    }

    /// An operator past what the loop answers itself. `i.d` is the second number of an instruction that carries it. It takes its place as
    /// plain numbers and writes its answer itself, so the loop's own state stays in the processor's registers.
    #[inline(never)]
    pub(super) fn arith(&mut self, pc: u32, base: u32, i: Instr) -> Next {
        let at = At { pc, base, depth: 0 };
        let own = matches!(i.op, Op::addi | Op::addi_u | Op::muli | Op::muli_u | Op::modi | Op::modi_u);
        let op = Sum::of(i.op);
        let x = self.get(at, i.b);
        let y = if own { Value::Int(i64::from(i.d)) } else { self.get(at, i.c) };
        // two floats: the commonest pair that comes here
        if let (Value::Num(a), Value::Num(b)) = (x, y)
            && let Some(r) = match op {
                Sum::Add => Some(a + b),
                Sum::Sub if i.d != 1 => Some(a - b),
                Sum::Mul => Some(a * b),
                Sum::Div if b != 0.0 => Some(a / b),
                _ => None,
            }
        {
            self.set_plain(at, i.a, if self.strict_at(pc) { Value::Num(r) } else { narrow(r) });
            return Next::Go;
        }
        // and two decimals of as many places
        if let (Value::Dec { s, c: a }, Value::Dec { s: t, c: b }) = (x, y)
            && s == t
            && let Some(c) = match op {
                Sum::Add => a.checked_add(b),
                Sum::Sub if i.d != 1 => a.checked_sub(b),
                _ => None,
            }
            && self.strict_at(pc)
        {
            self.set_plain(at, i.a, Value::Dec { s, c });
            return Next::Go;
        }
        if x.is_number() && y.is_number() {
            // `-x` is written `0 - x`, and a float or a decimal changes its sign alone
            let answer = match y {
                Value::Num(f) if op == Sum::Sub && i.d == 1 && self.strict_at(pc) => Ok(Value::Num(-f)),
                Value::Dec { s, c } if op == Sum::Sub && i.d == 1 && self.strict_at(pc) => Ok(Value::Dec { s, c: c.wrapping_neg() }),
                _ => self.numbers(pc, op, x, y),
            };
            return self.put_answer(at, i.a, answer);
        }
        if let Value::Obj(_) = x {
            return self.ask_operator(Operator { of: x, with: y, name: op.sign(), kind: 1, ..Operator::default() });
        }
        if let (Value::Obj(_), false) = (y, own) {
            if op == Sum::Sub && i.d == 1 {
                return self.ask_operator(Operator { of: y, with: Value::Int(0), name: "neg", kind: 1, ..Operator::default() });
            }
            // a list takes the object as one more item
            if op != Sum::Add || !matches!(x, Value::Vec(_)) {
                return self.ask_operator(Operator { of: y, with: x, name: op.right(), kind: 1, ..Operator::default() });
            }
        }
        if op == Sum::Add {
            let flag = if own { i32::from(i.c != 0) } else { i.d };
            let bare = own && !self.strict_at(pc);
            let next = self.plus(at, i.a, i.b, x, y, flag);
            self.bare = bare && next == Next::Raise;
            return next;
        }
        let answer = self.uneven(pc, op, x, y);
        self.put_answer(at, i.a, answer)
    }

    /// an answer that is not counted goes to its register, or the instruction raises
    fn put_answer(&mut self, at: At, r: u8, answer: Got<Value>) -> Next {
        match answer {
            Ok(v) => {
                self.set_plain(at, r, v);
                Next::Go
            }
            Err(Raised) => Next::Raise,
        }
    }

    /// `x + y` when one is no number: a text grows, a list takes an item
    fn plus(&mut self, at: At, a: u8, b: u8, x: Value, y: Value, flag: i32) -> Next {
        match self.plus_value(at, a, b, x, y, flag) {
            Ok(Some(v)) => {
                self.set(at, a, v);
                Next::Go
            }
            Ok(None) => Next::Go,
            Err(Raised) => Next::Raise,
        }
    }

    /// None when the answer is in its register already
    fn plus_value(&mut self, at: At, a: u8, b: u8, x: Value, y: Value, flag: i32) -> Got<Option<Value>> {
        let (mut x, mut y) = (x, y);
        if !matches!(x, Value::Vec(_)) {
            let strict = self.strict_at(at.pc);
            if (x.is_choice() || y.is_choice()) && strict {
                return self.coerce("+", x, y);
            }
            let boolean = matches!(x, Value::Bool(_)) || matches!(y, Value::Bool(_));
            let mixed = matches!(x, Value::Str(_)) && y.is_number() || x.is_number() && matches!(y, Value::Str(_));
            if strict && (boolean || mixed) && !planted("coerce") {
                return self.coerce("+", x, y);
            }
            if mixed {
                // `.ring` code knows no decimal: it is a float there
                let ring = |v: Value| if let Value::Dec { .. } = v { Value::Num(v.float().unwrap_or(0.0)) } else { v };
                (x, y) = (ring(x), ring(y));
            }
            (x, y) = (x.unboolean(), y.unboolean());
            if let (Some(p), Some(q), true) = (x.float(), y.float(), boolean) {
                return Ok(Some(narrow(p + q)));
            }
        }
        let (compound, literal) = (flag & 3 != 0, flag & 4 != 0);
        if matches!(x, Value::Nil(_)) || matches!(y, Value::Nil(_)) {
            return self.fail(R24);
        }
        match x {
            Value::Str(l) => {
                let number;
                let more: &[u8] = match y {
                    Value::Str(_) => y.bytes().unwrap_or_default(),
                    y if y.is_number() => {
                        number = self.num_text(y);
                        &number
                    }
                    _ => return self.fail(R21),
                };
                // the text a program adds to itself grows where it is: `t += c` in a loop copies nothing
                let alone = a == b && (l.count == 1 || flag & 3 == 2 && l.count == 2) && l.mark == Mark::Plain;
                let outside = if planted("join") { l.outside } else { l.outside.or(y.outside()) };
                if alone {
                    grow(l, y, more);
                    let mut l = l;
                    l.outside = outside;
                    return Ok(None);
                }
                let mut bytes = Vec::with_capacity(l.bytes.len() + more.len());
                bytes.extend_from_slice(&l.bytes);
                bytes.extend_from_slice(more);
                Ok(Some(Value::came(bytes, outside)))
            }
            Value::Vec(mut l) => {
                if compound {
                    return self.fail(R21);
                }
                let own = match y {
                    Value::Vec(v) if v.closure => y,
                    Value::Vec(_) | Value::Obj(_) if !planted("append") => self.copied(y, literal)?,
                    _ => y,
                };
                l.push(own);
                Ok(Some(x))
            }
            x if x.is_number() => {
                let Value::Str(t) = y else { return self.fail(R21) };
                if !compound && t.bytes == b"\n" {
                    let mut line = self.num_text(x);
                    line.push(b'\n');
                    return Ok(Some(Value::text(line)));
                }
                let more = self.as_number(y)?;
                Ok(Some(narrow(x.float().unwrap_or(0.0) + more)))
            }
            _ => self.fail(R21),
        }
    }

    /// `idiv` and `idivi`: the quotient of two integers, or the floor of any other
    #[inline(never)]
    pub(super) fn floor_div(&mut self, at: At, i: Instr) -> Got<Value> {
        let x = self.get(at, i.b);
        if i.op != Op::idiv {
            let Value::Int(x) = x else { return self.bad() };
            return Ok(Value::Int(floored(x, i64::from(i.d))));
        }
        match (x, self.get(at, i.c)) {
            (Value::Int(_), Value::Int(0)) => self.fail(R1),
            (Value::Int(x), Value::Int(y)) => Ok(Value::Int(floored(x, y))),
            (x, y) if x.is_number() && y.is_number() => {
                let (x, y) = (x.float().unwrap_or(0.0), y.float().unwrap_or(0.0));
                if y == 0.0 { self.fail(R1) } else { Ok(narrow((x / y).floor())) }
            }
            _ => self.bad(),
        }
    }

    // ---- comparison

    /// whether two values have an order, in any file
    fn has_order(&mut self, a: Value, b: Value) -> Got<()> {
        let (a, b) = (a.unboolean(), b.unboolean());
        if matches!(a, Value::Nil(_)) || matches!(b, Value::Nil(_)) {
            return self.fail(R24);
        }
        // a handle has no order: the Zig program read the memory at its number (HF-216)
        let plain = |v: Value| v.is_number() || matches!(v, Value::Str(_));
        if !plain(a) || !plain(b) {
            let word = |v: Value| matches!(v, Value::Str(t) if number_in(&t.bytes).is_none());
            let handle = |v: Value| matches!(v, Value::Ptr(_) | Value::Dll(_));
            return self.fail(if word(a) && handle(b) || handle(a) && word(b) { R41 } else { R21 });
        }
        match (a, b) {
            (Value::Str(_), Value::Str(_)) => Ok(()),
            (Value::Str(t), _) | (_, Value::Str(t)) if number_in(&t.bytes).is_none() => self.fail(R41),
            _ => Ok(()),
        }
    }

    /// The first rule of an order in a `.haro` file: two values of one type, and no float beside another number
    fn may_order(&mut self, pc: u32, x: Value, y: Value, op: &str) -> Got<()> {
        let numbers = x.is_number() && y.is_number();
        let one = std::mem::discriminant(&x) == std::mem::discriminant(&y);
        if numbers && !one && (is_float(x) || is_float(y)) && self.strict_at(pc) {
            return self.mixed(op, x, y);
        }
        let texts = matches!((x, y), (Value::Str(_), Value::Str(_))) && !x.is_choice() && !y.is_choice();
        let other = one && !matches!(x, Value::Str(_) | Value::Bool(_));
        if numbers || texts || other || !self.strict_at(pc) || planted("order") { Ok(()) } else { self.mismatch(op, x, y) }
    }

    /// The rule of `=` in a `.haro` file: two values of one type, no floats, one choice
    pub(super) fn may_equal(&mut self, pc: u32, x: Value, y: Value, op: &str) -> Got<()> {
        let one = std::mem::discriminant(&x) == std::mem::discriminant(&y);
        if one && !is_float(x) && !x.is_choice() && !y.is_choice() || !self.strict_at(pc) || planted("equal") {
            return Ok(());
        }
        if is_float(x) && is_float(y) {
            return self.fail(words!["Error (FLOAT_EQUALITY) : float ", op, " float claims a sameness binary floating point does not keep -- say how near: Near(fA, fB, fTolerance)"]);
        }
        if x.is_choice() || y.is_choice() {
            let (Value::Str(a), Value::Str(b)) = (x, y) else { return self.mismatch(op, x, y) };
            if !x.is_choice() || !y.is_choice() {
                return self.mismatch(op, x, y);
            }
            if a.mark == b.mark {
                return Ok(());
            }
            let (p, q) = (self.choice_name(x), self.choice_name(y));
            return self.fail(words!["Error (CHOICE_OF_ANOTHER) : a value of ", p, " ", op, " a value of ", q, " -- two choices share no value"]);
        }
        if x.is_number() && y.is_number() {
            return if is_float(x) || is_float(y) { self.mixed(op, x, y) } else { Ok(()) };
        }
        self.mismatch(op, x, y)
    }

    pub(super) fn same(&self, a: Value, b: Value) -> bool {
        equal(a, b, &|a, b| self.pointer(a) == self.pointer(b))
    }

    /// `x < y` and the three beside it, past two integers or two floats: whether the jump is taken
    #[inline(never)]
    pub(super) fn ordered(&mut self, pc: u32, base: u32, i: Instr) -> Result<bool, Next> {
        let at = At { pc, base, depth: 0 };
        let (x, y) = (self.get(at, i.a), self.get(at, i.b));
        let inverted = i.c != 0;
        let holds = |o: std::cmp::Ordering| match i.op {
            Op::jlt => o.is_lt(),
            Op::jle => o.is_le(),
            Op::jgt => o.is_gt(),
            _ => o.is_ge(),
        };
        if let (Value::Dec { .. }, Value::Dec { .. }) = (x, y) {
            return Ok(holds(order(x, y)));
        }
        let (name, right) = match (i.op, inverted) {
            (Op::jlt, false) | (Op::jge, true) => ("<", "r<"),
            (Op::jlt, true) | (Op::jge, false) => (">=", "r>="),
            (Op::jle, false) | (Op::jgt, true) => ("<=", "r<="),
            _ => (">", "r>"),
        };
        if self.may_order(pc, x, y, name).is_err() {
            return Err(Next::Raise);
        }
        if self.has_order(x, y).is_err() {
            return Err(self.operator_jump(x, y, name, right, inverted).unwrap_or(Next::Raise));
        }
        if matches!(i.op, Op::jlt | Op::jgt) && (no_order(x) || no_order(y)) {
            return Ok(inverted);
        }
        Ok(holds(order(x, y)))
    }

    /// The operator of an object that a comparison jumps on; None when neither value is one
    fn operator_jump(&mut self, x: Value, y: Value, name: &'static str, right: &'static str, inverted: bool) -> Option<Next> {
        let kind = if inverted { 3 } else { 2 };
        match (x, y) {
            (Value::Obj(_), _) => Some(self.ask_operator(Operator { of: x, with: y, name, kind, ..Operator::default() })),
            (_, Value::Obj(_)) if !matches!(name, "=" | "!=") => Some(self.ask_operator(Operator { of: y, with: x, name: right, kind, ..Operator::default() })),
            _ => None,
        }
    }

    /// `x = y` past two integers or two booleans: whether they are the same
    #[inline(never)]
    pub(super) fn equal_slow(&mut self, pc: u32, base: u32, i: Instr) -> Result<bool, Next> {
        let at = At { pc, base, depth: 0 };
        let (x, y) = (self.get(at, i.a), self.get(at, i.b));
        let name = if (i.op == Op::jeq) == (i.c == 0) { "=" } else { "!=" };
        if self.may_equal(pc, x, y, name).is_err() {
            return Err(Next::Raise);
        }
        match self.operator_jump(x, y, name, "", i.c != 0) {
            Some(next) => Err(next),
            None => Ok(self.same(x, y)),
        }
    }

    /// a comparison whose answer is a value: `cmpv`, by its number
    pub(super) fn compare(&mut self, pc: u32, x: Value, y: Value, which: i32) -> Result<bool, Next> {
        const NAMES: [(&str, &str); 6] = [("=", ""), ("!=", ""), ("<", "r<"), ("<=", "r<="), (">", "r>"), (">=", "r>=")];
        let (name, right) = NAMES[which.clamp(0, 5) as usize];
        if matches!(x, Value::Obj(_)) {
            return Err(self.ask_operator(Operator { of: x, with: y, name, kind: 1, ..Operator::default() }));
        }
        if which >= 2 && matches!(y, Value::Obj(_)) {
            return Err(self.ask_operator(Operator { of: y, with: x, name: right, kind: 1, ..Operator::default() }));
        }
        let may = if which < 2 { self.may_equal(pc, x, y, name) } else { self.may_order(pc, x, y, name) };
        if may.is_err() {
            return Err(Next::Raise);
        }
        if which < 2 {
            return Ok(self.same(x, y) == (which == 0));
        }
        if self.has_order(x, y).is_err() {
            return Err(Next::Raise);
        }
        let o = order(x, y);
        Ok(match which {
            2 => o.is_lt() && !no_order(x) && !no_order(y),
            3 => o.is_le() && !no_order(x) && !no_order(y),
            4 => o.is_gt() && !no_order(x) && !no_order(y),
            _ => o.is_ge() && !no_order(x) && !no_order(y),
        })
    }
}

/// A text that grows where it is
fn grow(mut l: P<Text>, y: Value, more: &[u8]) {
    let need = l.bytes.len() + more.len();
    if l.bytes.capacity() < need {
        let room = need.max(l.bytes.len() + l.bytes.len() / 2 + 32);
        let had = l.bytes.len();
        l.bytes.reserve_exact(room - had);
    }
    if matches!(y, Value::Str(t) if t == l) {
        let n = l.bytes.len();
        l.bytes.extend_from_within(..n);
    } else {
        l.bytes.extend_from_slice(more);
    }
}

/// A float as the decimal of its shortest digits; None for one that is no number, or has too many of them
pub fn shortest(f: f64) -> Option<Dec> {
    if !f.is_finite() {
        return None;
    }
    let mut t = vec![];
    crate::number::render(f, None, &mut t);
    decimal::parse(&t).ok().flatten()
}

pub fn floored(a: i64, b: i64) -> i64 {
    let q = a.wrapping_div(b);
    if a.wrapping_rem(b) != 0 && (a < 0) != (b < 0) { q - 1 } else { q }
}
