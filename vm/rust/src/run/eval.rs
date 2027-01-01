//! `Eval`: a text compiled while the program runs, as if it stood where it is given, and run there.
use super::call::places;
use super::program::{NO_FN, constant};
use super::words::R4;
use super::{At, Got, Machine, NIL, NO_MASK, Raised, Span};
use crate::compile::eval::{Eval, Known, Refused, Running, compile};
use crate::compile::konst::{CHOICE, HEAD, Konst};
use crate::keep::Keep;
use crate::plant::planted;
use crate::value::{Mark, Value, keep, release};
use crate::words;
use std::collections::HashMap;

/// how many `Eval`s may stand one inside the other
const DEPTH: usize = 32;
/// the texts whose instructions are kept, and how many instructions they may be together
const TEXTS: usize = 8192;
const INSTRUCTIONS: usize = 1 << 20;

/// where an `Eval` that is open stands: its function, and the last register it writes
#[derive(Clone, Copy)]
struct Open {
    function: u32,
    high: u8,
}

/// a text compiled where it stands: its function, the class of its object, and whose rules read it
type Key = (u32, Option<u16>, bool, Vec<u8>);

/// What the `Eval`s of a run share.
#[derive(Default)]
pub(super) struct Evals {
    open: Vec<Open>,
    kept: HashMap<Key, (u32, u8)>,
    instructions: usize,
    keep_none: bool,
    /// the program's constants, for the choices among them
    consts: Vec<Konst<'static>>,
    classes: HashMap<Vec<u8>, u32>,
    globals: HashMap<Vec<u8>, u32>,
    ready: bool,
    /// how many of the machine's constants are the program's own, in a program that files join
    own: usize,
}

impl Evals {
    /// The program is another one from here on: no text is kept, and what the tables were made from is read again. The constants that texts
    /// brought, which nothing holds any more
    pub(super) fn forget(&mut self, consts: &mut Vec<Value>) -> Vec<Value> {
        self.kept.clear();
        self.instructions = 0;
        self.ready = false;
        self.consts.clear();
        consts.split_off(self.own.min(consts.len()))
    }

    /// how many constants are the program's own
    pub(super) fn after(&mut self, own: usize) {
        self.own = own;
    }
}

impl Running for Machine {
    fn has_attr(&self, class: u16, name: &[u8]) -> bool {
        self.known_name(name).is_some_and(|n| self.slot(class, n).is_some())
    }

    fn has_method(&self, class: u16, name: &[u8]) -> bool {
        self.known_name(name).is_some_and(|n| self.dispatch[(u32::from(class) * self.width + n) as usize] != 0)
    }

    fn has_func(&self, name: &[u8]) -> bool {
        self.function_places.as_ref().is_some_and(|f| f.contains_key(&name.to_ascii_lowercase()))
    }

    fn class(&self, name: &[u8]) -> Option<u16> {
        self.texts.classes.get(&name.to_ascii_lowercase()).map(|c| *c as u16)
    }

    fn name(&self, name: &[u8]) -> Option<u16> {
        self.known_name(name).map(|n| n as u16)
    }

    fn global(&self, name: &[u8]) -> Option<(usize, &[u8])> {
        let g = *self.texts.globals.get(&name.to_ascii_lowercase())? as usize;
        Some((g, &self.global_names[g]))
    }

    fn prologue(&self, class: u16) -> Option<(u8, u8, i32)> {
        let id = self.classes[usize::from(class)].prologue;
        let f = self.functions.get(id as usize)?;
        Some((u8::try_from(id).ok().filter(|f| *f < 64).unwrap_or(NO_MASK), f.frame, f.entry as i32))
    }
}

impl Machine {
    fn known_name(&self, name: &[u8]) -> Option<u32> {
        self.name_places.as_ref()?.get(&name.to_ascii_lowercase()).copied()
    }

    /// the tables that a text's names are looked for in, made once
    fn ready_for_texts(&mut self) {
        if self.texts.ready {
            return;
        }
        let konst = |v: &Value| match *v {
            Value::Str(t) => {
                let mark = match t.mark {
                    Mark::Choice(id) => CHOICE | id,
                    Mark::Head(id) => CHOICE | HEAD | id,
                    _ => 0,
                };
                Konst::Text(v.bytes().unwrap_or_default(), mark)
            }
            // no other constant is asked for
            _ => Konst::Bool(false),
        };
        self.texts.consts = self.consts.iter().map(konst).collect();
        self.texts.classes = places(self.classes.iter().map(|c| c.lower.bytes()));
        self.texts.globals = places(self.global_names.iter().map(|g| Some(&g[..])));
        self.texts.keep_none = std::env::var_os("HARO_EVAL_NOCACHE").is_some();
        let _ = (self.name_place(b"init"), self.function_named(b"init"));
        self.texts.ready = true;
    }

    #[inline(never)]
    pub(super) fn eval_builtin(&mut self, at: At, x: Value) -> Got<Value> {
        let Some(text) = x.bytes() else { return self.bad() };
        self.run_as_code(at, x.outside())?;
        self.evals.push((at.pc, at.depth));
        let r = self.eval(at, text);
        self.evals.pop();
        self.escaped = false;
        r
    }

    fn eval(&mut self, at: At, text: &'static [u8]) -> Got<Value> {
        self.ready_for_texts();
        if self.texts.open.len() >= DEPTH {
            return self.fail(R4);
        }
        // the function whose locals the text sees: the caller's, or that of the `Eval` whose text this one stands in
        let caller = self.of.get(at.pc as usize).copied().filter(|f| *f != NO_FN);
        let nested = caller.is_none();
        let (function, frame) = match (caller, self.texts.open.last()) {
            (Some(f), _) => (f, self.functions[f as usize].frame),
            (None, Some(outer)) => (outer.function, outer.high.saturating_add(1)),
            (None, None) => return self.fail("Error (E1) : eval: nested eval with no frame"),
        };
        let f = &self.functions[function as usize];
        // a method runs for the class of its object, which may be a child of the one that declares it
        let owner = f.owner.map(|own| if let Value::Obj(o) = self.regs[at.base as usize] { o.class } else { own });
        let haro = self.haro && self.strict_at(at.pc) && !planted("evalrules");
        let keeps = !self.texts.keep_none && !nested && self.texts.open.is_empty();
        let key = keeps.then(|| (function, owner, haro, text.to_vec()));
        if let Some(&(entry, high)) = key.as_ref().and_then(|k| self.texts.kept.get(k)) {
            return self.run_text(at, function, frame, entry, high);
        }
        let held = Keep::default();
        let locals: Vec<Known> = f.locals.iter().map(|l| Known { name: &l.name, reg: l.reg, boxed: l.boxed }).collect();
        let ev = Eval {
            running: self,
            owner,
            haro,
            is_main: function == self.main,
            frame,
            next_reg: frame,
            marks: None,
            konst: &self.texts.consts,
            konst_base: self.consts.len() as i32,
        };
        let compiled = compile(text, ev, &locals, held.keeper()).map(|c| {
            let consts: Vec<Value> = c.konst.iter().map(|k| if let Konst::Text(t, _) = k { Value::text(*t) } else { constant(k) }).collect();
            (c.code, consts, c.high)
        });
        drop(locals);
        let (code, consts, high) = match compiled {
            Ok(c) => c,
            Err(Refused::Syntax(report)) => {
                self.print(&report);
                self.eval_refused = true;
                return self.fail("Error (R42) : Error in eval() function");
            }
            Err(Refused::Statement(why, word)) => {
                let long = why.len() + word.len() + 16 > 512;
                let said = if long { words!["Error (E1) : eval: could not compile"] } else { words!["Error (E1) : ", why, " `", word, "`"] };
                return self.fail(said);
            }
        };
        let (from, first) = (self.code.len(), self.consts.len());
        for v in &consts {
            keep(*v);
        }
        self.consts.extend(consts);
        let n = code.len();
        self.code.extend(code.into_iter().map(|mut i| {
            if i.op.jumps() {
                i.d += from as i32;
            }
            i
        }));
        self.spans.push(Span { from: from as u32, to: self.code.len() as u32, haro });
        if let Some(k) = key.filter(|_| self.texts.kept.len() < TEXTS && self.texts.instructions + n <= INSTRUCTIONS) {
            self.texts.kept.insert(k, (from as u32, high));
            self.texts.instructions += n;
            return self.run_text(at, function, frame, from as u32, high);
        }
        let r = self.run_text(at, function, frame, from as u32, high);
        self.code.truncate(from);
        self.spans.pop();
        while self.consts.len() > first {
            if let Some(v) = self.consts.pop() {
                release(v);
            }
        }
        r
    }

    fn run_text(&mut self, at: At, function: u32, frame: u8, entry: u32, high: u8) -> Got<Value> {
        if at.base as usize + usize::from(high) + 16 >= super::REGISTERS {
            return self.fail("Error (E1) : eval: register overflow");
        }
        self.texts.open.push(Open { function, high });
        let floor = std::mem::replace(&mut self.floor, self.tries.len());
        // the caller's window holds the text's registers while it runs
        let call = (at.depth as usize).checked_sub(1);
        let size = call.map_or(0, |c| self.frames[c].size);
        if let Some(c) = call {
            self.frames[c].size = size.max(high.saturating_add(1));
        }
        let v = self.run(At { pc: entry, ..at });
        let escaped = self.escaped;
        let own = (at.base + u32::from(frame)) as usize..=(at.base + u32::from(high)) as usize;
        if escaped && !planted("lent") {
            // a call that the error left may have borrowed a place, and its registers stand among the text's own (HF-228)
            self.forget(at.base, at.depth, self.left);
            self.regs[own.clone()].fill(NIL);
        }
        if let Some(c) = call {
            self.frames[c].size = size;
        }
        self.floor = floor;
        self.texts.open.pop();
        if !escaped {
            // the answer stands in a register that is cleared below, and its count is given back when it has another place
            keep(v);
        }
        for r in own {
            release(std::mem::replace(&mut self.regs[r], NIL));
        }
        if escaped { Err(Raised) } else { Ok(v) }
    }
}
