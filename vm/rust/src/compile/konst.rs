//! The constants of a program: each value once, a text by its letters, a choice's value beside the text of the same letters.
use super::Compiler;
use crate::decimal::{self, Dec};
use crate::plant::planted;
use crate::{number, numlit};
use std::borrow::Cow;

/// the mark of a choice's constants, with the choice's number under it
pub const CHOICE: u32 = 1 << 31;
/// the mark of the constant that holds the choice's name
pub const HEAD: u32 = 1 << 30;

#[derive(Clone, Copy, Debug)]
pub enum Konst<'t> {
    Int(i64),
    Num(f64),
    Bool(bool),
    Dec(Dec),
    Text(&'t [u8], u32),
}

impl<'t> Konst<'t> {
    pub fn text(&self) -> &'t [u8] {
        if let Konst::Text(t, _) = *self { t } else { b"" }
    }

    pub fn choice_mark(&self) -> u32 {
        if let Konst::Text(_, m) = *self { m } else { 0 }
    }

    /// Two constants of one key are one. 0.0 and -0.0 are, and a float that is no number is like no other.
    pub fn key(&self) -> Option<Key<'t>> {
        Some(match *self {
            Konst::Int(v) => Key::Number(1, v as u64, 0),
            Konst::Num(d) => Key::Number(2, (!d.is_nan()).then(|| (d + 0.0).to_bits())?, 0),
            Konst::Bool(b) => Key::Number(3, u64::from(b), 0),
            Konst::Dec(d) => Key::Number(4, d.c as u64, d.s),
            Konst::Text(t, _) => Key::Text(t),
        })
    }
}

/// what a constant is found by
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
pub enum Key<'t> {
    Number(u8, u64, u32),
    Text(&'t [u8]),
}

/// A literal number: small enough for an instruction to hold, or a constant.
#[derive(Clone, Copy, Debug)]
pub enum Is {
    Int(i32),
    At(i32),
}

/// the constant that holds a choice's name
pub fn choice_head(table: &[Konst], name: &[u8]) -> Option<u32> {
    table.iter().position(|k| k.choice_mark() & (CHOICE | HEAD) == CHOICE | HEAD && k.text() == name).map(|i| i as u32)
}

/// the values of a choice: the constants after its name
pub fn choice_values<'a, 't>(table: &'a [Konst<'t>], head: u32) -> &'a [Konst<'t>] {
    let after = &table[head as usize + 1..];
    let id = table[head as usize].choice_mark() & !HEAD;
    &after[..after.iter().take_while(|k| k.choice_mark() == id).count()]
}

fn word(t: &[u8]) -> &str {
    std::str::from_utf8(t).unwrap_or("")
}

pub fn int(t: &[u8]) -> Option<i64> {
    numlit::zig_int(word(t))
}

/// a number as D64 reads it: an exponent or a hex literal written out
pub fn plain(t: &[u8]) -> Cow<'_, [u8]> {
    match numlit::plain(word(t)) {
        Cow::Borrowed(t) => Cow::Borrowed(t.as_bytes()),
        Cow::Owned(t) => Cow::Owned(t.into_bytes()),
    }
}

/// the digits of a float literal, without its `f`
pub fn float_literal(t: &[u8]) -> Option<&[u8]> {
    match t {
        [b'0', b'x' | b'X', _, ..] => None,
        [digits @ .., b'f' | b'F'] if !digits.is_empty() => Some(digits),
        _ => None,
    }
}

impl<'t> Compiler<'t> {
    /// the number a constant is named by; an `Eval`'s begin after the program's
    fn numbered(&self, i: usize) -> i32 {
        i as i32 + self.eval.as_ref().map_or(0, |ev| ev.konst_base)
    }

    /// the place of the first constant like this one, which is put at the end when there is none
    fn first_like(&mut self, v: Konst<'t>) -> usize {
        for i in self.konst_read..self.konst.len() {
            if let Some(k) = self.konst[i].key() {
                self.konst_first.entry(k).or_insert(i as u32);
            }
        }
        self.konst_read = self.konst.len();
        if let Some(&i) = v.key().and_then(|k| self.konst_first.get(&k)) {
            return i as usize;
        }
        self.konst.push(v);
        self.konst.len() - 1
    }

    fn konst_value(&mut self, v: Konst<'t>) -> i32 {
        let i = self.first_like(v);
        self.numbered(i)
    }

    pub fn konst_bool(&mut self, b: bool) -> i32 {
        self.konst_value(Konst::Bool(b))
    }

    pub fn konst_int(&mut self, v: i64) -> i32 {
        self.konst_value(Konst::Int(v))
    }

    pub fn konst_num(&mut self, d: f64) -> i32 {
        self.konst_value(Konst::Num(d))
    }

    pub fn konst_dec(&mut self, d: Dec) -> i32 {
        self.konst_value(Konst::Dec(d))
    }

    /// a text as it is written, its quotes taken off
    pub fn konst_text(&mut self, raw: &'t [u8]) -> i32 {
        self.konst_bare(if let [b'"' | b'\'' | b'`', inside @ .., _] = raw { inside } else { raw })
    }

    pub fn konst_bare(&mut self, t: &'t [u8]) -> i32 {
        let next = self.konst.len() as i32;
        let i = *self.konst_map.entry(t).or_insert(next);
        if i == next {
            self.konst.push(Konst::Text(t, 0));
        }
        self.numbered(i as usize)
    }

    /// a text made for the program
    pub fn konst_made(&mut self, t: impl Into<Vec<u8>>) -> i32 {
        let t = self.keep.text(t);
        self.konst_bare(t)
    }

    /// `:name`: the first text of these letters, a choice's among them, without entering a new one in the index of texts
    pub fn konst_symbol(&mut self, raw: &'t [u8], keep_case: bool) -> i32 {
        let t = raw.strip_prefix(b":").unwrap_or(raw);
        let t = &t[t.iter().take_while(|b| matches!(b, b' ' | b'\t')).count()..];
        let t = if keep_case || !t.iter().any(u8::is_ascii_uppercase) { t } else { self.keep.text(t.to_ascii_lowercase()) };
        let i = self.first_like(Konst::Text(t, 0));
        self.numbered(i)
    }

    /// A text literal as the machine holds it: on Windows a line's end is one byte, but in an `Eval`.
    pub fn literal_text(&mut self, raw: &'t [u8]) -> &'t [u8] {
        if !cfg!(windows) || self.eval.is_some() || !raw.windows(2).any(|w| w == b"\r\n") {
            return raw;
        }
        let kept = (0..raw.len()).filter(|&i| !(raw[i] == b'\r' && raw.get(i + 1) == Some(&b'\n'))).map(|i| raw[i]).collect::<Vec<_>>();
        self.keep.text(kept)
    }

    /// A literal number: in a `.haro` file its type is what it is written as.
    pub fn konst_number(&mut self, digits: &[u8], neg: bool, haro: bool) -> Option<Is> {
        if !haro && numlit::is_exponent(word(digits)) {
            return None;
        }
        let t = if haro { plain(digits) } else { Cow::Borrowed(digits) };
        if let Some(v) = int(&t) {
            let v = if neg { -v } else { v };
            return Some(match i32::try_from(v) {
                Ok(v) => Is::Int(v),
                Err(_) if haro => Is::At(self.konst_int(v)),
                Err(_) => Is::At(self.konst_num(v as f64)),
            });
        }
        if haro {
            return self.haro_number(&t, neg).map(Is::At);
        }
        let d = number::parse_float(&t)?;
        Some(Is::At(self.konst_num(if neg { -d } else { d })))
    }

    /// a number that is no integer: a float by its `f`, else an exact decimal
    pub fn haro_number(&mut self, t: &[u8], neg: bool) -> Option<i32> {
        let float = if let [b'0', b'x' | b'X', _, ..] = t { Some(t) } else { float_literal(t) };
        if let Some(digits) = float {
            let d = number::parse_float(digits)?;
            return Some(self.konst_num(if neg { -d } else { d }));
        }
        let d = decimal::parse(t).ok()??;
        if planted("exact") {
            return Some(self.konst_num(decimal::to_f64(d)));
        }
        Some(self.konst_dec(Dec { c: if neg { -d.c } else { d.c }, s: d.s }))
    }
}
