//! A whole program: its files collected, its functions compiled twice -- once to learn what each register holds, once for good -- and the calls
//! between them given where each function begins.
use super::load::Unit;
use super::{Compiler, R, Trapped};
use crate::keep::Keeper;
use crate::op::{Instr, Op};
use crate::plant::planted;
use std::collections::HashSet;

/// the functions whose registers the machine keeps a mask for; every other call says it has none
pub const MASKS: u32 = 64;
pub const NO_MASK: u8 = 0xFF;

/// Where a finished program begins, and what the machine's tables are made from.
pub struct Program {
    /// where the function every other one is called from stands; None when the top of the program is all there is
    pub entry: Option<u32>,
    /// where the functions end and the calls that enter them begin
    pub body_end: u32,
    /// the constant that holds each class's name
    pub class_names: Vec<i32>,
}

impl<'t> Compiler<'t> {
    /// Compile a program whole. What is refused is left out, and counted.
    pub fn program(unit: Unit<'t>, keep: Keeper<'t>) -> R<(Compiler<'t>, Program)> {
        let mut c = Compiler::of(unit, keep);
        c.front()?;
        let p = c.finish()?;
        Ok((c, p))
    }

    /// Compile a library for the programs that will stand on it: no function is its beginning yet.
    pub fn library(unit: Unit<'t>, keep: Keeper<'t>) -> R<Compiler<'t>> {
        let mut c = Compiler::of(unit, keep);
        c.wants = Some(Default::default());
        c.front()?;
        Ok(c)
    }

    /// Compile a program to say what the compiler refuses in it: every refusal is kept, and nothing runs.
    pub fn questioned(unit: Unit<'t>, keep: Keeper<'t>) -> R<Compiler<'t>> {
        let mut c = Compiler::of(unit, keep);
        c.census = true;
        c.front()?;
        Ok(c)
    }

    /// The refused statements whose raises stand in the code: one that was compiled again leaves a record of its first time, and no raise.
    pub fn standing(&self) -> Vec<Trapped<'t>> {
        let raise = |w: &[Instr]| w[1].op == Op::trap && w[0].op == Op::loadk;
        let said: HashSet<i32> = self.code.windows(2).filter(|w| raise(w)).map(|w| w[0].d).collect();
        self.trapped.iter().filter(|t| said.contains(&t.konst) || planted("standing")).copied().collect()
    }

    /// Everything but the joining: what the files after the library's declare, and their code after the library's.
    pub(super) fn front(&mut self) -> R {
        let from = self.base.funcs;
        for f in self.base.files..self.files.len() {
            self.collect(self.files[f].root)?;
        }
        self.resolve_all_slots()?;
        self.splice_main(self.base.files);
        self.applies()?;
        self.passes()?;
        self.keep_promises(&[])?;
        for f in &mut self.funcs[from..] {
            f.poisoned_own = f.poisoned;
        }
        self.spread_direct += self.funcs[from..].iter().filter(|f| f.poisoned).count();
        self.spread_dyn = self.spread_poison();
        Ok(())
    }

    /// the code of every function that was collected
    pub(super) fn passes(&mut self) -> R {
        let from = self.base.funcs;
        // a first pass, whose code is dropped: it finds every name
        self.emit_all(from)?;
        self.hinted();
        self.open_items(from);
        for round in 0..if planted("classes") { 1 } else { 8 } {
            let mut changed = self.classify_round(from);
            if round == 0 {
                changed |= self.widen_entry_params(from);
            }
            if !changed {
                break;
            }
        }
        self.forget_pass();
        self.emit_all(from)
    }

    /// a parameter written with its type holds that type
    fn hinted(&mut self) {
        for f in &mut self.funcs[self.base.funcs..] {
            for (p, &hint) in f.params.iter().zip(&f.hints).filter(|x| *x.1 != super::Class::Unknown) {
                for l in f.locals.iter_mut().filter(|l| l.name.eq_ignore_ascii_case(p)) {
                    (l.class, l.declared) = (hint, true);
                    if hint == super::Class::List {
                        l.elem = super::Class::Int;
                    }
                }
            }
        }
    }

    fn forget_pass(&mut self) {
        let code = self.base.code;
        self.code.truncate(code);
        self.rows.truncate(code);
        self.file_ids.truncate(code);
        self.fixups.clear();
        self.forget_marks(code);
        self.dead.retain(|d| (d.1 as usize) <= code);
        self.refusals.clear();
        self.absent_classes.clear();
        self.natives.clear();
        (self.stmts_ok, self.stmts_bad, self.emit_failed, self.stmts_native) = (0, 0, 0, 0);
        for f in &mut self.funcs[self.base.funcs..] {
            (f.poisoned, f.late_calls) = (false, 0);
            f.calls_named.clear();
            f.calls_static.clear();
            f.calls_late.clear();
        }
    }

    /// A function that calls one the compiler could not finish cannot be finished either. The answer is how many were found by a method's name
    /// alone, which any class may have.
    fn spread_poison(&mut self) -> usize {
        let mut by_name = 0;
        for _ in 0..64 {
            let mut changed = false;
            let mut bad = vec![false; self.names.len()];
            for g in self.funcs.iter().filter(|g| g.poisoned && g.owner.is_some()) {
                bad[g.name_idx as usize] = true;
            }
            for i in 0..self.fixups.len() {
                let (to, from) = (self.fixups[i].fidx as usize, self.fixups[i].from as usize);
                if self.funcs[to].poisoned && !self.funcs[from].poisoned {
                    self.funcs[from].poisoned = true;
                    changed = true;
                }
            }
            for f in 0..self.funcs.len() {
                if !self.funcs[f].poisoned && self.funcs[f].calls_static.iter().any(|&m| self.funcs[m as usize].poisoned) {
                    self.funcs[f].poisoned = true;
                    changed = true;
                }
            }
            for f in self.funcs.iter_mut().filter(|f| !f.poisoned) {
                if f.calls_named.iter().any(|&n| bad[n as usize]) {
                    f.poisoned = true;
                    by_name += 1;
                    changed = true;
                }
            }
            if !changed {
                break;
            }
        }
        by_name
    }

    /// the frame, the mask and the place of a function, as a call of it holds them
    pub(super) fn way_in(&self, f: usize) -> (u8, u8, i32) {
        let f = &self.funcs[f];
        (f.frame, if f.id < MASKS { f.id as u8 } else { NO_MASK }, f.entry as i32)
    }

    pub(super) fn enter(&mut self, f: usize) -> u32 {
        let (frame, mask, entry) = self.way_in(f);
        self.emit(Op::call, 0, frame, mask, entry)
    }

    /// the program's `Main`, which runs after its statements
    pub(super) fn main_function(&self) -> Option<usize> {
        let is_main = |f: &super::Func| f.owner.is_none() && !f.is_main && f.lambda_at.is_none() && f.emitted && f.name.eq_ignore_ascii_case(b"main");
        self.funcs.iter().position(is_main)
    }

    /// the call of a program's `Main`, which takes nothing
    pub(super) fn enter_main(&mut self, main: usize) {
        let (node, params) = (self.funcs[main].node, self.funcs[main].params.len());
        (self.row, self.file) = (node.row() + 1, self.file_of(node.src()).unwrap_or(0));
        if params == 0 {
            self.enter(main);
        } else {
            let k = self.konst_text(b"\"Error (R19) : Calling function with less number of parameters\"");
            self.emit(Op::loadk, 0, 0, 0, k);
            self.emit(Op::trap, 0, 0, 0, 0);
        }
    }

    /// every call is told where its function begins
    pub(super) fn join_calls(&mut self) {
        for i in 0..self.fixups.len() {
            let (frame, mask, entry) = self.way_in(self.fixups[i].fidx as usize);
            let call = &mut self.code[self.fixups[i].site as usize];
            (call.b, call.c, call.d) = (frame, mask, entry);
        }
    }

    /// Join the functions: every call to its function, each function to a call that enters it from outside, and the program to one that runs the
    /// library's top, its own, and then its `Main`.
    pub(super) fn finish(&mut self) -> R<Program> {
        self.join_calls();
        let body_end = self.here();
        for f in 0..self.funcs.len() {
            self.funcs[f].tramp = self.enter(f);
            self.emit(Op::halt, 0, 0, 0, 0);
        }
        let main = self.main_function();
        // a program that could not be read stops before the library runs, and so does one whose own statements are refused whole
        let refused = self.main_fn.is_some_and(|m| self.funcs[m as usize].promise & super::promise::REFUSED != 0) && !planted("library-first");
        let library = self.funcs[..self.base.funcs].iter().position(|f| f.is_main).filter(|_| self.file_fault.is_none() && !refused);
        let entry = (main.is_some() || library.is_some()).then(|| self.here());
        if entry.is_some() {
            for top in library.into_iter().chain(self.main_fn.map(|f| f as usize)) {
                self.enter(top);
            }
        }
        if let Some(main) = main {
            self.enter_main(main);
        }
        if entry.is_some() {
            self.emit(Op::halt, 0, 0, 0, 0);
        }
        for a in self.classes.iter().flat_map(|c| &c.attrs).map(|a| a.name).collect::<Vec<_>>() {
            self.name_index(a)?;
        }
        let names: Vec<_> = self.classes.iter().map(|c| c.name.to_ascii_lowercase()).collect();
        let class_names = names.into_iter().map(|n| self.konst_made(n)).collect();
        Ok(Program { entry, body_end, class_names })
    }
}
