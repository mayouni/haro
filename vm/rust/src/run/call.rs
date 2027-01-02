//! Calls: which function a value or a name is, the arguments put where the parameters are, and the methods that answer an operator.
use super::arith::equal;
use super::outside::NAMED_WHY;
use super::roots::ASKED_WHY;
use super::program::{Method, UNCHECKED};
use super::words::{R4, R19, R20, R50, low};
use super::{At, CALLS, Frame, Got, Machine, NO_MASK, Next, Operator, REGISTERS, Raise};
use crate::op::{Instr, Op};
use crate::plant::planted;
use crate::sig::{self, Sig};
use crate::value::{List, NIL, Value, release};
use crate::words;
use std::collections::HashMap;

/// what a closure's first item adds to its function's number
pub(super) const BIAS: i64 = crate::compile::CLOSURE_BIAS as i64;
const R32: &str = "Error (R32) : The CALL command expect a variable contains string";
/// the longest name that is looked for
const LONG: usize = 250;

/// the first place of each name, whatever its case
pub(super) fn places<'a>(names: impl Iterator<Item = Option<&'a [u8]>>) -> HashMap<Vec<u8>, u32> {
    let mut at = HashMap::new();
    for (i, n) in names.enumerate() {
        if let Some(n) = n.filter(|n| (1..=LONG).contains(&n.len())) {
            at.entry(n.to_ascii_lowercase()).or_insert(i as u32);
        }
    }
    at
}

impl Machine {
    /// the function of a name, no method among them
    pub(super) fn function_named(&mut self, name: &[u8]) -> Option<u32> {
        if name.len() > LONG || !name.windows(2).any(|w| w == b"::") && name.contains(&b'.') {
            return None;
        }
        let functions = &self.functions;
        let all = self.function_places.get_or_insert_with(|| places(functions.iter().map(|f| f.owner.is_none().then_some(&f.name[..]))));
        all.get(&name.to_ascii_lowercase()).copied()
    }

    pub(super) fn name_place(&mut self, name: &[u8]) -> Option<u32> {
        let names = &self.names;
        let all = self.name_places.get_or_insert_with(|| places(names.iter().map(|n| Some(&n[..]))));
        all.get(&name.to_ascii_lowercase()).copied()
    }

    /// a call by its name of a function that joined the program after the call was compiled
    #[inline(never)]
    pub(super) fn enter_late(&mut self, at: &mut At, i: Instr, f: u32) -> Next {
        let (params, own) = (self.late.params[f as usize], &self.functions[f as usize]);
        let (entry, size) = (own.entry, own.frame);
        if params != UNCHECKED && params != i.c && !planted("late-arity") {
            return self.raise(if i.c < params { R19 } else { R20 });
        }
        let f = Frame { kind: 1, ..self.frame(size, u8::try_from(f).ok().filter(|f| *f < 64).unwrap_or(NO_MASK)) };
        self.enter(at, at.base + u32::from(i.b), entry, f)
    }

    /// a name that is called and that the program does not declare: another file's, or a library's
    #[inline(never)]
    pub(super) fn answered_name(&mut self, name: i32) -> Got<()> {
        let (f, name) = self.late_function(name);
        if f.is_some() { Ok(()) } else { self.native_named(name) }
    }

    /// a call of a function by its number
    pub(super) fn enter_function(&mut self, at: &mut At, a: u8, f: u32) -> Next {
        let (entry, frame) = (self.functions[f as usize].entry, self.functions[f as usize].frame);
        let f = self.frame(frame, u8::try_from(f).ok().filter(|f| *f < 64).unwrap_or(NO_MASK));
        self.enter(at, at.base + u32::from(a), entry, f)
    }

    /// `call x(...)`: the function that a value names or is. Its arguments go where its window begins.
    pub(super) fn function_value(&mut self, at: At, i: Instr) -> Got<u32> {
        let v = self.get(at, i.a);
        let window = at.base + u32::from(i.a);
        let (f, first) = match v {
            Value::Str(t) => {
                self.names_a_function(at, t.outside)?;
                if t.bytes.eq_ignore_ascii_case(b"haronamed") && self.strict_at(at.pc) && !planted("own-place") {
                    return self.fail(words!["Error (HARO_OWN_PLACE) : ", NAMED_WHY]);
                }
                if t.bytes.eq_ignore_ascii_case(b"harostandsin") && self.strict_at(at.pc) && !planted("own-standin-late") {
                    return self.fail(words!["Error (HARO_OWN_STANDIN) : ", ASKED_WHY]);
                }
                let Some(f) = self.function_seen(&t.bytes, at.pc) else {
                    let name = low(&t.bytes);
                    return self.r3(&name);
                };
                for k in 0..u32::from(i.b) {
                    self.set_at(window + k, self.regs[(window + k + 1) as usize]);
                }
                self.set_at(window + u32::from(i.b), NIL);
                (f, window)
            }
            Value::Vec(l) => match l.items.first() {
                Some(Value::Int(n)) if *n >= BIAS && n - BIAS < self.functions.len() as i64 => ((n - BIAS) as u32, window + 1),
                _ => return self.fail(R32),
            },
            _ => return self.fail(R32),
        };
        let names = if i.d != 0 { Some(self.const_text(i.d - 1)) } else { None };
        let name = self.functions[f as usize].name.clone();
        self.fit(first, i.b, self.functions[f as usize].entry, names, &name)?;
        Ok(f)
    }

    /// The arguments of a call that the compiler could not place: each put where its parameter is, and the defaults of those not given
    fn fit(&mut self, first: u32, argc: u8, entry: u32, names: Option<&'static [u8]>, callee: &[u8]) -> Got<u8> {
        let word = |k: u32| self.code.get(entry.wrapping_sub(k) as usize).copied();
        let own = match (word(1), word(2)) {
            (Some(s), _) | (Some(Instr { op: Op::jmp, .. }), Some(s)) if s.op == Op::sig => Some(s.d),
            _ => None,
        };
        let Some(own) = own else {
            if names.is_none() {
                return Ok(argc);
            }
            let end = "` names no parameter to a caller: its arguments are given by position";
            return self.fail(words!["Error (UNKNOWN_NAMED_ARGUMENT) : `", callee, end]);
        };
        let s = Sig::read(self.const_text(own));
        let count = s.params.len();
        if names.is_none() && (!s.has_defaults() || usize::from(argc) >= count) || planted("fit") {
            return Ok(argc);
        }
        let placed = match sig::place(&s, usize::from(argc), names) {
            Ok(p) => p,
            Err(f) => {
                let said = words!["Error (", f.code, ") : ", f.words];
                let short = words!["Error (", f.code, ") : the call does not fit the function's parameters"];
                return self.fail(if said.len() > 256 { short } else { said });
            }
        };
        if first as usize + count + 64 > REGISTERS {
            return self.fail(R4);
        }
        let window = first as usize..first as usize + usize::from(argc);
        let given: Vec<Value> = self.regs[window].iter_mut().map(|r| std::mem::replace(r, NIL)).collect();
        for (p, from) in placed.iter().enumerate() {
            let v = match (from, s.params[p].default.unwrap_or_default()) {
                (Some(a), _) => given[*a],
                (None, [b'i', n @ ..]) => Value::Int(crate::compile::konst::int(n).unwrap_or(0)),
                (None, [b'k', n @ ..]) => {
                    let k = crate::compile::konst::int(n).and_then(|k| usize::try_from(k).ok()).unwrap_or(0);
                    self.consts.get(k).copied().unwrap_or(NIL)
                }
                (None, kind) => {
                    let mut l = List::room(8);
                    l.map = kind == b"m";
                    Value::Vec(l)
                }
            };
            self.set_at(first + p as u32, v);
        }
        given.into_iter().for_each(release);
        Ok(count as u8)
    }

    /// the arguments of a method that has a signature, or another number of parameters
    #[cold]
    #[inline(never)]
    pub(super) fn fit_method(&mut self, at: At, i: Instr, m: Method) -> Got<u8> {
        let names = if i.c != 0 { Some(self.const_text(self.instr(at.pc.wrapping_sub(1)).d)) } else { None };
        let name = self.name(i.d);
        let argc = self.fit(at.base + u32::from(i.a) + 1, i.b, m.entry, names, &name)?;
        if m.params != argc && m.params != UNCHECKED && !planted("arity") {
            return self.fail(if argc < m.params { R19 } else { R20 });
        }
        Ok(argc)
    }

    /// A function given to an object as a method, `AddMethod`: it has no first parameter for the object, so its arguments begin the window
    #[cold]
    #[inline(never)]
    pub(super) fn drop_receiver(&mut self, window: u32, argc: u8) {
        let from = window as usize;
        let receiver = self.regs[from];
        self.regs.copy_within(from + 1..=from + usize::from(argc), from);
        self.regs[from + usize::from(argc)] = NIL;
        release(receiver);
    }

    #[cold]
    #[inline(never)]
    pub(super) fn no_method(&mut self, name: i32) -> Next {
        self.said = words!["Error (R14) : Calling Method without definition: ", low(&self.name(name))];
        Raise
    }

    #[cold]
    #[inline(never)]
    pub(super) fn no_class(&mut self, name: i32) -> Next {
        self.said = words!["Error (R11) : Error in class name, class not found: ", low(&self.name(name))];
        Raise
    }

    // ---- operators

    #[cold]
    #[inline(never)]
    pub(super) fn ask_operator(&mut self, o: Operator) -> Next {
        self.asked = o;
        Next::Operator
    }

    fn method_of(&self, class: u16, name: u32) -> Option<Method> {
        let slot = *self.dispatch.get((u32::from(class) * self.width + name) as usize)?;
        self.methods.get((slot as usize).checked_sub(1)?).copied()
    }

    /// The method that reads or writes an attribute for the program, `GetName` or `SetName`; none inside the object itself, or its class
    pub(super) fn accessor(&self, v: Value, name: i32, write: bool, mode: u8, base: u32) -> Option<Method> {
        let Value::Obj(o) = v else { return None };
        let all = if write { &self.setters } else { &self.getters };
        let m = self.method_of(o.class, all.get(name as usize).copied().filter(|m| *m != super::program::NO_FN)?)?;
        if let Value::Obj(own) = self.regs[base as usize]
            && (mode == 2 && own == o || mode == 3 && own.class == o.class)
        {
            return None;
        }
        Some(m)
    }

    /// Ask an object the operator that `asked` holds. Where its method begins, or where the program goes on; None when it raises.
    #[cold]
    #[inline(never)]
    pub(super) fn operator(&mut self, at: At) -> Option<At> {
        let q = std::mem::take(&mut self.asked);
        let Value::Obj(o) = q.of else { return None };
        let i = self.instr(at.pc);
        let method = match q.method {
            Some((m, _)) => Some(m),
            None => self.name_place(b"operator").and_then(|n| self.method_of(o.class, n)),
        };
        let Some(m) = method else {
            // two objects are the same one, or not
            if !q.name.starts_with(['=', '!']) {
                self.said = R50.into();
                return None;
            }
            let t = equal(q.of, q.with, &|a, b| a == b) == q.name.starts_with('=');
            let mut to = At { pc: at.pc + 1, ..at };
            match q.kind {
                1 => self.set_plain(at, i.a, Value::Int(i64::from(t))),
                2 | 3 if t == (q.kind == 2) => {
                    to.pc = at.pc;
                    self.jump(&mut to, i.d);
                }
                _ => {}
            }
            return Some(to);
        };
        if self.contract_runs(q.name, m.entry) || self.promises && self.total_enters(at, m.entry).is_err() {
            return None;
        }
        let size = if at.depth > 0 { u32::from(self.frames[at.depth as usize - 1].size) } else { 64 };
        let window = at.base + size;
        if at.depth as usize >= CALLS || window as usize + 64 > REGISTERS {
            self.said = R4.into();
            return None;
        }
        match q.method {
            None => {
                self.set_at(window, q.of);
                self.set_at(window + 1, Value::text(q.name));
                self.set_at(window + 2, q.with);
            }
            Some((_, true)) if m.shift => self.set_at(window, q.with),
            Some((_, write)) => {
                self.set_at(window, q.of);
                if write {
                    self.set_at(window + 1, q.with);
                }
            }
        }
        let mut to = at;
        let f = Frame { kind: q.kind, ..self.frame(m.frame, m.mask) };
        (self.enter(&mut to, window, m.entry, f) == Next::Go).then_some(to)
    }

    /// The answer of an operator's method goes where the instruction that asked wanted it
    #[cold]
    #[inline(never)]
    pub(super) fn answered(&mut self, at: &mut At, window: u32, kind: u8) -> Next {
        let v = std::mem::replace(&mut self.regs[window as usize], NIL);
        let i = self.instr(at.pc - 1);
        if kind == 1 {
            let old = self.get(*at, i.a);
            self.put(*at, i.a, v);
            release(old);
            return Next::Go;
        }
        let t = self.truthy(v);
        release(v);
        if matches!(kind, 2 | 3) && t == (kind == 2) {
            at.pc -= 1;
            return self.jump(at, i.d);
        }
        Next::Go
    }
}
