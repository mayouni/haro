//! What the files that join a running program bring to its machine. The compiler's thread makes an `Addition`, which holds nothing of the
//! compiler; the program's thread puts it at the end of each table, and can cut the last one off again.
use crate::order::InOrder;
use super::program::{Ask, Function, Method, NO_FN, Program, UNCHECKED, constant};
use super::reflect::Added;
use super::words::vector;
use super::{Machine, NIL};
use crate::compile::admit::{Joined, Marks, Start, internal};
use crate::compile::konst::Konst;
use crate::compile::Compiler;
use crate::kept::{In, Pack};
use crate::op::{Instr, Op};
use crate::plant::planted;
use crate::value::{Obj, P, Value, keep, release};
use std::collections::HashMap;

const NO_CLASS: u16 = u16::MAX;
/// the longest name that is looked for
const LONG: usize = 250;

/// A class of the program that these files define again: what changes in it, and in those that descend from it
struct Changed {
    class: u16,
    /// each new method, by the number of its name and its place among the methods these files bring
    own: Vec<(u32, u32)>,
    /// those that descend from it, and what their objects are asked now
    below: Vec<(u16, Vec<Ask>)>,
    slots: u32,
    attributes: Vec<(u32, u32)>,
    asks: Vec<Ask>,
    prologue: u32,
}

struct NewClass {
    name: Vec<u8>,
    /// the constant that is its name in lowercase
    lower: i32,
    parent: Option<u16>,
    slots: u32,
    attributes: Vec<(u32, u32)>,
    asks: Vec<Ask>,
    prologue: u32,
    own: Vec<(u32, u32)>,
}

pub struct Addition {
    /// how long each table of the program is before it
    pub before: Marks,
    /// it was given as code, under a name of its own
    pub coded: bool,
    pub entry: Option<u32>,
    pub functions_new: usize,
    pub functions_replaced: usize,
    pub statements: u32,
    pub stays: Option<&'static str>,
    code: Vec<Instr>,
    rows: Vec<u32>,
    files: Vec<u16>,
    of: Vec<u32>,
    file_names: Vec<Vec<u8>>,
    names: Vec<Vec<u8>>,
    global_names: Vec<Vec<u8>>,
    /// each constant as a kept file holds it
    consts: Vec<u8>,
    functions: Vec<Function>,
    /// how many arguments a call by its name gives each function, or `UNCHECKED`
    params: Vec<u8>,
    methods: Vec<Method>,
    changed: Vec<Changed>,
    /// a parent before its children
    classes: Vec<(u16, NewClass)>,
    gains: Vec<(u16, u32, Start)>,
    /// whether it writes, the number of an attribute's name, and that of its accessor's
    accessors: Vec<(bool, u32, u32)>,
    /// the function and the class that answer the number of a name, and the plain name that one of an app falls back to
    named_functions: Vec<(u32, u32)>,
    named_classes: Vec<(u32, u16)>,
    up: Vec<(u32, u32)>,
    /// the function that answers a name in lowercase
    by_letters: Vec<(Vec<u8>, u32)>,
    redirects: HashMap<i32, (u8, u8, i32)>,
    main: u32,
    haro: bool,
}

impl Addition {
    pub fn of(c: &mut Compiler, j: Joined, before: Marks, coded: bool) -> Addition {
        let (from, first) = (before.funcs, before.names as u32);
        // the last class of a name answers it: of a new name, and of a new class's
        let mut named_classes = vec![];
        for k in before.names..c.names.len() {
            named_classes.extend(c.find_class_plain(c.names[k]).map(|class| (k as u32, class)));
        }
        for x in before.classes..c.classes.len() {
            let name = c.classes[x].name;
            if let Some(&n) = c.name_map.get(&name.to_ascii_lowercase()) {
                named_classes.extend(c.find_class_plain(name).map(|class| (u32::from(n), class)));
            }
        }
        let c = &*c;
        let new = &c.funcs[from..];
        let names: Vec<Vec<u8>> = c.names[before.names..].iter().map(|n| n.to_vec()).collect();
        let number = |n: &[u8]| c.name_map.get(&n.to_ascii_lowercase()).map(|n| u32::from(*n));

        let mut consts = vec![];
        c.konst[before.konst..].iter().for_each(|k| k.put(&mut consts));

        let mut of = vec![NO_FN; c.code.len()];
        let end = j.body_end - j.start;
        let mut begins: Vec<(u32, u32)> = new.iter().zip(from as u32..).filter(|f| f.0.emitted).map(|(f, id)| (f.entry - j.start, id)).collect();
        begins.sort_unstable();
        for (k, &(at, id)) in begins.iter().enumerate() {
            let to = begins[k + 1..].iter().map(|b| b.0).find(|b| *b > at).unwrap_or(end);
            of[at as usize..to as usize].fill(id);
        }

        let mut methods = vec![];
        let mut own = |class: usize| -> Vec<(u32, u32)> {
            let of_these = c.classes[class].methods.iter().filter(|m| **m as usize >= from);
            of_these.map(|&m| (u32::from(c.funcs[m as usize].name_idx), { methods.push(Program::method(&c.funcs[m as usize])); methods.len() as u32 - 1 })).collect()
        };
        let mut changed = vec![];
        for class in c.replaced.iter().map(|r| r.cid) {
            let x = &c.classes[usize::from(class)];
            let descends = |d: &u16| *d != class && c.lineage(*d).any(|p| p == class);
            let below = (0..before.classes as u16).filter(descends).map(|d| (d, Program::asks(c, &c.classes[usize::from(d)]))).collect();
            let (slots, prologue) = (x.attrs.len() as u32, x.attrs_fn.unwrap_or(NO_FN));
            changed.push(Changed { class, own: own(usize::from(class)), below, slots, attributes: Program::attributes(c, x), asks: Program::asks(c, x), prologue });
        }
        let mut order: Vec<u16> = (before.classes as u16..c.classes.len() as u16).collect();
        order.in_order(|&k| c.lineage(k).take(c.classes.len()).count());
        let mut classes = vec![];
        for k in order {
            let x = &c.classes[usize::from(k)];
            classes.push((
                k,
                NewClass {
                    name: x.name.to_vec(),
                    lower: j.class_names[usize::from(k) - before.classes],
                    parent: x.parent,
                    slots: x.attrs.len() as u32,
                    attributes: Program::attributes(c, x),
                    asks: Program::asks(c, x),
                    prologue: x.attrs_fn.unwrap_or(NO_FN),
                    own: own(usize::from(k)),
                },
            ));
        }

        let mut accessors = vec![];
        let mut up = vec![];
        for (n, k) in names.iter().map(|n| n.to_ascii_lowercase()).zip(first..) {
            for (write, prefix) in [(false, b"get"), (true, b"set")] {
                accessors.extend(number(&[prefix, &n[..]].concat()).map(|by| (write, k, by)));
                let of = n.strip_prefix(prefix).filter(|of| !of.is_empty() && n.len() <= 256);
                accessors.extend(of.and_then(number).map(|of| (write, of, k)));
            }
            if let Some(at) = n.windows(2).rposition(|w| w == b"::").filter(|_| !internal(&n)) {
                up.extend(number(&n[at + 2..]).filter(|&j| j < k).map(|j| (k, j)));
            }
        }
        let mut named_functions = vec![];
        let mut by_letters = vec![];
        for &(f, by) in &j.answers {
            let f = &c.funcs[f as usize];
            if f.lambda_at.is_none() && !internal(f.name) {
                named_functions.push((u32::from(f.name_idx), by));
            }
            if (1..=LONG).contains(&f.name.len()) {
                by_letters.push((f.name.to_ascii_lowercase(), by));
            }
        }
        for &(public, target, class) in &j.exports {
            if class {
                named_classes.push((u32::from(public), target as u16));
            } else {
                named_functions.push((u32::from(public), target));
            }
        }
        let params = |f: &crate::compile::Func| {
            let counted = f.owner.is_none() && f.lambda_at.is_none() && !internal(f.name);
            u8::try_from(f.params.len()).ok().filter(|_| counted).unwrap_or(UNCHECKED)
        };
        Addition {
            before,
            coded,
            entry: j.entry,
            functions_new: j.functions,
            functions_replaced: j.replaced,
            statements: j.statements,
            stays: j.stays,
            code: c.code.clone(),
            rows: c.rows.clone(),
            files: c.file_ids.clone(),
            of,
            file_names: c.files[before.files..].iter().map(|f| f.name.as_bytes().to_vec()).collect(),
            names,
            global_names: c.globals[before.globals..].iter().map(|g| g.to_vec()).collect(),
            consts,
            functions: new.iter().map(Program::function).collect(),
            params: new.iter().map(params).collect(),
            methods,
            changed,
            classes,
            gains: j.gains.into_iter().map(|g| (g.cid, g.slot, g.value)).collect(),
            accessors,
            named_functions,
            named_classes,
            up,
            by_letters,
            redirects: j.redirects.into_iter().map(|(was, to)| (was as i32, to)).collect(),
            main: j.main.unwrap_or(NO_FN),
            haro: c.files.get(before.files).is_some_and(|f| f.haro),
        }
    }
}

/// What answers a name that nothing declared when the line that asks it was compiled. In a program that no file joins it is empty.
#[derive(Default)]
pub(super) struct Late {
    /// by the number of a name
    pub functions: Vec<u32>,
    classes: Vec<u16>,
    up: Vec<u32>,
    /// by the number of a function
    pub params: Vec<u8>,
    /// what an attribute that a class gained starts as in the objects made before
    gained: HashMap<(u16, u32), Value>,
}

/// a constant of files that may leave the program: it is counted, so nothing of it stays behind them
fn counted(k: &Konst) -> Value {
    let v = constant(k);
    if let Value::Str(mut t) = v {
        t.count = 0;
    }
    keep(v);
    v
}

/// a value of a class's own text: numbers, texts, and lists of them
fn copied(v: Value) -> Value {
    if let Value::Vec(l) = v { vector(l.items.iter().map(|v| copied(*v)).collect()) } else { v }
}

fn push_name(places: &mut Option<HashMap<Vec<u8>, u32>>, name: &[u8], at: u32) {
    if let Some(all) = places.as_mut().filter(|_| (1..=LONG).contains(&name.len())) {
        all.entry(name.to_ascii_lowercase()).or_insert(at);
    }
}

impl Machine {
    /// The program goes on with what was compiled for it.
    pub(super) fn install(&mut self, a: Addition) {
        self.forget_texts();
        self.code.extend_from_slice(&a.code);
        self.rows.extend_from_slice(&a.rows);
        self.files.extend_from_slice(&a.files);
        self.of.extend_from_slice(&a.of);
        self.strict.extend(a.file_names.iter().map(|f| f.ends_with(b".haro")));
        self.file_names.extend(a.file_names);
        let mut from = In(&a.consts);
        while let Some(k) = Konst::take(&mut from) {
            self.consts.push(counted(&k));
        }
        self.texts.after(self.consts.len());
        for (n, at) in a.names.iter().zip(self.names.len() as u32..) {
            push_name(&mut self.name_places, n, at);
        }
        let old_names = self.names.len();
        self.names.extend(a.names);
        self.global_names.extend(a.global_names);
        self.globals.resize(self.global_names.len() + 1, NIL);
        self.given.resize(self.global_names.len() + 1, false);
        for f in &a.functions {
            if let Some(m) = self.masks.get_mut(self.functions.len()) {
                *m = f.mask;
            }
            self.promises |= f.promises();
            self.functions.push(f.clone());
        }

        if !a.redirects.is_empty() && !planted("redirects") {
            for i in self.code.iter_mut().filter(|i| i.op == Op::call) {
                if let Some(&(frame, mask, entry)) = a.redirects.get(&i.d) {
                    (i.b, i.c, i.d) = (frame, mask, entry);
                }
            }
        }
        for (name, by) in a.by_letters {
            if let Some(all) = &mut self.function_places {
                all.insert(name, by);
            }
        }
        let n = self.names.len();
        self.late.functions.resize(n, NO_FN);
        self.late.classes.resize(n, NO_CLASS);
        self.late.up.resize(n, NO_FN);
        self.late.params.extend(a.params);
        a.named_functions.iter().for_each(|&(k, f)| self.late.functions[k as usize] = f);
        a.named_classes.iter().for_each(|&(k, c)| self.late.classes[k as usize] = c);
        a.up.iter().for_each(|&(k, plain)| self.late.up[k as usize] = plain);
        self.getters.resize(n, NO_FN);
        self.setters.resize(n, NO_FN);
        for (write, of, by) in a.accessors {
            (if write { &mut self.setters } else { &mut self.getters })[of as usize] = by;
        }

        self.widen();
        let first = self.methods.len() as u32 + 1;
        self.methods.extend(a.methods);
        for c in a.changed {
            self.change(c, first);
        }
        for (class, slot, start) in a.gains {
            let v = self.starts(&start);
            keep(v);
            if let Some(old) = self.late.gained.insert((class, slot), v) {
                release(old);
            }
        }
        // room for some more classes, when these have none: the table of a large program is large
        let more = a.classes.len() * self.width as usize;
        if self.dispatch.capacity() - self.dispatch.len() < more {
            self.dispatch.reserve_exact(more + self.dispatch.len() / 8);
        }
        self.dispatch.resize(self.dispatch.len() + more, 0);
        let mut made: Vec<_> = a.classes.into_iter().map(|(k, c)| (k, self.new_class(k, c, first))).collect();
        made.in_order(|c| c.0);
        self.classes.extend(made.into_iter().map(|c| c.1));
        self.attach(old_names);
        self.judged = super::object::judged_classes(&self.classes);
        (self.main, self.haro) = (a.main, a.haro);
    }

    /// what every `Eval` left: a text may have read a name that the program holds from now on as something else
    fn forget_texts(&mut self) {
        self.code.truncate(self.rows.len());
        self.spans.clear();
        for v in self.texts.forget(&mut self.consts) {
            release(v);
        }
    }

    /// a row of the dispatch is as wide as the names, and some more
    fn widen(&mut self) {
        let (was, names) = (self.width as usize, self.names.len());
        if names <= was {
            return;
        }
        let wide = names + names / 8 + 256;
        let mut all = vec![0; self.classes.len() * wide];
        for (old, new) in self.dispatch.chunks_exact(was.max(1)).zip(all.chunks_exact_mut(wide)) {
            new[..was].copy_from_slice(old);
        }
        (self.dispatch, self.width) = (all, wide as u32);
    }

    fn cell(&mut self, class: u16, name: u32) -> &mut u32 {
        &mut self.dispatch[(u32::from(class) * self.width + name) as usize]
    }

    /// a function that `AddMethod` gave a class under a name that no line held until now
    fn attach(&mut self, old_names: usize) {
        for k in 0..self.added.len() {
            let Added { class, method, .. } = self.added[k];
            let name = self.added[k].name.clone();
            if let Some(n) = self.name_place(&name).filter(|n| *n as usize >= old_names) {
                *self.cell(class, n) = method;
            }
        }
    }

    fn change(&mut self, c: Changed, first: u32) {
        let mut was: Vec<(u32, u32, u32)> = vec![];
        for (name, m) in c.own {
            let old = std::mem::replace(self.cell(c.class, name), first + m);
            match was.iter_mut().find(|w| w.0 == name) {
                Some(w) => w.2 = first + m,
                None => was.push((name, old, first + m)),
            }
        }
        // a class below it that writes none of its own has the parent's
        for (class, asks) in c.below {
            if !planted("belowasks") {
                self.classes[usize::from(class)].asks = asks;
            }
            for &(name, old, new) in &was {
                let cell = self.cell(class, name);
                if *cell == old && !planted("below") {
                    *cell = new;
                }
            }
        }
        let class = &mut self.classes[usize::from(c.class)];
        (class.slots, class.attributes, class.asks, class.prologue) = (c.slots, c.attributes, c.asks, c.prologue);
    }

    fn new_class(&mut self, k: u16, c: NewClass, first: u32) -> super::Class {
        for (name, m) in c.own {
            *self.cell(k, name) = first + m;
        }
        if let Some(p) = c.parent {
            let w = self.width as usize;
            for n in 0..w {
                let own = usize::from(k) * w + n;
                if self.dispatch[own] == 0 {
                    self.dispatch[own] = self.dispatch[usize::from(p) * w + n];
                }
            }
        }
        let lower = self.consts[c.lower as usize];
        super::Class { name: c.name, lower, parent: c.parent, slots: c.slots, attributes: c.attributes, asks: c.asks, prologue: c.prologue }
    }

    fn starts(&self, s: &Start) -> Value {
        match s {
            Start::Int(i) => Value::Int(i64::from(*i)),
            Start::Konst(k) => self.consts[*k as usize],
            Start::List(all) => vector(all.iter().map(|s| self.starts(s)).collect()),
        }
    }

    /// The last addition leaves the program, which is as long as `to` again. It brought no class, no replacement and no lambda.
    pub(super) fn cut(&mut self, to: &Marks, main: u32, haro: bool) {
        self.rows.truncate(to.code);
        self.files.truncate(to.code);
        self.of.truncate(to.code);
        self.forget_texts();
        for v in self.consts.split_off(to.konst) {
            release(v);
        }
        self.texts.after(to.konst);
        for v in self.globals.split_off(to.globals) {
            release(v);
        }
        self.globals.push(NIL);
        self.given.truncate(to.globals);
        self.given.push(false);
        self.global_names.truncate(to.globals);
        for f in self.functions.split_off(to.funcs).into_iter().filter(|f| f.owner.is_none()) {
            if let Some(all) = &mut self.function_places {
                let name = f.name.to_ascii_lowercase();
                if all.get(&name).is_some_and(|by| *by as usize >= to.funcs) {
                    all.remove(&name);
                }
            }
        }
        for m in self.masks.iter_mut().skip(to.funcs) {
            *m = 0;
        }
        for (n, at) in self.names.split_off(to.names).into_iter().zip(to.names as u32..) {
            if let Some(all) = &mut self.name_places
                && all.get(&n.to_ascii_lowercase()) == Some(&at)
            {
                all.remove(&n.to_ascii_lowercase());
            }
        }
        self.natives.truncate(to.names);
        self.late.cut(to);
        for all in [&mut self.getters, &mut self.setters] {
            all.truncate(to.names);
            all.iter_mut().filter(|by| **by as usize >= to.names).for_each(|by| *by = NO_FN);
        }
        // what `AddMethod` gave a class under a name that is gone
        let w = (self.width as usize).max(1);
        self.dispatch.chunks_exact_mut(w).for_each(|row| row[to.names..].fill(0));
        self.file_names.truncate(to.files);
        self.strict.truncate(to.files);
        (self.main, self.haro) = (main, haro);
    }

    /// the method `AddMethod` gave a class that is a function of the program's last addition, which begins at `from`
    pub(super) fn added_from(&self, from: usize) -> Option<&[u8]> {
        let of = |a: &&Added| self.methods.get(a.method.wrapping_sub(1) as usize).is_some_and(|m| m.entry as usize >= from);
        self.added.iter().find(of).map(|a| &a.name[..])
    }

    /// What does not hold together in the program's tables: nothing.
    pub(super) fn unsound(&self) -> Option<&'static str> {
        let (code, names) = (self.rows.len(), self.names.len());
        let checks = [
            (self.code.len() == code && self.files.len() == code && self.of.len() == code, "an instruction without its line, its file or its function"),
            (self.late.functions.len() == names && self.getters.len() == names && self.setters.len() == names, "a name without its place"),
            (self.late.params.len() == self.functions.len(), "a function without its count of parameters"),
            (self.dispatch.len() == self.classes.len() * self.width as usize && names <= self.width as usize, "a class without its row"),
            (self.dispatch.iter().all(|m| *m as usize <= self.methods.len()), "a class with a method that is gone"),
            (self.late.functions.iter().all(|f| *f == NO_FN || (*f as usize) < self.functions.len()), "a name of a function that is gone"),
            (self.getters.iter().chain(&self.setters).all(|n| *n == NO_FN || (*n as usize) < names), "an accessor whose name is gone"),
            (self.globals.len() == self.global_names.len() + 1 && self.given.len() == self.globals.len(), "a global without its value"),
            (self.strict.len() == self.file_names.len(), "a file whose rules are not known"),
            (self.code.iter().filter(|i| i.op == Op::call).all(|i| (i.d as usize) < code), "a call of what is gone"),
            (self.code.iter().filter(|i| i.op == Op::loadk).all(|i| (i.d as usize) < self.consts.len()), "a constant that is gone"),
        ];
        checks.iter().find(|c| !c.0).map(|c| c.1)
    }

    // ---- what a line asks that was compiled before its answer

    /// the number that answers for a name: in an app its own `app::name`, or the plain one while the app declares none
    fn answering(&self, name: i32, known: bool) -> i32 {
        match self.late.up.get(name as usize) {
            Some(&up) if up != NO_FN && !known => up as i32,
            _ => name,
        }
    }

    /// the function that a call by its name reaches, and the number that the name has here
    #[inline(never)]
    pub(super) fn late_function(&self, name: i32) -> (Option<u32>, i32) {
        let of = |n: i32| self.late.functions.get(n as usize).copied().filter(|f| *f != NO_FN);
        let n = self.answering(name, of(name).is_some());
        (of(n), n)
    }

    #[inline(never)]
    pub(super) fn late_class(&self, name: i32) -> Result<u16, i32> {
        let of = |n: i32| self.late.classes.get(n as usize).copied().filter(|c| *c != NO_CLASS);
        let n = self.answering(name, of(name).is_some());
        of(n).ok_or(n)
    }

    /// The function of a name where a line asks for it: an app sees its own first, and what others export
    pub(super) fn function_seen(&mut self, name: &[u8], pc: u32) -> Option<u32> {
        if self.resident.is_none() {
            return self.function_named(name);
        }
        let app = self.app_at(pc);
        if let Some(at) = name.windows(2).position(|w| w == b"::") {
            let own = app.is_none_or(|a| a.eq_ignore_ascii_case(&name[..at]));
            return if own { self.function_named(name) } else { None };
        }
        if let Some(own) = app.map(|a| [&a, &b"::"[..], name].concat()).filter(|n| n.len() <= LONG)
            && let Some(f) = self.function_named(&own)
        {
            return Some(f);
        }
        if name.contains(&b'.') {
            let n = self.name_place(name)?;
            return self.late.functions.get(n as usize).copied().filter(|f| *f != NO_FN);
        }
        self.function_named(name)
    }

    /// the app whose code stands at an instruction: what is before `::` in its function's name, or in its class's
    fn app_at(&self, pc: u32) -> Option<Vec<u8>> {
        let f = self.functions.get(*self.of.get(pc as usize)? as usize)?;
        let name = f.owner.map_or(&f.name, |c| &self.classes[usize::from(c)].name);
        let at = name.windows(2).position(|w| w == b"::").filter(|_| !internal(name))?;
        Some(name[..at].to_ascii_lowercase())
    }

    /// An object made before its class gained attributes takes them. Whether it did.
    #[cold]
    #[inline(never)]
    pub(super) fn grown(&self, mut o: P<Obj>) -> bool {
        let (had, has) = (o.slots.len(), self.classes.get(usize::from(o.class)).map_or(0, |c| c.slots as usize));
        for s in had..has {
            let v = self.late.gained.get(&(o.class, s as u32)).map_or(NIL, |v| copied(*v));
            keep(v);
            o.slots.push(v);
        }
        had < has && !planted("grown")
    }
}

impl Late {
    fn cut(&mut self, to: &Marks) {
        self.functions.truncate(to.names);
        self.functions.iter_mut().filter(|f| **f as usize >= to.funcs).for_each(|f| *f = NO_FN);
        self.classes.truncate(to.names);
        self.up.truncate(to.names);
        self.params.truncate(to.funcs);
    }
}

