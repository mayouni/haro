//! What a file in the proof profile may do (D159; doc/PROOF.md, section 6), asked of the code once it is written. The profile adds no form, it
//! refuses what an ordinary file may write:
//!
//! - a function that says no `uses` uses nothing (`SILENT`);
//! - what a function may do counts, where an ordinary promise asks what it does for certain: of a method that is one of several, every one; and what
//!   only the run knows is refused wherever it is reached, in the files that say no profile too;
//! - the file's `needs` bounds its headers and its statements, and that of the program's first file the statements of every file.
//!
//! Nothing here says that a program is proved (D108).
use crate::order::InOrder;
use super::{Broken, Edge, REFUSED, Unused, Walk, What, asks, quoted, targets};
use crate::builtin::Builtin as B;
use crate::compile::spell::basename;
use crate::hash::{Map, Set};
use crate::op::Op;
use crate::plant::planted;
use crate::promise::{self, ALL, DOOR_OF, DYNAMIC_LOAD, PROOF, SILENT, USES};
use crate::words;
use std::collections::VecDeque;

const NONE: &str = ", which is none in the proof profile";

pub(super) struct Held<'w, 'a, 't> {
    w: &'w Walk<'a, 't>,
    /// what each function that is followed may open, and those that come to something that only the run knows
    may: Map<u32, u16>,
    open: Set<u32>,
    /// the functions whose header says more than their file needs: they are refused, and open nothing
    past: Set<u32>,
    /// the functions that hold the statements at the top, a kept library's first
    tops: Vec<u32>,
    /// the program's first file, when it is in the profile: it speaks for every statement
    root: Option<u16>,
}

/// a place on the way from a function to what it comes to: the functions between, the words of the last, and its line
struct Way {
    through: Vec<u8>,
    last: Vec<u8>,
    line: Vec<u8>,
}

impl<'w, 'a, 't> Held<'w, 'a, 't> {
    pub(super) fn of(w: &'w Walk<'a, 't>, said: &[u32]) -> Held<'w, 'a, 't> {
        let c = w.c;
        let tops: Vec<u32> = c.funcs.iter().zip(0..).filter(|f| f.0.is_main && f.0.emitted).map(|f| f.1).collect();
        // a library that is being kept speaks for its own statements: the program that stands on it is another
        let first = (c.base.files as u16, c.files.get(c.base.files));
        let root = first.1.and_then(|f| f.profile).filter(|_| c.wants.is_none() || planted("library-root")).map(|_| first.0);
        let mut h = Held { w, may: Map::default(), open: Set::default(), past: Set::default(), tops, root };
        h.past = said.iter().copied().filter(|&f| h.beyond(f) != 0).collect();
        let held = c.funcs.iter().zip(0..).filter(|f| !f.0.is_main && c.files.get(usize::from(f.0.file)).is_some_and(|x| x.profile.is_some()));
        let from: Vec<u32> = held.map(|f| f.1).chain(h.tops.iter().copied()).chain(c.main_function().map(|f| f as u32)).collect();
        let all = w.reached_through(from.into_iter(), &|g| h.follows(g));
        loop {
            let mut changed = false;
            for &f in &all {
                let edges = w.edges(f);
                let now = edges.iter().fold(0, |d, e| d | h.opens(e));
                changed |= h.may.insert(f, now).unwrap_or(0) != now;
                if !h.open.contains(&f) && edges.iter().any(|e| h.comes_open(e)) {
                    h.open.insert(f);
                    changed = true;
                }
            }
            if !changed {
                return h;
            }
        }
    }

    fn promise(&self, g: u32) -> u16 {
        self.w.c.funcs[g as usize].promise
    }

    /// whether what a function does is asked in it, for who calls it: one in the profile is held to what it says, and Haro's own to nothing
    fn follows(&self, g: u32) -> bool {
        self.promise(g) & PROOF == 0 && !self.w.own(g)
    }

    /// the doors that a header names and that its file does not need
    fn beyond(&self, f: u32) -> u16 {
        let g = &self.w.c.funcs[f as usize];
        let needs = self.w.c.files.get(usize::from(g.file)).and_then(|f| f.profile).map_or(ALL, |p| p.doors);
        if g.promise & PROOF == 0 || planted("beyond") { 0 } else { g.promise & ALL & !needs }
    }

    /// the doors that a call of a function may open
    fn gives(&self, g: u32) -> u16 {
        let says = self.promise(g);
        if self.w.own(g) {
            self.w.own_doors(g)
        } else if says & REFUSED != 0 || self.past.contains(&g) {
            0
        } else if says & USES != 0 {
            says & ALL
        } else {
            self.may.get(&g).copied().unwrap_or(0)
        }
    }

    fn opens(&self, e: &Edge) -> u16 {
        let doors = match &e.what {
            What::Built(_, Some(_)) => 0,
            What::Built(b, None) => DOOR_OF[*b as usize],
            What::Native(n) => promise::native(&self.w.c.names[usize::from(*n)].to_ascii_lowercase()).unwrap_or(0),
            What::Method { to, .. } if planted("may") => to.iter().map(|&g| self.gives(g)).reduce(|a, b| a & b).unwrap_or(0),
            _ => targets(e).iter().fold(0, |d, &g| d | self.gives(g)),
        };
        // a library is no door of the profile: what loads one is refused by another name
        doors & !DYNAMIC_LOAD
    }

    /// whether a function stands in a `.ring` file, whose rules say nothing of all this
    fn ring(&self, g: u32) -> bool {
        self.ring_file(self.w.c.funcs[g as usize].file) && !self.w.own(g)
    }

    fn ring_file(&self, file: u16) -> bool {
        self.w.c.files.get(usize::from(file)).is_some_and(|f| !f.haro)
    }

    fn file(&self, file: u16) -> &'t str {
        self.w.c.files.get(usize::from(file)).map_or("?", |f| basename(f.path))
    }

    /// Why what stands at an edge is known to the run alone
    fn unknown(&self, e: &Edge) -> Option<Vec<u8>> {
        let (w, word) = (self.w, || self.w.word(e));
        // who may give an object a method while the program runs
        let gives = || match w.adds {
            Some(at) => Some(words!["AddMethod, ", w.line(at), ", may give an object "]),
            None => w.joins.then(|| b"a file that joins the program may give an object ".to_vec()),
        };
        Some(match &e.what {
            What::Built(b, _) if promise::runs_a_text(*b) => words![word(), " runs a text that only the run knows"],
            What::Built(B::addmethod, _) => words![word(), " gives an object a method that only the run knows"],
            What::Built(B::loadlib, _) => words![word(), " loads functions that Haro does not read"],
            What::Native(n) if promise::native(&w.c.names[usize::from(*n)].to_ascii_lowercase()).is_none() => {
                words!["no file of the program declares ", quoted(&word())]
            }
            What::Value => b"`call` runs a function that only the run knows".to_vec(),
            What::Late => b"`new` makes an object of a class that only the run knows".to_vec(),
            What::Method { fresh: false, name, .. } if let (Some(who), false) = (gives(), planted("given")) => {
                words![who, "another ", quoted(w.c.names[usize::from(*name)])]
            }
            What::Asked(_) if let (Some(who), false) = (gives(), planted("given-asked")) => {
                if self.operator(e) { words![who, "another `operator`"] } else { words![who, "its own way to hold ", quoted(&word())] }
            }
            _ => {
                let g = *targets(e).iter().find(|g| self.ring(**g)).filter(|_| !planted("ring-called"))?;
                let (name, file) = (w.c.titled(g), self.file(w.c.funcs[g as usize].file));
                words![quoted(&name), " is of ", file, ": a .ring file is outside the proof profile"]
            }
        })
    }

    fn comes_open(&self, e: &Edge) -> bool {
        self.unknown(e).is_some() || targets(e).iter().any(|g| self.follows(*g) && self.open.contains(g))
    }

    // ---- what is said

    /// whether an edge is an operator's, which no word names
    fn operator(&self, e: &Edge) -> bool {
        matches!(e.what, What::Asked(_)) && !matches!(self.w.c.code[e.at as usize].op, Op::gattrn | Op::sattrn)
    }

    /// whether the function that an edge enters is one of several that answer there
    fn one_of(&self, e: &Edge) -> bool {
        matches!(&e.what, What::Asked(_)) || matches!(&e.what, What::Method { to, .. } if to.len() > 1)
    }

    /// `` `Keep` may be `Clocked.Keep`, which `` uses [clock] -- or the function alone, where no other answers
    fn names(&self, e: &Edge, g: u32) -> Vec<u8> {
        let name = quoted(&self.w.c.titled(g));
        if !self.one_of(e) {
            return words![name, " "];
        }
        let who = if self.operator(e) { b"an operator".to_vec() } else { quoted(&self.w.word(e)) };
        words![who, " may be ", name, ", which "]
    }

    /// what needs a door at an edge, and the way to it
    fn needs(&self, e: &Edge, door: u16) -> Vec<u8> {
        let needs = |who: Vec<u8>| words![who, "needs ", promise::first(door)];
        let Some(&g) = targets(e).iter().find(|g| self.gives(**g) & door != 0) else { return needs(words![self.w.word(e), " "]) };
        if self.w.own(g) {
            return needs(if self.one_of(e) { self.names(e, g) } else { words![self.w.word(e), " "] });
        }
        if self.promise(g) & USES != 0 {
            return words![self.names(e, g), "uses ", promise::listed(self.promise(g) & ALL)];
        }
        let last = |e: &Edge| {
            if self.opens(e) & door == 0 {
                return None;
            }
            let by = targets(e).iter().copied().find(|&g| self.gives(g) & door != 0 && (self.promise(g) & USES != 0 || self.w.own(g)));
            match by {
                Some(g) if self.promise(g) & USES != 0 => {
                    Some(words![quoted(&self.w.c.titled(g)), ", which uses ", promise::listed(self.promise(g) & ALL)])
                }
                Some(_) => Some(self.w.word(e)),
                None => targets(e).is_empty().then(|| self.w.word(e)),
            }
        };
        let way = self.way(g, &last, &|h| self.gives(h) & door != 0);
        words![needs(self.names(e, g)), ": ", way.through, way.last, ", ", way.line]
    }

    /// what an edge comes to that only the run knows, and the way to it
    fn unclosed(&self, e: &Edge) -> Option<Vec<u8>> {
        if let Some(why) = self.unknown(e) {
            return Some(why);
        }
        let g = *targets(e).iter().find(|g| self.follows(**g) && self.open.contains(g))?;
        let way = self.way(g, &|e| self.unknown(e), &|h| self.open.contains(&h));
        let through = if way.through.is_empty() { vec![] } else { words!["through ", &way.through[..way.through.len() - 7], ", "] };
        Some(words![self.names(e, g), "is not closed: ", through, way.last, ", ", way.line])
    }

    /// the shortest way from a function to an edge that `last` has words for, through functions that `into` says lead there
    fn way(&self, g: u32, last: &dyn Fn(&Edge) -> Option<Vec<u8>>, into: &dyn Fn(u32) -> bool) -> Way {
        let (mut open, mut before) = (VecDeque::from([g]), Map::<u32, u32>::default());
        while let Some(f) = open.pop_front() {
            for e in self.w.edges(f).iter() {
                if let Some(last) = last(e) {
                    let back = |f: &u32| before.get(f).copied().filter(|b| *b != g);
                    let mut names: Vec<u32> = std::iter::successors((f != g).then_some(f), back).collect();
                    names.reverse();
                    let through = names.iter().flat_map(|f| words![quoted(&self.w.c.titled(*f)), ", then "]).collect();
                    return Way { through, last, line: self.w.line(self.stands(e, f)) };
                }
                for &h in targets(e).iter().filter(|h| self.follows(**h) && into(**h)) {
                    if h != g && !before.contains_key(&h) {
                        before.insert(h, f);
                        open.push_back(h);
                    }
                }
            }
        }
        Way { through: vec![], last: b"what it calls".to_vec(), line: vec![] }
    }

    /// where the text writes an edge: an operator's stands at the first instruction that may ask one
    fn stands(&self, e: &Edge, f: u32) -> u32 {
        if self.operator(e) { self.asked_in(f, &|_| true).unwrap_or(e.at) } else { e.at }
    }

    fn asked_in(&self, f: u32, file: &dyn Fn(u16) -> bool) -> Option<u32> {
        let &(from, to) = self.w.spans.get(&f)?;
        let c = self.w.c;
        (from..to).find(|&at| asks(c.code[at as usize].op) && file(c.file_ids[at as usize]) && !super::in_any(&self.w.dead, at))
    }

    fn breaks(&self, kind: Vec<u8>, e: &Edge, at: u32) -> Broken {
        let c = self.w.c;
        let sign = match c.code[at as usize].op {
            Op::add => "+",
            Op::sub => "-",
            Op::mul => "*",
            Op::div => "/",
            _ => "operator",
        };
        let word = if self.operator(e) { sign.as_bytes().to_vec() } else { self.w.word(e) };
        Broken { kind, word, row: c.rows[at as usize], file: c.file_ids[at as usize] }
    }

    /// `main.haro needs [clock]`, as the file says it
    fn says(&self, file: u16) -> Vec<u8> {
        let (name, p) = (self.file(file), self.w.c.files[usize::from(file)].profile);
        match p {
            Some(p) if !p.of.is_empty() => words![name, " is of ", p.of, ", which needs ", promise::listed(p.doors)],
            Some(p) if p.listed => words![name, " needs ", promise::listed(p.doors)],
            _ => words![name, " says no `needs`", NONE],
        }
    }

    /// what the profile refuses of a function in it: a header that says more than the file needs, a door that it does not say, and what only the
    /// run knows
    pub(super) fn broken(&self, f: u32) -> Vec<Broken> {
        let g = &self.w.c.funcs[f as usize];
        let who = if g.lambda_at.is_some() { b"a function written in place".to_vec() } else { quoted(&self.w.c.titled(f)) };
        let mut all = vec![];
        let more = self.beyond(f);
        if more != 0 {
            let doors = promise::names(more).collect::<Vec<_>>().join(", ");
            let kind = words!["DOOR_NOT_NEEDED -- ", &who[..], " uses ", doors, ", and ", self.says(g.file), "; written"];
            all.push(Broken { kind, word: g.name.to_vec(), row: g.head, file: g.file });
        }
        let edges = self.w.edges(f);
        if let Some((e, more)) = edges.iter().map(|e| (e, self.opens(e) & !g.promise & ALL)).find(|x| x.1 != 0 && !planted("profile-doors")) {
            let says = if g.promise & SILENT != 0 { words!["says no `uses`", NONE] } else { words!["uses ", promise::listed(g.promise & ALL)] };
            let why = self.needs(e, more & more.wrapping_neg());
            all.push(self.breaks(words!["DOOR_NOT_DECLARED -- ", &who[..], " ", says, ", and ", why, "; written"], e, self.stands(e, f)));
        }
        if let Some((e, why)) = edges.iter().find_map(|e| Some((e, self.unclosed(e)?))).filter(|_| !planted("closed")) {
            all.push(self.breaks(words!["NOT_CLOSED -- ", &who[..], " is in the proof profile, and ", why, "; written"], e, self.stands(e, f)));
        }
        all
    }

    /// What the profile refuses of the statements at the top, each asked what its own file needs and what the program's first file does, for each
    /// function that holds them: one is refused whole, and nothing of it runs.
    pub(super) fn tops(&self) -> Vec<(u32, Vec<Broken>)> {
        let all = self.tops.iter().filter(|&&f| self.promise(f) & REFUSED == 0).map(|&f| (f, self.top(f)));
        all.filter(|x| !x.1.is_empty() && !planted("tops")).collect()
    }

    fn top(&self, f: u32) -> Vec<Broken> {
        let (w, c) = (self.w, self.w.c);
        let own = |file: u16| c.files.get(usize::from(file)).is_some_and(|x| w.own.holds(x.path));
        let proof = |file: u16| c.files.get(usize::from(file)).is_some_and(|x| x.profile.is_some());
        let mut all: Vec<(u32, Broken)> = vec![];
        for e in w.edges(f).iter() {
            let here = c.file_ids[e.at as usize];
            let mut by: Vec<(u16, u32)> = vec![];
            if self.operator(e) {
                // no word of the text says where: each file that is asked has its own first place
                let files = (0..c.files.len() as u16).filter(|&x| proof(x) && Some(x) != self.root);
                by.extend(files.filter_map(|x| Some((x, self.asked_in(f, &|y| x == y)?))));
                by.extend(self.root.and_then(|x| Some((x, self.asked_in(f, &|y| !own(y))?))));
            } else if !own(here) {
                by.extend([Some(here).filter(|x| proof(*x)), self.root.filter(|x| *x != here)].into_iter().flatten().map(|x| (x, e.at)));
            }
            let broken = by.into_iter().find_map(|(file, at)| Some((at, self.breaks(self.top_kind(e, file)?, e, at))));
            all.extend(broken);
        }
        if let Some(root) = self.root {
            all.extend(self.ring_statement(f, root));
            // the last of them enters the program's `Main`, whatever file it stands in
            if Some(&f) == self.tops.last()
                && let Some(main) = c.main_function().filter(|_| !planted("main-of-another"))
            {
                let (e, g) = (Edge { at: c.funcs[main].entry, what: What::Call(main as u32), made: None }, &c.funcs[main]);
                let asked = self.top_kind(&e, root).map(|kind| Broken { kind, word: g.name.to_vec(), row: g.head, file: g.file });
                all.extend(asked.map(|b| (u32::MAX, b)));
            }
        }
        all.in_order(|x| x.0);
        all.dedup_by(|b, a| a.1.kind == b.1.kind && a.1.row == b.1.row && a.1.file == b.1.file);
        all.into_iter().map(|x| x.1).collect()
    }

    /// what the profile of `file` refuses a statement for
    fn top_kind(&self, e: &Edge, file: u16) -> Option<Vec<u8>> {
        let needs = self.w.c.files[usize::from(file)].profile.map_or(0, |p| p.doors);
        let more = self.opens(e) & !needs;
        if more != 0 {
            return Some(words!["DOOR_NOT_NEEDED -- ", self.says(file), ", and ", self.needs(e, more & more.wrapping_neg()), "; written"]);
        }
        Some(words!["NOT_CLOSED -- ", self.file(file), " is in the proof profile, and ", self.unclosed(e)?, "; written"])
    }

    /// the first statement that a `.ring` file adds to a program in the profile
    fn ring_statement(&self, f: u32, root: u16) -> Option<(u32, Broken)> {
        let c = self.w.c;
        let &(from, to) = self.w.spans.get(&f)?;
        let ring = |at: &u32| self.ring_file(c.file_ids[*at as usize]) && !matches!(c.code[*at as usize].op, Op::ret | Op::halt | Op::sig);
        let at = (from..to).find(ring).filter(|_| !planted("ring-statement"))?;
        let (row, file) = (c.rows[at as usize], c.file_ids[at as usize]);
        let kind = words!["NOT_CLOSED -- ", self.file(root), " is in the proof profile, and ", self.file(file), " is a .ring file, which is outside it; written"];
        let text = c.files[usize::from(file)].root.src().split(|b| *b == b'\n').nth(row.saturating_sub(1) as usize).unwrap_or_default();
        let word = if text.is_empty() { self.file(file).as_bytes() } else { text.trim_ascii() };
        Some((at, Broken { kind, word: word.to_vec(), row, file }))
    }

    // ---- what a check tells

    /// the doors that a profile lists and that nothing in its file needs, where all that it does is known
    pub(super) fn unneeded(&self) -> Vec<Unused> {
        let c = self.w.c;
        let files = c.files.iter().zip(0u16..).skip(c.base.files).filter_map(|(f, i)| Some((i, f.profile.filter(|p| p.listed)?)));
        let more = files.filter_map(|(i, p)| {
            let of: Vec<_> = c.funcs.iter().zip(0..).filter(|f| f.0.file == i && !f.0.is_main).collect();
            let said = of.iter().fold(0, |d, f| d | f.0.promise & ALL | self.may.get(&f.1).copied().unwrap_or(0));
            let edges = self.tops.iter().flat_map(|&f| self.w.edges(f).iter().map(|e| (e.at, self.opens(e))).collect::<Vec<_>>());
            let done = edges.filter(|e| self.root == Some(i) || c.file_ids[e.0 as usize] == i).fold(0, |d, e| d | e.1);
            let doors = p.doors & !said & !done;
            let whole = of.iter().all(|f| !f.0.poisoned) && self.tops.iter().all(|&f| !c.funcs[f as usize].poisoned) || planted("unneeded-known");
            let words = || words![self.file(i), " needs ", promise::names(doors).collect::<Vec<_>>().join(", "), ", and nothing in it needs that"];
            (doors != 0 && whole && !planted("unneeded")).then(|| Unused { file: i, row: p.row + 1, words: words() })
        });
        more.collect()
    }
}
