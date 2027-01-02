//! One function's code: its entry, what its parameters are asked, its statements, and what follows from them. And a function with more names
//! than the window has registers: names that never live together are given one register between them.
use crate::order::InOrder;
use super::reread::Reread;
use super::spell::{EntryFault, basename};
use super::{Compiler, Da, Fixup, MAXREG, PROLOGUE, R, Refusal, Regs, SHARE_PROV, SHARE_TEMPS, SeqRec, Stop, Trapped};
use crate::hash::{Map, Set};
use crate::kind::K;
use crate::op::{Instr, Op};
use crate::plant::planted;
use crate::tree::Node;
use crate::words;
use std::rc::Rc;

/// a statement of a function: how it is compiled, and the line and the text a refusal of it names
struct Whole<'t> {
    st: Node<'t>,
    what: Node<'t>,
    as_return: bool,
}

/// one name's stretch of a function: from the first statement that names it to the last
#[derive(Clone, Copy)]
struct Stretch { from: u32, to: u32, key: (u32, u32), local: usize }

/// the span a byte stands in
fn span_of(spans: &[(u32, u32)], at: u32) -> Option<usize> {
    let i = spans.partition_point(|s| s.0 <= at).checked_sub(1)?;
    (at < spans[i].1).then_some(i)
}

/// What a run says where it meets what the compiler refused: why, the text and its file, and the line
pub(super) fn not_compiled(kind: &[u8], named: Option<(&[u8], &str)>, row: u32) -> Vec<u8> {
    let place = match named {
        Some((text, file)) => words![" `", text, "`, line ", row, " of ", file],
        None => words![", line ", row],
    };
    words!["Haro refused this statement (", kind, &place[..], ") and did not compile it -- running past it would give a wrong answer"]
}

fn low_bits(n: u8) -> u64 {
    if n >= 64 { !0 } else { (1 << n) - 1 }
}

impl<'t> Compiler<'t> {
    pub fn emit_all(&mut self, from: usize) -> R {
        for f in from..self.funcs.len() {
            let from_code = self.here();
            let mut r = self.emit_one(f);
            if self.funcs[f].window_full && !self.funcs[f].share_tried && self.eval.is_none() {
                self.funcs[f].share_tried = true;
                let upto = self.here();
                if self.share_function(f) {
                    self.dead.push((from_code, upto));
                    r = self.emit_one(f);
                }
            }
            match r {
                Err(Stop::Unsupported) if self.lenient || self.census => {
                    self.funcs[f].poisoned = true;
                    self.emit_failed += 1;
                }
                r => r?,
            }
        }
        Ok(())
    }

    fn emit_one(&mut self, f: usize) -> R {
        self.active_loops.clear();
        self.counters.clear();
        self.funcs[f].ensures.clear();
        self.funcs[f].contracts.clear();
        let id = self.funcs[f].id;
        self.retired.remove(&id);
        self.now = f;
        (self.high, self.floor) = (0, 0);
        let params = self.funcs[f].params.clone();
        for p in &params {
            self.define(p)?;
        }
        self.temp = self.locals_top();
        let start = self.code.len();
        let whole = self.eval.is_none();
        let (main, evals, owner) = (self.funcs[f].is_main, self.funcs[f].calls_eval, self.funcs[f].owner);
        let prologue = self.funcs[f].name == PROLOGUE;
        if whole && let Some(t) = self.funcs[f].sig {
            let k = self.konst_text(t);
            self.emit(Op::sig, 0, 0, 0, k);
        }
        self.funcs[f].entry = self.here();
        self.funcs[f].emitted = true;
        self.da_on = whole && !main && !evals && !prologue && !planted("unset");
        self.da = Da::default();
        self.da_flag = Regs::default();
        for p in &params {
            if let Some(l) = self.lookup(p) {
                self.da.set.add(self.funcs[f].locals[l].reg);
            }
        }
        // the locals read where they may have no value are set to nothing first; which they are is known at the end
        let first = if whole && !main && !evals && !prologue { Some(self.emit(Op::jmp, 0, 0, 0, 0)) } else { None };
        if evals && !main && whole {
            let own = self.funcs[f].locals.len().saturating_sub(params.len()).min(255);
            self.emit(Op::dvclr, params.len().min(255) as u8, own as u8, 0, 0);
        }
        (self.ln_pend, self.ln_open, self.stmt_level) = (None, None, 0);
        if prologue
            && let Some(c) = owner
            && let Some(parent) = self.classes[c as usize].parent_prologue
        {
            self.scoped(|c2| {
                let win = c2.tmp()?;
                c2.emit(Op::r#move, win, 0, 1, 0);
                c2.reg(win + 8);
                c2.at_start(c2.classes[c as usize].node);
                let site = c2.emit(Op::call, win, 0, 0, 0);
                c2.fixups.push(Fixup { site, fidx: parent, from: f as u32 });
                Ok(())
            })?;
        }
        self.entry(f, &params, main, whole)?;
        let lines_from = self.here();
        self.statements(f, main)?;
        self.ln_seq_end();
        self.ln_thread(lines_from);
        self.temp = self.locals_top();
        if let Ok(r) = self.tmp() {
            if self.funcs[f].maybe {
                self.emit(Op::ldnone, r, 0, 0, 0);
            } else {
                self.load_text(r, b"");
            }
            if !self.funcs[f].ensures.is_empty() && !self.funcs[f].stmts.last().is_some_and(|s| s.is(K::ReturnStatement)) {
                let node = self.funcs[f].node;
                self.ask_ensures(r, node.end_row() + 1, self.file_of(node.src()))?;
            }
            self.emit(Op::ret, r, 0, 0, 0);
        } else {
            self.emit(Op::loadi, 0, 0, 0, 0);
            self.emit(Op::ret, 0, 0, 0, 0);
        }
        self.funcs[f].frame = self.high + 1;
        self.funcs[f].mask = self.mask_of(f);
        if let Some(at) = first {
            if self.da_flag == Regs::default() {
                self.funcs[f].entry = at + 1;
            } else {
                self.land(at);
                for r in self.da_flag.iter() {
                    self.emit(Op::nilr, r, 0, 0, 0);
                }
                self.emit(Op::jmp, 0, 0, 0, at as i32 + 1);
            }
        }
        self.da_on = false;
        if whole && !planted("inplace") {
            self.code[start..].iter_mut().for_each(in_place);
        }
        Ok(())
    }

    /// The registers of the first 64 that hold a counted value: all of the frame but those a plain number is in.
    fn mask_of(&self, f: usize) -> u64 {
        let f = &self.funcs[f];
        let all = low_bits(f.frame);
        if planted("mask") {
            return all;
        }
        let of = |boxed: bool| f.locals.iter().filter(|l| l.class.boxed() == boxed && l.reg < 64).fold(0u64, |m, l| m | 1 << l.reg);
        all & !of(false) | of(true) & all
    }

    /// What a function asks of its parameters before its first statement, and what its header is refused for.
    fn entry(&mut self, f: usize, params: &[&'t [u8]], main: bool, whole: bool) -> R {
        let node = self.funcs[f].node;
        let haro = whole && !main && self.haro_node(node);
        let mut fault = None;
        if haro && !params.is_empty() && self.funcs[f].sig_fault.is_none() {
            self.at_start(node);
            for &p in params {
                if p.is_empty() || p[0] == b'@' || p == b"this" {
                    continue;
                }
                if fault.is_none() && let Some(why) = self.letter_fault(p, false) {
                    fault = Some(EntryFault { why: self.keep.text(why), used: p, src: None });
                }
                let (Some(l), Some(at)) = (Self::letter_of(p), self.lookup(p)) else { continue };
                let r = self.funcs[f].locals[at].reg;
                if Self::is_checked(l) {
                    self.emit_letter_check(r, l, p);
                    if let Some(i) = self.code.last_mut().filter(|i| i.op == Op::lchk && i.c == 0) {
                        i.c = 1;
                    }
                } else if l != b'f' {
                    let k = self.konst_text(p);
                    self.emit(Op::lchk, r, l, 1, k);
                }
            }
            let ofs = self.funcs[f].ofs.clone();
            for (of, &p) in ofs.iter().zip(&params[params.len() - ofs.len()..]) {
                if of.is_empty() {
                    continue;
                }
                let Some(l) = self.lookup(p) else { continue };
                let r = self.funcs[f].locals[l].reg;
                self.of_check(r, of, p, false);
            }
        }
        if whole {
            fault = fault.or(self.funcs[f].sig_fault.map(|(why, used)| EntryFault { why, used, src: None }));
            if main && self.file_fault.is_some() {
                fault = self.file_fault;
            }
            if fault.is_none() && haro {
                fault = self.def_form(node).map(|(why, used)| EntryFault { why: why.as_bytes(), used, src: None });
            }
        }
        self.entry_fault = fault;
        Ok(())
    }

    fn statements(&mut self, f: usize, main: bool) -> R {
        let all = self.funcs[f].stmts.clone();
        let seq = all.first().and_then(|&s| self.seq_open(s));
        let mut from = 0;
        let r = self.each_statement(f, main, &all, seq, &mut from);
        if !all.is_empty() {
            self.seq_elem(seq, &all, from, all.len() - 1);
        }
        r
    }

    fn each_statement(&mut self, f: usize, main: bool, all: &[Node<'t>], seq: Option<usize>, from: &mut usize) -> R {
        let mut i = 0;
        while i < all.len() {
            let st = all[i];
            i += 1;
            if main && !self.nested_skip.is_empty() && self.nested_skip.contains_key(&super::place(st)) {
                continue;
            }
            if seq.is_some() && i > 1 {
                self.seq_elem(seq, all, *from, i - 2);
                *from = i - 1;
            }
            self.share_clear(st)?;
            (self.ln_has_next, self.ln_block_quirk) = (i < all.len(), false);
            if let Some((pieces, taken)) = self.reread_span(all, i - 1) {
                for Reread { node, down, as_return } in pieces {
                    (self.reread, self.reread_at) = (Some(st.src()), (st.start(), st.row() + 1 + down));
                    self.file = self.file_of(st.src()).unwrap_or(self.file);
                    self.ln_has_next = true;
                    if as_return {
                        self.ln_stmt_start(node);
                    }
                    let r = self.whole_statement(f, Whole { st, what: node, as_return });
                    self.reread = None;
                    r?;
                }
                i += taken - 1;
                continue;
            }
            if st.is(K::ReturnStatement)
                && st.named_count() == 0
                && let Some(&next) = all.get(i)
                && next.is(K::ExpressionStatement)
                && next.row() == st.end_row()
            {
                self.ln_stmt_start(st);
                self.whole_statement(f, Whole { st: next, what: next.nth(0), as_return: true })?;
                i += 1;
                continue;
            }
            self.whole_statement(f, Whole { st, what: st, as_return: false })?;
        }
        Ok(())
    }

    /// A statement of a function's body; one that is refused becomes a raise that says so when it is reached.
    fn whole_statement(&mut self, f: usize, w: Whole<'t>) -> R {
        if !(self.census || self.lenient) {
            return self.stmt_spelled(w.st, w.what, w.as_return);
        }
        let (code, fixups, refusals) = (self.code.len(), self.fixups.len(), self.refusals.len());
        match self.stmt_spelled(w.st, w.what, w.as_return) {
            Ok(()) => self.stmts_ok += 1,
            Err(Stop::Unsupported) => {
                self.note_unnamed(w.st, refusals);
                self.stmts_bad += 1;
                self.funcs[f].poisoned = true;
                self.refusal_trap(w.st, code, fixups);
            }
            Err(e) => return Err(e),
        }
        Ok(())
    }

    fn note_unnamed(&mut self, st: Node<'t>, before: usize) {
        if !self.census || self.refusals.len() != before {
            return;
        }
        let full = self.cur().window_full || self.cur().locals.len() >= MAXREG as usize;
        let kind: &[u8] = if full { b"the register window is full (200 locals and temporaries)" } else { b"unsupported, no cause recorded" };
        let text = &st.text()[..st.text().len().min(50)];
        self.refusals.push(Refusal { kind, row: st.row() + 1, text, func: self.cur().name, byte: st.start(), src: st.src() });
    }

    fn refusal_trap(&mut self, st: Node<'t>, code: usize, fixups: usize) {
        self.code.truncate(code);
        self.rows.truncate(code);
        self.file_ids.truncate(code);
        self.fixups.truncate(fixups);
        self.forget_marks(code);
        if planted("trap") {
            return;
        }
        let last = self.last.take();
        let (kind, row) = last.filter(|r| !r.kind.is_empty()).map_or((st.kind().name().as_bytes(), st.row() + 1), |r| (r.kind, r.row));
        let src = last.map_or(st.src(), |r| r.src);
        let text = last.map_or(&b""[..], |r| r.text);
        let file = self.file_of(src).map(|f| self.files[f as usize]);
        let named = file.filter(|f| !basename(f.path).is_empty() && !text.is_empty());
        let k = self.konst_made(not_compiled(kind, named.map(|f| (f.as_written(src, text), basename(f.path))), row));
        if self.census {
            let file = named.and_then(|_| self.file_of(src));
            self.trapped.push(Trapped { kind, text, row, src, file, konst: k });
        }
        let t = self.temp;
        if let Ok(r) = self.tmp() {
            self.emit(Op::loadk, r, 0, 0, k);
            self.emit(Op::trap, r, 0, 0, 0);
        }
        self.temp = t;
    }

    // ---- registers shared between names

    /// a register given to another name is emptied where that name's stretch begins
    pub fn share_clear(&mut self, st: Node<'t>) -> R {
        let Some(table) = self.cur().share.clone() else { return Ok(()) };
        if self.eval.is_some() || super::slot_of(st.src()) != super::slot_of(self.cur().node.src()) {
            return Ok(());
        }
        for &r in table.get(&(st.start(), st.end())).into_iter().flatten() {
            self.reg(r);
            self.emit(Op::loadi, r, 0, 0, 0);
            self.emit(Op::nilr, r, 0, 0, 0);
            if self.da_on {
                self.da.set.del(r);
            }
        }
        Ok(())
    }

    /// in the pass that measures a function, a list of statements it walks
    pub fn seq_open(&mut self, first: Node<'t>) -> Option<usize> {
        let same = super::slot_of(first.src()) == super::slot_of(self.cur().node.src());
        let depth = self.loop_try.len().saturating_sub(self.share_loop_base) as u32;
        let all = self.share_rec.as_mut().filter(|_| same)?;
        all.push(SeqRec { depth, keys: vec![], spans: vec![] });
        Some(all.len() - 1)
    }

    pub fn seq_elem(&mut self, seq: Option<usize>, list: &[Node<'t>], from: usize, to: usize) {
        let (Some(i), Some(all)) = (seq, &mut self.share_rec) else { return };
        if from > to || to >= list.len() {
            return;
        }
        all[i].keys.push((list[from].start(), list[from].end()));
        all[i].spans.push((list[from].start(), list[to].end()));
    }

    /// Give the names of a function whose window is full registers between them; false when that is not enough.
    fn share_function(&mut self, at: usize) -> bool {
        let f = &self.funcs[at];
        let np = f.params.len();
        if f.is_main || f.calls_eval || f.stmts.is_empty() || f.name == PROLOGUE || np + 8 >= SHARE_PROV || f.locals.len() < np || planted("share") {
            return false;
        }
        if f.params.iter().zip(&f.locals).any(|(p, l)| !l.name.eq_ignore_ascii_case(p)) {
            return false;
        }
        let before: Vec<_> = f.locals.iter().map(|l| l.reg).collect();
        let top_before = f.reg_top;
        // a pass that measures: the registers are given in turn, and which statements stand together is kept
        let f = &mut self.funcs[at];
        for (i, l) in f.locals.iter_mut().enumerate().skip(np) {
            l.reg = (np + (i - np) % (SHARE_PROV - np)) as u8;
        }
        f.reg_top = f.locals.len().min(SHARE_PROV) as u16;
        let (code, fixups, refusals) = (self.code.len(), self.fixups.len(), self.refusals.len());
        self.share_rec = Some(vec![]);
        self.share_loop_base = self.loop_try.len();
        let _ = self.emit_one(at);
        let seqs = self.share_rec.take().unwrap_or_default();
        self.code.truncate(code);
        self.rows.truncate(code);
        self.file_ids.truncate(code);
        self.fixups.truncate(fixups);
        self.forget_marks(code);
        self.refusals.truncate(refusals);

        let (mut stretches, own) = self.stretches(at, np, &seqs);
        stretches.in_order(|s| (s.from, s.local));
        let mut ends: Vec<u32> = vec![];
        let regs: Vec<usize> = stretches.iter().map(|s| {
            let free = ends.iter().position(|&e| e <= s.from).unwrap_or(ends.len());
            if free == ends.len() { ends.push(s.to) } else { ends[free] = s.to }
            free
        }).collect();
        let top = np + ends.len() + own.len();
        let f = &mut self.funcs[at];
        if top + SHARE_TEMPS as usize > MAXREG as usize {
            f.locals.truncate(before.len());
            for (l, r) in f.locals.iter_mut().zip(before) {
                l.reg = r;
            }
            f.reg_top = top_before;
            return false;
        }
        let mut table: Map<(u32, u32), Vec<u8>> = Map::default();
        for (s, r) in stretches.iter().zip(regs) {
            let r = (np + r) as u8;
            f.locals[s.local].reg = r;
            let at = table.entry(s.key).or_default();
            if !at.contains(&r) {
                at.push(r);
            }
        }
        for (i, &l) in own.iter().enumerate() {
            f.locals[l].reg = (np + ends.len() + i) as u8;
        }
        f.reg_top = top as u16;
        f.share = Some(Rc::new(table));
        f.window_full = false;
        self.shared.0 += 1;
        self.shared.1 += f.locals.len().saturating_sub(top);
        true
    }

    /// The stretch of each name of a function, and the names that keep a register to themselves: those a lambda holds, and those whose uses no
    /// list of statements outside a loop holds together.
    fn stretches(&self, at: usize, np: usize, seqs: &[SeqRec]) -> (Vec<Stretch>, Vec<usize>) {
        let f = &self.funcs[at];
        let (mut uses, mut held): (Map<Vec<u8>, Vec<u32>>, Set<Vec<u8>>) = Default::default();
        let mut stack: Vec<_> = f.stmts.iter().map(|&s| (s, false)).collect();
        while let Some((n, inner)) = stack.pop() {
            let inner = inner || n.is(K::AnonymousFunction);
            if n.is(K::Identifier) {
                let low = n.text().to_ascii_lowercase();
                if inner {
                    held.insert(low);
                } else {
                    uses.entry(low).or_default().push(n.start());
                }
            }
            stack.extend(n.named_kids().map(|k| (k, inner)));
        }
        let (mut out, mut own) = (vec![], vec![]);
        for (local, l) in f.locals.iter().enumerate().skip(np) {
            let low = l.name.to_ascii_lowercase();
            let used = uses.get(&low).filter(|_| !held.contains(&low)).map_or(&[][..], |u| u);
            let (Some(&first), Some(&last)) = (used.iter().min(), used.iter().max()) else {
                own.push(local);
                continue;
            };
            let mut best: Option<Stretch> = None;
            for s in seqs.iter().filter(|s| s.depth == 0) {
                let (Some(a), Some(z)) = (s.spans.first(), s.spans.last()) else { continue };
                if first < a.0 || last >= z.1 {
                    continue;
                }
                let Some(at) = used.iter().map(|&u| span_of(&s.spans, u)).collect::<Option<Vec<_>>>() else { continue };
                let (Some(&lo), Some(&hi)) = (at.iter().min(), at.iter().max()) else { continue };
                let one = Stretch { from: s.spans[lo].0, to: s.spans[hi].1, key: s.keys[lo], local };
                if best.is_none_or(|b| one.to - one.from < b.to - b.from) {
                    best = Some(one);
                }
            }
            match best {
                Some(b) => out.push(b),
                None => own.push(local),
            }
        }
        (out, own)
    }
}

/// an operation whose answer replaces its operand has an instruction of its own
fn in_place(i: &mut Instr) {
    let same = i.a == i.b;
    let own = match i.op {
        Op::add => Op::add_u,
        Op::sub => Op::sub_u,
        Op::mul => Op::mul_u,
        Op::addi if same => Op::addi_u,
        Op::muli if same => Op::muli_u,
        Op::modi if same => Op::modi_u,
        Op::idivi if same => Op::idivi_u,
        _ => return,
    };
    if same || i.a == i.c {
        i.op = own;
    }
}
