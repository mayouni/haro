//! What the machine says when a program asks for what cannot be done: the messages that hold no value of the program's, and the words
//! that name a value's type.
use super::{Got, Machine, Raised};
use crate::plant::planted;
use crate::value::{List, Mark, P, Value};
use crate::words;

pub const R1: &str = "Error (R1) : Can't divide by zero";
pub const R2: &str = "Error (R2) : Array Access (Index out of range)";
pub const R4: &str = "Error (R4) : Stack Overflow";
pub const R7: &str = "Error (R7) : Can't assign to a string letter more than one character";
pub const R19: &str = "Error (R19) : Calling function with less number of parameters";
pub const R20: &str = "Error (R20) : Calling function with extra number of parameters";
pub const R21: &str = "Error (R21) : Using operator with values of incorrect type";
pub const R24: &str = "Error (R24) : Using uninitialized variable";
pub const R28: &str = "Error (R28) : Using bad data type as step value";
pub const R29: &str = "Error (R29) : Using bad data type in for loop";
pub const R35: &str = "Error (R35) : Can't create/open the file";
pub const R41: &str = "Error (R41) : Invalid numeric string";
pub const R50: &str = "Error (R50) : Object does not support operator overloading";
pub const R51: &str = "Error (R51) : Value Error";
pub const E7: &str = "\nError (E7) : Internal error in using sscanf() function!\n";
pub const NULLPTR: &str = "Error in parameter, NULL pointer!";
pub const WAIT_IN_EVAL: &str =
    "Error (WAIT_IN_EVAL) : a program in a page waits for its visitor in its own code, and this wait is in the text an Eval runs";
pub const BADPARAM: &str = "Bad parameter type!";
pub const BADVALUE: &str = "Bad parameter value!";
pub const BADRANGE: &str = "Bad parameters value, error in range!";
pub const DEC_INEXACT: &str = "Error (DECIMAL_INEXACT) : this quotient has no exact decimal -- round it, Divide(a, b, iPlaces), or divide floats, Float(a) / Float(b)";
pub const DEC_OVER: &str = "Error (DECIMAL_OVERFLOW) : the decimal leaves 64 bits of digits";
pub const INT_OVER: &str = "Error (INTEGER_OVERFLOW) : the integer leaves 64 bits";

/// the first 128 bytes of a name, in lowercase
pub fn low(name: &[u8]) -> Vec<u8> {
    name[..name.len().min(128)].to_ascii_lowercase()
}

/// a value's type in one word, as `a + b` is refused with it
pub fn type_word(v: Value) -> &'static str {
    match v {
        Value::Bool(_) => "boolean",
        Value::Int(_) => "integer",
        Value::Num(_) => "float",
        Value::Dec { .. } => "decimal",
        Value::Str(_) if v.is_choice() => "choice",
        Value::Str(_) => "text",
        Value::Vec(l) if l.closure => "function",
        Value::Vec(_) => "vector",
        Value::Obj(_) => "object",
        Value::Nil(_) => "none",
        Value::Dll(_) | Value::Ptr(_) => "handle",
    }
}

/// a value's type with its article
pub fn type_article(v: Value) -> &'static str {
    match v {
        Value::Bool(_) => "a boolean",
        Value::Int(_) => "an integer",
        Value::Num(_) => "a float",
        Value::Dec { .. } => "a decimal",
        Value::Str(_) if v.is_choice() => "a choice",
        Value::Str(_) => "a text",
        Value::Vec(l) if l.closure => "a function",
        Value::Vec(l) if l.map => "a map",
        Value::Vec(_) => "a vector",
        Value::Obj(o) if o.record != 0 => "a record",
        Value::Obj(_) => "an object",
        Value::Nil(_) => "none",
        Value::Dll(_) | Value::Ptr(_) => "a handle",
    }
}

/// whether a value is of the type its name's letter says
pub fn letter_holds(l: u8, v: Value) -> bool {
    match l {
        b'b' => matches!(v, Value::Bool(_)),
        b'i' => matches!(v, Value::Int(_)),
        b'n' => v.is_number(),
        b'd' => matches!(v, Value::Dec { .. }),
        b'f' => matches!(v, Value::Num(_)),
        b't' => matches!(v, Value::Str(t) if !matches!(t.mark, Mark::Choice(_) | Mark::Head(_))),
        b'v' => matches!(v, Value::Vec(l) if !l.closure && !l.map),
        b'm' => matches!(v, Value::Vec(l) if l.map),
        b'o' => matches!(v, Value::Obj(o) if o.record == 0),
        b'r' => matches!(v, Value::Obj(o) if o.record != 0),
        b'h' => matches!(v, Value::Ptr(_) | Value::Dll(_)),
        b'e' => v.is_error(),
        _ => true,
    }
}

pub fn letter_word(l: u8) -> &'static str {
    match l {
        b'b' => "a boolean",
        b'i' => "an integer",
        b'n' => "a number",
        b'd' => "a decimal",
        b'f' => "a float",
        b't' => "a text",
        b'v' => "a vector",
        b'o' => "an object",
        b'r' => "a record",
        b'm' => "a map",
        b'h' => "a handle",
        b'e' => "an error",
        b's' => "a sentence",
        _ => "a value",
    }
}

pub fn letter_plural(l: u8) -> &'static str {
    match l {
        b'b' => "booleans",
        b'i' => "integers",
        b'n' => "numbers",
        b'd' => "decimals",
        b'f' => "floats",
        b't' => "texts",
        b'v' => "vectors",
        b'o' => "objects",
        b'r' => "records",
        b'm' => "maps",
        b'h' => "handles",
        _ => "values",
    }
}

impl Machine {
    /// The instruction fails, and this is what it says
    #[cold]
    #[inline(never)]
    pub(super) fn fail<T>(&mut self, said: impl Into<Vec<u8>>) -> Got<T> {
        self.said = said.into();
        Err(Raised)
    }

    pub(super) fn bad<T>(&mut self) -> Got<T> {
        self.fail(BADPARAM)
    }

    /// a function that no file defines
    pub(super) fn r3<T>(&mut self, name: &[u8]) -> Got<T> {
        self.fail(words!["Error (R3) : Calling Function without definition: ", low(name)])
    }

    pub(super) fn r24<T>(&mut self, name: &[u8]) -> Got<T> {
        self.fail(words!["Error (R24) : Using uninitialized variable: ", low(name)])
    }

    pub(super) fn coerce<T>(&mut self, op: &str, x: Value, y: Value) -> Got<T> {
        let todo = if matches!(x, Value::Bool(_)) || matches!(y, Value::Bool(_)) { "a comparison, or string(b)" } else { "string(x) or number(x)" };
        self.fail(words!["Error (NO_COERCION) : ", type_word(x), " ", op, " ", type_word(y), " -- a value changes type only when asked: ", todo])
    }

    pub(super) fn mismatch<T>(&mut self, op: &str, x: Value, y: Value) -> Got<T> {
        self.fail(if matches!((x, y), (Value::Bool(_), Value::Bool(_))) {
            words!["Error (TYPE_MISMATCH) : boolean ", op, " boolean -- ", op, " orders numbers and texts"]
        } else {
            words!["Error (TYPE_MISMATCH) : ", type_word(x), " ", op, " ", type_word(y), " -- ", op, " compares two values of one type"]
        })
    }

    /// a float and an integer or a decimal in one operation
    pub(super) fn mixed<T>(&mut self, op: &str, x: Value, y: Value) -> Got<T> {
        let other = if matches!(x, Value::Num(_)) { y } else { x };
        let end = if matches!(other, Value::Dec { .. }) {
            " -- a decimal and a float do not mix; convert one: Float(d), or Decimal(f, iPlaces)"
        } else {
            " -- an integer and a float do not mix; convert one: Float(i)"
        };
        self.fail(words!["Error (NUMBER_MIX) : ", type_word(x), " ", op, " ", type_word(y), end])
    }

    /// a condition that is no boolean
    pub(super) fn condition<T>(&mut self, v: Value) -> Got<T> {
        let todo = match v {
            Value::Int(_) | Value::Num(_) => "x != 0",
            Value::Str(_) if v.is_choice() => "x = Direction.Up",
            Value::Str(_) => "x != \"\"",
            Value::Vec(_) => "len(x) > 0",
            _ => "a comparison",
        };
        self.fail(words!["Error (BOOLEAN_EXPECTED) : a condition takes a boolean, and this is ", type_article(v), " -- say what is meant: ", todo])
    }

    /// a number as its type and its digits: `the decimal 2.5`, `the float 0.5f`
    pub(super) fn number_said(&self, v: Value) -> Vec<u8> {
        if let Value::Num(f) = v {
            let mut t = words!["the float "];
            crate::number::float_text(f, &mut t);
            t.push(b'f');
            return t;
        }
        words!["the decimal ", self.num_text(v)]
    }

    /// a list asked at a place that is no integer
    pub(super) fn bad_index<T>(&mut self, pc: u32, i: Value) -> Got<T> {
        if !self.strict_at(pc) || !matches!(i, Value::Dec { .. } | Value::Num(_)) {
            return self.bad();
        }
        let n = match i {
            Value::Num(_) => words!["the float ", self.num_text(i), "f"],
            _ => self.number_said(i),
        };
        self.fail(words!["Error (INDEX_NOT_INTEGER) : a list is indexed by an integer, and this index is ", n, " -- Integer(x) when it is whole"])
    }

    pub(super) fn key_fault(&mut self, k: Value) -> Got<()> {
        if matches!(k, Value::Int(_)) || matches!(k, Value::Str(_)) && !k.is_choice() || planted("key") {
            return Ok(());
        }
        self.fail(words!["Error (KEY_TYPE) : a map's key is a text or an integer, and this is ", type_article(k)])
    }

    pub(super) fn twice<T>(&mut self, k: Value) -> Got<T> {
        let key = match k {
            Value::Int(i) => words![i],
            _ => words!["\"", k.bytes().unwrap_or_default(), "\""],
        };
        self.fail(words!["Error (DUPLICATE_KEY) : the map holds the key ", key, " once"])
    }

    // ---- choices

    /// The values of the choice whose name stands at `head` among the constants, and their name
    pub(super) fn choice_at(&self, head: usize) -> (&'static [u8], Vec<Value>) {
        let Some(&Value::Str(h)) = self.consts.get(head) else { return (b"?", Vec::new()) };
        let Mark::Head(id) = h.mark else { return (b"?", Vec::new()) };
        let its = self.consts[head + 1..].iter().copied().take_while(|v| matches!(v, Value::Str(t) if t.mark == Mark::Choice(id)));
        // a constant is never freed
        (Value::Str(h).bytes().unwrap_or(b"?"), its.collect())
    }

    /// the name of the choice a value is of
    pub(super) fn choice_name(&self, v: Value) -> &'static [u8] {
        let Value::Str(t) = v else { return b"?" };
        let Mark::Choice(id) = t.mark else { return b"?" };
        let head = self.consts.iter().find(|k| matches!(k, Value::Str(h) if h.mark == Mark::Head(id)));
        head.and_then(|h| h.bytes()).unwrap_or(b"?")
    }

    /// `Direction.Values()`, `Direction.Named(t)`, and what a parameter of a choice is given: `what` 2, 1 and 0
    pub(super) fn choice(&mut self, v: Value, what: u8, head: usize, param: usize, ring: bool) -> Got<Value> {
        let (name, values) = self.choice_at(head);
        let of = |v: Value| v.bytes().unwrap_or_default();
        match what {
            2 => {
                let mut out = List::room(values.len());
                values.iter().for_each(|v| out.push(*v));
                return Ok(Value::Vec(out));
            }
            1 => {
                if !matches!(v, Value::Str(_)) || v.is_choice() {
                    return self.fail(words!["Error (TYPE_MISMATCH) : ", name, ".Named takes a text, and is given ", type_article(v)]);
                }
                return Ok(values.iter().copied().find(|x| of(*x) == of(v)).unwrap_or(crate::value::NONE));
            }
            _ => {}
        }
        let given = self.consts.get(param).and_then(|k| k.bytes()).unwrap_or(b"?");
        if let Value::Str(t) = v {
            if v.is_choice() {
                let same = matches!((&t.mark, self.consts[head]), (Mark::Choice(a), Value::Str(h)) if h.mark == Mark::Head(*a));
                if same || planted("choice") {
                    return Ok(v);
                }
                let other = self.choice_name(v);
                return self.fail(words!["Error (CHOICE_OF_ANOTHER) : `", given, "` is of ", name, ", and is given a value of ", other]);
            }
            if ring {
                if let Some(x) = values.iter().copied().find(|x| of(*x).eq_ignore_ascii_case(of(v))) {
                    return Ok(x);
                }
                let all: Vec<&[u8]> = values.iter().map(|v| of(*v)).collect();
                return self.fail(words!["Error (CHOICE_UNKNOWN) : `", name, "` has no value ", of(v), " -- its values are ", all.join(&b", "[..])]);
            }
        }
        self.fail(words!["Error (CHOICE_EXPECTED) : `", given, "` is of ", name, ", and is given ", type_article(v)])
    }
}

/// a list as a value, for the places that build one
pub fn vector(items: Vec<Value>) -> Value {
    let l: P<List> = List::with(Vec::with_capacity(items.len().max(1)));
    let mut l = l;
    items.into_iter().for_each(|v| l.push(v));
    Value::Vec(l)
}
