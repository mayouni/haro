//! A contract while it is asked (D62, D162): the conditions that only a clause writes, and the error of one that does not hold, which names the
//! clause, its line and the values it read. compile/contract.rs says what each number of the instruction `clause` means.
use super::words::type_article;
use super::{At, Got, Machine};
use crate::builtin::Builtin as B;
use crate::compile::contract::{ABSENT, BEGINS, BROKEN, CONTAINS, EMPTY, ENDS, NAME, NONEMPTY, PRESENT, SHOWN};
use crate::op::Instr;
use crate::plant::planted;
use crate::value::{Nothing, Outside, Value};
use crate::words;

/// how much of a text an error shows
const CUT: usize = 60;

impl Machine {
    /// Ask what the instruction says: whether the program goes on to the next one.
    #[cold]
    #[inline(never)]
    pub(super) fn clause(&mut self, at: At, i: Instr) -> Got<()> {
        let x = self.get(at, i.b);
        let yes = match i.c {
            BEGINS | ENDS => {
                self.asking = i.c == BEGINS;
                return Ok(());
            }
            BROKEN => return self.broken(at, i),
            CONTAINS => self.contains(at, x, self.get(at, i.d as u8))?,
            EMPTY | NONEMPTY => self.holds_nothing(x, i.c)? == (i.c == EMPTY),
            ABSENT | PRESENT => matches!(x, Value::Nil(_)) == (i.c == ABSENT),
            _ => false,
        };
        self.set_plain(at, i.a, Value::Bool(yes));
        Ok(())
    }

    fn not_asked<V>(&mut self, word: &str, asks: &str, v: Value) -> Got<V> {
        self.fail(words!["Error (TYPE_MISMATCH) : `", word, "` asks ", asks, ", and this is ", type_article(v)])
    }

    /// A vector contains a value when `Find` finds it, a text contains each text written in it.
    fn contains(&mut self, at: At, x: Value, y: Value) -> Got<bool> {
        match (x, y) {
            (Value::Vec(l), _) if !l.closure && !l.map => Ok(!matches!(self.list_builtin(at.pc, B::find2, [x, y, Value::Int(0), Value::Int(0)])?, Value::Int(0))),
            (Value::Str(t), Value::Str(part)) if !x.is_choice() && !y.is_choice() => {
                Ok(part.bytes.is_empty() || t.bytes.windows(part.bytes.len()).any(|w| w == &part.bytes[..]))
            }
            (Value::Str(_), _) if !x.is_choice() => self.not_asked("contains", "a text what text it contains", y),
            _ => self.not_asked("contains", "a vector or a text", x),
        }
    }

    fn holds_nothing(&mut self, x: Value, how: u8) -> Got<bool> {
        match x {
            Value::Vec(l) if !l.closure => Ok(l.items.is_empty()),
            Value::Str(t) if !x.is_choice() => Ok(t.bytes.is_empty()),
            _ => self.not_asked(if how == EMPTY { "empty" } else { "nonempty" }, "a vector, a map or a text", x),
        }
    }

    fn broken(&mut self, at: At, i: Instr) -> Got<()> {
        self.asking = false;
        let text = self.const_text(i.d);
        let mut parts = text.split(|b| *b == NAME);
        let said = parts.next().unwrap_or(b"");
        let (code, said) = match said.split_first() {
            Some((b'R', rest)) => ("CONTRACT_REQUIRES", rest),
            Some((b'E', rest)) => ("CONTRACT_ENSURES", rest),
            Some((_, rest)) => ("CONTRACT_INVARIANT", rest),
            None => ("CONTRACT", said),
        };
        let mut out = words!["Error (", code, ") : ", said];
        let (mut shown, mut from) = (0, Outside::No);
        for (k, name) in (0..i.b).zip(parts) {
            let v = self.get(at, i.a + k);
            // a name that the clause did not come to may have no value, and the item of an `all` that held is none to show
            if matches!(v, Value::Nil(Nothing::Unset)) || planted("clause-values") || shown == SHOWN {
                continue;
            }
            from = from.or(v.outside_within());
            out.extend(words![if shown == 0 { ", and " } else { ", " }, name, " is ", &self.as_shown(v)[..]]);
            shown += 1;
        }
        // what it says of a text that came from outside did too
        self.said_from = if planted("clause-outside") { Outside::No } else { from };
        self.fail(out)
    }

    /// A value as an error shows it: a number, a boolean and a choice as they print, a text in quotes, and of anything that holds others how many.
    fn as_shown(&self, v: Value) -> Vec<u8> {
        match v {
            Value::Bool(b) => words![if b { "true" } else { "false" }],
            Value::Str(t) if v.is_choice() => t.bytes.to_vec(),
            Value::Str(t) => {
                let all = &t.bytes[..];
                // a character is not cut in two
                let end = if all.len() > CUT { (0..=CUT).rev().find(|e| all[*e] & 0xC0 != 0x80).unwrap_or(CUT) } else { all.len() };
                let line: Vec<u8> = all[..end].iter().map(|b| if b.is_ascii_control() { b' ' } else { *b }).collect();
                if end < all.len() { words!["\"", line, "...\" (", all.len(), ")"] } else { words!["\"", line, "\""] }
            }
            Value::Vec(l) if !l.closure => words![type_article(v), " of ", l.items.len()],
            _ if v.is_number() => self.number_text(!planted("clause-float"), v),
            _ => words![type_article(v)],
        }
    }

    /// A method that a clause would run without naming it: an object's operator, or what reads an attribute for the program.
    pub(super) fn contract_runs(&mut self, name: &str, entry: u32) -> bool {
        if !self.asking || planted("clause-asking") {
            return false;
        }
        let who = self.titled(self.function_at(entry));
        let what = if name.is_empty() { words!["reading an attribute"] } else { words!["`", name, "`"] };
        self.said = words!["Error (CONTRACT_ASKS) : a contract runs no function of the program, and ", what, " here would run `", who, "`"];
        true
    }
}
