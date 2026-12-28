//! What a register holds: 16 bytes, a tag and one payload. An integer, a float, a boolean and a decimal are in the value itself; a text,
//! a vector and an object are counted things on the heap, and the count is kept by whoever stores the value (`Machine::set`), not by
//! the value, so a copy of a register is a copy of 16 bytes.
use crate::decimal::Dec;
use std::ptr::NonNull;

#[derive(Clone, Copy, Debug)]
#[repr(u32)]
pub enum Value {
    /// nothing was assigned, or Haro's `none`
    Nil(Nothing),
    Int(i64),
    Num(f64),
    Str(NonNull<Text>),
    Vec(NonNull<List>),
    Bool(bool),
    /// a decimal: its scale stands beside the tag, so the value stays 16 bytes
    Dec { s: u32, c: i64 },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Nothing {
    /// no assignment ever ran
    Unset,
    /// `none`
    None,
}

const _: () = assert!(size_of::<Value>() == 16);

/// The count a constant starts with: no program reaches it, so a constant is never freed
pub const PINNED: u32 = 1 << 30;

#[derive(Debug)]
pub struct Text {
    pub bytes: Vec<u8>,
    pub count: u32,
}

#[derive(Debug)]
pub struct List {
    pub items: Vec<Value>,
    pub count: u32,
    /// built as a function's value and what it captured
    pub closure: bool,
    /// read and written by key in `.haro` code
    pub map: bool,
}

impl From<Dec> for Value {
    #[inline(always)]
    fn from(d: Dec) -> Value {
        Value::Dec { s: d.s, c: d.c }
    }
}

impl Value {
    pub fn text(bytes: &[u8], count: u32) -> Value {
        Value::Str(NonNull::from(Box::leak(Box::new(Text { bytes: bytes.to_vec(), count }))))
    }

    pub fn list(room: usize) -> Value {
        let items = Vec::with_capacity(if room == 0 { 8 } else { room });
        Value::Vec(NonNull::from(Box::leak(Box::new(List { items, count: 0, closure: false, map: false }))))
    }

    /// whether it is one of the counted things
    #[inline(always)]
    pub fn counted(self) -> bool {
        matches!(self, Value::Str(_) | Value::Vec(_))
    }

    #[inline(always)]
    pub fn is_number(self) -> bool {
        matches!(self, Value::Int(_) | Value::Num(_) | Value::Dec { .. })
    }

    /// an integer or a decimal, exactly
    #[inline(always)]
    pub fn exact(self) -> Option<Dec> {
        match self {
            Value::Int(c) => Some(Dec { c, s: 0 }),
            Value::Dec { s, c } => Some(Dec { c, s }),
            _ => None,
        }
    }

    /// any number as a float
    #[inline(always)]
    pub fn float(self) -> Option<f64> {
        match self {
            Value::Int(i) => Some(i as f64),
            Value::Num(f) => Some(f),
            Value::Dec { s, c } => Some(crate::decimal::to_f64(Dec { c, s })),
            _ => None,
        }
    }
}
