//! The built-ins that search a list, sort it or make one, and those of a map.
use super::object::extra_at;
use super::sort::sort;
use super::words::{BADRANGE, type_article, vector};
use super::{Got, Machine};
use crate::builtin::Builtin as B;
use crate::memory;
use crate::value::{List, Mark, P, Value};
use crate::words;

const R12: &str = "Error (R12) : Error in property name, property not found";

/// whether `Find` takes one value for the other: numbers by what they are, texts by their bytes, lists and objects when they are the same one
fn found(a: Value, b: Value) -> bool {
    match (a, b) {
        (Value::Bool(x), Value::Bool(y)) => x == y,
        (Value::Str(x), Value::Str(y)) => x.bytes == y.bytes,
        (Value::Vec(x), Value::Vec(y)) => match (x.items.first(), y.items.first()) {
            (Some(f), Some(g)) if x.closure && y.closure => found(*f, *g),
            _ => x == y,
        },
        (Value::Obj(x), Value::Obj(y)) => x == y,
        _ => a.is_number() && b.is_number() && a.float() == b.float(),
    }
}

/// the choice a value is one of
fn choice(v: Value) -> Option<(bool, u32)> {
    match v {
        Value::Str(t) => match t.mark {
            Mark::Choice(id) => Some((false, id)),
            Mark::Head(id) => Some((true, id)),
            _ => None,
        },
        _ => None,
    }
}

/// what stands in a column of a row; the value itself when no column is asked
fn column(v: Value, col: i64) -> Option<Value> {
    if let Value::Vec(l) = v { l.items.get(usize::try_from(col.checked_sub(1)?).ok()?).copied() } else { None }
}

fn less(a: Value, b: Value) -> bool {
    match (a, b) {
        (Value::Str(x), Value::Str(y)) => x.bytes < y.bytes,
        _ if a.is_number() && b.is_number() => a.float() < b.float(),
        _ => a.is_number() && b.bytes().is_some(),
    }
}

impl Machine {
    #[inline(never)]
    pub(super) fn list_builtin(&mut self, pc: u32, b: B, [x, y, z, w]: [Value; 4]) -> Got<Value> {
        match b {
            B::mapof1 | B::keys1 | B::values1 | B::haskey2 => return self.map_builtin(b, x, y),
            B::list1 | B::newlist1 => return self.new_list(x, None),
            B::list2d | B::newlist2d => return self.new_list(x, Some(y)),
            B::reverse => {
                if let Some(t) = x.bytes() {
                    return Ok(Value::text(t.iter().rev().copied().collect::<Vec<u8>>()));
                }
            }
            _ => {}
        }
        let Value::Vec(l) = x else { return self.bad() };
        // a column that is no number is none
        let col = |v: Value| if v.is_number() { v.whole() } else { 0 };
        let strict = self.strict_at(pc);
        let plain = |v: Value| if strict { v } else { v.unboolean() };
        match b {
            B::find2 | B::find3 => {
                let is = |v: &Value| (!strict || choice(*v) == choice(y)) && found(plain(*v), plain(y));
                let at = match b {
                    B::find2 => l.items.iter().position(is),
                    _ => l.items.iter().position(|row| column(*row, col(z)).is_some_and(|v| is(&v))),
                };
                Ok(Value::Int(at.map_or(0, |p| p as i64 + 1)))
            }
            B::find4 => self.find_attribute(l, y, z, w),
            B::sort1 | B::sort2 => {
                let col = if b == B::sort2 { col(y) } else { 0 };
                let mut items = self.copies(l.items.iter())?;
                let key = |v: &Value| plain(column(*v, col).unwrap_or(*v));
                sort(&mut items, |a, b| less(key(a), key(b)));
                Ok(vector(items))
            }
            B::reverse => Ok(vector(self.copies(l.items.iter().rev())?)),
            _ => self.lines(strict, l, b, y, z),
        }
    }

    fn copies<'a>(&mut self, items: impl Iterator<Item = &'a Value>) -> Got<Vec<Value>> {
        items.map(|v| self.copied(*v, false)).collect()
    }

    /// `Find(list, what, column, attribute)`: the first object whose attribute is `what`
    fn find_attribute(&mut self, l: P<List>, what: Value, col: Value, name: Value) -> Got<Value> {
        let Some(name) = name.bytes() else { return self.bad() };
        let sought = what.is_number() || matches!(what, Value::Str(_) | Value::Vec(_) | Value::Obj(_));
        if !sought || !col.is_number() || col.float().is_none_or(|c| c.is_nan() || c < 0.0) {
            return self.bad();
        }
        let col = col.whole();
        if col <= 0 {
            return Ok(Value::Int(0));
        }
        for (i, item) in l.items.iter().enumerate() {
            let item = if col > 1 { column(*item, col) } else { Some(*item) };
            let Some(Value::Obj(o)) = item else { continue };
            let slot = self.name_place(name).and_then(|n| self.slot(o.class, n));
            if slot.is_some_and(|s| s as usize >= o.slots.len()) {
                self.grown(o);
            }
            let v = match (slot, extra_at(o, name), o.extra) {
                (Some(s), ..) => o.slots.get(s as usize).copied(),
                (None, Some(x), Some(e)) => e.items.get(x).copied(),
                _ => None,
            };
            let Some(v) = v else { return self.fail(R12) };
            let same = match (what, v) {
                (Value::Vec(x), Value::Vec(y)) => x == y,
                (Value::Vec(_), _) => false,
                _ => found(what, v),
            };
            if same {
                return Ok(Value::Int(i as i64 + 1));
            }
        }
        Ok(Value::Int(0))
    }

    /// `List2Str`: one item a line
    fn lines(&mut self, strict: bool, l: P<List>, b: B, from: Value, to: Value) -> Got<Value> {
        let len = l.items.len();
        let (mut first, mut last) = (1, len);
        if b != B::list2str1 {
            let Some(f) = from.float().filter(|_| from.is_number()) else { return self.bad() };
            if !(1.0..=len as f64).contains(&f) {
                return self.fail(BADRANGE);
            }
            first = f as usize;
        }
        if b == B::list2str3 {
            let Some(f) = to.float().filter(|_| to.is_number()) else { return self.bad() };
            if !(first as f64..=len as f64).contains(&f) {
                return self.fail(BADRANGE);
            }
            last = f as usize;
        }
        let mut out = Vec::new();
        for (i, v) in l.items[first - 1..last].iter().enumerate() {
            if i > 0 {
                out.push(b'\n');
            }
            match v {
                Value::Str(t) => out.extend_from_slice(&t.bytes),
                Value::Bool(t) if !strict => out.push(b'0' + u8::from(*t)),
                v if v.is_number() => out.extend(self.number_text(strict, *v)),
                _ => {}
            }
        }
        Ok(Value::text(out))
    }

    /// `List(n)`: n times 0; `List(n, m)`: n rows of m
    fn new_list(&mut self, rows: Value, columns: Option<Value>) -> Got<Value> {
        let number = |v: Value| v.float().filter(|_| v.is_number());
        let (Some(r), Some(c)) = (number(rows), columns.map_or(Some(1.0), number)) else { return self.bad() };
        if !(1.0..=1e9).contains(&r) || !(1.0..=1e9).contains(&c) || r * c > 1e9 {
            return self.fail(BADRANGE);
        }
        let Some(mut items) = memory::room(r as usize) else { return self.fail(BADRANGE) };
        items.resize(r as usize, Value::Int(0));
        if columns.is_some() {
            for v in &mut items {
                *v = vector(vec![Value::Int(0); c as usize]);
            }
        }
        Ok(vector(items))
    }

    fn map_builtin(&mut self, b: B, x: Value, k: Value) -> Got<Value> {
        let Value::Vec(l) = x else {
            return if b == B::mapof1 { self.bad() } else { self.no_map(x) };
        };
        if b == B::mapof1 {
            let mut m = List::room(l.items.len() / 2);
            m.map = true;
            for pair in l.items.chunks_exact(2) {
                if self.map_has(m, pair[0])? {
                    return self.twice(pair[0]);
                }
                self.map_write(m, pair[0], pair[1])?;
            }
            return Ok(Value::Vec(m));
        }
        if !l.map {
            return self.no_map(x);
        }
        match b {
            B::haskey2 => self.map_has(l, k).map(|h| Value::Int(i64::from(h))),
            _ => {
                let part = i64::from(b != B::keys1) + 1;
                Ok(vector(l.items.iter().filter_map(|p| column(*p, part)).collect()))
            }
        }
    }

    fn no_map(&mut self, x: Value) -> Got<Value> {
        self.fail(words!["Error (TYPE_LETTER) : a map is asked for, and this is ", type_article(x)])
    }
}
