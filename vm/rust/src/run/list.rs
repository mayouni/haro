//! Lists and texts read and written by place or by key, `for`, a range, and the copy a second name takes.
use super::arith::{narrow, number_in};
use super::map;
use super::words::{BADPARAM, BADRANGE, DEC_OVER, R2, R4, R7, R28, R29, R41};
use super::{At, Got, Machine, Next, Operator, Raise, Raised};
use crate::decimal::{self, Dec};
use crate::op::{Instr, Op};
use crate::plant::planted;
use crate::value::{List, Obj, Outside, P, Text, Value, keep, release, truncated};

/// lists one inside the other, past which a copy is refused: a list may hold itself
const DEEP: u32 = 5000;
const IN_PLACE: &str = "Error (TEXT_IN_PLACE) : a text is not written in place -- build a new one: left(t, i - 1) + c + substr(t, i + 1)";
const NOT_LOCAL: &str = "Haro: a letter of a text held by a global, an attribute or a list item is not written yet -- copy it to a local, write the letter, and assign it back";

/// a place in a list or a text of this length, counted from 1
fn place(i: i64, len: usize) -> Option<usize> {
    usize::try_from(i.wrapping_sub(1)).ok().filter(|at| *at < len)
}

/// the first place of a text in another, counted from 1; 0 when it is not there
pub fn find_bytes(hay: &[u8], needle: &[u8]) -> Option<usize> {
    let Some((&first, rest)) = needle.split_first() else { return Some(0) };
    let mut from = 0;
    while let Some(n) = hay[from..].iter().position(|&b| b == first) {
        if hay[from + n + 1..].starts_with(rest) {
            return Some(from + n);
        }
        from += n + 1;
    }
    None
}

fn position(hay: &[u8], needle: &[u8]) -> Value {
    Value::Int(find_bytes(hay, needle).map_or(0, |p| p as i64 + 1))
}

impl Machine {
    /// the text of one letter, made once
    pub(super) fn letter(&mut self, b: u8) -> Value {
        if let Some(v) = self.letters[usize::from(b)] {
            return v;
        }
        let v = Value::text([b]);
        keep(v);
        self.letters[usize::from(b)] = Some(v);
        v
    }

    /// one letter of a text: that of a text from outside is from outside too, and is made once for each place it may come from
    #[inline]
    pub(super) fn letter_of(&mut self, b: u8, outside: Outside) -> Value {
        if outside == Outside::No || planted("outside-letter") {
            return self.letter(b);
        }
        let at = usize::from(b) + 256 * (outside as usize - 1);
        if self.outside_letters.is_empty() {
            self.outside_letters.resize(256 * Outside::Func as usize, None);
        }
        *self.outside_letters[at].get_or_insert_with(|| {
            let v = Value::came([b], outside);
            keep(v);
            v
        })
    }

    fn ask(&mut self, of: Value, with: Value, name: &'static str, kind: u8) -> Next {
        self.ask_operator(Operator { of, with, name, kind, method: None })
    }

    fn answer(&mut self, at: At, r: u8, v: Got<Value>, counted: bool) -> Next {
        match v {
            Ok(v) => {
                self.set_if(at, r, v, counted);
                Next::Go
            }
            Err(Raised) => Raise,
        }
    }

    // ---- reading

    /// `x[k]`, past an integer in a list
    #[cold]
    #[inline(never)]
    pub(super) fn read(&mut self, pc: u32, base: u32, i: Instr) -> Next {
        let at = At { pc, base, depth: 0 };
        let (x, k) = (self.get(at, i.b), self.get(at, i.c));
        let v = match x {
            Value::Obj(_) if i.op != Op::vget => return self.ask(x, k, "[]", 1),
            Value::Vec(l) => self.read_list(pc, l, k),
            Value::Str(t) if i.op == Op::dget => match k {
                Value::Int(n) => match place(n, t.bytes.len()) {
                    Some(n) => {
                        let v = self.letter_of(t.bytes[n], t.outside);
                        self.set(at, i.a, v);
                        return Next::Go;
                    }
                    None => self.fail(R2),
                },
                k => self.bad_index(pc, k),
            },
            _ if i.op == Op::dget && !matches!(k, Value::Int(_)) => self.bad_index(pc, k),
            _ => self.bad(),
        };
        self.answer(at, i.a, v, i.d != 0)
    }

    fn read_list(&mut self, pc: u32, l: P<List>, k: Value) -> Got<Value> {
        if l.map && self.strict_at(pc) {
            return self.map_read(l, k);
        }
        match k {
            Value::Str(_) => Ok(map::pair_read(l, k).unwrap_or_else(|| Value::text(""))),
            Value::Int(n) => match place(n, l.items.len()) {
                Some(n) => Ok(l.items[n]),
                None => self.fail(R2),
            },
            k => self.bad_index(pc, k),
        }
    }

    /// an item that is written into next: the register borrows it
    #[inline(always)]
    pub(super) fn borrow(&mut self, pc: u32, x: Value, k: Value) -> Got<Value> {
        let Value::Vec(l) = x else { return self.bad() };
        match k {
            Value::Int(n) => match place(n, l.items.len()) {
                Some(n) => Ok(l.items[n]),
                None => self.fail(R2),
            },
            Value::Str(_) => match map::pair_read(l, k) {
                Some(v) => Ok(v),
                None => self.bad(),
            },
            k => self.bad_index(pc, k),
        }
    }

    /// the item a `for ... in` stands at
    #[inline(never)]
    pub(super) fn read_any(&mut self, pc: u32, base: u32, i: Instr) -> Next {
        let at = At { pc, base, depth: 0 };
        let (x, k) = (self.get(at, i.b), self.get(at, i.c));
        let n = match k {
            Value::Int(n) => n,
            Value::Num(f) if f.is_finite() && f.abs() < 9.0e15 => f as i64,
            _ => return self.raise(BADPARAM),
        };
        let v = match x {
            Value::Vec(l) => place(n, l.items.len()).map(|n| l.items[n]),
            Value::Str(t) => place(n, t.bytes.len()).map(|n| self.letter_of(t.bytes[n], t.outside)),
            Value::Obj(_) => return self.ask(x, k, "[]", 1),
            _ => return self.raise(BADPARAM),
        };
        let Some(v) = v else { return self.raise(R2) };
        self.set(at, i.a, v);
        Next::Go
    }

    #[cold]
    #[inline(never)]
    pub(super) fn len_other(&mut self, v: Value, d: i32) -> Next {
        if let Value::Obj(_) = v {
            return self.ask(v, Value::Int(0), "len", 1);
        }
        self.raise(if d == 2 { R29 } else { BADPARAM })
    }

    pub(super) fn find_text(&mut self, x: Value, y: Value) -> Got<Value> {
        match (x.bytes(), y.bytes()) {
            (Some(hay), Some(needle)) => Ok(position(hay, needle)),
            _ => self.bad(),
        }
    }

    /// `SubStr(t, x)`: where a text stands in it, or what it holds from a place on
    pub(super) fn after_text(&mut self, at: At, i: Instr) -> Got<Value> {
        let x = self.get(at, i.b);
        match (x.bytes(), self.get(at, i.c)) {
            (Some(t), Value::Str(n)) => Ok(position(t, &n.bytes)),
            (Some(t), n @ (Value::Int(_) | Value::Num(_))) => {
                Ok(Value::came(place(n.whole(), t.len()).map_or(&b""[..], |n| &t[n..]), x.outside()))
            }
            _ => {
                let said = self.const_text(i.d);
                self.fail(said)
            }
        }
    }

    // ---- writing

    /// `x[k] = v`, past an integer in a list
    #[cold]
    #[inline(never)]
    pub(super) fn write_item(&mut self, pc: u32, base: u32, i: Instr) -> Next {
        let at = At { pc, base, depth: 0 };
        let (x, k, v) = (self.get(at, i.a), self.get(at, i.b), self.get(at, i.c));
        let done = match x {
            Value::Vec(l) if l.map && self.strict_at(pc) => self.map_write(l, k, v),
            Value::Vec(l) => match k {
                Value::Str(_) => {
                    map::pair_write(l, k, v);
                    Ok(())
                }
                Value::Int(n) => match place(n, l.items.len()) {
                    Some(n) => {
                        put_item(l, n, v);
                        Ok(())
                    }
                    None => self.fail(R2),
                },
                k => self.bad_index(pc, k),
            },
            Value::Str(t) if i.op == Op::vset => self.write_letter(at, i, t, k, v),
            _ => self.bad(),
        };
        if done.is_ok() { Next::Go } else { Raise }
    }

    /// `text[n] = c`, in a `.ring` file: the text is a new one
    fn write_letter(&mut self, at: At, i: Instr, of: P<Text>, k: Value, v: Value) -> Got<()> {
        let t = &of.bytes;
        if self.strict_at(at.pc) {
            return self.fail(IN_PLACE);
        }
        if i.d & 2 == 0 {
            return self.fail(NOT_LOCAL);
        }
        if !k.is_number() {
            return self.bad();
        }
        let Some(n) = place(k.whole(), t.len()) else { return self.fail(R2) };
        let c = match v {
            Value::Str(c) => match c.bytes[..] {
                [c] => c,
                _ => return self.fail(R7),
            },
            v if v.is_number() => v.whole() as u8,
            _ => return self.bad(),
        };
        let mut new = t.to_vec();
        new[n] = c;
        self.set(at, i.a, Value::came(new, if planted("outside-write") { of.outside } else { of.outside.or(v.outside()) }));
        Ok(())
    }

    /// what `list + x` is for something else than a list
    #[cold]
    #[inline(never)]
    pub(super) fn push_other(&mut self, x: Value, v: Value) -> Next {
        if let Value::Obj(_) = x { self.ask(x, v, "+", 4) } else { self.raise(BADPARAM) }
    }

    /// `Insert`, `Del`, and the item a `for ... in` gives back
    pub(super) fn change_list(&mut self, at: At, i: Instr) -> Got<()> {
        let (x, k) = (self.get(at, i.a), self.get(at, i.b));
        if i.op == Op::vsetq {
            let n = match k {
                Value::Int(n) => n,
                Value::Num(f) if f.is_finite() && f.abs() < 9.0e15 => f as i64,
                _ => 0,
            };
            if let Value::Vec(l) = x
                && let Some(n) = place(n, l.items.len())
            {
                let v = self.get(at, i.c);
                put_item(l, n, v);
            }
            return Ok(());
        }
        let Value::Vec(mut l) = x else { return self.bad() };
        if i.op == Op::vdel && l.map && self.strict_at(at.pc) {
            return self.map_del(l, k);
        }
        if !k.is_number() {
            return self.bad();
        }
        let name = if i.op == Op::vins { "Insert" } else { "Del" };
        self.integer(at.pc, at.depth, name, "index", 1, k)?;
        let n = k.whole();
        let n = if i.op == Op::vins {
            let Some(n) = usize::try_from(n).ok().filter(|n| *n <= l.items.len()) else { return self.fail(BADRANGE) };
            let v = self.get(at, i.c);
            keep(v);
            l.items.insert(n, v);
            n
        } else {
            let Some(n) = place(n, l.items.len()) else { return self.fail(BADRANGE) };
            release(l.items.remove(n));
            n
        };
        map::moved(&mut l, n);
        Ok(())
    }

    /// `a to b` written for a list
    pub(super) fn range(&mut self, a: Value, b: Value) -> Got<Value> {
        if a.is_number()
            && b.is_number()
            && let (Some(from), Some(to)) = (a.float(), b.float())
        {
            let from = truncated(from);
            if to.is_nan() {
                return Ok(Value::Vec(List::room(0)));
            }
            // past 2^53 several integers are one float: the range goes on while the float of the next is no further than its end
            let up = (from as f64) <= to;
            let mut last = truncated(if up { to.floor() } else { to.ceil() });
            while let Some(n) = last.checked_add(if up { 1 } else { -1 })
                && if up { n as f64 <= to } else { n as f64 >= to }
            {
                last = n;
            }
            let count = (i128::from(last) - i128::from(from)).unsigned_abs() + 1;
            if count > u128::from(u32::MAX) / 2 {
                return self.fail(super::words::BADVALUE);
            }
            let by = if last >= from { 1 } else { -1 };
            return Ok(Value::Vec(List::with((0..count as i64).map(|n| Value::Int(from + n * by)).collect())));
        }
        if let (Some(&[a]), Some(&[b])) = (a.bytes(), b.bytes()) {
            let mut l = List::room(usize::from(a.abs_diff(b)) + 1);
            let letters: Box<dyn Iterator<Item = u8>> = if a <= b { Box::new(a..=b) } else { Box::new((b..=a).rev()) };
            letters.for_each(|c| l.push(self.letter(c)));
            return Ok(Value::Vec(l));
        }
        self.bad()
    }

    // ---- for

    /// A bound or a step written as a text that is a number, in a `.ring` file
    fn operand(&mut self, at: At, r: u8, bad: &str) -> Got<Value> {
        let v = self.get(at, r);
        if v.is_number() {
            return Ok(v);
        }
        let Some(t) = v.bytes() else { return self.fail(bad) };
        let Some(f) = number_in(t) else { return self.fail(R41) };
        self.set_plain(at, r, narrow(f));
        Ok(narrow(f))
    }

    fn prepare(&mut self, at: At, i: Instr) -> Got<()> {
        let step = if i.d != 0 { self.operand(at, i.c, R28)? } else { Value::Int(1) };
        let to = self.operand(at, i.b, R29)?;
        let from = self.get(at, i.a);
        if !from.is_number() {
            return self.fail(R29);
        }
        let counter = match (from, step) {
            (Value::Int(a), Value::Int(s)) => {
                let bound = match to {
                    Value::Num(f) => Value::Int(truncated(if s >= 0 { f.floor() } else { f.ceil() })),
                    v => match v.exact() {
                        Some(d) => Value::Int(if s >= 0 { decimal::floor(d) } else { decimal::ceil(d) }),
                        None => v,
                    },
                };
                self.put(at, i.b, bound);
                Value::Int(a.wrapping_sub(s))
            }
            _ => match (from.exact(), to.exact(), step.exact()) {
                (Some(a), Some(_), Some(s)) if !planted("exact_for") => match decimal::sub(a, s) {
                    Ok(d) => d.into(),
                    Err(_) => return self.fail(DEC_OVER),
                },
                _ => Value::Num(from.float().unwrap_or(0.0) - step.float().unwrap_or(0.0)),
            },
        };
        self.put(at, i.a, counter);
        Ok(())
    }

    /// The counter one step before its first value
    #[inline(never)]
    pub(super) fn for_prepare(&mut self, base: u32, i: Instr) -> Next {
        if self.prepare(At { pc: 0, base, depth: 0 }, i).is_ok() { Next::Go } else { Raise }
    }

    /// One step of a loop that does not count in integers: exact with no float in it
    #[cold]
    #[inline(never)]
    pub(super) fn for_slow(&mut self, base: u32, i: Instr) -> Got<bool> {
        let at = At { pc: 0, base, depth: 0 };
        let step = if i.op == Op::forloops { self.get(at, i.c) } else { Value::Int(1) };
        let (a, b) = (self.get(at, i.a), self.get(at, i.b));
        if !a.is_number() || !b.is_number() || !step.is_number() {
            return self.bad();
        }
        if let (Some(x), Some(to), Some(s)) = (a.exact(), b.exact(), step.exact()) {
            let Ok(n) = decimal::add(x, s) else { return self.fail(DEC_OVER) };
            let whole = matches!((a, step), (Value::Int(_), Value::Int(_)));
            self.put(at, i.a, if whole { Value::Int(n.c) } else { n.into() });
            let way = decimal::cmp(s, Dec { c: 0, s: 0 });
            return Ok(way.is_gt() && decimal::cmp(n, to).is_le() || way.is_lt() && decimal::cmp(n, to).is_ge());
        }
        let of = |v: Value| v.float().unwrap_or(0.0);
        let n = of(a) + of(step);
        self.put(at, i.a, narrow(n));
        Ok(of(step) > 0.0 && n <= of(b) || of(step) < 0.0 && n >= of(b))
    }

    // ---- the copy a second name takes

    /// A list or an object given a second name is copied, unless `Ref` made it one thing under two names
    #[inline(never)]
    pub(super) fn copy_value(&mut self, at: At, i: Instr) -> Got<()> {
        let v = self.get(at, i.a);
        let (count, mut shared) = match v {
            Value::Vec(l) => (l.count, l.shared),
            Value::Obj(o) => (o.count, o.shared),
            _ => return Ok(()),
        };
        if shared == 1 && self.holders(v, at) <= 1 {
            shared = 0;
            match v {
                Value::Vec(mut l) => l.shared = 0,
                Value::Obj(mut o) => o.shared = 0,
                _ => {}
            }
        }
        if i.b == 1 {
            pin(v, 0);
        }
        if count > 1 && shared == 0 && !planted("copy") {
            let new = self.copied(v, false)?;
            self.set(at, i.a, new);
        }
        Ok(())
    }

    /// A list or an object whole, and what it holds. What `Ref` gave is the same thing in the copy; `literal`: a list literal takes it
    pub(super) fn copied(&mut self, v: Value, literal: bool) -> Got<Value> {
        self.copy_deep(v, literal || self.pins, 0)
    }

    fn copy_deep(&mut self, v: Value, literal: bool, depth: u32) -> Got<Value> {
        if depth > DEEP {
            return self.fail(R4);
        }
        match v {
            Value::Vec(mut l) => {
                if l.shared != 0 {
                    if literal && depth > 0 {
                        l.shared = 2;
                    }
                    return Ok(v);
                }
                let mut new = List::room(l.items.len());
                (new.closure, new.map) = (l.closure, l.map);
                for x in &l.items {
                    let x = if x.counted() { self.copy_deep(*x, literal, depth + 1)? } else { *x };
                    new.push(x);
                }
                Ok(Value::Vec(new))
            }
            Value::Obj(mut o) => {
                if o.shared != 0 {
                    if literal && depth > 0 {
                        o.shared = 2;
                    }
                    return Ok(v);
                }
                let mut new = Obj { slots: Vec::with_capacity(o.slots.len()), class: o.class, record: o.record, ..Obj::default() };
                for x in &o.slots {
                    let x = self.copy_deep(*x, literal, depth + 1)?;
                    keep(x);
                    new.slots.push(x);
                }
                if let Some(x) = o.extra
                    && let Value::Vec(x) = self.copy_deep(Value::Vec(x), literal, depth + 1)?
                {
                    keep(Value::Vec(x));
                    new.extra = Some(x);
                }
                Ok(Value::Obj(P::new(new)))
            }
            v => Ok(v),
        }
    }
}

/// the item at `n` is another one from now on
fn put_item(mut l: P<List>, n: usize, v: Value) {
    map::moved(&mut l, n);
    keep(v);
    release(std::mem::replace(&mut l.items[n], v));
}

/// What `Ref` gave and a list literal holds stays one thing for good
fn pin(v: Value, depth: u32) {
    if depth > DEEP {
        return;
    }
    let items = match v {
        Value::Vec(mut l) if depth > 0 && l.shared != 0 => return l.shared = 2,
        Value::Obj(mut o) if depth > 0 && o.shared != 0 => return o.shared = 2,
        Value::Vec(l) => l.items.clone(),
        Value::Obj(o) => o.slots.clone(),
        _ => return,
    };
    items.into_iter().filter(|x| x.counted()).for_each(|x| pin(x, depth + 1));
}
