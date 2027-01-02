//! The compiler: a program's trees to the instructions the machine runs. The Rust of vm/src/compile.zig, one file for each of its parts.
//! This one holds what every part shares: the compiler's state, an instruction written with its line, which locals are set, what a jump out
//! of a `try` owes, a function's locals, and a refusal.
pub mod admit;
pub mod assign;
mod call;
mod classify;
mod collect;
pub mod eval;
mod expr;
pub mod konst;
pub mod link;
pub mod load;
pub mod contract;
mod named;
mod object;
pub mod onto;
pub mod promise;
mod reread;
mod share;
pub(crate) mod spell;
mod stmt;

use crate::plant::planted;
use crate::hash::{First, Map, Set};
use crate::keep::Keeper;
use crate::kind::K;
use crate::op::{Instr, Op};
use crate::tree::Node;
use konst::Konst;
use std::rc::Rc;

pub type R<T = ()> = Result<T, Stop>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stop { Unsupported, BadNumber, PrefixInapplicable, Refused }

pub const MAXREG: u8 = 200;
/// the `d` of an instruction that a call of a built-in by its name wrote
pub const CFN: i32 = 1;
pub const SHARE_PROV: usize = 140;
pub const SHARE_TEMPS: u16 = 40;
pub const PROLOGUE: &[u8] = b"@@attrs";
pub const MAIN: &[u8] = b"@@main";
/// a lambda is named by the function it is made in, from this number on
pub const CLOSURE_BIAS: i32 = 1 << 30;
/// how deep an expression may go
pub const MAX_DEPTH: u32 = 200;
/// how an attribute is reached: through its accessor when there is one, as it stands, on an object that is not `this`, inside braces
pub const ACC_CHECK: u8 = 0;
pub const ACC_RAW: u8 = 1;
pub const ACC_NOT_THIS: u8 = 2;
pub const ACC_BRACE: u8 = 3;

/// a name in lowercase, in a place given for it; None for one longer than any name
pub fn low<'a>(name: &[u8], b: &'a mut [u8; 256]) -> Option<&'a [u8]> {
    let to = b.get_mut(..name.len())?;
    to.copy_from_slice(name);
    to.make_ascii_lowercase();
    Some(to)
}

/// which text a slice is a piece of: the address it begins at
pub fn slot_of(src: &[u8]) -> usize { src.as_ptr() as usize }
/// where a node stands, among every text of the program
pub fn place(n: Node) -> (usize, u32) { (slot_of(n.src()), n.start()) }

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Class { #[default] Unknown, Int, List, Str, Ref }
impl Class {
    pub fn boxed(self) -> bool { self != Class::Int }
    pub fn join(self, o: Class) -> Class {
        match (self, o) { (Class::Unknown, x) | (x, Class::Unknown) => x, (a, b) if a == b => a, _ => Class::Ref }
    }
    pub fn name(self) -> &'static str { ["unknown", "int", "list", "str", "ref"][self as usize] }
}

/// a set of registers
#[derive(Clone, Copy, Default, PartialEq, Eq)]
pub struct Regs([u64; 4]);
impl Regs {
    pub fn has(self, r: u8) -> bool { self.0[r as usize >> 6] >> (r & 63) & 1 == 1 }
    pub fn add(&mut self, r: u8) { self.0[r as usize >> 6] |= 1 << (r & 63); }
    pub fn del(&mut self, r: u8) { self.0[r as usize >> 6] &= !(1 << (r & 63)); }
    pub fn both(self, o: Regs) -> Regs { Regs(std::array::from_fn(|i| self.0[i] & o.0[i])) }
    pub fn iter(self) -> impl Iterator<Item = u8> { (0..=255u8).filter(move |&r| self.has(r)) }
}

/// The locals set on every way to here; `dead` when no way leads here.
#[derive(Clone, Copy, Default)]
pub struct Da { pub set: Regs, pub dead: bool }
impl Da {
    pub fn has(self, r: u8) -> bool { self.dead || self.set.has(r) }
    pub fn meet(self, o: Da) -> Da { if self.dead { o } else if o.dead { self } else { Da { set: self.set.both(o.set), dead: false } } }
}

pub struct Local<'t> { pub name: &'t [u8], pub reg: u8, pub class: Class, pub declared: bool, pub cls: Option<u16>, pub cls_bad: bool, pub elem: Class }

pub struct Func<'t> {
    pub name: &'t [u8], pub node: Node<'t>, pub params: Vec<&'t [u8]>, pub entry: u32, pub id: u32, pub frame: u8, pub mask: u64,
    pub ret: Class, pub hints: Vec<Class>, pub ret_elem: Class, pub called: bool, pub tramp: u32, pub locals: Vec<Local<'t>>,
    pub body_from: u32, pub owner: Option<u16>, pub name_idx: u16, pub poisoned: bool, pub poisoned_own: bool,
    pub calls_named: Vec<u16>, pub calls_static: Vec<u32>, pub late_calls: u32, pub calls_late: Vec<u16>, pub captures: Vec<&'t [u8]>,
    pub lambda_at: Option<u32>, pub encl: Option<u32>, pub emitted: bool, pub calls_eval: bool, pub is_main: bool, pub maybe: bool,
    /// what its header says it answers, after `of`: nothing when it says nothing
    pub answers: &'t [u8],
    /// what its header promises, the bits of promise.rs; and the line of its header
    pub promise: u16, pub head: u32, pub file: u16,
    /// what one that says it ends calls, by its number and by a method's name: a file that joins the program later is asked about them
    pub goes: Vec<u32>, pub asks: Vec<u16>,
    pub sig: Option<&'t [u8]>, pub ofs: Vec<&'t [u8]>, pub sig_fault: Option<(&'t [u8], &'t [u8])>, pub stmts: Vec<Node<'t>>,
    /// what it ensures, asked where it answers; and every clause it holds, for a check
    pub ensures: Vec<Node<'t>>, pub contracts: Vec<contract::Clause<'t>>,
    pub reg_top: u16, pub window_full: bool, pub share_tried: bool, pub share: Option<Rc<Map<(u32, u32), Vec<u8>>>>, pub replaced_by: Option<u32>,
}
impl<'t> Func<'t> {
    pub fn new(name: &'t [u8], node: Node<'t>) -> Func<'t> {
        Func {
            name, node, params: vec![], entry: 0, id: 0, frame: 0, mask: 0, ret: Class::Unknown, hints: vec![], ret_elem: Class::Unknown, called: false,
            tramp: 0, locals: vec![], body_from: 0, owner: None, name_idx: 0, poisoned: false, poisoned_own: false, calls_named: vec![],
            calls_static: vec![], late_calls: 0, calls_late: vec![], captures: vec![], lambda_at: None, encl: None, emitted: false, calls_eval: false,
            is_main: false, maybe: false, answers: b"", promise: 0, head: 0, file: 0, goes: vec![], asks: vec![], sig: None, ofs: vec![], sig_fault: None, stmts: vec![], ensures: vec![], contracts: vec![], reg_top: 0, window_full: false, share_tried: false,
            share: None, replaced_by: None,
        }
    }
}

#[derive(Clone, Copy)]
pub struct Attr<'t> { pub name: &'t [u8], pub slot: u32 }
/// An attribute as a class of a `.haro` file declares it: its name, whose letter says its type, and what `of` says it holds.
#[derive(Clone, Copy)]
pub struct Hold<'t> { pub name: &'t [u8], pub of: &'t [u8] }
pub struct ClassInfo<'t> {
    pub name: &'t [u8], pub node: Node<'t>, pub parent_name: &'t [u8], pub parent: Option<u16>, pub attrs_fn: Option<u32>, pub attrs_done: bool,
    pub attrs: Vec<Attr<'t>>, pub holds: Vec<Hold<'t>>, pub methods: Vec<u32>, pub id: u16, pub is_record: bool, pub inherited: u32, pub pass: u32, pub resolving: bool,
    pub graft_pass: u32, pub grafted: u32, pub grafting: bool, pub parent_prologue: Option<u32>,
}
impl<'t> ClassInfo<'t> {
    pub fn new(name: &'t [u8], node: Node<'t>, id: u16) -> ClassInfo<'t> {
        ClassInfo {
            name, node, parent_name: b"", parent: None, attrs_fn: None, attrs_done: false, attrs: vec![], holds: vec![], methods: vec![], id, is_record: false,
            inherited: 0, pass: 0, resolving: false, graft_pass: 0, grafted: 0, grafting: false, parent_prologue: None,
        }
    }
}
#[derive(Clone, Copy)] pub struct Fixup { pub site: u32, pub fidx: u32, pub from: u32 }
#[derive(Clone, Copy)] pub struct Brace { pub reg: u8, pub cid: Option<u16>, pub late: bool }
/// A statement that ends in a call, a subscript or a member at the end of a line: the instruction after it is on the line of what follows.
#[derive(Clone, Copy)] pub struct Tail { pub end: u32, pub start: u32, pub row: u32 }
#[derive(Clone, Copy)] pub struct LnRegion { pub start: u32, pub end: u32, pub level: u32, pub srow: u32 }
#[derive(Clone, Copy)] pub enum NewEarly { Global(i32), Local { reg: u8, boxed: bool } }
#[derive(Clone, Copy)] pub struct BlockSite<'t> { pub using: bool, pub name: Node<'t>, pub save: u8, pub slot: i32 }
#[derive(Clone, Copy)] pub struct FinRegion<'t> { pub node: Node<'t>, pub try_level: u32, pub catch_len: u32, pub site: Option<BlockSite<'t>> }
#[derive(Clone, Copy)] pub struct Origin<'t> { pub src: &'t [u8], pub shift: i64 }
#[derive(Clone, Copy)] pub struct Refusal<'t> { pub kind: &'t [u8], pub row: u32, pub text: &'t [u8], pub func: &'t [u8], pub byte: u32, pub src: &'t [u8] }
/// A statement the compiler refused, as the run names it: for `haro check`.
#[derive(Clone, Copy)]
pub struct Trapped<'t> {
    pub kind: &'t [u8], pub text: &'t [u8], pub row: u32, pub src: &'t [u8],
    /// the file it stands in, when the run says the text
    pub file: Option<u16>,
    /// the constant that holds what the raise says
    pub konst: i32,
}
pub struct SeqRec { pub depth: u32, pub keys: Vec<(u32, u32)>, pub spans: Vec<(u32, u32)> }

pub struct Compiler<'t> {
    pub keep: Keeper<'t>, pub eval: Option<eval::Eval<'t>>,
    pub files: Vec<load::File<'t>>, pub places: load::Places, pub file_keys: Map<String, usize>, pub file_slots: Map<usize, u16>,
    pub nested_stmts: Map<u16, Rc<[Node<'t>]>>, pub nested_skip: Map<(usize, u32), ()>,
    pub code: Vec<Instr>, pub rows: Vec<u32>, pub file_ids: Vec<u16>, pub row: u32, pub file: u16, pub last_file: Option<(usize, u16)>,
    pub funcs: Vec<Func<'t>>, pub now: usize, pub func_names: First, pub class_names: First, pub global_names: First, pub main_fn: Option<u32>,
    pub classes: Vec<ClassInfo<'t>>, pub method_maps: Vec<Option<Map<Vec<u8>, u32>>>, pub resolve_pass: u32, pub global_cls: Map<Vec<u8>, Option<u16>>,
    pub names: Vec<&'t [u8]>, pub name_map: Map<Vec<u8>, u16>, pub globals: Vec<&'t [u8]>, pub natives: Vec<u16>,
    pub konst: Vec<Konst<'t>>, pub konst_map: Map<&'t [u8], i32>,
    /// where each constant's value first stands, up to the constant `konst_read`
    pub konst_first: Map<konst::Key<'t>, u32>, pub konst_read: usize,
    pub choice_files: usize, pub fixups: Vec<Fixup>,
    pub temp: u8, pub floor: u8, pub high: u8, pub depth: u32, pub stmt_level: u32, pub braces: Vec<Brace>, pub brace_walk: bool,
    /// the loops' variables that are gone, for each function
    pub retired: Map<u32, Vec<&'t [u8]>>, pub active_loops: Vec<&'t [u8]>, pub breaks: Vec<Vec<u32>>, pub continues: Vec<Vec<u32>>,
    pub try_open: u32, pub loop_try: Vec<u32>, pub try_borrows: Vec<Regs>, pub fin_regions: Vec<FinRegion<'t>>, pub loop_fin: Vec<u32>,
    pub catch_regs: Vec<u8>, pub new_early: Option<NewEarly>, pub bool_call: Option<(usize, u32)>,
    /// what is asked of the value being given, until the attribute that takes it is written
    pub asked: Option<assign::Asked<'t>>,
    pub fail: Option<Refusal<'t>>, pub last: Option<Refusal<'t>>, pub census: bool, pub refusals: Vec<Refusal<'t>>, pub absent_classes: Vec<Refusal<'t>>, pub trapped: Vec<Trapped<'t>>,
    /// the functions whose names share registers, and how many registers that saves
    pub shared: (usize, usize),
    pub spell: spell::Spelling<'t>, pub uses: spell::Uses<'t>, pub entry_fault: Option<spell::EntryFault<'t>>, pub file_fault: Option<spell::EntryFault<'t>>,
    pub da_on: bool, pub da: Da, pub da_flag: Regs, pub share_rec: Option<Vec<SeqRec>>, pub share_loop_base: usize,
    pub stmts_native: u32, pub stmts_ok: u32, pub stmts_bad: u32, pub spread_direct: usize, pub spread_dyn: usize, pub emit_failed: u32,
    pub reread: Option<&'t [u8]>, pub reread_at: (u32, u32), pub reread_own: bool, pub reread_origin: Map<usize, Origin<'t>>, pub line_starts: Map<usize, Rc<[u32]>>,
    pub ln_pend: Option<LnRegion>, pub ln_open: Option<LnRegion>, pub ln_has_next: bool, pub ln_block_quirk: bool, pub tail: Option<Tail>,
    pub maybe_attrs: Set<&'t [u8]>, pub maybe_funcs: Map<&'t [u8], u8>, pub lenient: bool,
    /// the program is running already, and these files join it
    pub resident: bool,
    /// they take the place of what it holds, the app whose names they declare, the classes they defined again, and the attributes they said may be none
    pub replacing: bool, pub app: Option<&'t [u8]>, pub replaced: Vec<admit::Replaced<'t>>, pub maybe_new: Vec<&'t [u8]>,
    /// how many tries a call may still be made in
    pub try_depth: u32,
    /// a `return` whose value the grammar read as the definition after it, and where that value ends
    pub ret_ext: Map<(usize, u32), u32>, pub absorbed: Vec<collect::Absorbed<'t>>,
    /// how much of each list the library under this program filled, and what a library that is being compiled looks for
    pub base: onto::Base, pub wants: Option<onto::Wants>,
    /// what the walk of promises reads beside the code (promise.rs): what each call of a method is known to go to, and the same of the library
    /// under this program; where the turns of a total function may have no end; and the code that no function runs
    pub sites: Vec<promise::Site>, pub base_sites: &'t [u8], pub unending: Vec<promise::Unending<'t>>, pub dead: Vec<(u32, u32)>,
    /// the line of the clause or of the answer that a contract is asked at, held while it is; and the items it would show, each with its register
    pub row_held: bool, pub items: Vec<((usize, u32), &'t [u8], u8)>,
    /// the registers of the counts that are open
    pub counters: Vec<u8>,
    /// for a check: what each function may reach, by its number
    pub reaches: Vec<promise::Reach>,
    /// and the doors that a profile names and nothing in its file needs
    pub unneeded: Vec<promise::Unused>,
    /// what that library looked for, in order, and the name for which it does not apply
    pub under: Vec<&'t [u8]>, pub blocked: &'t [u8],
}

impl<'t> Compiler<'t> {
    /// the compiler of a program, nothing of it read yet
    pub fn of(unit: load::Unit<'t>, keep: Keeper<'t>) -> Compiler<'t> {
        let mut c = Compiler {
            keep, eval: None, files: unit.files, places: unit.places, file_keys: Map::default(), file_slots: Map::default(),
            nested_stmts: Map::default(), nested_skip: Map::default(), code: vec![], rows: vec![], file_ids: vec![], row: 0, file: 0, last_file: None,
            funcs: vec![], now: 0, func_names: First::default(), class_names: First::default(), global_names: First::default(), main_fn: None, classes: vec![], method_maps: vec![], resolve_pass: 0,
            global_cls: Map::default(), names: vec![], name_map: Map::default(), globals: vec![], natives: vec![], konst: vec![],
            konst_map: Map::default(), konst_first: Map::default(), konst_read: 0, choice_files: 0, fixups: vec![], temp: 0, floor: 0, high: 0, depth: 0, stmt_level: 0, braces: vec![],
            brace_walk: false, retired: Map::default(), active_loops: vec![], breaks: vec![], continues: vec![], try_open: 0, loop_try: vec![],
            try_borrows: vec![], fin_regions: vec![], loop_fin: vec![], catch_regs: vec![], new_early: None, bool_call: None, asked: None, fail: None, last: None,
            census: false, refusals: vec![], absent_classes: vec![], trapped: vec![], shared: (0, 0), spell: Default::default(), uses: Default::default(), entry_fault: None, file_fault: None, da_on: false,
            da: Da::default(), da_flag: Regs::default(), share_rec: None, share_loop_base: 0, stmts_native: 0, stmts_ok: 0, stmts_bad: 0,
            spread_direct: 0, spread_dyn: 0, emit_failed: 0, reread: None, reread_at: (0, 0), reread_own: false, reread_origin: Map::default(),
            line_starts: Map::default(), ln_pend: None, ln_open: None, ln_has_next: false, ln_block_quirk: false, tail: None,
            maybe_attrs: Set::default(), maybe_funcs: Map::default(), lenient: true, resident: false, replacing: false, app: None, replaced: vec![], maybe_new: vec![], try_depth: 0, ret_ext: Map::default(),
            absorbed: vec![], base: onto::Base { files: unit.top, ..Default::default() }, wants: None, sites: vec![], base_sites: b"", unending: vec![], dead: vec![],
            row_held: false, items: vec![], counters: vec![], reaches: vec![], unneeded: vec![], under: vec![], blocked: b"",
        };
        c.index_files();
        c
    }

    pub fn cur(&self) -> &Func<'t> { &self.funcs[self.now] }
    pub fn cur_mut(&mut self) -> &mut Func<'t> { &mut self.funcs[self.now] }

    // ---- instructions, and the line each is on
    pub fn emit(&mut self, op: Op, a: u8, b: u8, c: u8, d: i32) -> u32 {
        // a borrowed place is given back when a raise leaves the try it was borrowed in
        if matches!(op, Op::ggetw | Op::gattrw | Op::vgetw) && !planted("borrow") { for s in &mut self.try_borrows { s.add(a); } }
        self.code.push(Instr { op, a, b, c, d });
        self.rows.push(self.row);
        self.file_ids.push(self.file);
        self.code.len() as u32 - 1
    }
    pub fn here(&self) -> u32 { self.code.len() as u32 }
    pub fn land(&mut self, at: u32) { self.code[at as usize].d = self.code.len() as i32; }
    fn at(&mut self, n: Node<'t>, byte: u32, row: u32) {
        if n.is(K::Nothing) || self.row_held { return; }
        if self.reread.is_some() {
            if let Some(r) = self.file_row(n.src(), byte) { self.row = r; }
            return;
        }
        let slot = slot_of(n.src());
        let f = match self.last_file {
            Some((s, f)) if s == slot => f,
            _ => { let Some(f) = self.file_of(n.src()) else { return }; self.last_file = Some((slot, f)); f }
        };
        (self.row, self.file) = (row + 1, f);
    }
    pub fn at_node(&mut self, n: Node<'t>) { self.at(n, n.end(), n.end_row()); }
    pub fn at_start(&mut self, n: Node<'t>) { self.at(n, n.start(), n.row()); }
    pub fn file_of(&self, src: &[u8]) -> Option<u16> { if self.eval.is_some() { None } else { self.file_slots.get(&slot_of(src)).copied() } }
    /// a byte of a text that was read again, in the file it was written in
    pub fn origin(&self, src: &'t [u8], at: u32) -> Option<(&'t [u8], u32)> {
        let (mut src, mut at) = (src, i64::from(at));
        for _ in 0..16 {
            let Some(o) = self.reread_origin.get(&slot_of(src)) else { return u32::try_from(at).ok().map(|at| (src, at)) };
            at += o.shift;
            src = o.src;
        }
        None
    }
    /// the line, in its file, of a byte of a text that was read again; None for any other text
    pub fn file_row(&mut self, src: &'t [u8], b: u32) -> Option<u32> {
        if !self.reread_origin.contains_key(&slot_of(src)) { return None; }
        let (src, at) = self.origin(src, b)?;
        if at as usize > src.len() { return None; }
        let starts = self.line_starts.entry(slot_of(src)).or_insert_with(|| {
            std::iter::once(0).chain(src.iter().enumerate().filter(|x| *x.1 == b'\n').map(|x| x.0 as u32 + 1)).collect()
        });
        Some(starts.partition_point(|&s| s <= at) as u32)
    }
    /// the line a node begins at
    fn start_line(&mut self, n: Node<'t>) -> u32 {
        if self.reread.is_some() { self.file_row(n.src(), n.start()).unwrap_or(self.row) } else { n.row() + 1 }
    }

    // ---- the line a jump carries (`jmpl`, `lnhi`): a block's end is on the line of the statement after it
    fn ln_close(&mut self, r: LnRegion, hi: u32) {
        if planted("lines") { return; }
        let end = r.end.min(self.here());
        let [a, b, c, _] = r.srow.min(0xFF_FFFF).to_le_bytes();
        for p in r.start as usize..(end as usize).saturating_sub(1) {
            if self.code[p].op == Op::jmpl && self.code[p].d == r.end as i32 && self.code[p + 1].op == Op::lnhi {
                self.code[p + 1] = Instr { op: Op::lnhi, a, b, c, d: hi as i32 };
            }
        }
    }
    pub fn ln_stmt_start(&mut self, n: Node<'t>) {
        if let Some(o) = self.ln_open.take() { self.ln_close(o, self.here()); }
        if let Some(p) = self.ln_pend.take() {
            if p.level == self.stmt_level { let srow = self.start_line(n); self.ln_open = Some(LnRegion { srow, ..p }); } else { self.ln_close(p, p.end); }
        }
    }
    pub fn ln_seq_end(&mut self) {
        if let Some(o) = self.ln_open.filter(|o| o.level == self.stmt_level) { self.ln_close(o, self.here()); self.ln_open = None; }
        if let Some(p) = self.ln_pend.filter(|p| p.level == self.stmt_level) { self.ln_close(p, p.end); self.ln_pend = None; }
    }
    /// The jump that ends a branch, whose last named child is the one before `from`.
    pub fn branch_end(&mut self, owner: Node<'t>, from: u32, kw: Option<Node<'t>>, quirk: bool) -> u32 {
        if !quirk { return self.emit(Op::jmp, 0, 0, 0, 0); }
        let mut last = owner.nth(from - 1).end_row();
        for i in from..owner.named_count() {
            let ch = owner.nth(i);
            match ch.kind() { K::ElseifClause | K::ElseClause => break, K::Comment => {} _ => last = ch.end_row() }
        }
        let at = kw.filter(|k| k.row() > last).unwrap_or(owner);
        let [a, b, c, _] = self.start_line(at).min(0xFF_FFFF).to_le_bytes();
        let j = self.emit(Op::jmpl, a, b, c, 0);
        self.emit(Op::lnhi, 0, 0, 0, 0);
        j
    }
    /// a jump to a jump goes where that one goes, with its line
    pub fn ln_thread(&mut self, lo: u32) {
        let end = self.code.len();
        for p in lo as usize..end.saturating_sub(1) {
            let i = self.code[p];
            if i.op != Op::jmpl || i.a | i.b | i.c == 0 { continue; }
            for _ in 0..64 {
                let t = self.code[p].d as usize;
                if t + 1 >= end || self.code[t].op != Op::jmpl { break; }
                self.code[p].d = self.code[t].d;
                self.code[p + 1] = self.code[t + 1];
            }
        }
    }

    // ---- which locals are set
    pub fn da_read(&mut self, l: usize, name: &'t [u8]) -> R {
        let r = self.cur().locals[l].reg;
        if self.da_on && !self.da.has(r) { let k = self.name_index(name)?; self.emit(Op::chkl, r, 0, 0, i32::from(k)); self.da_flag.add(r); }
        Ok(())
    }
    pub fn da_write(&mut self, r: u8) { if self.da_on { self.da.set.add(r); } }
    pub fn da_end(&mut self) { if self.da_on { self.da.dead = true; } }

    // ---- what a jump out of a `try` owes
    fn leave_tries(&mut self, k: u32) { for _ in 0..k { self.emit(Op::pend, 0, 0, 0, 0); } }
    pub fn leave_loops(&mut self, lv: usize) -> R {
        let n = self.loop_try.len();
        if lv == 0 || lv > n { return Ok(()); }
        self.unwind(self.loop_try[n - lv], self.loop_fin[self.loop_fin.len() - lv] as usize)
    }
    /// leave the function, its answer standing in `keep`
    pub fn leave_all(&mut self, keep: u8) -> R {
        let floor = self.floor;
        self.floor = floor.max(keep + 1);
        let r = self.unwind(0, 0);
        self.floor = floor;
        r
    }
    fn unwind(&mut self, to_try: u32, to_fin: usize) -> R {
        let mut open = self.try_open;
        for j in (to_fin..self.fin_regions.len()).rev() {
            let r = self.fin_regions[j];
            self.leave_tries(open - r.try_level);
            open = r.try_level;
            if !planted("finally") { self.inline_finally(j, r)?; }
        }
        self.leave_tries(open - to_try);
        Ok(())
    }
    /// The body of a `finally`, written again where a jump leaves it; inside it, the tries it stands in are the ones around it.
    fn inline_finally(&mut self, j: usize, r: FinRegion<'t>) -> R {
        let (fins, bors, cats) = (self.fin_regions.split_off(j), self.try_borrows.split_off(r.try_level as usize), self.catch_regs.split_off(r.catch_len as usize));
        let open = std::mem::replace(&mut self.try_open, r.try_level);
        self.fin_body(r.node, r.site)?; // Zig leaves the three lists short when this fails: the statement is refused
        self.try_open = open;
        self.fin_regions.extend(fins); self.try_borrows.extend(bors); self.catch_regs.extend(cats);
        Ok(())
    }
    pub fn forget_borrows(&mut self, b: Regs) { for r in b.iter() { self.emit(Op::loadi, r, 1, 0, 0); } }

    // ---- registers and locals
    pub fn reg(&mut self, r: u8) -> u8 { self.high = self.high.max(r); r }
    pub fn tmp(&mut self) -> R<u8> {
        if self.temp >= MAXREG {
            if self.eval.is_none() && self.cur().reg_top + SHARE_TEMPS >= u16::from(MAXREG) { self.cur_mut().window_full = true; }
            return Err(Stop::Unsupported);
        }
        self.temp += 1;
        Ok(self.reg(self.temp - 1))
    }
    /// what `f` takes for itself is given back
    pub fn scoped<T>(&mut self, f: impl FnOnce(&mut Self) -> R<T>) -> R<T> { let t = self.temp; let r = f(self); self.temp = t; r }
    pub fn lookup(&mut self, name: &'t [u8]) -> Option<usize> {
        let i = self.cur().locals.iter().rposition(|l| l.name.eq_ignore_ascii_case(name))?;
        if self.spell.on { let d = self.cur().locals[i].name; self.spell_at(name, d, b""); }
        Some(i)
    }
    /// a parameter whose name begins with `$`
    pub fn param_local(&mut self, name: &'t [u8]) -> Option<usize> {
        (name.len() > 1 && name[0] == b'$' && self.cur().params.iter().any(|p| p.eq_ignore_ascii_case(name))).then(|| self.lookup(name))?
    }
    pub fn define(&mut self, name: &'t [u8]) -> R<usize> {
        if let Some(l) = self.lookup(name) { return Ok(l); }
        let (n, p) = (self.cur().locals.len(), self.cur().params.len());
        let (r, class) = if let Some(ev) = &mut self.eval {
            if ev.next_reg >= MAXREG { return Err(Stop::Unsupported); }
            let r = ev.next_reg; ev.next_reg += 1;
            self.temp = self.temp.max(r + 1);
            (r, Class::Ref) // declared: true
        } else if self.share_rec.is_some() {
            // a first pass that measures: registers are given in turn
            let r = if n < p { n } else { p + (n - p) % (SHARE_PROV - p) } as u8;
            let f = self.cur_mut(); f.reg_top = f.reg_top.max(u16::from(r) + 1);
            (r, Class::Unknown)
        } else {
            let r = self.cur().reg_top;
            if r >= u16::from(MAXREG) { self.cur_mut().window_full = true; return Err(Stop::Unsupported); }
            self.cur_mut().reg_top = r + 1;
            (r as u8, Class::Unknown)
        };
        self.reg(r);
        let declared = self.eval.is_some();
        self.cur_mut().locals.push(Local { name, reg: r, class, declared, cls: None, cls_bad: false, elem: Class::Unknown });
        Ok(n)
    }
    /// the first register past the locals (`bottom`; localsTop differs in an eval: it is the count of locals)
    pub fn bottom(&self) -> u8 { self.eval.as_ref().map_or(self.cur().reg_top as u8, |ev| ev.next_reg) }
    pub fn locals_top(&self) -> u8 { if self.eval.is_some() { self.cur().locals.len() as u8 } else { self.cur().reg_top as u8 } }
    pub fn was_loop_var(&self, name: &[u8]) -> bool { let id = self.cur().id; self.retired.get(&id).is_some_and(|r| r.iter().any(|r| r.eq_ignore_ascii_case(name))) }
    pub fn retire(&mut self, name: &'t [u8]) { if !self.was_loop_var(name) { let id = self.cur().id; self.retired.entry(id).or_default().push(name); } }
    pub fn unretire(&mut self, name: &[u8]) { let id = self.cur().id; if let Some(r) = self.retired.get_mut(&id) { r.retain(|r| !r.eq_ignore_ascii_case(name)); } }
    pub fn loop_var_in_use(&self, name: &[u8]) -> bool { self.active_loops.iter().any(|a| a.eq_ignore_ascii_case(name)) }
    pub fn is_capture(&self, name: &[u8]) -> bool { self.cur().captures.iter().any(|c| c.eq_ignore_ascii_case(name)) }
    pub fn lambda_of_main(&self) -> bool {
        let mut f = self.cur();
        for _ in 0..64 {
            if f.lambda_at.is_none() { break; }
            let Some(e) = f.encl.and_then(|e| self.funcs.get(e as usize)) else { return false };
            f = e;
            if f.is_main { return true; }
        }
        false
    }
    // share.rs: share_clear(st) (loadi reg,0,0,0 then nilr reg; da.del), seq_open(first)->Option<usize>, seq_elem(seq, list, from, to)

    // ---- refusals
    pub fn reread_src(&self, n: Node<'t>) -> &'t [u8] { self.reread.unwrap_or(n.src()) }
    pub fn haro_node(&self, n: Node<'t>) -> bool {
        if let Some(ev) = &self.eval { return ev.haro; }
        // a text of no file is read as the program's root is
        self.file_of(self.reread_src(n)).map_or(self.files.get(self.base.files).is_some_and(|f| f.haro), |f| self.files[f as usize].haro)
    }
    /// A statement is refused: the first refusal and the last are kept, a long text cut.
    pub fn refused(&mut self, r: Refusal<'t>, cut: bool) -> Stop {
        let to = |n: usize| if cut { &r.text[..r.text.len().min(n)] } else { r.text };
        if self.census { self.refusals.push(Refusal { text: to(50), ..r }); }
        let r = Refusal { text: to(60), ..r };
        self.last = Some(r);
        self.fail.get_or_insert(r);
        Stop::Unsupported
    }
    pub fn nope_kind(&mut self, n: Node<'t>, why: impl Into<Vec<u8>>) -> Stop {
        let kind = self.keep.text(why);
        let (byte, row) = if self.reread.is_some() { self.reread_at } else { (n.start(), n.row() + 1) };
        // where a part is not there, the refusal is of no file
        let src = if self.reread.is_none() && n.kind().name().is_empty() { b"" } else { self.reread_src(n) };
        self.refused(Refusal { kind, row, text: n.text(), func: self.cur().name, byte, src }, true)
    }
    pub fn nope(&mut self, n: Node<'t>) -> Stop { self.nope_kind(n, n.kind().name()) }
    pub fn nope_name(&mut self, n: Node<'t>) -> Stop {
        if self.known_global(n.text()).is_some() { return self.nope_kind(n, "bare name is not a local (Rule A)"); }
        self.nope(n)
    }
    pub fn expr(&mut self, n: Node<'t>, dst: u8) -> R {
        self.expr_body(n, dst)?;
        if let Some(t) = self.tail && n.end() == t.end && n.start() == t.start { self.row = t.row; }
        Ok(())
    }
}

/// the sign of an operation; a range's is `:`, written `to`
pub fn op_of(n: Node) -> K {
    n.kids().find(|k| !k.named()).map_or(K::Nothing, |k| if k.is(K::Shl) && k.text() == b"to" { K::Colon } else { k.kind() })
}
pub fn compound(k: K) -> Option<Op> {
    Some(match k { K::PlusEq => Op::add, K::MinusEq => Op::sub, K::StarEq => Op::mul, K::SlashEq => Op::div, K::PercentEq => Op::r#mod, _ => return None })
}
/// an addition may write into the text or the list it reads
pub fn in_place(o: Op, mark: i32) -> i32 { if o == Op::add { mark } else { 0 } }

/// The last call, subscript, parenthesis or member a statement ends in, and the last word of it.
fn postfix_tail<'t>(n: Node<'t>) -> Option<(Node<'t>, Node<'t>)> {
    if !matches!(n.kind(), K::ExpressionStatement | K::SeeStatement | K::ReturnStatement) { return None; }
    let (mut cur, mut top) = (n, None);
    while let Some(l) = cur.kids().rev().find(|k| !k.is(K::Comment)) {
        if top.is_none() && matches!(l.kind(), K::CallExpression | K::SubscriptExpression | K::ParenthesizedExpression | K::MemberExpression) { top = Some(l); }
        cur = l;
    }
    top.filter(|p| p.end() == cur.end()).map(|p| (p, cur))
}

impl<'t> Compiler<'t> {
    /// The line a statement's last call answers on, when that call ends its line: the line of what follows it. A `.haro` file's
    /// statement answers on its own.
    pub fn tail_of(&self, n: Node<'t>) -> Option<Tail> {
        if self.reread.is_some() { return None; }
        let (call, leaf) = postfix_tail(n)?;
        let src = n.src();
        let (mut p, mut ends) = (leaf.end() as usize, 0);
        loop {
            match src.get(p..).unwrap_or(b"") {
                [b'\n', ..] => { ends += 1; p += 1; }
                [b' ' | b'\t' | b'\r', ..] => p += 1,
                [b'#', ..] | [b'/', b'/', ..] => p += src[p..].iter().position(|&b| b == b'\n').unwrap_or(src.len() - p),
                [b'/', b'*', rest @ ..] => {
                    // the last byte of a comment that is never closed is not looked at
                    let len = rest.windows(2).position(|w| w == b"*/").unwrap_or(rest.len().saturating_sub(1));
                    ends += rest[..len].iter().filter(|&&b| b == b'\n').count() as u32;
                    p += len + 4;
                }
                _ => break,
            }
        }
        let ends = if self.haro_node(n) && !planted("ownline") { 0 } else { ends };
        (ends > 0).then(|| Tail { end: leaf.end(), start: call.start(), row: leaf.end_row() + 1 + ends })
    }
}

/// Whether the last branch of an `if` ends on the line of the statement after it.
pub fn if_merges_next(n: Node) -> bool {
    let Some(e) = n.named_kids().skip(1).filter(|k| k.is(K::ElseClause)).last() else { return false };
    let last = e.named_kids().filter(|k| !k.is(K::Comment)).last();
    if last.is_some_and(|l| postfix_tail(l).is_some()) { return false; }
    n.end_row() > last.map_or(e.row(), |l| l.end_row()) || last.is_some_and(|l| l.is(K::IfStatement) && if_merges_next(l))
}

/// The lines a jump carries, switched off for a court that compares two programs without them.
pub fn lines_static() -> bool {
    static OFF: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *OFF.get_or_init(|| std::env::var_os("HARO_LINES_STATIC").is_some())
}
