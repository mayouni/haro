//! Files that join a program while it runs, `haro resident`: they are compiled after everything it holds, whole or not at all, and only what
//! they bring is made anew. What stands -- the names, the constants, the functions and the classes of every file admitted so far -- is a
//! `Standing`; an admission borrows its lists for as long as it compiles, and a refusal leaves them as they were.
use super::collect::is_private_marker;
use super::konst::{Is, Key, Konst};
use super::load::{Places, Root, Shelf, Unit, same_file};
use super::object::new_args;
use super::onto::Source;
use super::{Attr, ClassInfo, Compiler, Func, NewEarly, R, Stop};
use crate::builtin::Builtin;
use crate::hash::{First, Map, Set};
use crate::keep::Keep;
use crate::kept::{In, Pack};
use crate::kind::K;
use crate::op::Op;
use crate::order::InOrder;
use crate::plan::Choices;
use crate::plant::planted;
use crate::refuse;
use crate::tree::Node;
use crate::words;

/// A class that the program holds and a file defines again in its place: its number, and what it was.
pub struct Replaced<'t> {
    pub cid: u16,
    pub was: ClassInfo<'t>,
}

/// What an attribute starts as in the objects made before their class had it: what its class writes, which runs nothing.
#[derive(Clone, Debug)]
pub enum Start {
    Int(i32),
    Konst(i32),
    List(Vec<Start>),
}

/// an attribute that a replaced class adds after those its objects hold
pub struct Gain {
    pub cid: u16,
    pub slot: u32,
    pub value: Start,
}

/// What another app reaches an app's function or class by, `app.Name`: that name's number, and what answers it.
#[derive(Clone, Debug)]
struct Export {
    public: u16,
    internal: Vec<u8>,
    class: bool,
}

/// What the files that join bring, beside what stands in the compiler's lists after those of the program.
pub struct Joined {
    /// where the program's own code ends, and that of these files begins
    pub start: u32,
    /// where their functions end, and the calls that enter them begin
    pub body_end: u32,
    /// where their top begins; None when nothing of them runs
    pub entry: Option<u32>,
    pub main: Option<u32>,
    pub class_names: Vec<i32>,
    pub gains: Vec<Gain>,
    /// each function of the program that is replaced, by where it begins, and the way into the one that takes its place
    pub redirects: Vec<(u32, (u8, u8, i32))>,
    /// the function that answers each new function's name from now on, the first new one of each name
    pub answers: Vec<(u32, u32)>,
    /// the public names of apps, what answers each, and whether that is a class
    pub exports: Vec<(u16, u32, bool)>,
    /// how many functions are new, and how many of the program's they replace
    pub functions: usize,
    pub replaced: usize,
    pub statements: u32,
    /// why the admission cannot be taken back
    pub stays: Option<&'static str>,
}

fn bounded(why: Vec<u8>, short: &'static str) -> Vec<u8> {
    // the reason has 512 bytes
    if why.len() > 512 { short.into() } else { why }
}

/// a function the compiler made and named itself. A program may name its own `@@`, or `@@NL`.
pub fn internal(name: &[u8]) -> bool {
    match name.strip_prefix(b"@@") {
        Some(b"main" | b"attrs" | b"eval") => true,
        Some(rest) => rest.strip_prefix(b"lambda").is_some_and(|n| !n.is_empty() && n.iter().all(u8::is_ascii_digit)),
        None => false,
    }
}

/// The letters `name` has inside the app `app`; None when it says already whose it is.
fn qualified(app: &[u8], name: &[u8]) -> Option<Vec<u8>> {
    if name.contains(&b'.') || name.windows(2).any(|w| w == b"::") {
        return None;
    }
    Some(words![app, "::", name]).filter(|n| n.len() <= 300)
}

/// The statements a class's `new` runs: those between its header and its first method, and after each `private`.
fn region(class: Node<'_>) -> Vec<Node<'_>> {
    let mut inside = true;
    let mut out = vec![];
    for c in class.named_kids().skip(1).flat_map(|c| {
        let count = if c.is(K::PrivateSection) { c.named_count() } else { 0 };
        std::iter::once(c).chain((0..count).map(move |i| c.nth(i)))
    }) {
        match c.kind() {
            K::ClassDefinition | K::FunctionDefinition => inside = false,
            K::ClassParent => {}
            _ if is_private_marker(c) => inside = true,
            _ if inside => out.push(c),
            _ => {}
        }
    }
    out
}

fn mentions(n: Node, name: &[u8]) -> bool {
    n.is(K::Identifier) && n.text().eq_ignore_ascii_case(name) || n.named_kids().any(|k| mentions(k, name))
}

fn arity(f: &Func) -> usize {
    f.params.len() - usize::from(f.owner.is_some() && f.params.first() == Some(&&b"this"[..]))
}

impl<'t> Compiler<'t> {
    /// A class of the running program that no file of this admission replaces: its objects are laid out, and its methods compiled for them.
    pub(super) fn frozen(&self, c: usize) -> bool {
        self.resident && c < self.base.classes && !self.replaced.iter().any(|r| usize::from(r.cid) == c)
    }

    /// what runs now under a function's number
    pub fn live(&self, mut f: u32) -> u32 {
        while let Some(by) = self.funcs[f as usize].replaced_by {
            f = by;
        }
        f
    }

    // ---- an app: a program inside the running one, whose names are its own

    /// the name an app gives what its code calls `name`
    pub(super) fn app_name(&self, name: &[u8]) -> Option<Vec<u8>> {
        qualified(self.app?, name)
    }

    /// the name of a function or a class that an app declares
    pub(super) fn named_in_app(&mut self, name: &'t [u8]) -> &'t [u8] {
        match self.app {
            Some(app) => self.keep.text(words![app, "::", name]),
            None => name,
        }
    }

    /// The number of a name that nothing declares yet: in an app its own `app::name`, after the plain one that it falls back to.
    pub(super) fn late_name(&mut self, name: &'t [u8]) -> R<u16> {
        let plain = self.name_index(name)?;
        let Some(own) = self.app_name(name).filter(|_| self.eval.is_none()) else { return Ok(plain) };
        let own = self.keep.text(own);
        self.name_index(own)
    }

    /// a class's parent is its own app's class of that name, before any other
    pub(super) fn parent_in_app(&mut self, c: usize) {
        let ci = &self.classes[c];
        let Some(at) = ci.name.windows(2).position(|w| w == b"::") else { return };
        let (app, name) = (&ci.name[..at + 2], ci.parent_name);
        let own = |p: &ClassInfo| p.name.len() == at + 2 + name.len() && p.name[..at + 2].eq_ignore_ascii_case(app) && p.name[at + 2..].eq_ignore_ascii_case(name);
        if let Some(p) = self.classes.iter().rposition(own) {
            self.classes[c].parent = Some(p as u16);
        }
    }

    /// Whether `ledger` in `ledger.Sum(...)` is another app: a name that nothing here declares.
    pub(super) fn app_ref(&mut self, of: Node<'t>) -> bool {
        if !self.resident || self.eval.is_some() || !of.is(K::Identifier) || !self.braces.is_empty() {
            return false;
        }
        let t = of.text();
        let word = [&b"this"[..], b"self", b"super"].iter().any(|w| t.eq_ignore_ascii_case(w));
        if word || matches!(t.first(), None | Some(b'$' | b'@')) {
            return false;
        }
        self.lookup(t).is_none() && self.known_global(t).is_none() && (self.cur().owner.is_none() || self.declared_attr(t).is_none())
    }

    /// A call of another app's function by its public name, looked for when it runs.
    pub(super) fn app_call(&mut self, callee: Node<'t>, args: Option<Node<'t>>, dst: u8) -> R {
        if args.is_some_and(|a| a.named_count() > 16) {
            return Err(self.nope(callee));
        }
        if args.is_some_and(|a| self.has_names(a)) {
            let why = "UNKNOWN_NAMED_ARGUMENT -- another program's function is given its arguments by position; written";
            return Err(self.nope_kind(callee, why));
        }
        let name = self.keep.text(words![callee.nth(0).text(), ".", callee.nth(1).text()]);
        let k = self.name_index(name)?;
        self.natives.push(k);
        self.stmts_native += 1;
        self.at_start(callee);
        self.emit(Op::nchk, 0, 0, 0, i32::from(k));
        self.scoped(|c| {
            let base = c.temp;
            let argc = c.args_into(args)?;
            c.at_node(callee);
            c.emit(Op::ncall, dst, base, argc, i32::from(k));
            Ok(())
        })
    }

    /// `new` of a class that nothing declares yet: a file that joins later may, so it is looked for when the line runs.
    pub(super) fn new_late(&mut self, n: Node<'t>, named: Node<'t>, early: Option<NewEarly>, dst: u8) -> R {
        self.scoped(|c| {
            let k = c.late_name(named.text())?;
            let obj = c.tmp()?;
            c.at_node(named);
            c.emit(Op::newn, obj, 0, 0, i32::from(k));
            c.scoped(|c| {
                let win = c.tmp()?;
                c.emit(Op::r#move, win, obj, 1, 0);
                c.reg(win + 8);
                c.at_start(n);
                c.emit(Op::callp, win, 0, 0, 0);
                Ok(())
            })?;
            match early {
                Some(NewEarly::Global(slot)) => {
                    c.emit(Op::gset, obj, 0, 0, slot);
                }
                Some(NewEarly::Local { reg, boxed }) => {
                    c.emit(Op::r#move, reg, obj, boxed as u8, 0);
                    c.da_write(reg);
                }
                None => {}
            }
            let args = new_args(n);
            if args.is_some() || n.is(K::NewWithParens) || n.text().contains(&b'(') || n.named_kids().any(|k| k.is(K::CallExpression)) {
                c.scoped(|c| {
                    let (t, of, name) = (c.tmp()?, c.tmp()?, c.tmp()?);
                    c.emit(Op::r#move, of, obj, 1, 0);
                    c.load_text(name, b"init");
                    c.emit(Op::bcall, t, of, 2, Builtin::ismethod as i32);
                    let without = c.emit(Op::jfalsy, t, 0, 0, 0);
                    c.temp = t;
                    let win = c.tmp()?;
                    c.emit(Op::r#move, win, obj, 1, 0);
                    let argc = c.args_into(args)?;
                    c.reg(win + argc + 8);
                    let k = c.name_index(b"init")?;
                    c.emit(Op::callm, win, argc, 0, i32::from(k));
                    c.land(without);
                    Ok(())
                })?;
            }
            let header = |k: &Node| matches!(k.kind(), K::QualifiedIdentifier | K::Identifier | K::Arguments | K::CallExpression);
            if let Some(from) = n.named_kids().position(|k| !header(&k)) {
                c.brace_block(obj, None, true, n, from as u32)?;
            }
            c.emit(Op::r#move, dst, obj, 1, 0);
            Ok(())
        })
    }

    // ---- what the files declare

    /// A class of a file: a new one, or, in a file that replaces, the program's class of that name defined again.
    pub(super) fn class_joins(&mut self, mut ci: ClassInfo<'t>) {
        ci.name = self.named_in_app(ci.name);
        let held = |c: &ClassInfo| c.name.eq_ignore_ascii_case(ci.name);
        let Some(cid) = self.classes[..self.base.classes].iter().position(held).filter(|_| self.resident && self.replacing) else {
            self.classes.push(ci);
            return;
        };
        let was = &mut self.classes[cid];
        (ci.name, ci.id, ci.is_record, ci.methods) = (was.name, was.id, was.is_record, was.methods.clone());
        let was = std::mem::replace(was, ci);
        self.replaced.push(Replaced { cid: cid as u16, was });
        self.method_maps.clear();
    }

    /// Compile the files that join, after what the program holds. `unset` answers, for a name's number, the first function of the program that
    /// reads that name where nothing gives it a value; `start` is where the program's code ends.
    fn join(&mut self, unset: &Map<u16, u32>, start: u32, exports: &[Vec<u8>], held: &[Export]) -> Result<(Joined, Vec<Export>), Vec<u8>> {
        let as_it_is = |e: Stop| format!("{e:?}").into_bytes();
        (self.resident, self.census, self.lenient, self.main_fn) = (true, true, true, None);
        let (globals, names) = (self.globals.len(), self.names.len());
        for f in self.base.files..self.files.len() {
            self.collect(self.files[f].root).map_err(as_it_is)?;
        }
        self.resolve_all_slots().map_err(as_it_is)?;
        if self.files.len() - self.base.files > 1 {
            self.splice_main(self.base.files);
        }
        let mut pairs = self.pair_functions()?;
        self.new_classes()?;
        let gains = self.pair_classes(&mut pairs)?;
        if self.replacing && pairs.is_empty() && self.replaced.is_empty() && !planted("replaces-nothing") {
            return Err(words!["it replaces nothing: no function or class it defines is in the program (admitfile and admitcode add new ones)"]);
        }
        self.passes().map_err(as_it_is)?;
        self.joined_promises(&pairs)?;
        self.keep_promises(&pairs).map_err(as_it_is)?;
        if self.stmts_bad + self.emit_failed > 0 && !planted("refused-statement") {
            return Err(words![self.stmts_bad + self.emit_failed, " statement(s) do not compile"]);
        }
        self.new_globals(globals, names, unset)?;
        let new = self.exported(exports)?;
        let mut redirects = vec![];
        for (was, by) in pairs {
            let was = self.live(was);
            self.funcs[was as usize].replaced_by = Some(by);
            redirects.push(was);
        }
        let joined = self.placed_after(start, gains, &redirects, held, &new).map_err(as_it_is)?;
        Ok((joined, new))
    }

    /// The functions the files define that the program holds: each is refused, or takes the place of the one there, with as many parameters.
    fn pair_functions(&mut self) -> Result<Vec<(u32, u32)>, Vec<u8>> {
        let mut pairs: Vec<(u32, u32)> = vec![];
        for i in self.base.funcs..self.funcs.len() {
            let f = &self.funcs[i];
            let (name, params) = (f.name, f.params.len());
            if f.owner.is_some() || f.lambda_at.is_some() || internal(name) {
                continue;
            }
            let Some(g) = self.find_func_quiet(name).filter(|&g| g < self.base.funcs) else { continue };
            if !self.replacing {
                if planted("already-defined") {
                    continue;
                }
                let why = words!["function ", name, " is already defined (Ring: C22); replacefile and replacecode replace a running function"];
                return Err(bounded(why, "a function is already defined"));
            }
            let was = self.funcs[self.live(g as u32) as usize].params.len();
            if was != params && !planted("replaced-parameters") {
                let why = words!["function ", name, " takes ", was, " parameter(s) and its replacement ", params, ": the running program's calls pass ", was];
                return Err(bounded(why, "a replacement changes a parameter count"));
            }
            // of two in the file the first is taken, as in a program read whole
            if !pairs.iter().any(|p| p.0 == g as u32) {
                pairs.push((g as u32, i as u32));
            }
        }
        Ok(pairs)
    }

    /// The classes the files add: none the program holds, and none that a class of the program was laid out without.
    fn new_classes(&self) -> Result<(), Vec<u8>> {
        let (held, new) = self.classes.split_at(self.base.classes);
        if let Some(c) = new.iter().find(|c| held.iter().any(|h| h.name.eq_ignore_ascii_case(c.name))).filter(|_| !planted("already-defined")) {
            let why = words!["class ", c.name, " is already defined (Ring: C26); replacefile and replacecode replace a class the program holds"];
            return Err(bounded(why, "a class is already defined"));
        }
        for c in new {
            let without = |h: &&ClassInfo| h.parent.is_none() && !h.parent_name.is_empty() && h.parent_name.eq_ignore_ascii_case(c.name);
            if let Some(h) = held.iter().find(without).filter(|_| !planted("late-parent")) {
                let why = words!["class ", c.name, ": class ", h.name, ", admitted earlier, names it as its parent and was laid out without one"];
                return Err(bounded(why, "a class an earlier one names as its parent"));
            }
        }
        Ok(())
    }

    /// The classes the files define again. Each keeps what its objects and the calls of them were compiled for, and its methods are paired with
    /// those they take the place of.
    fn pair_classes(&mut self, pairs: &mut Vec<(u32, u32)>) -> Result<Vec<Gain>, Vec<u8>> {
        let mut gains = vec![];
        for r in 0..self.replaced.len() {
            let (cid, was) = (self.replaced[r].cid, &self.replaced[r].was);
            let now = &self.classes[usize::from(cid)];
            let name = now.name;
            let under = |p: Option<u16>| p.map_or(&b"no parent"[..], |p| self.classes[usize::from(p)].name);
            let (held, new) = (was.attrs.len(), now.attrs.len());
            let same = |x: (&Attr, &Attr)| x.0.name.eq_ignore_ascii_case(x.1.name);
            if (new < held || now.parent != was.parent || !now.attrs.iter().zip(&was.attrs).all(same)) && !planted("layout") {
                let mut why = words!["class ", name, ": its objects hold ", held, " attribute(s) laid out under ", under(was.parent), "; the replacement lays out "];
                why.extend(words![new, " under ", under(now.parent), " -- a replacement keeps the attributes, their order and the parent, and may add"]);
                why.extend(b" attributes after them");
                return Err(bounded(why, "a replaced class changes its layout"));
            }
            if new > held {
                gains.extend(self.gained(cid, held)?);
            }
            let (now, was) = (&self.classes[usize::from(cid)], &self.replaced[r].was);
            if now.attrs_fn.is_some() != was.attrs_fn.is_some() && !planted("prologue") {
                let runs = if now.attrs_fn.is_some() { ("runs", "ran none") } else { ("runs no", "ran some") };
                let mut why = words!["class ", name, ": the replacement ", runs.0, " code at `new` (initial values, class-region statements) where the class "];
                why.extend(words![runs.1, "; a `new ", name, "` compiled for the old class would not"]);
                return Err(bounded(why, "a replaced class changes its code at new"));
            }
            if self.has_init(now.parent, &now.methods) && !self.has_init(now.parent, &was.methods) && !planted("init") {
                let why = words!["class ", name, ": the replacement adds an init where the class had none; a `new ", name, "()` compiled for the old class calls none"];
                return Err(bounded(why, "a replaced class adds an init"));
            }
            for &m in now.methods.iter().filter(|&&m| m as usize >= self.base.funcs) {
                let new = &self.funcs[m as usize];
                let of = |o: u32| &self.funcs[self.live(o) as usize];
                let Some(&old) = was.methods.iter().find(|&&o| of(o).name.eq_ignore_ascii_case(new.name)) else { continue };
                let (had, has) = (arity(of(old)), arity(new));
                if had != has && !planted("replaced-parameters") {
                    let mut why = words!["method ", name, ".", new.name, " takes ", had, " parameter(s) and its replacement ", has];
                    why.extend(words![": the running program's calls pass ", had]);
                    return Err(bounded(why, "a replacement changes a parameter count"));
                }
                if !pairs.iter().any(|p| p.0 == old) {
                    pairs.push((old, m));
                }
            }
            if let (Some(old), Some(new)) = (was.attrs_fn, now.attrs_fn) {
                pairs.push((old, new));
            }
        }
        Ok(gains)
    }

    /// whether a class of these methods, under this parent, answers `init`: what `new K()` asked when it was compiled
    fn has_init(&self, parent: Option<u16>, own: &[u32]) -> bool {
        let any = |all: &[u32]| all.iter().any(|&m| self.funcs[m as usize].name.eq_ignore_ascii_case(b"init"));
        any(own) || parent.is_some_and(|p| self.lineage(p).any(|c| any(&self.classes[usize::from(c)].methods)))
    }

    /// The attributes a replaced class adds after the `held` its objects have. An object made before takes each when it is first asked for it,
    /// so what it starts as must be written in the class, once, and run nothing.
    fn gained(&mut self, cid: u16, held: usize) -> Result<Vec<Gain>, Vec<u8>> {
        let class = &self.classes[usize::from(cid)];
        let (name, statements) = (class.name, region(class.node));
        let below = |&d: &usize| d != usize::from(cid) && self.lineage(d as u16).skip(1).any(|p| p == cid);
        if let Some(d) = (0..self.base.classes).find(below).map(|d| self.classes[d].name).filter(|_| !planted("gained-by-parent")) {
            let mut why = words!["class ", name, ": it gains attributes, and the program's class ", d, " inherits from it -- ", d, "'s own attributes come after "];
            why.extend(words![name, "'s, and its methods were compiled for their slots"]);
            return Err(bounded(why, "a class with subclasses gains attributes"));
        }
        let mut gains = vec![];
        for a in self.classes[usize::from(cid)].attrs[held..].to_vec() {
            // `name`, or `name = value`
            let declares = |&st: &Node<'t>| {
                let e = if st.is(K::ExpressionStatement) { st.named_kid(0)? } else { return None };
                let is = |n: Node| n.is(K::Identifier) && n.text().eq_ignore_ascii_case(a.name);
                let given = e.is(K::AssignmentExpression) && e.named_count() >= 2 && is(e.nth(0));
                (given || is(e)).then(|| (st, given.then(|| e.nth(e.named_count() - 1))))
            };
            let mut all = statements.iter().filter_map(declares);
            let (Some((at, value)), None) = (all.next(), all.next()) else {
                let mut why = words!["class ", name, ": the attribute ", a.name, " it gains is not declared once as `", a.name, "` or `", a.name];
                why.extend(b" = <constant>` in its class region -- the objects made before it need its starting value without running code");
                return Err(bounded(why, "a gained attribute is not declared once"));
            };
            let value = match value {
                None => Start::Konst(self.konst_bare(b"NULL")),
                Some(v) => self.written(v).ok_or_else(|| {
                    let mut why = words!["class ", name, ": the attribute ", a.name, " it gains starts as `", v.text(), "`, which runs code -- the objects"];
                    why.extend(b" made before it need a constant (a number, a string, a symbol, TRUE, FALSE, NULL, or a list of them)");
                    bounded(why, "a gained attribute's starting value is not a constant")
                })?,
            };
            if let Some(st) = statements.iter().find(|st| st.id != at.id && mentions(**st, a.name)).filter(|_| !planted("gained-used")) {
                let mut why = words!["class ", name, ": its class region uses the attribute ", a.name, " it gains beyond declaring it (`"];
                why.extend(words![st.text().trim_ascii(), "`) -- the objects made before it cannot be given what that code computes"]);
                return Err(bounded(why, "a gained attribute is used in the class region"));
            }
            gains.push(Gain { cid, slot: a.slot, value });
        }
        Ok(gains)
    }

    /// a value that is written whole: a number, a text, a symbol, true, false, null, or a list of them
    fn written(&mut self, n: Node<'t>) -> Option<Start> {
        let haro = self.haro_node(n);
        let number = |c: &mut Self, n: Node<'t>, neg| match c.konst_number(n.text().trim_ascii(), neg, haro)? {
            Is::Int(i) => Some(Start::Int(i)),
            Is::At(k) => Some(Start::Konst(k)),
        };
        Some(match n.kind() {
            K::Number => number(self, n, false)?,
            K::UnaryExpression if n.named_count() == 1 && n.text().trim_ascii().starts_with(b"-") && n.nth(0).is(K::Number) => number(self, n.nth(0), true)?,
            K::Boolean => {
                let yes = n.text().trim_ascii().eq_ignore_ascii_case(b"true");
                if haro { Start::Konst(self.konst_bool(yes)) } else { Start::Int(i32::from(yes)) }
            }
            K::Null => Start::Konst(self.konst_bare(b"")),
            K::String => {
                let t = self.literal_text(n.text());
                Start::Konst(self.konst_text(t))
            }
            K::Symbol => Start::Konst(self.konst_symbol(n.text(), haro)),
            K::ParenthesizedExpression if n.named_count() == 1 => self.written(n.nth(0))?,
            K::ListLiteral => Start::List(n.named_kids().map(|k| self.written(k)).collect::<Option<_>>()?),
            _ => return None,
        })
    }

    /// A global these files bring is none that a function of the program reads as a name without a value.
    fn new_globals(&self, globals: usize, names: usize, unset: &Map<u16, u32>) -> Result<(), Vec<u8>> {
        for g in self.globals[globals..].iter().filter(|g| g.len() <= 256) {
            let read = self.name_map.get(&g.to_ascii_lowercase()).filter(|&&n| usize::from(n) < names).and_then(|n| unset.get(n));
            if let Some(&f) = read.filter(|_| !planted("rule-a")) {
                let mut why = words!["global ", g, ": the admitted function ", self.funcs[f as usize].name, " reads ", g, " as an unassigned local, and a "];
                why.extend(b"global of that name would change what it reads (Rule A)");
                return Err(bounded(why, "a new global changes an admitted function"));
            }
        }
        Ok(())
    }

    /// what an app says other apps may ask of it, each a function or a class it defines
    fn exported(&mut self, names: &[Vec<u8>]) -> Result<Vec<Export>, Vec<u8>> {
        let Some(app) = self.app else { return Ok(vec![]) };
        let mut out = vec![];
        for e in names {
            let internal = words![app, "::", e];
            let class = self.find_func_plain(&internal).is_none();
            if e.is_empty() || class && self.find_class_plain(&internal).is_none() {
                let why = words!["it exports ", e, ", and ", app, " defines no function or class of that name"];
                return Err(bounded(why, "an export names nothing the app defines"));
            }
            let public = self.keep.text(words![app, ".", e]);
            let public = self.name_index(public).map_err(|e| format!("{e:?}").into_bytes())?;
            out.push(Export { public, internal, class });
        }
        Ok(out)
    }

    /// The code of the files stands after the program's: each call goes to the function that answers now, and each function is entered.
    fn placed_after(&mut self, start: u32, gains: Vec<Gain>, replaced: &[u32], held: &[Export], new: &[Export]) -> R<Joined> {
        let from = self.base.funcs;
        for f in &mut self.funcs[from..] {
            f.entry += start;
        }
        for i in self.code.iter_mut().filter(|i| i.op.jumps()) {
            i.d += start as i32;
        }
        for x in 0..self.fixups.len() {
            let to = self.live(self.fixups[x].fidx);
            let (frame, mask, entry) = self.way_in(to as usize);
            let call = &mut self.code[self.fixups[x].site as usize];
            (call.b, call.c, call.d) = (frame, mask, entry);
        }
        let body_end = start + self.here();
        for f in from..self.funcs.len() {
            self.funcs[f].tramp = start + self.enter(f);
            self.emit(Op::halt, 0, 0, 0, 0);
        }
        // a `Main` that a file admitted earlier brought is not this one's to run
        let main = self.find_func_plain(b"main").filter(|&f| f >= from && self.funcs[f].emitted && self.funcs[f].lambda_at.is_none());
        let mut entry = self.main_fn.map(|m| self.funcs[m as usize].tramp);
        if let Some(main) = main {
            entry = Some(start + self.here());
            if let Some(top) = self.main_fn {
                self.enter(top as usize);
            }
            self.enter_main(main);
            self.emit(Op::halt, 0, 0, 0, 0);
        }
        let new_classes = self.base.classes..self.classes.len();
        let laid = self.replaced.iter().map(|r| usize::from(r.cid)).chain(new_classes.clone());
        for a in laid.flat_map(|c| &self.classes[c].attrs).map(|a| a.name).collect::<Vec<_>>() {
            self.name_index(a)?;
        }
        let names: Vec<_> = self.classes[new_classes.clone()].iter().map(|c| c.name.to_ascii_lowercase()).collect();
        let class_names = names.into_iter().map(|n| self.konst_made(n)).collect();
        let redirects = replaced.iter().map(|&f| (self.funcs[f as usize].entry, self.way_in(self.live(f) as usize))).collect();
        let mut answers: Vec<(u32, u32)> = vec![];
        for f in from..self.funcs.len() {
            if self.funcs[f].owner.is_none()
                && let Some(first) = self.find_func_plain(self.funcs[f].name)
            {
                answers.push((f as u32, self.live(first as u32)));
            }
        }
        let mut exports = vec![];
        for e in held.iter().filter(|_| !replaced.is_empty()).chain(new) {
            let target = if e.class {
                self.find_class_plain(&e.internal).map(u32::from)
            } else {
                self.find_func_plain(&e.internal).map(|f| self.live(f as u32))
            };
            exports.extend(target.map(|t| (e.public, t, e.class)));
        }
        let mut stays = None;
        for (is, why) in [
            (self.replacing, "it replaced what the program held"),
            (self.app.is_some(), "it admitted an app, whose names other apps may reach by its exports"),
            (!new_classes.is_empty(), "it defined a class, whose objects could outlive it"),
            (self.funcs[from..].iter().any(|f| f.lambda_at.is_some()), "it defined a lambda, which could outlive it"),
        ] {
            stays = if is && !planted("releasable") { Some(why) } else { stays };
        }
        Ok(Joined {
            start,
            body_end,
            entry,
            main: self.main_fn,
            class_names,
            gains,
            redirects,
            answers,
            exports,
            functions: self.funcs[from..].iter().filter(|f| f.lambda_at.is_none() && !internal(f.name)).count(),
            replaced: replaced.iter().filter(|&&f| !internal(self.funcs[f as usize].name)).count(),
            statements: self.stmts_ok,
            stays,
        })
    }

    /// the program's lists, taken by a compiler or given back
    fn trade(&mut self, l: &mut Lists<'t>) {
        use std::mem::swap;
        swap(&mut self.funcs, &mut l.funcs);
        swap(&mut self.func_names, &mut l.func_names);
        swap(&mut self.classes, &mut l.classes);
        swap(&mut self.class_names, &mut l.class_names);
        swap(&mut self.method_maps, &mut l.method_maps);
        swap(&mut self.names, &mut l.names);
        swap(&mut self.name_map, &mut l.name_map);
        swap(&mut self.globals, &mut l.globals);
        swap(&mut self.global_names, &mut l.global_names);
        swap(&mut self.konst, &mut l.konst);
        swap(&mut self.konst_map, &mut l.konst_map);
        swap(&mut self.konst_first, &mut l.konst_first);
        swap(&mut self.konst_read, &mut l.konst_read);
        swap(&mut self.maybe_attrs, &mut l.maybe_attrs);
        swap(&mut self.maybe_funcs, &mut l.maybe_funcs);
    }
}

/// what every admission's compiler goes on with
#[derive(Default)]
struct Lists<'t> {
    funcs: Vec<Func<'t>>,
    func_names: First,
    classes: Vec<ClassInfo<'t>>,
    class_names: First,
    method_maps: Vec<Option<Map<Vec<u8>, u32>>>,
    names: Vec<&'t [u8]>,
    name_map: Map<Vec<u8>, u16>,
    globals: Vec<&'t [u8]>,
    global_names: First,
    konst: Vec<Konst<'t>>,
    konst_map: Map<&'t [u8], i32>,
    konst_first: Map<Key<'t>, u32>,
    konst_read: usize,
    maybe_attrs: Set<&'t [u8]>,
    maybe_funcs: Map<&'t [u8], u8>,
}

/// How long each list of the program is: what an admission is taken back to.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Marks {
    pub files: usize,
    pub funcs: usize,
    pub classes: usize,
    pub names: usize,
    pub globals: usize,
    pub konst: usize,
    pub code: usize,
    maybe: usize,
    exports: usize,
    held: usize,
}

/// What asks to join a program.
#[derive(Clone, Debug, Default)]
pub struct Job {
    /// a file's path, or the name of the code
    pub name: String,
    pub code: Option<Vec<u8>>,
    /// it takes the place of what the program holds
    pub replaces: bool,
    /// it is an app, which exports these
    pub app: bool,
    pub exports: Vec<Vec<u8>>,
}

/// a statement that kept its file out
pub struct Bad {
    pub file: String,
    pub row: u32,
    pub func: Vec<u8>,
    pub kind: Vec<u8>,
    pub text: Vec<u8>,
}

/// why nothing joins
pub struct Refused {
    pub why: Vec<u8>,
    /// the first statements that do not compile, and how many there are
    pub bad: Vec<Bad>,
    pub count: usize,
}

/// What an admission reads and makes, for as long as it compiles.
#[derive(Default)]
struct Work {
    files: Shelf,
    texts: Keep,
}

/// an admission that compiled and has not joined yet
struct Ready {
    work: *mut Work,
    before: Marks,
    replaced: Vec<Replaced<'static>>,
    /// the functions given a replacement
    redirected: Vec<u32>,
    /// the key of each file that was read, its path and its name
    sources: Vec<(String, (String, String))>,
    exports: Vec<Export>,
    unset: Vec<(u16, u32)>,
    code: usize,
    coded: bool,
}

/// The program, as its next admission finds it. Its texts stand in buffers of its own, one for each admission.
pub struct Standing {
    places: Places,
    lists: Lists<'static>,
    sources: Vec<Source<'static>>,
    choices: Choices,
    /// for the number of a name, the first function that reads it where nothing gives it a value
    unset: Map<u16, u32>,
    maybe: Vec<&'static [u8]>,
    exports: Vec<Export>,
    /// how many instructions the program has, and how many admissions were of code
    code: usize,
    codes: usize,
    held: Vec<*mut [u8]>,
    ready: Option<Ready>,
}

impl Standing {
    pub fn new(places: Places) -> Standing {
        Standing {
            places,
            lists: Lists::default(),
            sources: vec![],
            choices: Choices::new(),
            unset: Map::default(),
            maybe: vec![],
            exports: vec![],
            code: 0,
            codes: 0,
            held: vec![],
            ready: None,
        }
    }

    pub fn marks(&self) -> Marks {
        let l = &self.lists;
        Marks {
            files: self.sources.len(),
            funcs: l.funcs.len(),
            classes: l.classes.len(),
            names: l.names.len(),
            globals: l.globals.len(),
            konst: l.konst.len(),
            code: self.code,
            maybe: self.maybe.len(),
            exports: self.exports.len(),
            held: self.held.len(),
        }
    }

    /// Compile what asks to join. `bring` makes of it what the machine takes; the program keeps it when `keep` follows, and is as it was
    /// when `drop` does.
    pub fn admit<T>(&mut self, job: &Job, bring: impl FnOnce(&mut Compiler<'static>, Joined) -> T) -> Result<T, Refused> {
        let work = Box::into_raw(Box::<Work>::default());
        // SAFETY: the work is given back in `give_back` alone, once nothing in the program's lists is a piece of it: `cut` takes out what the
        // admission added, and `keep` writes it into a buffer of the program's own first
        let lent: &'static Work = unsafe { &*work };
        let before = self.marks();
        let mut ready = Ready {
            work,
            before,
            replaced: vec![],
            redirected: vec![],
            sources: vec![],
            exports: vec![],
            unset: vec![],
            code: 0,
            coded: job.code.is_some(),
        };
        let made = self.compile(job, lent, &mut ready, bring);
        self.ready = Some(ready);
        if made.is_err() {
            self.undo();
        }
        made
    }

    fn compile<T>(&mut self, job: &Job, work: &'static Work, ready: &mut Ready, bring: impl FnOnce(&mut Compiler<'static>, Joined) -> T) -> Result<T, Refused> {
        let refused = |why: &str| Refused { why: why.into(), bad: vec![], count: 0 };
        let path = match &job.code {
            Some(_) => format!("{}:{}:{}", if job.app { "admitapp" } else { "admitcode" }, self.codes + 1, job.name),
            None => job.name.clone(),
        };
        let mut keep = work.texts.keeper();
        let root = Root { path: &path, name: &job.name, text: job.code.as_deref(), again: job.replaces && job.code.is_none() };
        let unit = Unit::load_root(&root, &self.sources, self.places.clone(), &work.files, &mut keep, &mut self.choices, &[]);
        if unit.files.len() == unit.top {
            return Err(refused(if unit.missing > 0 { "it cannot be read" } else { "it is already admitted (Ring loads a file once)" }));
        }
        if refuse::respelling(&unit).is_some() {
            return Err(refused("Ring would read an implicit file beside it (C-28)"));
        }
        if refuse::never_ending(&unit) > 0 {
            return Err(refused("a file does not scan (an unclosed literal or comment)"));
        }
        if unit.missing > 0 {
            return Err(refused("a load names a file that cannot be opened"));
        }
        if let Some(at) = unit.files[unit.top..].iter().position(|f| f.profile.is_some()).filter(|_| !planted("proof-joins")) {
            let who = if at == 0 { "it" } else { super::spell::basename(unit.files[unit.top + at].path) };
            return Err(refused(&format!("NOT_CLOSED -- {who} is in the proof profile, and a program that takes files while it runs is not closed")));
        }
        let app = job.app.then(|| keep.text(job.name.as_bytes()));
        ready.sources = unit.files[unit.top..].iter().map(|f| (same_file(f.path), (f.path.to_string(), f.name.to_string()))).collect();
        let mut c = Compiler::of(unit, keep);
        c.trade(&mut self.lists);
        let m = &ready.before;
        c.base = super::onto::Base { files: m.files, funcs: m.funcs, classes: m.classes, konst: m.konst, code: 0 };
        c.choice_files = m.files;
        (c.replacing, c.app) = (job.replaces, app);
        let joined = c.join(&self.unset, self.code as u32, &job.exports, &self.exports);
        let made = match joined {
            Ok((j, exports)) => {
                ready.exports = exports;
                ready.redirected = (0..m.funcs as u32).filter(|&f| c.funcs[f as usize].replaced_by.is_some_and(|b| b as usize >= m.funcs)).collect();
                ready.code = c.code.len();
                ready.unset = c.reads_unset(j.start);
                Ok(bring(&mut c, j))
            }
            Err(why) => Err(c.refusal(why)),
        };
        ready.replaced = std::mem::take(&mut c.replaced);
        self.maybe.append(&mut c.maybe_new);
        c.trade(&mut self.lists);
        made
    }

    /// The program goes on without the admission that was compiled last.
    pub fn undo(&mut self) {
        let Some(mut r) = self.ready.take() else { return };
        for f in r.redirected {
            self.lists.funcs[f as usize].replaced_by = None;
        }
        if !r.replaced.is_empty() {
            self.lists.method_maps.clear();
        }
        // a class defined twice was replaced twice
        while let Some(x) = r.replaced.pop() {
            self.lists.classes[usize::from(x.cid)] = x.was;
        }
        self.cut(&r.before);
        // SAFETY: it came from `Box::into_raw` in `admit`; the compiler that read it is gone, and `cut` left nothing of it in the lists
        drop(unsafe { Box::from_raw(r.work) });
    }

    /// Everything after these marks is forgotten.
    pub fn cut(&mut self, to: &Marks) {
        let l = &mut self.lists;
        l.func_names.cut(to.funcs, l.funcs.len(), |i| if l.funcs[i].owner.is_none() { l.funcs[i].name } else { b"" });
        l.class_names.cut(to.classes, l.classes.len(), |i| l.classes[i].name);
        l.global_names.cut(to.globals, l.globals.len(), |i| l.globals[i]);
        for n in l.names.drain(to.names..) {
            l.name_map.remove(&n.to_ascii_lowercase());
        }
        let maybe = l.funcs.drain(to.funcs..).any(|f| f.maybe);
        if maybe {
            l.maybe_again();
        }
        l.classes.truncate(to.classes);
        l.method_maps.truncate(to.classes);
        l.globals.truncate(to.globals);
        l.forget_konst(to.konst);
        l.konst.truncate(to.konst);
        for a in self.maybe.drain(to.maybe..) {
            l.maybe_attrs.remove(a);
        }
        self.unset.retain(|_, f| (*f as usize) < to.funcs);
        self.sources.truncate(to.files);
        self.exports.truncate(to.exports);
        self.code = to.code;
        for b in self.held.drain(to.held..) {
            // SAFETY: it came from `Box::into_raw` in `keep`, and what the lists held of it was taken out above
            drop(unsafe { Box::from_raw(b) });
        }
    }

    /// What was compiled last is the program's: its texts and lists are written into one buffer, and read back from it.
    pub fn keep(&mut self) {
        let Some(r) = self.ready.take() else { return };
        let (l, m) = (&mut self.lists, &r.before);
        let by_letters = |(i, k): (usize, &Konst<'static>)| (*k, matches!(k, Konst::Text(t, _) if l.konst_map.get(t) == Some(&(i as i32))));
        let konst: Vec<_> = l.konst.iter().enumerate().skip(m.konst).map(by_letters).collect();
        l.forget_konst(m.konst);
        l.konst.truncate(m.konst);
        let mut b = vec![];
        r.sources.put(&mut b);
        let funcs = l.funcs.split_off(m.funcs);
        let again = funcs.iter().any(|f| f.maybe);
        funcs.put(&mut b);
        l.classes.split_off(m.classes).put(&mut b);
        for x in &r.replaced {
            l.classes[usize::from(x.cid)].put(&mut b);
        }
        l.names.split_off(m.names).put(&mut b);
        l.globals.split_off(m.globals).put(&mut b);
        konst.put(&mut b);
        let maybe = self.maybe.split_off(m.maybe);
        for a in &maybe {
            l.maybe_attrs.remove(a);
        }
        maybe.put(&mut b);
        let b = Box::into_raw(b.into_boxed_slice());
        self.held.push(b);
        // SAFETY: the buffer is given back in `cut` alone, with everything that was read from it
        let mut from = In(unsafe { &*b });
        let back = l.take_back(&mut from, &r.replaced, &mut self.sources, &mut self.maybe);
        assert!(back.is_some(), "what was written is read back");
        if again {
            l.maybe_again();
        }
        for (name, f) in r.unset {
            self.unset.entry(name).or_insert(f);
        }
        self.exports.extend(r.exports);
        self.code += r.code;
        self.codes += usize::from(r.coded);
        // SAFETY: it came from `Box::into_raw` in `admit`; the compiler that read it is gone, and what the lists held of it stands in `b` now
        drop(unsafe { Box::from_raw(r.work) });
    }

    /// The first text of the program's lists that stands in none of its buffers: there is none.
    pub fn stray(&self) -> Option<String> {
        let ours = |t: &[u8]| {
            let at = t.as_ptr() as usize;
            // SAFETY: a buffer of the program is given back in `cut` alone
            t.is_empty() || self.held.iter().map(|b| unsafe { &**b }.as_ptr_range()).any(|r| at >= r.start as usize && at + t.len() <= r.end as usize)
        };
        let l = &self.lists;
        // what the compiler names itself is written in the compiler
        let own = |t: &[u8]| t.starts_with(b"@@") || t == b"this" || ours(t);
        let of = |f: &Func| own(f.name) && f.params.iter().all(|p| own(p)) && f.locals.iter().all(|v| own(v.name)) && f.sig.is_none_or(ours);
        let laid = |c: &ClassInfo| ours(c.name) && ours(c.parent_name) && c.attrs.iter().all(|a| ours(a.name));
        let named = |what: &str, t: &[u8]| Some(format!("{what} {}", String::from_utf8_lossy(t)));
        if let Some(f) = l.funcs.iter().find(|f| !of(f)) {
            return named("function", f.name);
        }
        if let Some(c) = l.classes.iter().find(|c| !laid(c)) {
            return named("class", c.name);
        }
        let texts = l.konst.iter().map(Konst::text).chain(l.konst_map.keys().copied());
        let keys = l.konst_first.keys().filter_map(|k| if let Key::Text(t) = k { Some(*t) } else { None });
        let all = l.names.iter().chain(&l.globals).chain(&self.maybe).chain(&l.maybe_attrs).chain(l.maybe_funcs.keys()).copied();
        all.chain(texts).chain(keys).find(|t| !ours(t)).and_then(|t| named("text", t))
    }
}

impl Lists<'static> {
    /// the constants from `from` on are found by nothing
    fn forget_konst(&mut self, from: usize) {
        for (i, k) in self.konst.iter().enumerate().skip(from) {
            if let Konst::Text(t, _) = k
                && self.konst_map.get(t) == Some(&(i as i32))
            {
                self.konst_map.remove(t);
            }
            if let Some(key) = k.key()
                && self.konst_first.get(&key) == Some(&(i as u32))
            {
                self.konst_first.remove(&key);
            }
        }
        self.konst_read = self.konst_read.min(from);
    }

    fn maybe_again(&mut self) {
        self.maybe_funcs.clear();
        for f in self.funcs.iter().filter(|f| f.maybe) {
            *self.maybe_funcs.entry(f.name).or_default() |= if f.owner.is_some() { 2 } else { 1 };
        }
    }

    /// what `keep` wrote
    fn take_back(
        &mut self,
        from: &mut In<'static>,
        replaced: &[Replaced<'static>],
        sources: &mut Vec<Source<'static>>,
        maybe: &mut Vec<&'static [u8]>,
    ) -> Option<()> {
        sources.extend(Vec::<(&str, (&str, &str))>::take(from)?.into_iter().map(|(key, (path, name))| Source { path, name, key, profile: None }));
        self.funcs.append(&mut Pack::take(from)?);
        self.classes.append(&mut Pack::take(from)?);
        for x in replaced {
            self.classes[usize::from(x.cid)] = Pack::take(from)?;
        }
        self.names.append(&mut Pack::take(from)?);
        self.globals.append(&mut Pack::take(from)?);
        for (k, by_letters) in Vec::<(Konst<'static>, bool)>::take(from)? {
            if let (Konst::Text(t, _), true) = (k, by_letters) {
                self.konst_map.insert(t, self.konst.len() as i32);
            }
            self.konst.push(k);
        }
        let new = Vec::<&'static [u8]>::take(from)?;
        self.maybe_attrs.extend(new.iter().copied());
        maybe.extend(new);
        Some(())
    }
}

impl<'t> Compiler<'t> {
    /// Where these files read a name that nothing gives a value: its number, and the function, for each that is no top level.
    fn reads_unset(&self, start: u32) -> Vec<(u16, u32)> {
        let from = self.base.funcs;
        let mut begins: Vec<(u32, u32)> = self.funcs[from..].iter().zip(from as u32..).filter(|f| f.0.emitted).map(|(f, i)| (f.entry - start, i)).collect();
        begins.ordered();
        let mut out = vec![];
        for (at, i) in self.code.iter().enumerate().filter(|(_, i)| i.op == Op::r24 && i.d >= 0) {
            let k = begins.partition_point(|b| b.0 as usize <= at);
            if let Some(&(_, f)) = k.checked_sub(1).map(|k| &begins[k])
                && !self.funcs[f as usize].is_main
            {
                out.push((i.d as u16, f));
            }
        }
        out
    }

    /// the words of a refusal, and the first statements it is about
    fn refusal(&self, why: Vec<u8>) -> Refused {
        let whole = |r: &super::Refusal| {
            let file = self.file_of(r.src).map_or("", |f| self.files[usize::from(f)].path);
            Bad { file: file.into(), row: r.row, func: r.func.to_vec(), kind: r.kind.to_vec(), text: r.text.to_vec() }
        };
        let said = why.ends_with(b"statement(s) do not compile");
        let bad = if said { self.refusals.iter().take(8).map(whole).collect() } else { vec![] };
        Refused { why, bad, count: if said { self.refusals.len() } else { 0 } }
    }
}
