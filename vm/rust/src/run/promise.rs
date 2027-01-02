//! What a run holds of the promises on a header's line (D158), where the program's text did not say what would be met: a door opened by a text that
//! is run, or by a method that no one knew the object would answer; a file that turns out to be the standard input; an operator; a count.
use super::{At, Got, Machine};
use crate::builtin::Builtin as B;
use crate::{c, decimal};
use crate::op::Instr;
use crate::plant::planted;
use crate::promise::{self, DOOR_OF, DYNAMIC_LOAD, OWN, PROCESS, TOTAL, USES};
use crate::value::Value;
use crate::words;

const WAITS: &str = " waits for someone outside the program";
const FLOATS: &str = "a `for` that counts with a float may never reach its end";
const WRAPS: &str = "a `for` whose count passes 64 bits may never reach its end";
const GREW: &str = "the list of its `for` grew while it was turned over";

/// whether a count from `from` to `last` by `step` needs a number past 64 bits after its last turn: it would begin again from the other end
fn passes(from: i64, last: i64, step: i64) -> bool {
    let (from, last, by) = (i128::from(from), i128::from(last), i128::from(step));
    let way = (last - from) * by.signum();
    by != 0 && way >= 0 && i64::try_from(from + (way / by.abs() + 1) * by).is_err()
}

impl Machine {
    /// A built-in that opens a door or may wait, in a program that promises something: every function that is open now is asked.
    #[cold]
    #[inline(never)]
    pub(super) fn promised(&mut self, at: At, b: B, a: usize, argc: u8) -> Got<()> {
        // the standard input and outputs are no file of the program's
        let standard = match self.regs[a] {
            Value::Ptr(p) if argc > 0 && promise::on_a_file(b) => (0..3).find(|&i| self.pointer(p) == c::standard(i) as usize),
            _ => None,
        };
        let doors = if standard.is_some() && !planted("standard") { 0 } else { DOOR_OF[b as usize] };
        let waits = promise::waits(b) || promise::reads(b) && standard == Some(0);
        if doors == 0 && !waits {
            return Ok(());
        }
        let word = promise::word(b, self.strict_at(at.pc));
        self.every_open(at, doors, waits, &word)
    }

    /// the same of a function that no file declares
    #[cold]
    #[inline(never)]
    pub(super) fn promised_native(&mut self, at: At, name: i32) -> Got<()> {
        let name = self.name(name).to_vec();
        let low = name.to_ascii_lowercase();
        let doors = promise::native(&low).unwrap_or(DYNAMIC_LOAD);
        let word = promise::written(&name, self.strict_at(at.pc));
        self.every_open(at, doors, promise::native_waits(&low), &word)
    }

    fn every_open(&mut self, at: At, doors: u16, waits: bool, word: &[u8]) -> Got<()> {
        if planted("open-functions") {
            return Ok(());
        }
        let (mut pc, mut k, mut first) = (self.site(at.pc, at.depth), at.depth, true);
        loop {
            let f = self.function_at(pc);
            let says = self.functions.get(f as usize).map_or(0, |f| f.promise);
            if says & OWN != 0 {
                // Haro's own functions open no door of the program's, but for the one that starts a command it declared
                if first && doors & PROCESS == 0 && !planted("own-open") {
                    return Ok(());
                }
            } else {
                first = false;
                let more = doors & !says;
                if says & USES != 0 && more != 0 {
                    let (who, has) = (self.titled(f), promise::listed(says & promise::ALL));
                    return self.fail(words!["Error (DOOR_NOT_DECLARED) : `", who, "` uses ", has, ", and ", word, " needs ", promise::first(more)]);
                }
                if says & TOTAL != 0 && waits {
                    return self.may_not_end(f, &words![word, WAITS]);
                }
            }
            if k <= u32::from(self.alone) {
                return Ok(());
            }
            k -= 1;
            pc = self.site(self.frames[k as usize].back.saturating_sub(1), k);
        }
    }

    fn may_not_end(&mut self, f: u32, why: &[u8]) -> Got<()> {
        let who = self.titled(f);
        self.fail(words!["Error (MAY_NOT_END) : `", who, "` is total, and ", why])
    }

    /// The method that begins at `entry` is entered by what no line names: an operator, an attribute, a function given to an object. In a function
    /// that says it ends, it says so too, and it is not open already.
    #[cold]
    #[inline(never)]
    pub(super) fn total_enters(&mut self, at: At, entry: u32) -> Got<()> {
        let f = self.function_at(self.site(at.pc, at.depth));
        let says = |m: &Machine, f: u32| m.functions.get(f as usize).map_or(0, |f| f.promise);
        let g = self.function_at(entry);
        if says(self, f) & TOTAL == 0 || says(self, g) & OWN != 0 || planted("entered") {
            return Ok(());
        }
        if says(self, g) & TOTAL == 0 {
            let who = self.titled(g);
            return self.may_not_end(f, &words!["`", who, "` is not"]);
        }
        let open = |k: u32| self.function_at(self.site(self.frames[k as usize].back.saturating_sub(1), k)) == g;
        if (f == g || (u32::from(self.alone)..at.depth).any(open)) && !planted("entered-again") {
            let who = self.titled(g);
            return self.may_not_end(f, &words!["`", who, "` comes back to itself"]);
        }
        Ok(())
    }

    /// The turns of a loop in a function that says it ends: counted exactly, to an end inside 64 bits, over a list that does not grow
    pub(super) fn held_loop(&mut self, at: At, i: Instr) -> Got<()> {
        let (a, b) = (self.get(at, i.a), self.get(at, i.b));
        let why = match (i.d, a, b) {
            (2, Value::Int(now), Value::Int(then)) if now > then && !planted("grew") => GREW,
            (0 | 1, from, to) => {
                let step = if i.d == 1 { self.get(at, i.c) } else { Value::Int(1) };
                let float = |v: Value| matches!(v, Value::Num(_));
                if (float(from) || float(to) || float(step)) && !planted("float-count") {
                    FLOATS
                } else if let (Value::Int(from), Value::Int(step)) = (from, step)
                    && let Some(last) = to.exact().map(|d| if step < 0 { decimal::ceil(d) } else { decimal::floor(d) })
                    && passes(from, last, step)
                    && !planted("wraps")
                {
                    WRAPS
                } else {
                    return Ok(());
                }
            }
            _ => return Ok(()),
        };
        self.may_not_end(self.function_at(self.site(at.pc, at.depth)), why.as_bytes())
    }

    /// a function as a refusal names it: a method with its class
    pub(super) fn titled(&self, f: u32) -> Vec<u8> {
        let Some(f) = self.functions.get(f as usize) else { return vec![] };
        match f.owner.and_then(|o| self.classes.get(usize::from(o))) {
            Some(k) => words![&k.name[..], ".", &f.name[..]],
            None => f.name.clone(),
        }
    }
}
