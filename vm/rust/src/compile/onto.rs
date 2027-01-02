//! A library compiled once for the programs whose first statement loads it, and a program compiled on it: its files are read and compiled after
//! the library's, as if both had been compiled together. Where a program would have changed what the library became, the library does not apply
//! and the program is compiled whole: it declares a name the library looked for.
use super::konst::{Konst, choice_head, choice_values};
use super::load::{File, Profile, Unit, same_file};
use super::{Attr, Class, ClassInfo, Compiler, Func, Hold, Local, R, Stop, link};
use crate::check::whole::opens;
use crate::decimal::Dec;
use crate::keep::Keeper;
use crate::kept::{In, Pack, Runs, absolute, pack};
use crate::lift;
use crate::op::Instr;
use crate::order::InOrder;
use crate::plant::planted;
use crate::tree::nowhere;
use std::cell::RefCell;
use std::collections::BTreeSet;

/// How much of each list a library filled: all 0 for a program compiled whole.
#[derive(Clone, Copy, Debug, Default)]
pub struct Base {
    pub files: usize,
    pub funcs: usize,
    pub classes: usize,
    pub konst: usize,
    pub code: usize,
}

/// How a library looked for a name that none of its files declares.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Want {
    /// a function, a class, a record or a choice
    Named = b'n',
    /// an attribute, between the braces of an object
    Attribute = b'a',
    /// what may be none
    Maybe = b'm',
    /// a member, as it is spelled
    Spelled = b's',
}

/// the names a library looked for, each after the letter of its `Want`
pub type Wants = RefCell<BTreeSet<Vec<u8>>>;

fn wanted_as(how: Want, name: &[u8]) -> Vec<u8> {
    let mut w = vec![how as u8];
    match how {
        Want::Named | Want::Attribute => w.extend(name.to_ascii_lowercase()),
        Want::Maybe | Want::Spelled => w.extend(name),
    }
    w
}

/// A file of a library, as the programs on it name it.
pub struct Source<'t> {
    pub path: &'t str,
    pub name: &'t str,
    /// what it is known by, whatever the way to it
    pub key: &'t str,
    /// what it says on its first line, when it is in the proof profile
    pub profile: Option<Profile<'t>>,
}

impl<'t> Source<'t> {
    pub fn file(&self) -> File<'t> {
        File { path: self.path, name: self.name, haro: lift::is_haro(self.path), root: nowhere(), written: b"", forged: false, inserts: &[], marks: None, fault: None, profile: self.profile }
    }
}

/// What a compiled library leaves: every list of its compiler that a later file can ask about.
#[derive(Default)]
pub struct Library<'t> {
    pub sources: Vec<Source<'t>>,
    /// what its files do that a check of a program on it must know: check/whole.rs, `opens`
    pub opens: u8,
    code: Vec<Instr>,
    rows: Vec<u32>,
    file_ids: Runs<u16>,
    names: Vec<&'t [u8]>,
    pub globals: Vec<&'t [u8]>,
    /// each constant, and whether a text of its letters is looked for by them
    konst: Vec<(Konst<'t>, bool)>,
    pub funcs: Vec<Func<'t>>,
    pub classes: Vec<ClassInfo<'t>>,
    /// the attributes that may hold none
    maybe: Vec<&'t [u8]>,
    /// in order
    wants: Vec<&'t [u8]>,
    /// for the walk of promises: what each call of a method is known to go to, ten bytes each, and the code that no function runs
    sites: &'t [u8],
    dead: Vec<(u32, u32)>,
    unending: Vec<super::promise::Unending<'t>>,
}

pack!(Source<'t>, Source { path, name, key, profile });
pack!(Profile<'t>, Profile { row, doors, listed, of });
pack!(Library<'t>, Library { sources, opens, code, rows, file_ids, names, globals, konst, funcs, classes, maybe, wants, sites, dead, unending });
pack!(Attr<'t>, Attr { name, slot });
pack!(Hold<'t>, Hold { name, of });
pack!(Local<'t>, Local { name, reg, class } .. Local { name, reg, class, declared: true, cls: None, cls_bad: false, elem: Class::Ref });
pack!(Func<'t>, Func { name, params, locals, entry, id, mask, frame, name_idx, owner, ret, ret_elem, poisoned, poisoned_own, is_main, called, emitted, maybe, promise, head, file, goes, asks, sig }
    .. Func::new(name, nowhere()));
pack!(ClassInfo<'t>, ClassInfo { name, parent_name, parent, attrs_fn, attrs_done, attrs, holds, methods, id, is_record, inherited }
    .. ClassInfo::new(name, nowhere(), id));

impl<'t> Pack<'t> for Class {
    fn put(&self, out: &mut Vec<u8>) {
        out.push(*self as u8);
    }

    fn take(from: &mut In<'t>) -> Option<Class> {
        [Class::Unknown, Class::Int, Class::List, Class::Str, Class::Ref].get(usize::from(u8::take(from)?)).copied()
    }
}

impl<'t> Pack<'t> for Konst<'t> {
    fn put(&self, out: &mut Vec<u8>) {
        match *self {
            Konst::Int(i) => (0u8, i).put(out),
            Konst::Num(f) => (1u8, f).put(out),
            Konst::Bool(b) => (2u8, b).put(out),
            Konst::Dec(d) => (3u8, d).put(out),
            Konst::Text(t, mark) => (4u8, (t, mark)).put(out),
        }
    }

    fn take(from: &mut In<'t>) -> Option<Konst<'t>> {
        Some(match u8::take(from)? {
            0 => Konst::Int(Pack::take(from)?),
            1 => Konst::Num(Pack::take(from)?),
            2 => Konst::Bool(Pack::take(from)?),
            3 => Konst::Dec(Dec::take(from)?),
            4 => Konst::Text(Pack::take(from)?, Pack::take(from)?),
            _ => return None,
        })
    }
}

impl<'t> Compiler<'t> {
    /// a name is looked for, and nothing declares it
    pub fn looked(&self, how: Want, name: &[u8]) {
        if let Some(w) = &self.wants {
            w.borrow_mut().insert(wanted_as(how, name));
        }
    }

    /// What is left of a library once it is compiled. The place each of its calls goes to is written into it, since nothing moves a function.
    pub fn into_library(mut self) -> Library<'t> {
        self.join_calls();
        let mut keep = self.keep;
        let mut text = |t: String| std::str::from_utf8(keep.text(t)).unwrap_or_default();
        let sources = self.files.iter().map(|f| Source { path: text(absolute(f.path)), name: f.name, key: text(same_file(f.path)), profile: f.profile }).collect();
        for &n in &self.natives {
            self.looked(Want::Named, self.names[usize::from(n)]);
        }
        let by_letters = |(i, k): (usize, &Konst<'t>)| (*k, matches!(k, Konst::Text(t, _) if self.konst_map.get(t) == Some(&(i as i32))));
        let konst = self.konst.iter().enumerate().map(by_letters).collect();
        let mut maybe: Vec<_> = self.maybe_attrs.into_iter().collect();
        maybe.ordered();
        let wants = self.wants.unwrap_or_default().into_inner();
        let sites: Vec<u8> = self.sites.iter().flat_map(|s| [&s.at.to_le_bytes()[..], &s.to.to_le_bytes(), &s.under.to_le_bytes()].concat()).collect();
        Library {
            sources,
            opens: self.files.iter().fold(0, |all, f| all | opens(f.root.src())),
            code: self.code,
            rows: self.rows,
            file_ids: Runs(self.file_ids),
            names: self.names,
            globals: self.globals,
            konst,
            funcs: self.funcs,
            classes: self.classes,
            maybe,
            wants: wants.into_iter().map(|w| keep.text(w)).collect(),
            sites: keep.text(sites),
            dead: self.dead,
            unending: self.unending,
        }
    }

    /// Compile a program on a library, whose files `unit` begins with.
    pub fn onto(unit: Unit<'t>, lib: Library<'t>, keep: Keeper<'t>) -> Result<(Compiler<'t>, link::Program), (Stop, &'t [u8])> {
        let mut c = Compiler::on(unit, lib, keep);
        match c.front().and_then(|()| c.finish()) {
            Ok(p) => Ok((c, p)),
            Err(e) => Err((e, c.blocked)),
        }
    }

    /// `questioned`, of a program on a library
    pub fn questioned_onto(unit: Unit<'t>, lib: Library<'t>, keep: Keeper<'t>) -> Result<Compiler<'t>, (Stop, &'t [u8])> {
        let mut c = Compiler::on(unit, lib, keep);
        c.census = true;
        match c.front() {
            Ok(()) => Ok(c),
            Err(e) => Err((e, c.blocked)),
        }
    }

    /// the compiler of a program, holding what its library left
    fn on(unit: Unit<'t>, lib: Library<'t>, keep: Keeper<'t>) -> Compiler<'t> {
        let mut c = Compiler::of(unit, keep);
        c.base = Base { files: c.base.files, funcs: lib.funcs.len(), classes: lib.classes.len(), konst: lib.konst.len(), code: lib.code.len() };
        c.choice_files = c.base.files;
        (c.code, c.rows, c.file_ids) = (lib.code, lib.rows, lib.file_ids.0);
        for (i, n) in lib.names.iter().enumerate() {
            c.name_map.insert(n.to_ascii_lowercase(), i as u16);
        }
        // a global of the library may be given an object of any class
        c.global_cls = lib.globals.iter().map(|g| (g.to_ascii_lowercase(), None)).collect();
        (c.names, c.globals) = (lib.names, lib.globals);
        for (i, (k, by_letters)) in lib.konst.into_iter().enumerate() {
            if let (Konst::Text(t, _), true) = (k, by_letters) {
                c.konst_map.insert(t, i as i32);
            }
            c.konst.push(k);
        }
        for f in lib.funcs.iter().filter(|f| f.maybe) {
            *c.maybe_funcs.entry(f.name).or_default() |= if f.owner.is_some() { 2 } else { 1 };
        }
        c.maybe_attrs = lib.maybe.into_iter().collect();
        (c.funcs, c.classes) = (lib.funcs, lib.classes);
        c.under = lib.wants;
        (c.base_sites, c.dead, c.unending) = (lib.sites, lib.dead, lib.unending);
        c
    }

    pub(super) fn does_not_apply(&mut self, name: &'t [u8]) -> Stop {
        self.blocked = name;
        Stop::PrefixInapplicable
    }

    /// whether the library under this program looked for a name; a member is wanted when its letters are the same and its case is not
    fn wanted(&self, how: Want, name: &[u8]) -> bool {
        let off = match how {
            Want::Named => planted("named-by-library"),
            Want::Attribute => planted("attribute-of-library"),
            Want::Maybe => planted("maybe-of-library"),
            Want::Spelled => planted("spelled-by-library"),
        };
        if off {
            return false;
        }
        if how == Want::Spelled {
            let from = self.under.partition_point(|w| w[0] < how as u8);
            return self.under[from..].iter().take_while(|w| w[0] == how as u8).any(|w| w[1..].eq_ignore_ascii_case(name) && &w[1..] != name);
        }
        self.under.binary_search(&&wanted_as(how, name)[..]).is_ok()
    }

    /// Whether the library under this program is what it would have been in one compile with it: no name the program declares is one the
    /// library declares too, or looked for.
    pub(super) fn applies(&mut self) -> R {
        let b = self.base;
        if b.funcs == 0 || planted("applies") {
            return Ok(());
        }
        for i in b.funcs..self.funcs.len() {
            let name = self.funcs[i].name;
            // what the compiler names itself is never called by its name
            if self.funcs[i].owner.is_some() || name.starts_with(b"@@") {
                continue;
            }
            if self.wanted(Want::Named, name) || self.find_func_quiet(name) != Some(i) {
                return Err(self.does_not_apply(name));
            }
        }
        let (was, new) = self.classes.split_at(b.classes);
        if let Some(name) = new.iter().map(|x| x.name).find(|n| was.iter().any(|y| y.name.eq_ignore_ascii_case(n))) {
            return Err(self.does_not_apply(name));
        }
        let mut found = None;
        for x in new {
            if self.wanted(Want::Named, x.name) {
                found = Some(x.name);
            }
            for a in &x.attrs {
                let maybe = self.maybe_attrs.contains(a.name) && self.wanted(Want::Maybe, a.name);
                if maybe || self.wanted(Want::Attribute, a.name) || self.wanted(Want::Spelled, a.name) {
                    found = Some(a.name);
                }
            }
        }
        for f in self.funcs[b.funcs..].iter().filter(|f| f.owner.is_some()) {
            if self.wanted(Want::Spelled, f.name) || f.maybe && self.wanted(Want::Maybe, f.name) {
                found = Some(f.name);
            }
        }
        for m in self.files[b.files..].iter().filter_map(|f| f.marks) {
            for ch in &m.choices {
                let other = |head: u32| !choice_values(&self.konst, head).iter().map(Konst::text).eq(ch.values.iter().map(|v| &v[..]));
                match choice_head(&self.konst[..b.konst], &ch.name) {
                    Some(head) if other(head) && !planted("choice") => found = Some(&ch.name[..]),
                    None if self.wanted(Want::Named, &ch.name) => found = Some(&ch.name[..]),
                    _ => {}
                }
            }
        }
        found.map_or(Ok(()), |name| Err(self.does_not_apply(name)))
    }
}
