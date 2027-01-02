//! An error: the `try` it lands in, what a program asks a caught one, and the report of one that nothing caught.
use super::words::R24;
use super::{At, Frame, Got, Line, Machine, NIL, Next, Raise};
use crate::builtin::Builtin;
use crate::compile::MAIN;
use crate::op::{Instr, Op};
use crate::plant::planted;
use crate::value::{Mark, Origin, Outside, P, Text, Value, keep, release};
use crate::words;

impl Machine {
    /// The instruction at `at` failed. Where the program goes on; None when an `Eval` stands between it and the `try`.
    #[cold]
    #[inline(never)]
    pub(super) fn raised(&mut self, at: At) -> Option<At> {
        #[cfg(feature = "plants")]
        crate::plant::seen("error", 0, || {
            let said = String::from_utf8_lossy(&self.said);
            said.trim_start().strip_prefix("Error (").and_then(|t| t.split(')').next()).unwrap_or("without a code").to_string()
        });
        let bare = std::mem::take(&mut self.bare);
        self.asking = self.asking && planted("clause-over");
        if self.spent && !planted("spent") {
            self.tries.truncate(self.floor);
        }
        if self.tries.len() == self.floor {
            let further = self.raised_further();
            if further.unwrap_or(self.floor != 0) {
                (self.escaped, self.left) = (true, at);
                return None;
            }
            let said = std::mem::take(&mut self.said);
            if bare {
                self.print(&words!["Error: ", said, "\n"]);
                self.flush();
            } else {
                self.report(&said, at.pc, at.depth, false);
            }
            if further.is_some() {
                (self.escaped, self.left) = (true, at);
                return None;
            }
            self.ends(1);
        }
        let said = std::mem::take(&mut self.said);
        (self.native_failed, self.eval_refused) = (false, false);
        let outside = std::mem::take(&mut self.said_from);
        let outside = if planted("outside-error") { Outside::No } else { outside };
        let e = self.with_origin(Value::came(said, outside), at, false);
        Some(self.land(at, at, e))
    }

    /// `raise e` written by the program (b = 1), or by the compiler for what it refused. `d` names the register of the error that a
    /// `finally` held, and `c` = 1 that a `finally` lets the error it held go on: it is reported where it was raised.
    #[cold]
    #[inline(never)]
    pub(super) fn trap(&mut self, at: At, i: Instr) -> Option<At> {
        let mut e = self.get(at, i.a);
        if i.d > 0 {
            e = with_cause(e, self.get(at, (i.d - 1) as u8));
        }
        let raised = match e {
            Value::Str(t) => if let Mark::Error(o) = &t.mark { o.raised } else { i.b == 1 },
            _ => i.b == 1,
        };
        let from = if i.c == 1 && !planted("held") { self.raised_at(at, e) } else { at };
        if self.tries.len() == self.floor {
            let said = e.bytes().unwrap_or(b"raised").to_vec();
            let further = self.raised_further();
            if further.unwrap_or(self.floor != 0) {
                (self.said, self.escaped, self.left) = (said, true, at);
                return None;
            }
            self.report(&said, from.pc, from.depth, raised);
            if further.is_some() {
                (self.escaped, self.left) = (true, at);
                return None;
            }
            self.ends(1);
        }
        let e = self.with_origin(e, at, i.b == 1);
        Some(self.land(at, from, e))
    }

    /// Where the error that a `finally` held was raised. The calls it left are put back above this one, where nothing runs, for the report
    /// or the next `finally` to read.
    fn raised_at(&mut self, at: At, e: Value) -> At {
        let Value::Str(t) = e else { return at };
        let Mark::Error(o) = &t.mark else { return at };
        for (k, &back) in o.via.iter().enumerate() {
            self.frames[at.depth as usize + k].back = back;
        }
        At { pc: o.from.0, depth: o.from.1, ..at }
    }

    /// The place an error was raised at, and the calls it leaves, kept in it by the `finally` it lands in
    fn hold(&self, e: Value, from: At, to: u32) {
        let via = (to..from.depth).map(|k| self.site(self.frames[k as usize].back.saturating_sub(1), k) + 1).collect();
        if let Value::Str(mut t) = e
            && let Mark::Error(o) = &mut t.mark
        {
            (o.from, o.via) = ((self.site(from.pc, from.depth), from.depth), via);
        }
    }

    fn land(&mut self, at: At, from: At, e: Value) -> At {
        // `raised` and `trap` asked that one is open
        let Some(t) = self.tries.pop() else { return at };
        if t.holds {
            self.hold(e, from, t.depth);
        }
        self.forget(t.base, t.depth, at);
        let to = At { pc: t.catch, base: t.base, depth: t.depth };
        self.set(to, t.reg, e);
        keep(e);
        release(std::mem::replace(&mut self.last_caught, e));
        to
    }

    /// The registers of the calls that the error leaves are empty again. What they held is not given back: one of them may be a borrow.
    pub(super) fn forget(&mut self, base: u32, depth: u32, at: At) {
        let of = |k: u32| self.frames[k as usize];
        let own = |k: u32| if k + 1 < at.depth { of(k + 1).base } else { at.base };
        let top = base + if depth > 0 { u32::from(of(depth - 1).size) } else { 0 };
        let high = (depth..at.depth).map(|k| own(k) + u32::from(of(k).size)).fold(top, u32::max);
        let low = if depth < at.depth { top.min(own(depth)) } else { top };
        if planted("forget") {
            return;
        }
        let end = (high as usize).min(self.regs.len());
        if (low as usize) < end {
            self.regs[low as usize..end].fill(NIL);
        }
    }

    /// A text that is an error from now on, and knows where it was raised; an error, or what is no text, as it is
    fn with_origin(&self, e: Value, at: At, raised: bool) -> Value {
        let Value::Str(t) = e else { return e };
        if e.is_error() {
            return e;
        }
        let pc = self.site(at.pc, at.depth);
        let mark = Mark::Error(Box::new(Origin { file: self.file(pc), line: self.row(pc, at.depth), cause: NIL, raised, from: (0, 0), via: vec![] }));
        if t.count == 0 {
            let mut t = t;
            t.mark = mark;
            return e;
        }
        Value::Str(P::new(Text { bytes: t.bytes.clone(), count: 0, outside: t.outside, mark }))
    }

    // ---- where an instruction stands

    /// the instruction of the program that an instruction of an `Eval`'s text runs for
    pub(super) fn site(&self, pc: u32, depth: u32) -> u32 {
        let mut pc = pc;
        for &(from, open) in self.evals.iter().rev() {
            if (pc as usize) < self.rows.len() {
                break;
            }
            if open == depth {
                pc = from;
            }
        }
        pc
    }

    /// The line of an instruction: its own, or the one that a jump out of a block carried
    pub(super) fn row(&self, pc: u32, depth: u32) -> u32 {
        let row = self.rows.get(pc as usize).copied().unwrap_or(0);
        match self.lines.get(depth as usize) {
            Some(Line { line, lo, hi, srow }) if *line != 0 && (*lo..*hi).contains(&pc) && row == *srow => *line,
            _ => row,
        }
    }

    pub(super) fn file(&self, pc: u32) -> u16 {
        self.files.get(pc as usize).copied().unwrap_or(0)
    }

    pub(super) fn file_name(&self, f: u16) -> Vec<u8> {
        self.file_names.get(usize::from(f)).cloned().unwrap_or_else(|| b"?".to_vec())
    }

    pub(super) fn function_at(&self, pc: u32) -> u32 {
        self.of.get(pc as usize).copied().unwrap_or(self.main)
    }

    // ---- the report

    /// the built-in that the instruction calls, as a report names it
    fn built_in_at(&self, pc: u32) -> Option<Vec<u8>> {
        let i = self.code.get(pc as usize)?;
        let word = match i.op {
            Op::ncall if self.native_failed => return Some(super::words::low(&self.name(i.d))),
            Op::bcall => match Builtin::ALL.get(usize::try_from(i.d).ok()?)? {
                Builtin::eval => return self.eval_refused.then(|| b"eval".to_vec()),
                b => return b.reported().map(|n| n.as_bytes().to_vec()),
            },
            Op::vdel => "del",
            Op::vins => "insert",
            Op::clsname if i.c == 1 => "parentclassname",
            Op::clsname => "classname",
            Op::substr2d | Op::sfind => "substr",
            Op::vpush if i.d == 1 => "add",
            Op::dlen if i.d == 1 => "len",
            _ => return None,
        };
        Some(word.as_bytes().to_vec())
    }

    /// What a program that ends by an error prints: the line and the words, then each call that was open
    pub(super) fn report(&mut self, said: &[u8], from: u32, depth: u32, raised: bool) {
        if self.rows.is_empty() || self.of.is_empty() {
            self.print(&words!["Error: ", said, "\n"]);
            self.flush();
            return;
        }
        let pc = self.site(from, depth);
        let mut out = words!["\nLine ", self.row(pc, depth), " ", said, " \n"];
        if raised {
            out.extend_from_slice(b"In raise() ");
        } else if let Some(b) = self.built_in_at(from) {
            out.extend(words!["In ", b, "() "]);
        }
        let mut f = self.function_at(pc);
        if self.is_top(f) {
            out.extend(words!["in file ", self.file_name(self.file(pc)), " "]);
        } else {
            self.name_function(f, self.file(pc), &mut out);
            // `haro call` asked for the function, and no line of the program
            for k in (u32::from(self.alone)..depth).rev() {
                let call = self.site(self.frames[k as usize].back.saturating_sub(1), k);
                out.extend(words!["\nCalled from line ", self.row(call, k), " "]);
                f = self.function_at(call);
                if self.is_top(f) {
                    out.extend(words!["in file ", self.file_name(self.file(call)), " "]);
                    break;
                }
                self.name_function(f, self.file(call), &mut out);
            }
        }
        self.print(&out);
        self.flush();
    }

    fn is_top(&self, f: u32) -> bool {
        f == self.main || self.functions.get(f as usize).is_none_or(|f| f.name == MAIN && !planted("librarytop"))
    }

    fn name_function(&self, f: u32, file: u16, out: &mut Vec<u8>) {
        let f = &self.functions[f as usize];
        let what = if f.owner.is_some() { "method " } else { "function " };
        out.extend(words!["In ", what, super::words::low(&f.name), "() in file ", self.file_name(file), "\n"]);
    }

    // ---- what a caught error answers

    /// `e.Message()`, `e.Code()`, `e.Span()` and `e.Cause()`: a call of a method on what is no object
    #[cold]
    #[inline(never)]
    pub(super) fn call_error(&mut self, window: u32, i: Instr) -> Next {
        let v = self.regs[window as usize];
        let answer = match v {
            Value::Str(t) if i.b == 0 => match &t.mark {
                Mark::Error(o) => self.error_answer(&t.bytes, o, &self.name(i.d).to_ascii_lowercase()).map(|v| v.marked(if planted("outside-message") { Outside::No } else { t.outside })),
                _ => None,
            },
            _ => None,
        };
        match answer {
            Some(v) => {
                self.set_at(window, v);
                Next::Go
            }
            None => {
                let _: Got<()> = self.bad();
                Raise
            }
        }
    }

    fn error_answer(&self, said: &[u8], o: &Origin, name: &[u8]) -> Option<Value> {
        Some(match name {
            b"message" => Value::text(said),
            b"code" => {
                let code = said.strip_prefix(b"Error (").and_then(|t| t.split_at_checked(t.iter().position(|&b| b == b')')?));
                Value::text(code.map_or(&b""[..], |c| c.0))
            }
            b"span" => {
                let pair = |k: &str, v: Value| super::words::vector(vec![Value::text(k), v]);
                super::words::vector(vec![pair("file", Value::text(self.file_name(o.file))), pair("line", Value::Int(i64::from(o.line)))])
            }
            b"cause" if matches!(o.cause, Value::Nil(_)) => Value::text(""),
            b"cause" => o.cause,
            _ => return None,
        })
    }

    // ---- a name that has no value

    #[cold]
    #[inline(never)]
    pub(super) fn unset_local(&mut self, i: Instr) -> Next {
        let name = if i.c == 1 { self.const_text(i.d).to_vec() } else { self.name(i.d) };
        let _: Got<()> = self.r24(&name);
        Raise
    }

    #[cold]
    #[inline(never)]
    pub(super) fn global_borrow(&mut self, i: Instr) -> Next {
        if i.c != 1 {
            return self.raise(R24);
        }
        let name = self.global_name(i.d);
        let _: Got<()> = self.r24(&name);
        Raise
    }

    pub(super) fn global_name(&self, slot: i32) -> Vec<u8> {
        self.global_names.get(slot as usize).cloned().unwrap_or_else(|| b"?".to_vec())
    }

    /// a global that no statement gave a value: an attribute that `AddAttribute` gave the object, or an error
    #[cold]
    #[inline(never)]
    pub(super) fn global_unset(&mut self, base: u32, i: Instr) -> Next {
        let at = At { pc: 0, base, depth: 0 };
        let name = self.global_name(i.d);
        if i.c == 1
            && let Some(v) = self.own_extra(at, &name)
        {
            self.set(at, i.a, v);
            return Next::Go;
        }
        let _: Got<()> = self.r24(&name);
        Raise
    }

    /// a name that no declaration knows: `r24` in the program, `dvget` in an `Eval`'s text
    #[cold]
    #[inline(never)]
    pub(super) fn loose_name(&mut self, at: At, i: Instr) -> Got<Value> {
        let eval = i.op == Op::dvget;
        if !eval && i.d < 0 {
            return self.fail(R24);
        }
        let name = if eval { self.const_text(i.d).to_vec() } else { self.name(i.d) };
        if i.c & 1 != 0
            && let Some(v) = self.own_extra(at, &name)
        {
            return Ok(v);
        }
        let local = eval || i.c & 2 != 0;
        let found = local.then(|| self.loose_at(at.depth, &name)).flatten().or_else(|| self.loose_at(0, &name));
        match found {
            Some(k) => Ok(self.loose[k].value),
            None => self.r24(&name),
        }
    }

    fn loose_at(&self, depth: u32, name: &[u8]) -> Option<usize> {
        self.loose.iter().position(|l| l.depth == depth && l.name.eq_ignore_ascii_case(name))
    }

    pub(super) fn set_loose(&mut self, depth: u32, name: &[u8], v: Value) {
        keep(v);
        match self.loose_at(depth, name) {
            Some(k) => release(std::mem::replace(&mut self.loose[k].value, v)),
            None => self.loose.push(super::Loose { depth, name: name.to_ascii_lowercase(), value: v }),
        }
    }

    /// the names that the calls of this depth and deeper ones gave a value are gone
    pub(super) fn clear_loose(&mut self, depth: u32) {
        self.loose.retain(|l| {
            if l.depth >= depth {
                release(l.value);
            }
            l.depth < depth
        });
    }

    /// how many of a value's holders are names: what the windows of the open calls hold is not one, when it is no local
    pub(super) fn holders(&self, v: Value, at: At) -> u32 {
        let count = match v {
            Value::Vec(l) => l.count,
            Value::Obj(o) => o.count,
            _ => return 1,
        };
        let same = |x: Value| match (x, v) {
            (Value::Vec(a), Value::Vec(b)) => a == b,
            (Value::Obj(a), Value::Obj(b)) => a == b,
            _ => false,
        };
        let window = |k: u32| if k < at.depth { self.frames[k as usize].base } else { at.base };
        let mut n = count;
        for k in 0..at.depth {
            let Frame { size, .. } = self.frames[k as usize];
            let own = window(k + 1);
            let pc = if k + 1 < at.depth { self.frames[k as usize + 1].back.saturating_sub(1) } else { at.pc };
            let locals = self.of.get(pc as usize).and_then(|f| self.functions.get(*f as usize)).map_or(&[][..], |f| &f.locals);
            let mut size = u32::from(size);
            if k + 1 < at.depth {
                let next = window(k + 2);
                if next > own {
                    size = size.min(next - own);
                }
            }
            for r in 0..size {
                if same(self.regs[(own + r) as usize]) && !locals.iter().any(|l| u32::from(l.reg) == r) {
                    n = n.saturating_sub(1);
                }
            }
        }
        n
    }
}

/// An error raised while a `finally` held another one: the held one is its cause, unless it has one or the held one leads back to it
fn with_cause(new: Value, held: Value) -> Value {
    let (Value::Str(mut n), Value::Str(_)) = (new, held) else { return new };
    let Mark::Error(o) = &n.mark else { return new };
    if !matches!(o.cause, Value::Nil(_)) {
        return new;
    }
    let mut k = held;
    while let Value::Str(t) = k {
        let Mark::Error(o) = &t.mark else { break };
        if t == n {
            return new;
        }
        k = o.cause;
    }
    keep(held);
    if let Mark::Error(o) = &mut n.mark {
        o.cause = held;
    }
    new
}
