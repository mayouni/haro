//! What a program's text shows of its promises (D158): every function that says `uses [...]` or `total` on its header's line is followed through
//! all it calls, and one that cannot keep its word is refused before any of it runs. What only the run knows -- a function called by a name, a
//! text that is run, which class an object is of -- is held there (run/promise.rs).
//!
//! The code says what calls what, so it is the code that is read, once both passes have written it. Of a library under the program too.
//!
//! Of a file in the proof profile (D159), what its functions and its statements may do is refused here whole, and nothing is left to the run:
//! promise/proof.rs.
mod proof;

use crate::order::InOrder;
use super::share::not_compiled;
use super::spell::basename;
use super::{Compiler, PROLOGUE, R, Refusal, Trapped};
use crate::builtin::Builtin as B;
use crate::forge::Own;
use crate::hash::{Map, Set};
use crate::kept::pack;
use crate::op::Op;
use crate::plant::planted;
use crate::promise::{self, ALL, DOOR_OF, DYNAMIC_LOAD, OWN, PROCESS, PROOF, TOTAL, USES};
use crate::sig::Sig;
use crate::words;
use std::cell::{OnceCell, RefCell};
use std::collections::VecDeque;
use std::rc::Rc;

/// beside what a function says (promise.rs): it is refused, and its body never runs
pub const REFUSED: u16 = 1 << 11;
/// in a `Site`: the object was just made, so no class below its own answers and no one gave it another method
pub const FRESH: u32 = 1 << 31;

/// A call of a method, and the one its object's class `under` is known to have: that one answers, or one of a class below it.
#[derive(Clone, Copy)]
pub struct Site {
    pub at: u32,
    pub to: u32,
    pub under: u16,
}

/// A place whose turns may have no end, in a function that promises one or in a class's first values
pub struct Unending<'t> {
    pub at: u32,
    /// its place in `TURNS`
    what: u8,
    word: &'t [u8],
    row: u32,
    file: u16,
}
pack!(Unending<'t>, Unending { at, what, word, row, file });

const MAY: &str = "may turn for ever -- a `for` counts its turns";
const TURNS: [(&str, &str); 4] = [("a `while`", MAY), ("a `do`", MAY), ("a `for`", "is held to no end there"), ("", "writes the count of its own `for`")];

/// A door that a header or a profile names and that nothing it speaks of needs, for a check
#[derive(Clone)]
pub struct Unused {
    pub file: u16,
    pub row: u32,
    pub words: Vec<u8>,
}

/// The doors a function may open, all it calls included; `open` says why there may be more, and at what line of it
#[derive(Clone, Debug, Default)]
pub struct Reach {
    pub doors: u16,
    pub open: Option<(Vec<u8>, u32)>,
}

enum What {
    /// a built-in that opens a door, waits or runs a text, and the standard file it is given when that is written
    Built(B, Option<B>),
    /// a function that no file declares, by the number of its name
    Native(u16),
    Call(u32),
    Method { name: u16, to: Vec<u32>, fresh: bool },
    /// methods the machine enters by itself: an operator's, one that reads or writes an attribute
    Asked(Vec<u32>),
    /// `call x()`
    Value,
    /// the first values of a class that only the run knows
    Late,
    Turns(usize),
}

struct Edge {
    at: u32,
    what: What,
    /// the class that `new` names there
    made: Option<u16>,
}

/// What a promise is refused with: the words up to `written`, the word, and its place
struct Broken {
    kind: Vec<u8>,
    word: Vec<u8>,
    row: u32,
    file: u16,
}

struct Walk<'a, 't> {
    c: &'a Compiler<'t>,
    /// where each function's code begins and ends
    spans: Map<u32, (u32, u32)>,
    dead: Vec<(u32, u32)>,
    by_entry: Map<u32, u32>,
    by_name: Map<u16, Vec<u32>>,
    sites: OnceCell<Map<u32, (u32, u16)>>,
    fixed: Map<u32, u32>,
    operator: Vec<u32>,
    edges: RefCell<Map<u32, Rc<[Edge]>>>,
    own: Own,
    own_files: RefCell<Map<u16, bool>>,
    /// what takes the place of a running program's functions
    swaps: Map<u32, u32>,
    /// where the program first gives an object a method, and whether a file may join it
    adds: Option<u32>,
    joins: bool,
    certain: Map<u32, u16>,
}

/// Whether an instruction may ask an object for its operator: a sum, an order, an item, a count of items. Those that only carry a value, go to
/// another place, call, or write into the object they stand in ask nothing.
fn asks(op: Op) -> bool {
    use Op::*;
    let carry = matches!(op, halt | r#move | loadi | loadk | nilr | ldnone | say | gget | gset | ggeta | ggetw | isglob | gattr | sattr | gattrw | vnew | newn | copyv);
    let go = matches!(op, jmp | jmpl | lnhi | ret | trap | r24 | ptry | pend | jfalsy | jtruthy | jnone | truth | lnot);
    let call_ = matches!(op, call | callm | callmq | callmf | calli | callp | ncall | bcall | newobj | gattrn | sattrn);
    let check = matches!(op, sig | labels | lchk | chkl | nchk | ofck | istag | clsname | choice | Op::asks | held | gorc);
    !(carry || go || call_ || check)
}

fn quoted(name: &[u8]) -> Vec<u8> {
    words!["`", name, "`"]
}

impl<'t> Compiler<'t> {
    pub(super) fn known_method(&mut self, at: u32, to: Option<u32>, under: Option<u16>) {
        if let (Some(to), Some(under)) = (to, under) {
            self.sites.push(Site { at, to, under });
        }
    }

    /// the marks beside the code from `code` on are those of a text that is written again
    pub(super) fn forget_marks(&mut self, code: usize) {
        self.sites.truncate(self.sites.partition_point(|s| (s.at as usize) < code));
        self.unending.truncate(self.unending.partition_point(|u| (u.at as usize) < code));
    }

    /// A statement that turns, met in a function that promises to end, or in the first values of a class, whose loops nothing holds
    pub(super) fn turns(&mut self, word: &'static str) {
        let first = self.cur().name == PROLOGUE;
        if !first && (self.cur().promise & TOTAL == 0 || word == "for") || planted("turns") {
            return;
        }
        let what = ["while", "do", "for"].iter().position(|w| *w == word).unwrap_or(0) as u8;
        let (at, row, file) = (self.here(), self.row, self.file);
        self.unending.push(Unending { at, what, word: word.as_bytes(), row, file });
    }

    /// The register `r` is written: in a function that promises to end it is none that counts an open loop.
    pub(super) fn count_written(&mut self, r: u8, name: &'t [u8]) {
        if self.cur().promise & TOTAL == 0 || !self.counters.contains(&r) || planted("counter") {
            return;
        }
        let (at, row, file) = (self.here(), self.row, self.file);
        self.unending.push(Unending { at, what: 3, word: name, row, file });
    }

    /// Every promise is asked of the code, `pairs` being the functions of a running program and what takes their place. A function that breaks one
    /// is given a raise in place of its body.
    pub(super) fn keep_promises(&mut self, pairs: &[(u32, u32)]) -> R {
        let from = self.base.funcs;
        for i in from..self.funcs.len() {
            self.funcs[i].file = self.file_of(self.funcs[i].node.src()).unwrap_or(0);
        }
        let said: Vec<u32> = (0..self.funcs.len()).filter(|&f| self.funcs[f].promise & (USES | TOTAL) != 0).map(|f| f as u32).collect();
        let proof = self.files.iter().any(|f| f.profile.is_some());
        if said.is_empty() && !proof && !self.census && !self.resident || self.eval.is_some() {
            return Ok(());
        }
        let mut w = Walk::of(self, pairs);
        w.settle(&said);
        let reaches = if self.census { w.reaches() } else { vec![] };
        let held = proof.then(|| proof::Held::of(&w, &said));
        let mut broken: Vec<(u32, (u32, u32), Vec<Broken>)> = vec![];
        let mut goes = vec![];
        for &f in &said {
            if self.funcs[f as usize].promise & TOTAL != 0 {
                goes.push((f, w.goes(f)));
            }
            // one that a running program holds was asked when it came
            let Some(&span) = w.spans.get(&f).filter(|_| self.funcs[f as usize].promise & REFUSED == 0) else { continue };
            let doors = match &held {
                Some(held) if self.funcs[f as usize].promise & PROOF != 0 => held.broken(f),
                _ => w.door_broken(f).into_iter().collect(),
            };
            let all: Vec<_> = doors.into_iter().chain(w.end_broken(f)).collect();
            if !all.is_empty() {
                broken.push((f, span, all));
            }
        }
        if let Some(held) = &held {
            broken.extend(held.tops().into_iter().filter_map(|(f, all)| Some((f, *w.spans.get(&f)?, all))));
        }
        let unneeded = held.as_ref().filter(|_| self.census).map_or(vec![], |h| h.unneeded());
        let own: Vec<usize> = (0..w.c.funcs.len()).filter(|&f| w.own(f as u32)).collect();
        drop(held);
        (self.reaches, self.unneeded) = (reaches, unneeded);
        for f in own {
            self.funcs[f].promise |= OWN;
        }
        for (f, (calls, names)) in goes {
            let f = &mut self.funcs[f as usize];
            (f.goes, f.asks) = (calls, names);
        }
        for (f, span, all) in broken {
            self.refuse_function(f as usize, span, all)?;
        }
        Ok(())
    }

    fn refuse_function(&mut self, f: usize, span: (u32, u32), all: Vec<Broken>) -> R {
        let (place, was) = ((self.row, self.file), self.funcs[f].entry);
        if let Some(t) = self.funcs[f].sig.filter(|_| !planted("sig-word")) {
            let k = self.konst_text(t);
            self.emit(Op::sig, 0, 0, 0, k);
        }
        let r = self.funcs[f].frame;
        {
            let f = &mut self.funcs[f];
            f.entry = self.code.len() as u32;
            f.frame += 1;
            f.mask |= 1u64.checked_shl(u32::from(r)).unwrap_or(0);
            (f.promise, f.poisoned) = (f.promise | REFUSED, true);
        }
        self.dead.push(span);
        self.stmts_bad += 1;
        for b in all {
            let file = self.files[usize::from(b.file)];
            let (kind, text) = (self.keep.text(b.kind), self.keep.text(b.word));
            let k = self.konst_made(not_compiled(kind, Some((text, basename(file.path))), b.row));
            (self.row, self.file) = (b.row, b.file);
            self.emit(Op::loadk, r, 0, 0, k);
            self.emit(Op::trap, r, 0, 0, 0);
            if self.census {
                let src = file.root.src();
                let lines = src.split_inclusive(|c| *c == b'\n').take(b.row.saturating_sub(1) as usize).map(<[u8]>::len).sum::<usize>();
                let func = self.funcs[f].name;
                self.refusals.push(Refusal { kind, row: b.row, text, func, byte: lines as u32, src });
                self.trapped.push(Trapped { kind, text, row: b.row, src, file: Some(b.file), konst: k });
            }
        }
        (self.row, self.file) = place;
        // the library's calls hold the place they go to
        if f < self.base.funcs && !self.resident && !planted("library-way") {
            let (frame, mask, entry) = self.way_in(f);
            for i in self.code[..self.base.code].iter_mut().filter(|i| i.op == Op::call && i.d == was as i32) {
                (i.b, i.c, i.d) = (frame, mask, entry);
            }
        }
        Ok(())
    }

    /// What joins a running program breaks no promise of it: what takes the place of a function that ends says that it ends, and so does a method
    /// that such a function may find by its name.
    pub(super) fn joined_promises(&self, pairs: &[(u32, u32)]) -> Result<(), Vec<u8>> {
        let total = |f: u32| self.funcs[f as usize].promise & TOTAL != 0;
        if let Some(&(was, _)) = pairs.iter().find(|p| total(self.live(p.0)) && !total(p.1)).filter(|_| !planted("replaced-total")) {
            return Err(words!["`", self.titled(was), "` is total, and its replacement is not: write `total` after its header"]);
        }
        let asked: Set<u16> = self.funcs[..self.base.funcs].iter().flat_map(|f| f.asks.iter().copied()).collect();
        let new = self.base.funcs as u32..self.funcs.len() as u32;
        let loose = |&f: &u32| self.funcs[f as usize].owner.is_some() && asked.contains(&self.funcs[f as usize].name_idx) && !total(f);
        if let Some(f) = new.into_iter().find(loose).filter(|_| !planted("joined-method")) {
            let name = self.funcs[f as usize].name;
            let by = self.funcs[..self.base.funcs].iter().position(|g| g.asks.contains(&self.funcs[f as usize].name_idx)).unwrap_or(0);
            let by = self.titled(by as u32);
            return Err(words!["`", by, "` is total and calls a method `", name, "`, and `", self.titled(f), "` is not: write `total` after its header"]);
        }
        Ok(())
    }

    /// What headers name and no call needs: said where all that a function reaches is known, and nowhere else
    pub fn doors_unused(&self) -> Vec<Unused> {
        let named = (self.base.funcs..self.funcs.len()).filter(|&f| self.funcs[f].promise & (USES | REFUSED) == USES);
        let more = named.filter_map(|f| {
            let (g, r) = (&self.funcs[f], self.reaches.get(f)?);
            let doors = g.promise & ALL & !r.doors;
            let known = r.open.is_none() || planted("unused-open");
            let words = || words!["`", self.titled(f as u32), "` uses ", promise::names(doors).collect::<Vec<_>>().join(", "), ", and nothing it calls needs it"];
            (doors != 0 && known && !planted("unused")).then(|| Unused { file: g.file, row: g.head, words: words() })
        });
        more.chain(self.unneeded.iter().cloned()).collect()
    }

    /// a function as a refusal names it: a method with its class, and a class for what gives its objects their first values
    pub fn titled(&self, f: u32) -> Vec<u8> {
        let f = &self.funcs[f as usize];
        match f.owner.and_then(|o| self.classes.get(usize::from(o))) {
            Some(k) if f.name == PROLOGUE => k.name.to_vec(),
            Some(k) => words![k.name, ".", f.name],
            None => f.name.to_vec(),
        }
    }
}

impl<'a, 't> Walk<'a, 't> {
    fn of(c: &'a Compiler<'t>, pairs: &[(u32, u32)]) -> Walk<'a, 't> {
        let swaps: Map<u32, u32> = pairs.iter().map(|p| (c.live(p.0), p.1)).collect();
        let live = |f: u32| swaps.get(&c.live(f)).copied().unwrap_or(c.live(f));
        let held = if c.resident { c.base.funcs } else { 0 };
        let mut begins: Vec<(u32, u32)> = (held..c.funcs.len()).filter(|&f| c.funcs[f].emitted).map(|f| (c.funcs[f].entry, f as u32)).collect();
        begins.sort_unstable();
        let ends = begins.iter().skip(1).map(|b| b.0).chain([c.here()]);
        let spans = begins.iter().zip(ends).map(|(&(at, f), to)| (f, (at, to))).collect();
        let mut dead = c.dead.clone();
        dead.sort_unstable();
        let by_entry = if c.resident { Map::default() } else { c.funcs[..c.base.funcs].iter().zip(0..).map(|(f, i)| (f.entry, i)).collect() };
        let mut by_name: Map<u16, Vec<u32>> = Map::default();
        for &m in c.classes.iter().flat_map(|k| &k.methods) {
            let (all, m) = (by_name.entry(c.funcs[m as usize].name_idx).or_default(), live(m));
            if !all.contains(&m) {
                all.push(m);
            }
        }
        let operator = c.name_map.get(&b"operator"[..]).and_then(|k| by_name.get(k)).cloned().unwrap_or_default();
        let built = |b: fn(B) -> bool| {
            let calls = |i: &crate::op::Instr| i.op == Op::bcall && B::ALL.get(i.d as usize).is_some_and(|x| b(*x));
            c.code.iter().enumerate().filter(|x| calls(x.1)).map(|x| x.0 as u32).find(|&at| !in_any(&dead, at))
        };
        let (adds, joins) = (built(|b| b == B::addmethod), c.resident || built(|b| b != B::eval && promise::runs_a_text(b)).is_some());
        Walk {
            c,
            spans,
            by_entry,
            by_name,
            sites: OnceCell::new(),
            fixed: c.fixups.iter().map(|x| (x.site, live(x.fidx))).collect(),
            operator,
            edges: RefCell::default(),
            own: Own::of(&c.places.exe),
            own_files: RefCell::default(),
            swaps,
            adds,
            joins,
            certain: Map::default(),
            dead,
        }
    }

    fn live(&self, f: u32) -> u32 {
        self.swaps.get(&self.c.live(f)).copied().unwrap_or(self.c.live(f))
    }

    fn known(&self, at: u32) -> Option<(u32, u16)> {
        let all = self.sites.get_or_init(|| {
            let word = |b: &[u8]| b.iter().rev().fold(0u32, |n, b| n << 8 | u32::from(*b));
            let held = self.c.base_sites.chunks_exact(10).map(|b| (word(&b[..4]), (word(&b[4..8]), word(&b[8..]) as u16)));
            held.chain(self.c.sites.iter().map(|s| (s.at, (s.to, s.under)))).collect()
        });
        all.get(&at).copied()
    }

    fn haro(&self, at: u32) -> bool {
        self.c.files.get(usize::from(self.c.file_ids[at as usize])).is_some_and(|f| f.haro)
    }

    /// `line 7 of main.haro`
    fn placed(&self, row: u32, file: u16) -> Vec<u8> {
        words!["line ", row, " of ", self.c.files.get(usize::from(file)).map_or("?", |f| basename(f.path))]
    }

    fn line(&self, at: u32) -> Vec<u8> {
        self.placed(self.c.rows[at as usize], self.c.file_ids[at as usize])
    }

    fn says(&self, f: u32, bit: u16) -> bool {
        self.c.funcs[f as usize].promise & bit != 0
    }

    /// A function of Haro's own files, which promises nothing and is followed no further: it opens what it was asked to, and ends.
    fn own(&self, f: u32) -> bool {
        let f = &self.c.funcs[f as usize];
        let path = || self.c.files.get(usize::from(f.file)).is_some_and(|x| self.own.holds(x.path));
        f.promise & !OWN == 0 && *self.own_files.borrow_mut().entry(f.file).or_insert_with(path) && !planted("own-files")
    }

    fn first_values(&self, f: u32) -> bool {
        self.c.funcs[f as usize].name == PROLOGUE
    }

    /// whether a call of this many arguments enters the function: another count is an error before its first line
    fn fits(&self, f: u32, argc: u8, labels: bool) -> bool {
        let g = &self.c.funcs[f as usize];
        let takes = g.params.len() - usize::from(g.params.first() == Some(&&b"this"[..]));
        planted("arity") || labels || takes == usize::from(argc) || takes > usize::from(argc) && g.sig.is_some_and(|s| Sig::read(s).has_defaults())
    }

    fn methods(&self, at: u32, name: u16, argc: u8, labels: bool) -> (Vec<u32>, bool) {
        let named = || self.by_name.get(&name).into_iter().flatten().copied().filter(|&m| self.fits(m, argc, labels));
        match self.known(at) {
            Some((to, _)) if to & FRESH != 0 => (vec![to & !FRESH], !planted("fresh")),
            Some((to, under)) if !planted("below") => {
                let below = |m: &u32| {
                    let owner = self.c.funcs[*m as usize].owner;
                    *m != to && owner.is_some_and(|o| o != under && self.c.lineage(o).any(|p| p == under))
                };
                ([to].into_iter().chain(named().filter(below)).collect(), false)
            }
            Some((to, _)) => (vec![to], false),
            None => (named().collect(), false),
        }
    }

    /// what a function's code calls, and where its turns may have no end, in the order of its text
    fn edges(&self, f: u32) -> Rc<[Edge]> {
        if let Some(all) = self.edges.borrow().get(&f) {
            return all.clone();
        }
        let all: Rc<[Edge]> = self.read(f).into();
        self.edges.borrow_mut().insert(f, all.clone());
        all
    }

    fn read(&self, f: u32) -> Vec<Edge> {
        let Some(&(from, to)) = self.spans.get(&f) else { return vec![] };
        let code = &self.c.code;
        let lands: Set<u32> = code[from as usize..to as usize].iter().filter(|i| i.op.jumps()).map(|i| i.d as u32).collect();
        let dead: Vec<_> = self.dead.iter().filter(|d| d.0 < to && d.1 > from).collect();
        let mut all = vec![];
        // the registers that hold a standard file, as far as the next place another way leads to
        let mut standard: Vec<(u8, B)> = vec![];
        // and those that hold an object just made, with its class: of its method, one is known
        let mut held: Vec<(u8, u16)> = vec![];
        let (mut operators, mut newest) = (false, None);
        let mut at = from;
        while at < to {
            if let Some(d) = dead.iter().find(|d| (d.0..d.1).contains(&at) && !planted("dead")) {
                at = d.1;
                continue;
            }
            let i = code[at as usize];
            if lands.contains(&at) && !planted("lands") {
                standard.clear();
                held.clear();
            }
            let mut made = None;
            let what = match i.op {
                Op::newobj => {
                    newest = Some(i.d as u16);
                    None
                }
                Op::call => self.fixed.get(&at).or_else(|| self.by_entry.get(&(i.d as u32))).map(|&g| {
                    made = newest.filter(|_| self.first_values(g));
                    What::Call(g)
                }),
                Op::callm | Op::callmq | Op::callmf => {
                    let name = i.d as u16;
                    let (mut to, fresh) = self.methods(at, name, i.b, i.c != 0);
                    let class = held.iter().find(|h| h.0 == i.a && !fresh && !planted("just-made")).map(|h| h.1);
                    let owned = |k: u16| to.iter().copied().find(|m| self.c.funcs[*m as usize].owner == Some(k));
                    if let Some(m) = class.and_then(|k| self.c.lineage(k).find_map(owned)) {
                        to = vec![m];
                    }
                    made = self.known(at).filter(|s| s.0 & FRESH != 0).map(|s| s.1);
                    Some(What::Method { name, to, fresh })
                }
                Op::calli => Some(What::Value),
                Op::callp => Some(What::Late),
                Op::ncall => Some(What::Native(i.d as u16)),
                Op::bcall => B::ALL.get(i.d as usize).copied().and_then(|b| {
                    let given = standard.iter().find(|s| s.0 == i.b && i.c > 0 && promise::on_a_file(b)).map(|s| s.1);
                    (DOOR_OF[b as usize] != 0 || promise::waits(b) || promise::runs_a_text(b) || b == B::addmethod).then_some(What::Built(b, given))
                }),
                Op::gattrn | Op::sattrn => {
                    let prefix: &[u8] = if i.op == Op::gattrn { b"get" } else { b"set" };
                    let name = self.c.names.get(i.d as usize).map(|n| [prefix, &n.to_ascii_lowercase()].concat());
                    // no class has the method, and the name is there: an object may be given one
                    let named = name.and_then(|n| self.c.name_map.get(&n));
                    named.map(|k| What::Asked(self.by_name.get(k).cloned().unwrap_or_default()))
                }
                _ => None,
            };
            operators |= what.is_none() && asks(i.op);
            standard.retain(|s| s.0 != i.a);
            let holds = match i.op {
                Op::newobj => Some(i.d as u16),
                Op::r#move => held.iter().find(|h| h.0 == i.b).map(|h| h.1),
                _ => None,
            };
            held.retain(|h| h.0 != i.a);
            held.extend(holds.map(|k| (i.a, k)));
            if i.op == Op::bcall
                && !planted("standard-written")
                && let Some(&b @ (B::stdinv | B::stdoutv | B::stderrv)) = B::ALL.get(i.d as usize)
            {
                standard.push((i.a, b));
            }
            all.extend(what.map(|what| Edge { at, what, made }));
            at += 1;
        }
        if operators && self.c.name_map.contains_key(&b"operator"[..]) {
            all.push(Edge { at: from, what: What::Asked(self.operator.clone()), made: None });
        }
        let turns = self.c.unending.iter().enumerate().filter(|u| (from..to).contains(&u.1.at) && !dead.iter().any(|d| (d.0..d.1).contains(&u.1.at)));
        all.extend(turns.map(|(k, u)| Edge { at: u.at, what: What::Turns(k), made: None }));
        all.in_order(|e| (e.at, !matches!(e.what, What::Turns(_))));
        all
    }

    /// the word that the text writes at an edge
    fn word(&self, e: &Edge) -> Vec<u8> {
        if let Some(k) = e.made {
            return self.c.classes[usize::from(k)].name.to_vec();
        }
        let called = |g: u32| self.c.funcs[g as usize].name.to_vec();
        match &e.what {
            What::Built(b, _) => promise::word(*b, self.haro(e.at)),
            What::Native(n) => promise::written(self.c.names[usize::from(*n)], self.haro(e.at)),
            What::Call(g) => called(*g),
            What::Method { name, to, .. } => to.first().map_or_else(|| self.c.names[usize::from(*name)].to_vec(), |g| called(*g)),
            What::Value => b"call".to_vec(),
            What::Late => b"new".to_vec(),
            What::Turns(k) => self.c.unending[*k].word.to_vec(),
            What::Asked(_) => {
                let i = self.c.code[e.at as usize];
                let named = matches!(i.op, Op::gattrn | Op::sattrn).then(|| self.c.names.get(i.d as usize)).flatten();
                named.map_or(vec![], |n| n.to_vec())
            }
        }
    }

    // ---- which doors a function opens for certain

    /// the doors that a call of a function is known to open
    fn doors(&self, g: u32) -> u16 {
        if self.says(g, USES) && !planted("declared") {
            return self.c.funcs[g as usize].promise & ALL;
        }
        if self.own(g) { self.own_doors(g) } else { self.certain.get(&g).copied().unwrap_or(0) }
    }

    /// Haro's own functions open no door of the program's, but for the one that starts a command it declared
    fn own_doors(&self, g: u32) -> u16 {
        let starts = |e: &Edge| matches!(e.what, What::Native(n) if self.c.names[usize::from(n)].eq_ignore_ascii_case(b"systemrun"));
        if self.edges(g).iter().any(starts) && !planted("own-starts") { PROCESS } else { 0 }
    }

    /// whether what answers a method's name is not a method of the program's classes alone: an error answers these
    fn by_the_machine(&self, name: u16) -> bool {
        let name = self.c.names[usize::from(name)].to_ascii_lowercase();
        matches!(&name[..], b"message" | b"code" | b"span" | b"cause")
    }

    fn opens(&self, e: &Edge) -> u16 {
        match &e.what {
            What::Built(_, Some(_)) => 0,
            What::Built(b, None) => DOOR_OF[*b as usize],
            What::Native(n) => {
                let low = self.c.names[usize::from(*n)].to_ascii_lowercase();
                promise::native(&low).unwrap_or(if self.joins { 0 } else { DYNAMIC_LOAD })
            }
            What::Call(g) => self.doors(*g),
            What::Method { name, .. } if self.by_the_machine(*name) && !planted("machine-names") => 0,
            What::Method { fresh: false, .. } if (self.adds.is_some() || self.joins) && !planted("added-open") => 0,
            What::Method { to, .. } => to.iter().map(|&g| self.doors(g)).reduce(|a, b| if planted("one-of-many") { a | b } else { a & b }).unwrap_or(0),
            _ => 0,
        }
    }

    /// whether what a function calls is followed into it
    fn through(&self, g: u32) -> bool {
        !self.says(g, USES) && !self.own(g)
    }

    /// the functions that these may enter, and they themselves, each after most of those it calls
    fn reached(&self, from: impl Iterator<Item = u32>) -> Vec<u32> {
        self.reached_through(from, &|g| self.through(g))
    }

    fn reached_through(&self, from: impl Iterator<Item = u32>, through: &dyn Fn(u32) -> bool) -> Vec<u32> {
        let (mut seen, mut out): (Set<u32>, _) = (Set::default(), vec![]);
        for f in from {
            if !seen.insert(f) {
                continue;
            }
            let mut open = vec![(f, self.calls(f))];
            while let Some((f, rest)) = open.last_mut() {
                match rest.pop() {
                    Some(g) => {
                        if through(g) && seen.insert(g) {
                            open.push((g, self.calls(g)));
                        }
                    }
                    None => {
                        out.push(*f);
                        open.pop();
                    }
                }
            }
        }
        out
    }

    fn calls(&self, f: u32) -> Vec<u32> {
        self.edges(f).iter().rev().flat_map(|e| targets(e).iter().copied()).collect()
    }

    /// what every function that a promise reaches opens for certain
    fn settle(&mut self, said: &[u32]) {
        let all = self.reached(said.iter().copied().filter(|&f| self.says(f, USES)));
        loop {
            let mut changed = false;
            for &f in &all {
                let now = self.edges(f).iter().fold(0, |d, e| d | self.opens(e));
                if self.certain.insert(f, now).unwrap_or(0) != now {
                    changed = true;
                }
            }
            if !changed {
                return;
            }
        }
    }

    fn door_broken(&self, f: u32) -> Option<Broken> {
        let says = self.c.funcs[f as usize].promise;
        if says & USES == 0 || planted("doors") {
            return None;
        }
        let edges = self.edges(f);
        let (e, more) = edges.iter().map(|e| (e, self.opens(e) & !says & ALL)).find(|x| x.1 != 0)?;
        let door = more & more.wrapping_neg();
        let needs = |who: Vec<u8>| words![who, " needs ", promise::first(door)];
        let g = targets(e).first().copied().filter(|_| !matches!(e.what, What::Built(..) | What::Native(_)));
        let why = match g {
            Some(g) if self.says(g, USES) => words![quoted(&self.c.titled(g)), " uses ", promise::listed(self.c.funcs[g as usize].promise & ALL)],
            Some(g) if !self.own(g) => words![needs(quoted(&self.c.titled(g))), ": ", self.way(g, door)],
            _ => needs(self.word(e)),
        };
        let kind = words!["DOOR_NOT_DECLARED -- ", quoted(&self.c.titled(f)), " uses ", promise::listed(says & ALL), ", and ", why, "; written"];
        Some(self.broken(kind, e))
    }

    fn broken(&self, kind: Vec<u8>, e: &Edge) -> Broken {
        let (row, file) = match e.what {
            What::Turns(k) => (self.c.unending[k].row, self.c.unending[k].file),
            _ => (self.c.rows[e.at as usize], self.c.file_ids[e.at as usize]),
        };
        Broken { kind, word: self.word(e), row, file }
    }

    /// The shortest way from a function to what opens a door: each function it goes through, and where the last one opens it
    fn way(&self, g: u32, door: u16) -> Vec<u8> {
        let (mut open, mut before) = (VecDeque::from([g]), Map::<u32, u32>::default());
        while let Some(f) = open.pop_front() {
            for e in self.edges(f).iter().filter(|e| self.opens(e) & door != 0) {
                let next = targets(e);
                let last = match next.first() {
                    Some(&g) if self.says(g, USES) => {
                        Some(words![quoted(&self.c.titled(g)), ", which uses ", promise::listed(self.c.funcs[g as usize].promise & ALL)])
                    }
                    Some(&g) if !self.own(g) => None,
                    _ => Some(self.word(e)),
                };
                let Some(last) = last else {
                    for &h in next.iter().filter(|h| self.through(**h)) {
                        if h != g && !before.contains_key(&h) {
                            before.insert(h, f);
                            open.push_back(h);
                        }
                    }
                    continue;
                };
                let mut names: Vec<u32> = std::iter::successors((f != g).then_some(f), |f| before.get(f).copied().filter(|b| *b != g)).collect();
                names.reverse();
                let steps: Vec<Vec<u8>> = names.iter().map(|f| quoted(&self.c.titled(*f))).chain([last]).collect();
                return words![&steps.join(&b", then "[..])[..], ", ", self.line(e.at)];
            }
        }
        vec![]
    }

    // ---- whether a function ends

    fn end_broken(&self, f: u32) -> Option<Broken> {
        if !self.says(f, TOTAL) {
            return None;
        }
        let edges = self.edges(f);
        let (e, why) = edges.iter().find_map(|e| Some((e, self.no_end(e, &[]).or_else(|| self.comes_back(f, e))?)))?;
        let kind = words!["MAY_NOT_END -- ", quoted(&self.c.titled(f)), " is total, and ", why, "; written"];
        Some(self.broken(kind, e))
    }

    /// Why what stands at an edge may have no end. `made` holds the first values it is written in, those of each class that another makes.
    fn no_end(&self, e: &Edge, made: &[u32]) -> Option<Vec<u8>> {
        let class = made.last().map(|g| self.class_of(*g));
        let says = |who: &[u8], why: &str| {
            let by = class.map_or(vec![], |k| words![", which the first values of `", k, "` ", if who.starts_with(b"a `") { "write" } else { "call" }, ","]);
            Some(if who.is_empty() { why.as_bytes().to_vec() } else { words![who, by, " ", why] })
        };
        const WAITS: &str = "waits for someone outside the program";
        match &e.what {
            What::Turns(k) => {
                let (what, why) = TURNS[usize::from(self.c.unending[*k].what)];
                says(what.as_bytes(), why)
            }
            What::Built(b, given) => {
                if promise::waits(*b) || promise::reads(*b) && *given == Some(B::stdinv) {
                    return says(&self.word(e), WAITS).filter(|_| !planted("waits"));
                }
                promise::runs_a_text(*b).then(|| says(&self.word(e), "runs a text that only the run knows")).flatten().filter(|_| !planted("text"))
            }
            What::Native(n) => {
                let low = self.c.names[usize::from(*n)].to_ascii_lowercase();
                match promise::native(&low) {
                    Some(_) if promise::native_waits(&low) => says(&self.word(e), WAITS).filter(|_| !planted("waits")),
                    Some(_) => None,
                    None => says(&self.word(e), "is of a loaded library, which Haro does not read").filter(|_| !planted("loaded")),
                }
            }
            What::Value => says(b"`call`", "runs a function that only the run knows").filter(|_| !planted("called")),
            What::Late => says(b"`new`", "makes an object of a class that only the run knows"),
            What::Call(g) => self.callee_no_end(*g, made),
            What::Method { fresh: false, name, .. } if let (Some(at), false) = (self.adds, planted("added")) => {
                let who = words!["AddMethod, ", self.line(at), ","];
                says(&who, &format!("may give an object another `{}`", String::from_utf8_lossy(self.c.names[usize::from(*name)])))
            }
            What::Method { to, .. } => to.iter().find_map(|g| self.callee_no_end(*g, made)),
            What::Asked(_) => None,
        }
    }

    fn class_of(&self, g: u32) -> &'t [u8] {
        self.c.funcs[g as usize].owner.map_or(b"", |o| self.c.classes[usize::from(o)].name)
    }

    fn callee_no_end(&self, g: u32, made: &[u32]) -> Option<Vec<u8>> {
        let class = made.last().map(|g| self.class_of(*g));
        let by = || class.map_or(vec![], |k| words![", which the first values of `", k, "` call,"]);
        let h = &self.c.funcs[g as usize];
        if self.says(g, TOTAL) {
            return None;
        }
        if self.own(g) {
            let waits = self.own_doors(g) & PROCESS != 0 && !planted("waits");
            return waits.then(|| words![h.name, by(), " waits for someone outside the program"]);
        }
        if self.first_values(g) {
            if made.contains(&g) {
                return Some(words!["the first values of `", self.class_of(g), "` come back to themselves"]);
            }
            let made = [made, &[g]].concat();
            return self.edges(g).iter().find_map(|e| self.no_end(e, &made)).filter(|_| !planted("first-values"));
        }
        let who = quoted(&self.c.titled(g));
        let file = self.c.files.get(usize::from(h.file))?;
        if !file.haro {
            return Some(words![who, by(), " is of ", basename(file.path), ": a .ring file is outside this promise"]).filter(|_| !planted("ring"));
        }
        if planted("total-callee") {
            return None;
        }
        Some(words![who, by(), " is not: write `total` after its header, ", self.placed(h.head, h.file)])
    }

    /// The functions that one that ends calls, by their numbers and by a method's name: what a file that joins later is asked about
    fn goes(&self, f: u32) -> (Vec<u32>, Vec<u16>) {
        let held = &self.c.funcs[f as usize];
        if !self.spans.contains_key(&f) {
            return (held.goes.clone(), held.asks.clone());
        }
        let (mut calls, mut names, mut open, mut seen) = (vec![], vec![], vec![f], Set::default());
        while let Some(f) = open.pop() {
            for e in self.edges(f).iter() {
                match &e.what {
                    What::Call(g) if self.first_values(*g) => open.extend(seen.insert(*g).then_some(*g)),
                    What::Call(g) => calls.push(*g),
                    What::Method { name, to, .. } => {
                        calls.extend(to);
                        names.push(*name);
                    }
                    _ => {}
                }
            }
        }
        (calls, names)
    }

    /// the functions that end, or give first values, that this one may enter
    fn next(&self, f: u32) -> Vec<u32> {
        let kept = |g: &u32| self.says(*g, TOTAL) || self.first_values(*g) && !self.own(*g);
        if self.spans.contains_key(&f) {
            return self.edges(f).iter().filter(|e| !matches!(e.what, What::Asked(_))).flat_map(|e| targets(e).iter().copied()).filter(kept).collect();
        }
        let held = &self.c.funcs[f as usize];
        let named = held.asks.iter().filter_map(|n| self.by_name.get(n)).flatten();
        held.goes.iter().chain(named).map(|&g| self.live(g)).filter(kept).collect()
    }

    /// A call from which a function comes back to itself, and through what
    fn comes_back(&self, f: u32, e: &Edge) -> Option<Vec<u8>> {
        if planted("comes-back") || matches!(e.what, What::Asked(_)) {
            return None;
        }
        let first = targets(e).iter().copied().filter(|g| self.says(*g, TOTAL) || self.first_values(*g) && !self.own(*g));
        let (mut open, mut before) = (VecDeque::new(), Map::<u32, Option<u32>>::default());
        for g in first {
            if g == f {
                return Some(b"calls itself".to_vec());
            }
            before.entry(g).or_insert_with(|| {
                open.push_back(g);
                None
            });
        }
        while let Some(g) = open.pop_front() {
            for h in self.next(g) {
                if h == f {
                    let mut names: Vec<u32> = std::iter::successors(Some(g), |g| before.get(g).copied().flatten()).collect();
                    names.reverse();
                    let names: Vec<Vec<u8>> = names.iter().map(|g| quoted(&self.c.titled(*g))).collect();
                    return Some(words!["comes back to itself through ", &names.join(&b", "[..])[..]]);
                }
                before.entry(h).or_insert_with(|| {
                    open.push_back(h);
                    Some(g)
                });
            }
        }
        None
    }

    // ---- what a check tells of every function

    /// what each function of the program may reach, and what is not known of it
    fn reaches(&self) -> Vec<Reach> {
        let all = self.reached(self.c.base.funcs as u32..self.c.funcs.len() as u32);
        let mut known: Vec<Reach> = vec![Reach::default(); self.c.funcs.len()];
        for &f in &all {
            let g = &self.c.funcs[f as usize];
            if g.poisoned {
                known[f as usize].open = Some((b"a statement of it is refused".to_vec(), g.head));
            }
        }
        loop {
            let mut changed = false;
            for &f in &all {
                let mut now = known[f as usize].clone();
                for e in self.edges(f).iter() {
                    self.adds_to(&mut now, e, &known);
                }
                if now.doors != known[f as usize].doors || now.open.is_some() != known[f as usize].open.is_some() {
                    known[f as usize] = now;
                    changed = true;
                }
            }
            if !changed {
                return known;
            }
        }
    }

    fn adds_to(&self, now: &mut Reach, e: &Edge, known: &[Reach]) {
        let row = self.c.rows[e.at as usize];
        let mut opens = |why: Vec<u8>| {
            now.open.get_or_insert((why, row));
        };
        match &e.what {
            What::Built(b, _) if promise::runs_a_text(*b) => opens(words![self.word(e), " runs a text that only the run knows"]),
            What::Native(n) if self.joins && promise::native(&self.c.names[usize::from(*n)].to_ascii_lowercase()).is_none() => {
                opens(words![quoted(&self.word(e)), " may be a function of a file that joins later"]);
            }
            What::Value => opens(b"`call` runs a function that only the run knows".to_vec()),
            What::Late => opens(b"`new` makes an object of a class that only the run knows".to_vec()),
            What::Method { fresh: false, name, .. } if self.adds.is_some() || self.joins => {
                let who = if self.adds.is_some() { "AddMethod" } else { "a file that joins later" };
                opens(words![who, " may give an object another `", self.c.names[usize::from(*name)], "`"]);
            }
            _ => {}
        }
        if matches!(e.what, What::Built(..) | What::Native(_)) {
            now.doors |= self.opens(e);
            return;
        }
        for &g in targets(e) {
            if self.says(g, USES) || self.own(g) {
                now.doors |= self.doors(g);
                continue;
            }
            let k = &known[g as usize];
            now.doors |= k.doors;
            if let Some((why, _)) = &k.open {
                now.open.get_or_insert_with(|| (why.clone(), row));
            }
        }
    }
}

fn in_any(dead: &[(u32, u32)], at: u32) -> bool {
    dead.iter().any(|d| (d.0..d.1).contains(&at))
}

/// the functions an edge may enter
fn targets(e: &Edge) -> &[u32] {
    match &e.what {
        What::Call(g) => std::slice::from_ref(g),
        What::Method { to, .. } | What::Asked(to) => to,
        _ => &[],
    }
}
