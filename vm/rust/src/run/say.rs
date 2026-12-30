//! What a program prints: the output's buffer, and how each value is written by `see`, `print` and `?`.
use super::words::{low, type_article};
use super::{At, Instr, Machine, PRINTED};
use crate::decimal::{self, Dec};
use crate::number::{EXACT, float_text, places, write_int};
use crate::value::{Obj, P, Value};
use crate::words;
use std::io::Write;
use std::mem::ManuallyDrop;

/// maps one inside the other are written down to here
const DEEP: usize = 16;

/// the standard output or the error output as a file, whose bytes go out as they are
pub fn stream(error: bool) -> ManuallyDrop<std::fs::File> {
    #[cfg(windows)]
    {
        use std::os::windows::io::{FromRawHandle, RawHandle};
        // `std::io::stdout()` makes a list of its own before it says its handle, and this is also how the last words go out when no memory is left
        unsafe extern "system" {
            fn GetStdHandle(which: u32) -> RawHandle;
        }
        // SAFETY: the process holds this handle until it ends, and `ManuallyDrop` never closes it
        ManuallyDrop::new(unsafe { std::fs::File::from_raw_handle(GetStdHandle(if error { -12i32 } else { -11 } as u32)) })
    }
    #[cfg(not(windows))]
    {
        use std::os::fd::FromRawFd;
        // SAFETY: as above
        ManuallyDrop::new(unsafe { std::fs::File::from_raw_fd(if error { 2 } else { 1 }) })
    }
}

/// how a value is written: by Haro's rules, or as Ring writes it
#[derive(Clone, Copy, PartialEq, Eq)]
enum How {
    Haro,
    Ring,
}

impl Machine {
    pub(super) fn print(&mut self, t: &[u8]) {
        if self.out.len() + t.len() > PRINTED {
            self.flush();
        }
        self.out.extend_from_slice(t);
    }

    /// What was printed goes out, before anything else writes or waits. A reader that has gone is no error of the program's.
    pub(super) fn flush(&mut self) {
        if !self.out.is_empty() {
            let _ = stream(false).write_all(&self.out);
            self.out.clear();
        }
    }

    #[inline(never)]
    pub(super) fn say(&mut self, pc: u32, base: u32, i: Instr) {
        let v = self.get(At { pc, base, depth: 0 }, i.a);
        let mut t = std::mem::take(&mut self.out);
        let from = t.len();
        match v {
            Value::Str(s) => t.extend_from_slice(&s.bytes),
            Value::Int(n) => write_int(n, &mut t),
            v => self.write(v, if self.strict_at(pc) { How::Haro } else { How::Ring }, &mut t),
        }
        if i.c == 0 {
            t.push(b'\n');
        }
        self.out = t;
        if self.out.len() > PRINTED || self.out.len() - from > PRINTED / 2 {
            self.flush();
        }
    }

    pub(super) fn told(&self, v: Value, pc: u32) -> Vec<u8> {
        let mut t = vec![];
        match v {
            Value::Nil(_) => t.extend_from_slice(b"<nil>"),
            Value::Obj(_) => t.extend_from_slice(b"<object>"),
            Value::Vec(l) => t.extend(words!["<list of ", l.items.len(), ">"]),
            v => self.write(v, if self.strict_at(pc) { How::Haro } else { How::Ring }, &mut t),
        }
        t
    }

    fn write(&self, v: Value, how: How, t: &mut Vec<u8>) {
        match v {
            Value::Nil(_) => t.extend_from_slice(b"NULL"),
            Value::Int(n) => write_int(n, t),
            Value::Bool(b) if how == How::Haro => t.extend_from_slice(if b { b"true" } else { b"false" }),
            Value::Bool(b) => t.push(b'0' + u8::from(b)),
            Value::Dec { s, c } if how == How::Haro => decimal::write(Dec { c, s }, t),
            Value::Num(f) if how == How::Haro => float_text(f, t),
            Value::Dec { .. } | Value::Num(_) => self.ring_float(v.float().unwrap_or(0.0), t),
            Value::Str(s) => t.extend_from_slice(&s.bytes),
            Value::Dll(_) => t.extend_from_slice(b"[DLL]"),
            Value::Ptr(p) => t.extend(words![format!("{:016X}", self.pointer(p)).as_str(), "\n", self.pointer_kind(p), "\n0\n"]),
            Value::Vec(l) if l.map && how == How::Haro => self.write_inline(v, 0, t),
            Value::Vec(l) => self.write_items(&l.items, how, t),
            Value::Obj(o) => match (self.judged(v), o.slots.get(2)) {
                (Some(_), Some(Value::Str(s))) => t.extend_from_slice(&s.bytes),
                _ => self.write_attributes(o, how, t),
            },
        }
    }

    /// a float with the places the program asked for, `Decimals`; a whole one with none
    fn ring_float(&self, f: f64, t: &mut Vec<u8>) {
        if f == f.trunc() && f.abs() <= EXACT as f64 {
            write_int(f as i64, t);
        } else {
            places(f, self.decimals, 127, t);
        }
    }

    /// one item a line, the lists inside it item by item
    fn write_items(&self, items: &[Value], how: How, t: &mut Vec<u8>) {
        for v in items {
            match v {
                Value::Vec(l) => self.write_items(&l.items, how, t),
                Value::Obj(o) => self.write_attributes(*o, how, t),
                v => {
                    self.write(*v, how, t);
                    t.push(b'\n');
                }
            }
        }
    }

    fn write_attributes(&self, o: P<Obj>, how: How, t: &mut Vec<u8>) {
        self.grown(o);
        for (s, v) in o.slots.iter().enumerate() {
            t.extend(words![low(&self.attribute_name(o.class, s as u32)), ": "]);
            self.write_attribute(*v, how, t);
        }
        for pair in o.extra.iter().flat_map(|x| x.items.chunks_exact(2)) {
            if let Value::Str(name) = pair[0] {
                t.extend(words![name.bytes, ": "]);
            }
            self.write_attribute(pair[1], how, t);
        }
    }

    fn write_attribute(&self, v: Value, how: How, t: &mut Vec<u8>) {
        match v {
            Value::Vec(_) | Value::Ptr(_) => t.extend_from_slice(b"[This Attribute Contains A List]"),
            Value::Obj(_) => t.extend_from_slice(b"Object..."),
            Value::Nil(_) => {}
            v => self.write(v, how, t),
        }
        t.push(b'\n');
    }

    /// a map on one line, `["ada": 36]`
    pub(super) fn write_inline(&self, v: Value, depth: usize, t: &mut Vec<u8>) {
        match v {
            Value::Str(s) => t.extend(words!["\"", s.bytes, "\""]),
            Value::Int(_) | Value::Dec { .. } | Value::Num(_) | Value::Bool(_) => self.write(v, How::Haro, t),
            Value::Vec(_) if depth > DEEP => t.extend_from_slice(b"[...]"),
            Value::Vec(l) => {
                t.push(b'[');
                if l.map && l.items.is_empty() {
                    t.push(b':');
                }
                for (i, v) in l.items.iter().enumerate() {
                    if i > 0 {
                        t.extend_from_slice(b", ");
                    }
                    match v {
                        Value::Vec(p) if l.map && p.items.len() > 1 => {
                            self.write_inline(p.items[0], depth + 1, t);
                            t.extend_from_slice(b": ");
                            self.write_inline(p.items[1], depth + 1, t);
                        }
                        v => self.write_inline(*v, depth + 1, t),
                    }
                }
                t.push(b']');
            }
            Value::Nil(_) => t.extend_from_slice(b"none"),
            v => t.extend_from_slice(type_article(v).as_bytes()),
        }
    }
}
