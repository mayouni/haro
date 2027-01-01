//! What a register holds: 16 bytes, a tag and one payload. An integer, a float, a boolean and a decimal are in the value itself; a text,
//! a vector and an object are counted things on the heap, and the count is kept by whoever stores the value (`keep`, `release`), not by
//! the value, so a copy of a register is a copy of 16 bytes.
use crate::decimal::{self, Dec};
use crate::plant::planted;
use std::ops::{Deref, DerefMut};
use std::ptr::NonNull;

/// A counted thing. It is read and written only while a register, a list, an object or a count taken by hand holds it, and that is what
/// makes each use of it sound: the machine never lets one go while an instruction still reads it.
pub struct P<T>(NonNull<T>);

impl<T> Clone for P<T> {
    fn clone(&self) -> P<T> {
        *self
    }
}
impl<T> Copy for P<T> {}
impl<T> PartialEq for P<T> {
    fn eq(&self, o: &P<T>) -> bool {
        self.0 == o.0
    }
}
impl<T> std::fmt::Debug for P<T> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{:p}", self.0)
    }
}

impl<T> P<T> {
    pub fn new(t: T) -> P<T> {
        P(NonNull::from(Box::leak(Box::new(t))))
    }

    pub fn address(self) -> usize {
        self.0.as_ptr() as usize
    }

    /// the thing at an address `address` gave
    pub fn at(address: usize) -> Option<P<T>> {
        NonNull::new(address as *mut T).map(P)
    }

    /// The thing itself, taken off the heap: nothing holds it any more
    fn take(self) -> Box<T> {
        // SAFETY: made by `new`, and its count has just come to zero
        unsafe { Box::from_raw(self.0.as_ptr()) }
    }
}

impl<T> Deref for P<T> {
    type Target = T;
    #[inline(always)]
    fn deref(&self) -> &T {
        // SAFETY: whoever reads it holds it (see `P`)
        unsafe { self.0.as_ref() }
    }
}
impl<T> DerefMut for P<T> {
    #[inline(always)]
    fn deref_mut(&mut self) -> &mut T {
        // SAFETY: as `deref`, and the machine is one thread that writes through one name at a time
        unsafe { self.0.as_mut() }
    }
}

#[derive(Clone, Copy, Debug)]
#[repr(u32)]
pub enum Value {
    /// nothing was assigned, or Haro's `none`
    Nil(Nothing),
    Int(i64),
    Num(f64),
    Str(P<Text>),
    Vec(P<List>),
    Obj(P<Obj>),
    Bool(bool),
    /// a decimal: its scale stands beside the tag, so the value stays 16 bytes
    Dec { s: u32, c: i64 },
    /// a library that was loaded
    Dll(i64),
    /// a file or another thing of the outside: its place in the machine's table of them
    Ptr(i64),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Nothing {
    /// no assignment ever ran
    Unset,
    /// `none`
    None,
}

pub const NIL: Value = Value::Nil(Nothing::Unset);
pub const NONE: Value = Value::Nil(Nothing::None);

const _: () = assert!(size_of::<Value>() == 16);

/// The count a constant starts with: no program reaches it, so a constant is never freed
pub const PINNED: u32 = 1 << 30;

#[derive(Debug, Default)]
pub struct Text {
    pub bytes: Vec<u8>,
    pub count: u32,
    pub outside: Outside,
    pub mark: Mark,
}

/// Where a text came from, when it is not the program's own (doc/DOORS.md, 3.7). It goes wherever the text goes, and no text loses it.
/// A whole word: as one byte it left three of the text's bytes unwritten, and each new text cost 5 ns more, a copy waiting for what it read across them.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
#[repr(u32)]
pub enum Outside {
    #[default]
    No,
    File,
    Line,
    Env,
    Input,
    Child,
    Folder,
    Web,
    Func,
}

impl Outside {
    /// the first of two marks that are one from now on
    #[inline(always)]
    pub fn or(self, other: Outside) -> Outside {
        if self == Outside::No { other } else { self }
    }

    /// itself, but for the source that a plant leaves out
    #[inline(always)]
    fn kept(self) -> Outside {
        const PLANTS: [&str; 9] = ["", "from-file", "from-line", "from-env", "from-input", "from-child", "from-folder", "from-web", "from-func"];
        if self != Outside::No && planted(PLANTS[self as usize]) { Outside::No } else { self }
    }

    pub fn said(self) -> &'static str {
        match self {
            Outside::No => "the program",
            Outside::File => "a file",
            Outside::Line => "the command line",
            Outside::Env => "the environment",
            Outside::Input => "the standard input",
            Outside::Child => "a program that was run",
            Outside::Folder => "a folder",
            Outside::Web => "a web request",
            Outside::Func => "a function declared unjudged",
        }
    }
}

/// What a text is beside its bytes
#[derive(Debug, Default, PartialEq)]
pub enum Mark {
    #[default]
    Plain,
    /// an error that was caught, and where it was raised
    Error(Box<Origin>),
    /// a value of the choice of this number, or the choice's own name
    Choice(u32),
    Head(u32),
}

#[derive(Clone, Debug)]
pub struct Origin {
    pub file: u16,
    pub line: u32,
    pub cause: Value,
    pub raised: bool,
    /// for an error that a `finally` holds: where it was raised, and the return addresses of the calls it left
    pub from: (u32, u32),
    pub via: Vec<u32>,
}

impl PartialEq for Origin {
    fn eq(&self, _: &Origin) -> bool {
        false
    }
}

#[derive(Debug, Default)]
pub struct List {
    pub items: Vec<Value>,
    pub count: u32,
    /// built as a function's value and what it captured
    pub closure: bool,
    /// read and written by key in `.haro` code
    pub map: bool,
    /// an item of a list that has an index, so its first item may be a key there
    pub keyed: bool,
    /// see `Obj::shared`
    pub shared: u8,
    pub index: Option<Box<Index>>,
}

/// Where each key of a list of pairs stands: open addressing, a slot holds a place plus one and 0 is empty
#[derive(Debug)]
pub struct Index {
    pub slots: Vec<u32>,
    /// how many items of the list it was asked to hold; those after them were added since
    pub count: u32,
    /// see `run::map`
    pub rekeyed: u32,
    /// an item was a list too short to be a pair, and may become one
    pub holes: bool,
}

#[derive(Debug, Default)]
pub struct Obj {
    pub slots: Vec<Value>,
    pub class: u16,
    /// 0: a second name takes a copy of it. 1: `Ref` gave it, so a second name is the same thing while two hold it. 2: a list literal
    /// holds what `Ref` gave, for good
    pub shared: u8,
    /// a record: one more than the number of its name; 0 for an object
    pub record: u16,
    pub count: u32,
    /// attributes that no class declares: a name, then its value
    pub extra: Option<P<List>>,
}

/// Takes one more count of what a value refers to
#[inline(always)]
pub fn keep(v: Value) {
    match v {
        Value::Str(mut t) => t.count += 1,
        Value::Vec(mut l) => l.count += 1,
        Value::Obj(mut o) => o.count += 1,
        _ => {}
    }
}

/// Gives a count back; what nothing holds any more is freed
#[inline(always)]
pub fn release(v: Value) {
    if v.counted() {
        release_counted(v);
    }
}

fn release_counted(v: Value) {
    match v {
        Value::Str(mut t) => {
            t.count = t.count.wrapping_sub(1);
            if t.count == 0
                && let Mark::Error(o) = t.take().mark
            {
                release(o.cause);
            }
        }
        Value::Vec(mut l) => {
            l.count = l.count.wrapping_sub(1);
            if l.count == 0 {
                free_list(l);
            } else if l.count == 1 && l.shared == 1 {
                l.shared = 0;
            }
        }
        Value::Obj(mut o) => {
            o.count = o.count.wrapping_sub(1);
            if o.count == 0 {
                free_object(o);
            } else if o.count == 1 && o.shared == 1 {
                o.shared = 0;
            }
        }
        _ => {}
    }
}

#[cold]
#[inline(never)]
pub fn release_cold(v: Value) {
    release_counted(v);
}

#[cold]
#[inline(never)]
fn free_list(l: P<List>) {
    for v in &l.take().items {
        release(*v);
    }
}

#[cold]
#[inline(never)]
fn free_object(o: P<Obj>) {
    let o = o.take();
    for v in &o.slots {
        release(*v);
    }
    if let Some(x) = o.extra {
        release(Value::Vec(x));
    }
}

impl From<Dec> for Value {
    #[inline(always)]
    fn from(d: Dec) -> Value {
        Value::Dec { s: d.s, c: d.c }
    }
}

impl List {
    /// a list nobody holds yet
    pub fn with(items: Vec<Value>) -> P<List> {
        P::new(List { items, ..List::default() })
    }

    pub fn room(n: usize) -> P<List> {
        List::with(Vec::with_capacity(if n == 0 { 8 } else { n }))
    }

    /// each text of a list that nothing else reads, marked
    pub fn mark_items(&mut self, outside: Outside) {
        for v in &mut self.items {
            let new = v.marked_within(outside, 1);
            let same = match (new, *v) {
                (Value::Str(a), Value::Str(b)) => a == b,
                (Value::Vec(a), Value::Vec(b)) => a == b,
                _ => true,
            };
            if !same {
                keep(new);
                release(std::mem::replace(v, new));
            }
        }
    }

    /// one more item, which the list holds from now on
    pub fn push(&mut self, v: Value) {
        keep(v);
        self.items.push(v);
    }
}

impl Value {
    /// a text nobody holds yet
    pub fn text(bytes: impl Into<Vec<u8>>) -> Value {
        Value::Str(P::new(Text { bytes: bytes.into(), ..Text::default() }))
    }

    /// a constant of the program: never freed
    pub fn pinned(bytes: impl Into<Vec<u8>>, mark: Mark) -> Value {
        Value::Str(P::new(Text { bytes: bytes.into(), count: PINNED, mark, ..Text::default() }))
    }

    /// a text nobody holds yet, that came from outside
    pub fn came(bytes: impl Into<Vec<u8>>, outside: Outside) -> Value {
        Value::Str(P::new(Text { bytes: bytes.into(), outside: outside.kept(), ..Text::default() }))
    }

    /// where a text came from; what is no text is the program's
    #[inline(always)]
    pub fn outside(self) -> Outside {
        if let Value::Str(t) = self { t.outside } else { Outside::No }
    }

    /// where the first text of a value that came from outside came from, in a list however deep
    pub fn outside_within(self) -> Outside {
        match self {
            Value::Str(t) => t.outside,
            Value::Vec(l) => l.items.iter().map(|v| v.outside_within()).find(|o| *o != Outside::No).unwrap_or_default(),
            _ => Outside::No,
        }
    }

    /// The value with each of its texts marked. What nobody holds yet is marked where it is; what is held, a constant or a list of the
    /// program's, stays as it was, and the answer is another.
    #[cold]
    #[inline(never)]
    pub fn marked(self, outside: Outside) -> Value {
        self.marked_within(outside.kept(), 0)
    }

    /// `own` is the count of a thing that nothing else holds
    fn marked_within(self, outside: Outside, own: u32) -> Value {
        if outside == Outside::No {
            return self;
        }
        match self {
            Value::Str(mut t) if t.outside == Outside::No && !self.is_choice() => {
                if t.count <= own {
                    t.outside = outside;
                    return self;
                }
                let mark = if let Mark::Error(o) = &t.mark {
                    keep(o.cause);
                    Mark::Error(o.clone())
                } else {
                    Mark::Plain
                };
                Value::Str(P::new(Text { bytes: t.bytes.clone(), count: 0, outside, mark }))
            }
            Value::Vec(l) if !l.closure => {
                let mut l = l;
                if l.count > own {
                    let mut new = List { closure: false, map: l.map, ..List::default() };
                    l.items.iter().for_each(|v| new.push(*v));
                    l = P::new(new);
                }
                l.mark_items(outside);
                Value::Vec(l)
            }
            v => v,
        }
    }

    /// whether it is one of the counted things
    #[inline(always)]
    pub fn counted(self) -> bool {
        matches!(self, Value::Str(_) | Value::Vec(_) | Value::Obj(_))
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

    /// any number as a float; a boolean is 1 or 0
    #[inline(always)]
    pub fn float(self) -> Option<f64> {
        match self {
            Value::Int(i) => Some(i as f64),
            Value::Num(f) => Some(f),
            Value::Bool(b) => Some(f64::from(u8::from(b))),
            Value::Dec { s, c } => Some(decimal::to_f64(Dec { c, s })),
            _ => None,
        }
    }

    /// The number as an integer, its part after the point left out; 0 for what is no number, which nobody asks
    #[inline]
    pub fn whole(self) -> i64 {
        match self {
            Value::Int(i) => i,
            Value::Bool(b) => i64::from(b),
            v => truncated(v.float().unwrap_or(0.0)),
        }
    }

    /// The bytes of a text; whoever asks holds the text for as long as it reads them (see `P`)
    #[inline(always)]
    pub fn bytes<'a>(self) -> Option<&'a [u8]> {
        // SAFETY: the text outlives the reading, by the rule above
        if let Value::Str(t) = self { Some(unsafe { &*std::ptr::from_ref::<[u8]>(&t.bytes) }) } else { None }
    }

    pub fn is_error(self) -> bool {
        matches!(self, Value::Str(t) if matches!(t.mark, Mark::Error(_)))
    }

    pub fn is_choice(self) -> bool {
        matches!(self, Value::Str(t) if matches!(t.mark, Mark::Choice(_) | Mark::Head(_)))
    }

    /// a boolean as `.ring` code reads it: 1 or 0
    #[inline(always)]
    pub fn unboolean(self) -> Value {
        if let Value::Bool(b) = self { Value::Int(i64::from(b)) } else { self }
    }
}

/// a float as an integer of 64 bits, its part after the point left out; past them the nearest one
pub fn truncated(f: f64) -> i64 {
    if f >= 9.2e18 {
        i64::MAX
    } else if f <= -9.2e18 {
        i64::MIN
    } else {
        f as i64
    }
}
