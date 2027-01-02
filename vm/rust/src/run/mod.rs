//! The machine: it runs the instructions the compiler wrote. The Rust of vm/src/main.zig, one file for each of its parts.
//!
//! This file holds what every part shares -- the registers, the calls that are open, what the program is made of -- and the loop, which is
//! one `match` inside a `loop`. What keeps the loop quick is that nothing in the `match` has an address: an instruction's rare part is a
//! function of its own, never inlined, which takes its place as plain numbers and writes its answer itself (doc/RUST.md, section 8).
pub(crate) mod addition;
mod arith;
mod builtin;
mod call;
mod command;
pub(crate) mod console;
mod contract;
mod error;
mod eval;
mod files;
mod folders;
mod host;
mod list;
mod lists;
mod map;
mod numbers;
mod object;
pub mod outside;
pub mod program;
mod promise;
mod reflect;
pub mod roots;
pub(crate) mod resident;
pub(crate) mod say;
mod server;
mod sort;
mod texts;
mod times;
mod web;
mod words;

use crate::op::{Instr, Op};
use crate::page::Wait;
use crate::plant::planted;
use crate::value::{List, NIL, NONE, Nothing, Obj, Outside, P, Value, keep, release, release_cold};
use program::{Class, Function, Method, NO_FN, Program, UNCHECKED};
use std::collections::{HashMap, HashSet};
use words::{BADPARAM, R2, R4, WAIT_IN_EVAL};

/// The registers of a run; the margin is what an instruction may name past the last one a call is given
const REGISTERS: usize = 65536;
const MARGIN: usize = 512;
/// the calls that may stand one inside the other
const CALLS: usize = 1000;
/// a function past the table of masks: its whole window is swept when it returns
const NO_MASK: u8 = 0xFF;
/// a buffer of what the program prints, written out when it is full, before anything else writes, and at the end
const PRINTED: usize = 64 * 1024;

/// One call that is open
#[derive(Clone, Copy, Debug, Default)]
struct Frame {
    /// the counted registers of the function called, one bit each
    mask: u64,
    back: u32,
    base: u32,
    size: u8,
    whole: bool,
    /// what the answer is for, when no `call` instruction waits for it: see `Operator::kind`
    kind: u8,
}

/// The line that a jump out of a block carries: an error raised between `lo` and `hi`, on the line `srow`, is reported at `line`
#[derive(Clone, Copy, Debug, Default)]
struct Line {
    line: u32,
    lo: u32,
    hi: u32,
    srow: u32,
}

/// A `try` that is open
#[derive(Clone, Copy)]
struct Try {
    catch: u32,
    depth: u32,
    base: u32,
    reg: u8,
    /// a `finally` holds the error and lets it go on
    holds: bool,
}

/// A name that an `Eval` gave a value and nothing declares
struct Loose {
    depth: u32,
    name: Vec<u8>,
    value: Value,
}

/// An operator, or an accessor, that an object answers with a method of its class
#[derive(Clone, Copy)]
struct Operator {
    of: Value,
    with: Value,
    name: &'static str,
    /// 1: the answer goes to the instruction's register. 2 and 3: the instruction jumps when it is true, or false. 4: nothing waits
    kind: u8,
    /// the accessor's method, and whether it writes
    method: Option<(Method, bool)>,
}

impl Default for Operator {
    fn default() -> Operator {
        Operator { of: NIL, with: NIL, name: "", kind: 0, method: None }
    }
}

/// Where the run is
#[derive(Clone, Copy)]
struct At {
    pc: u32,
    base: u32,
    depth: u32,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Next {
    Go,
    Stop,
    /// the instruction failed, and `said` is what it says
    Raise,
    /// an object is asked for the operator that `asked` holds
    Operator,
}
use Next::{Go, Raise, Stop};

/// The instruction failed; `Machine::said` holds the words
#[derive(Clone, Copy, Debug)]
struct Raised;
type Got<T> = Result<T, Raised>;

/// what an `Eval` left in the program's code: from where to where, and whether Haro's rules read it
struct Span {
    from: u32,
    to: u32,
    haro: bool,
}

pub struct Machine {
    code: Vec<Instr>,
    regs: Box<[Value; REGISTERS + MARGIN]>,
    frames: Box<[Frame; CALLS]>,
    masks: [u64; 64],
    consts: Vec<Value>,
    globals: Vec<Value>,
    given: Vec<bool>,
    /// the method of each class for each name, one more than its place in `methods`; 0 for none
    dispatch: Vec<u32>,
    width: u32,
    methods: Vec<Method>,
    /// the file of each instruction, and whether a file is Haro's: a `.ring` file's numbers are Ring's
    files: Vec<u16>,
    strict: Vec<bool>,
    /// and whether it is in the proof profile, when one is
    proof: Vec<bool>,
    lines: Box<[Line; CALLS + 1]>,
    /// the clock the watchdog stops the program at, 0 for none
    watchdog: u64,
    /// the steps so far, a turn of a loop or a call, counted when something looks at them; and how many the run was given, 0 for no limit
    ticks: u64,
    limit: u64,
    watched: bool,
    /// the steps that an admission was given are spent: its error passes every `try` of it
    spent: bool,

    // ---- what the program is made of, asked by the rarer instructions
    rows: Vec<u32>,
    of: Vec<u32>,
    file_names: Vec<Vec<u8>>,
    functions: Vec<Function>,
    /// whether any of them says what it uses, or that it ends
    promises: bool,
    classes: Vec<Class>,
    names: Vec<Vec<u8>>,
    global_names: Vec<Vec<u8>>,
    getters: Vec<u32>,
    setters: Vec<u32>,
    main: u32,
    haro: bool,
    /// the classes that hold a judged thing: a sentence, a place, an invocation and an endpoint
    judged: Vec<(u16, usize)>,
    name_places: Option<HashMap<Vec<u8>, u32>>,
    function_places: Option<HashMap<Vec<u8>, u32>>,

    // ---- the state of a run
    /// what the instruction that raised says
    said: Vec<u8>,
    /// where what it quotes came from
    said_from: Outside,
    /// whether the condition of a contract is being asked: it runs no function of the program (run/contract.rs)
    asking: bool,
    /// its report is the words alone
    bare: bool,
    native_failed: bool,
    eval_refused: bool,
    /// the function that runs was asked for by `haro call`
    alone: bool,
    asked: Operator,
    tries: Vec<Try>,
    /// the `try`s that belong to the text an `Eval` stands in: an error goes no further inside the `Eval`
    floor: usize,
    escaped: bool,
    /// where it stood
    left: At,
    last_caught: Value,
    loose: Vec<Loose>,
    spans: Vec<Span>,
    texts: eval::Evals,
    /// where each `Eval` that is open was asked: the instruction, and how many calls were open
    evals: Vec<(u32, u32)>,
    /// a list literal takes what `Ref` gave
    pins: bool,
    letters: [Option<Value>; 256],
    /// see `Machine::letter_of`
    outside_letters: Vec<Option<Value>>,
    /// the places a float of `.ring` code is written with
    decimals: usize,
    args: Vec<String>,
    out: Vec<u8>,
    /// the pointers the program holds, each with its kind, and those of the standard input and outputs
    pointers: Vec<(usize, &'static str)>,
    standard: [Option<Value>; 3],
    input_ended: bool,
    /// what the console's modes were before the program changed them
    console: Option<(u32, u32)>,
    clock: times::Clock,
    /// the numbers that names of temporary files are drawn from
    drawn: Option<folders::Names>,
    /// the functions of libraries that a call has found, by their names' numbers, and how many libraries were loaded
    natives: Vec<Option<host::Found>>,
    libraries: i64,
    added: Vec<reflect::Added>,
    /// what files that joined later give the names of the program, and what files join by, in a program that they can join
    late: addition::Late,
    resident: Option<Box<resident::Resident>>,
    served: Option<std::net::TcpListener>,
    server: server::Server,
    /// what the program has stopped for, in a page, and where (page.rs)
    waits: Option<Wait>,
    stands: At,
    /// where a native was called last
    calls: At,
    /// see `Machine::log_whole`
    whole_log: Option<std::ffi::OsString>,
    whole_seen: HashSet<(u32, u8)>,
    /// see `outside.rs`
    outside_log: Option<std::ffi::OsString>,
    outside_seen: HashSet<(u32, u8)>,
    /// the folders a test gave the run, and what it reached outside them
    roots: Option<Box<roots::Roots>>,
}

/// when a run is stopped, `HARO_WATCHDOG` seconds from now, in the clock's milliseconds
fn ends_at() -> u64 {
    let asked = std::env::var("HARO_WATCHDOG").ok().and_then(|s| s.trim().parse::<u64>().ok()).filter(|s| *s > 0);
    asked.map_or(0, |s| now().saturating_add(s.saturating_mul(1000)))
}

fn now() -> u64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_millis() as u64)
}

/// the random numbers of this run begin elsewhere than those of the last one
pub fn seed() {
    begin_chance(crate::c::now() as u32);
}

fn begin_chance(from: u32) {
    // SAFETY: it asks nothing of its caller
    unsafe { crate::c::srand(from) };
}

/// Where the item of an index stands. An index counts from 1; 0 and below, and one that a page's 32 bits do not hold, stand past any length.
#[inline(always)]
fn item(k: i64) -> usize {
    let at = k.wrapping_sub(1).cast_unsigned();
    if planted("cutindex") { at as usize } else { usize::try_from(at).unwrap_or(usize::MAX) }
}

impl Machine {
    /// what the run is given in place of the machine's clock, which its chance begins from too, and in place of folders
    pub fn stand_in(&mut self, all: crate::standin::StandIns) {
        if !all.roots.is_empty() {
            self.roots = Some(Box::new(roots::Roots::new(all.roots)));
        }
        let Some(clock) = all.clock else { return };
        let from = clock.chance();
        if !planted("dice") {
            begin_chance(from);
        }
        if !planted("names") {
            self.drawn = Some(folders::Names::from(u64::from(from)));
        }
        self.clock = times::Clock::given(clock);
    }

    /// `args`: what the program was started with, its own path among them
    pub fn new(p: Program, args: Vec<String>) -> Machine {
        crate::memory::now(crate::memory::Doing::Running);
        let mut masks = [0; 64];
        for (m, f) in masks.iter_mut().zip(&p.functions) {
            *m = f.mask;
        }
        let strict = p.file_names.iter().map(|f| f.ends_with(b".haro")).collect();
        let registers = vec![NIL; REGISTERS + MARGIN].into_boxed_slice();
        let watchdog = ends_at();
        let judged = object::judged_classes(&p.classes);
        Machine {
            code: p.code,
            regs: registers.try_into().expect("the registers are counted above"),
            frames: vec![Frame::default(); CALLS].into_boxed_slice().try_into().expect("as the registers"),
            masks,
            consts: p.consts,
            globals: vec![NIL; p.global_names.len() + 1],
            given: vec![false; p.global_names.len() + 1],
            dispatch: p.dispatch,
            width: p.names.len() as u32,
            methods: p.methods,
            files: p.files,
            strict,
            proof: p.proof,
            lines: vec![Line::default(); CALLS + 1].into_boxed_slice().try_into().expect("as the registers"),
            watchdog,
            ticks: 0,
            limit: 0,
            watched: watchdog != 0,
            spent: false,
            rows: p.rows,
            of: p.of,
            file_names: p.file_names,
            promises: p.functions.iter().any(Function::promises),
            functions: p.functions,
            classes: p.classes,
            names: p.names,
            global_names: p.global_names,
            getters: p.getters,
            setters: p.setters,
            main: p.main,
            haro: p.haro,
            judged,
            name_places: None,
            function_places: None,
            said: Vec::new(),
            said_from: Outside::No,
            asking: false,
            bare: false,
            native_failed: false,
            eval_refused: false,
            alone: false,
            asked: Operator::default(),
            tries: Vec::new(),
            floor: 0,
            escaped: false,
            left: At { pc: 0, base: 0, depth: 0 },
            last_caught: NIL,
            loose: Vec::new(),
            spans: Vec::new(),
            texts: eval::Evals::default(),
            evals: Vec::new(),
            pins: false,
            letters: [None; 256],
            outside_letters: Vec::new(),
            decimals: 2,
            args,
            out: Vec::with_capacity(PRINTED),
            pointers: Vec::new(),
            standard: [None; 3],
            input_ended: false,
            console: None,
            clock: times::Clock::new(),
            drawn: None,
            natives: vec![],
            libraries: 0,
            added: Vec::new(),
            late: addition::Late::default(),
            resident: None,
            served: None,
            server: server::Server::default(),
            waits: None,
            stands: At { pc: 0, base: 0, depth: 0 },
            calls: At { pc: 0, base: 0, depth: 0 },
            whole_log: std::env::var_os("HARO_WHOLE_LOG").filter(|p| !p.is_empty()),
            whole_seen: HashSet::new(),
            outside_log: std::env::var_os("HARO_OUTSIDE_LOG").filter(|p| !p.is_empty()),
            outside_seen: HashSet::new(),
            roots: None,
        }
    }

    /// Run the program from an instruction on, until it stops.
    pub fn start(&mut self, entry: u32) {
        assert!(!self.code.is_empty(), "a program has at least one instruction");
        crate::memory::printed(&self.out);
        self.run(At { pc: entry, base: 0, depth: 0 });
        self.flush();
    }

    /// The program goes on at the instruction that waited, until it stops again.
    pub fn go_on(&mut self) {
        self.waits = None;
        self.run(self.stands);
        self.flush();
    }

    /// what the program has stopped for, when it has not ended
    pub fn waits(&self) -> Option<Wait> {
        self.waits
    }

    /// The program stops at the instruction that runs now, which runs again when what it waits for is there.
    #[cold]
    fn wait<T>(&mut self, w: Wait) -> Got<T> {
        if !self.evals.is_empty() && !planted("evalwait") {
            return self.fail(WAIT_IN_EVAL);
        }
        self.waits = Some(w);
        Err(Raised)
    }

    /// What a function answers that is given these values, after what ran before: as its file would print it, a list by its length
    pub fn call(&mut self, entry: u32, given: &[Value]) -> Vec<u8> {
        self.alone = true;
        let at = At { pc: entry, base: 0, depth: 0 };
        for (r, v) in (0..).zip(given) {
            self.set(at, r, *v);
        }
        crate::memory::printed(&self.out);
        self.run(at);
        self.flush();
        self.told(self.get(at, 0), entry)
    }

    // ---- the only places that read or write memory by a number the program gives. The compiler writes the program, so each number is
    // ---- in its bounds; the checked build asks.

    #[inline(always)]
    fn instr(&self, pc: u32) -> Instr {
        // SAFETY: a jump or a call goes to an instruction of the program, and a program ends with `halt`
        unsafe { *self.code.get_unchecked(pc as usize) }
    }

    #[inline(always)]
    fn get(&self, at: At, r: u8) -> Value {
        // SAFETY: a call is refused when its window would pass the last register, and the margin holds what an instruction names past it
        unsafe { *self.regs.get_unchecked((at.base + u32::from(r)) as usize) }
    }

    /// a register written without a look at what it held
    #[inline(always)]
    fn put(&mut self, at: At, r: u8, v: Value) {
        // SAFETY: as `get`
        unsafe { *self.regs.get_unchecked_mut((at.base + u32::from(r)) as usize) = v }
    }

    /// A register written with a value that may be counted: it is kept before the old one is let go, so `x = x` holds
    #[inline(always)]
    fn set(&mut self, at: At, r: u8, v: Value) {
        let old = self.get(at, r);
        keep(v);
        self.put(at, r, v);
        release(old);
    }

    /// A register written with a value that is not counted, or a borrowed one: what it held is let go all the same
    #[inline(always)]
    fn set_plain(&mut self, at: At, r: u8, v: Value) {
        let old = self.get(at, r);
        self.put(at, r, v);
        if old.counted() {
            release_cold(old);
        }
    }

    /// `set` when the register is one that is swept, `set_plain` when it is not
    #[inline(always)]
    fn set_if(&mut self, at: At, r: u8, v: Value, counted: bool) {
        if counted { self.set(at, r, v) } else { self.set_plain(at, r, v) }
    }

    /// A register by its own number, counted: the window of a call that is being prepared
    fn set_at(&mut self, r: u32, v: Value) {
        self.set(At { pc: 0, base: r, depth: 0 }, 0, v);
    }

    // ---- what is asked on the slow paths

    /// whether the instruction stands in a `.haro` file, or in a text that Haro's rules read
    #[inline]
    fn strict_at(&self, pc: u32) -> bool {
        match self.files.get(pc as usize) {
            Some(f) => self.strict.get(usize::from(*f)).copied().unwrap_or(false),
            None => self.strict_text(pc),
        }
    }

    /// whether the instruction stands in a file of the proof profile
    fn proof_at(&self, pc: u32) -> bool {
        !self.proof.is_empty() && self.files.get(pc as usize).is_some_and(|f| self.proof.get(usize::from(*f)) == Some(&true))
    }

    #[cold]
    #[inline(never)]
    fn strict_text(&self, pc: u32) -> bool {
        let i = self.spans.partition_point(|s| s.to <= pc);
        self.spans.get(i).is_some_and(|s| pc >= s.from && s.haro)
    }

    /// whether the function that is running was called from `.ring` code
    fn ring_caller(&self, depth: u32) -> bool {
        depth > 0 && !self.strict_at(self.frames[depth as usize - 1].back.saturating_sub(1))
    }

    /// the text of a constant
    fn const_text(&self, i: i32) -> &'static [u8] {
        // a constant is never freed while the program that names it runs
        usize::try_from(i).ok().and_then(|i| self.consts.get(i)).and_then(|v| v.bytes()).unwrap_or(b"?")
    }

    fn name(&self, i: i32) -> Vec<u8> {
        usize::try_from(i).ok().and_then(|i| self.names.get(i)).cloned().unwrap_or_else(|| b"?".to_vec())
    }

    #[cold]
    #[inline(never)]
    fn raise(&mut self, said: &str) -> Next {
        self.said = said.as_bytes().to_vec();
        Raise
    }

    // ---- where a program can go back

    /// One step more. Whether it is one too many for the admission that is running; a program run alone ends there.
    #[inline(always)]
    fn tick(&mut self, at: At) -> bool {
        self.watched && self.count(at.pc, at.depth)
    }

    #[cold]
    #[inline(never)]
    fn count(&mut self, pc: u32, depth: u32) -> bool {
        // the call that starts the program is no step of it
        self.ticks += u64::from(depth > 0 || self.alone);
        let said = if self.limit != 0 && self.ticks > self.limit << u32::from(planted("steps")) {
            let said = format!("Error (STEP_LIMIT) : the run was given {} steps, and they are spent", self.limit);
            if self.resident.is_some() {
                (self.said, self.spent) = (said.into_bytes(), true);
                return true;
            }
            said
        } else if self.watchdog != 0 && self.ticks & 0xff == 0 && now() >= self.watchdog {
            "Haro diagnostic: watchdog -- still running here".into()
        } else {
            return false;
        };
        // no `catch` and no `finally` of the program sees it
        self.report(said.as_bytes(), pc, depth, false);
        self.ends(1);
    }

    /// The run ends when it has made this many steps, a turn of a loop or a call each.
    pub fn allow(&mut self, steps: u64) {
        self.limit = steps;
        self.watched = self.watchdog != 0 || steps != 0;
    }

    #[inline(always)]
    fn jump(&mut self, at: &mut At, to: i32) -> Next {
        let to = to.cast_unsigned();
        if to <= at.pc && self.tick(*at) {
            return Raise;
        }
        at.pc = to;
        Go
    }

    /// to the instruction named when `yes`, else to the next one
    #[inline(always)]
    fn branch(&mut self, at: &mut At, yes: bool, to: i32) -> Next {
        if yes {
            return self.jump(at, to);
        }
        at.pc += 1;
        Go
    }

    /// the next instruction, unless this one asks for something else
    #[inline(always)]
    fn after(at: &mut At, next: Next) -> Next {
        if next == Go {
            at.pc += 1;
        }
        next
    }

    // ---- arithmetic: two integers here, everything else in arith.rs

    #[inline(always)]
    fn sum<const U: bool>(&mut self, at: &mut At, i: Instr, op: u8, x: Value, y: Value) -> Next {
        if let (Value::Int(a), Value::Int(b)) = (x, y) {
            let r = match op {
                b'+' => Some(a.wrapping_add(b)),
                b'-' => Some(a.wrapping_sub(b)),
                b'*' => a.checked_mul(b),
                b'%' => a.checked_rem(b),
                _ => None,
            };
            if let Some(r) = r
                && arith::in_exact(r)
            {
                // the twin of an instruction, `_u`, writes over a number it has just read
                if U { self.put(*at, i.a, Value::Int(r)) } else { self.set_plain(*at, i.a, Value::Int(r)) }
                at.pc += 1;
                return Go;
            }
        }
        let next = self.arith(at.pc, at.base, i);
        Machine::after(at, next)
    }

    #[inline(always)]
    fn op3<const U: bool>(&mut self, at: &mut At, i: Instr, op: u8) -> Next {
        let (x, y) = (self.get(*at, i.b), self.get(*at, i.c));
        self.sum::<U>(at, i, op, x, y)
    }

    #[inline(always)]
    fn op_const<const U: bool>(&mut self, at: &mut At, i: Instr, op: u8) -> Next {
        let x = self.get(*at, i.b);
        self.sum::<U>(at, i, op, x, Value::Int(i64::from(i.d)))
    }

    #[inline(always)]
    fn truth(&mut self, v: Value, asked: bool) -> Got<bool> {
        match v {
            Value::Bool(b) => Ok(b),
            _ if asked && !planted("condition") => self.condition(v),
            v => Ok(self.truthy(v)),
        }
    }

    fn truthy(&self, v: Value) -> bool {
        match v {
            Value::Nil(_) => false,
            Value::Bool(b) => b,
            Value::Int(i) => i != 0,
            Value::Num(f) => f != 0.0,
            Value::Dec { c, .. } => c != 0,
            Value::Str(t) => !t.bytes.is_empty(),
            Value::Vec(l) => !l.items.is_empty(),
            Value::Obj(_) | Value::Dll(_) => true,
            Value::Ptr(p) => self.pointer(p) != 0,
        }
    }

    // ---- calls

    /// One more call: the function's window begins at `base`
    #[inline(always)]
    fn enter(&mut self, at: &mut At, base: u32, entry: u32, f: Frame) -> Next {
        if (at.depth as usize >= CALLS || base as usize + 64 > REGISTERS) && !planted("calls") {
            return self.raise(R4);
        }
        #[cfg(feature = "plants")]
        self.log_arguments(*at, base, entry);
        self.frames[at.depth as usize] = Frame { back: at.pc + 1, base: at.base, ..f };
        *at = At { pc: entry, base, depth: at.depth + 1 };
        Go
    }

    /// the frame of a function by its size and the number of its mask
    #[inline(always)]
    fn frame(&self, size: u8, mask: u8) -> Frame {
        let whole = mask == NO_MASK;
        Frame { size, whole, mask: if whole { 0 } else { self.masks[usize::from(mask & 63)] }, ..Frame::default() }
    }

    #[inline(always)]
    fn leave(&mut self, at: &mut At, i: Instr) -> Next {
        let mut v = self.get(*at, i.a);
        at.depth -= 1;
        let f = self.frames[at.depth as usize];
        if i.b == 1
            && let Value::Num(n) = v
        {
            v = self.float_for_haro(n, f.back);
        }
        // the answer survives the sweep of the registers it stands among
        keep(v);
        if f.whole {
            self.sweep_whole(at.base, f.size);
        } else {
            let mut m = f.mask;
            while m != 0 {
                let r = m.trailing_zeros() as u8;
                m &= m - 1;
                release(self.get(*at, r));
                self.put(*at, r, NIL);
            }
        }
        self.put(*at, 0, v);
        let window = at.base;
        (at.pc, at.base) = (f.back, f.base);
        if f.kind != 0 { self.answered(at, window, f.kind) } else { Go }
    }

    /// a fraction that `.ring` code answers is a decimal for a caller in a `.haro` file
    #[cold]
    #[inline(never)]
    fn float_for_haro(&self, f: f64, back: u32) -> Value {
        let to_haro = self.strict_at(back.saturating_sub(1));
        to_haro.then(|| arith::shortest(f)).flatten().map_or(Value::Num(f), Value::from)
    }

    #[cold]
    #[inline(never)]
    fn sweep_whole(&mut self, base: u32, size: u8) {
        let at = At { pc: 0, base, depth: 0 };
        for r in 0..size {
            release(self.get(at, r));
            self.put(at, r, NIL);
        }
    }

    // ---- the loop

    /// Run from `at` until a `halt`; the answer is the register it names. NIL when an error left it, which `escaped` says.
    fn run(&mut self, from: At) -> Value {
        let mut at = from;
        loop {
            let i = self.instr(at.pc);
            match self.step(&mut at, i) {
                Go => {}
                Stop if self.escaped => return NIL,
                Stop => return self.get(at, self.instr(at.pc).a),
                Raise if self.waits.is_some() => {
                    self.stands = at;
                    return NIL;
                }
                Raise => match self.raised(at) {
                    Some(to) => at = to,
                    None => return NIL,
                },
                Next::Operator => match self.operator(at) {
                    Some(to) => at = to,
                    None => match self.raised(at) {
                        Some(to) => at = to,
                        None => return NIL,
                    },
                },
            }
        }
    }

    #[inline(always)]
    fn step(&mut self, at: &mut At, i: Instr) -> Next {
        // what most instructions end with
        macro_rules! go {
            () => {{
                at.pc += 1;
                Go
            }};
        }
        macro_rules! got {
            ($e:expr) => {
                match $e {
                    Ok(v) => v,
                    Err(Raised) => return Raise,
                }
            };
        }
        // `inverted` (c): the jump of a condition that fails, which a float that is no number takes
        macro_rules! ordered {
            ($ints:expr, $floats:expr) => {{
                let taken = match (self.get(*at, i.a), self.get(*at, i.b)) {
                    (Value::Int(a), Value::Int(b)) => $ints(a, b),
                    (Value::Num(a), Value::Num(b)) => $floats(a, b),
                    _ => match self.ordered(at.pc, at.base, i) {
                        Ok(taken) => taken,
                        Err(next) => return next,
                    },
                };
                self.branch(at, taken, i.d)
            }};
        }
        #[cfg(feature = "plants")]
        crate::plant::seen("op", 1 + i.op as usize, || format!("{:?}", i.op));
        match i.op {
            Op::halt => Stop,
            Op::loadi => {
                let v = Value::Int(i64::from(i.d));
                // b = 1: the end of a borrow, which was never counted
                if i.b == 1 { self.put(*at, i.a, v) } else { self.set_plain(*at, i.a, v) }
                go!()
            }
            Op::loadk => {
                let v = self.consts[i.d as usize];
                self.set(*at, i.a, v);
                go!()
            }
            Op::r#move => {
                let v = self.get(*at, i.b);
                self.set_if(*at, i.a, v, i.c != 0);
                go!()
            }
            Op::ldnone => {
                // or nothing at all: what a contract may not have reached has no value to show
                self.set_plain(*at, i.a, if i.b == 0 { NONE } else { NIL });
                go!()
            }
            Op::nilr => {
                self.put(*at, i.a, NIL);
                go!()
            }
            Op::sig | Op::labels | Op::lnhi => go!(),

            // ---- numbers
            Op::add => self.op3::<false>(at, i, b'+'),
            Op::add_u => self.op3::<true>(at, i, b'+'),
            Op::sub => self.op3::<false>(at, i, b'-'),
            Op::sub_u => self.op3::<true>(at, i, b'-'),
            Op::mul => self.op3::<false>(at, i, b'*'),
            Op::mul_u => self.op3::<true>(at, i, b'*'),
            Op::r#mod => self.op3::<false>(at, i, b'%'),
            Op::div => self.op3::<false>(at, i, b'/'),
            Op::addi => self.op_const::<false>(at, i, b'+'),
            Op::addi_u => self.op_const::<true>(at, i, b'+'),
            Op::muli => self.op_const::<false>(at, i, b'*'),
            Op::muli_u => self.op_const::<true>(at, i, b'*'),
            Op::modi => self.op_const::<false>(at, i, b'%'),
            Op::modi_u => self.op_const::<true>(at, i, b'%'),
            Op::band | Op::bor | Op::bxor | Op::shl | Op::shr => {
                let next = self.arith(at.pc, at.base, i);
                Machine::after(at, next)
            }
            Op::idiv | Op::idivi | Op::idivi_u => {
                let v = match self.get(*at, i.b) {
                    Value::Int(a) if i.op != Op::idiv => Value::Int(arith::floored(a, i64::from(i.d))),
                    _ => got!(self.floor_div(*at, i)),
                };
                self.set_plain(*at, i.a, v);
                go!()
            }

            // ---- jumps
            Op::jmp => self.jump(at, i.d),
            Op::jmpl => {
                self.carry_line(*at, i);
                at.pc = i.d.cast_unsigned();
                Go
            }
            Op::jlt => ordered!(|a, b| a < b, |a: f64, b: f64| if i.c == 0 { a < b } else { !(a >= b) }),
            Op::jle => ordered!(|a, b| a <= b, |a: f64, b: f64| !(a > b)),
            Op::jgt => ordered!(|a, b| a > b, |a: f64, b: f64| if i.c == 0 { a > b } else { !(a <= b) }),
            Op::jge => ordered!(|a, b| a >= b, |a: f64, b: f64| !(a < b)),
            Op::jeq | Op::jne => {
                let same = match (self.get(*at, i.a), self.get(*at, i.b)) {
                    (Value::Int(a), Value::Int(b)) => a == b,
                    (Value::Bool(a), Value::Bool(b)) => a == b,
                    _ => match self.equal_slow(at.pc, at.base, i) {
                        Ok(same) => same,
                        Err(next) => return next,
                    },
                };
                self.branch(at, same == (i.op == Op::jeq), i.d)
            }
            Op::jeqi | Op::jnei | Op::jgti => {
                let (n, k) = (self.get(*at, i.a).whole(), i64::from(i.c));
                let taken = match i.op {
                    Op::jeqi => n == k,
                    Op::jnei => n != k,
                    _ => n > k,
                };
                self.branch(at, taken, i.d)
            }
            Op::jnone => {
                if matches!(self.get(*at, i.a), Value::Nil(_)) {
                    at.pc = i.d.cast_unsigned();
                    return Go;
                }
                go!()
            }
            Op::jfalsy | Op::jtruthy => {
                let v = self.get(*at, i.a);
                let t = got!(self.truth(v, i.c == 1));
                self.branch(at, t == (i.op == Op::jtruthy), i.d)
            }
            Op::truth | Op::lnot => {
                let v = self.get(*at, i.b);
                if i.c == 4 && i.op == Op::truth {
                    // the answer of a call that may be Ring's: its 1 and 0 become true and false
                    if let Value::Int(n @ 0..=1) = v {
                        self.set_plain(*at, i.a, Value::Bool(n == 1));
                    }
                    return go!();
                }
                let t = got!(self.truth(v, i.c == 1)) == (i.op == Op::truth);
                self.set_plain(*at, i.a, if i.c != 0 { Value::Bool(t) } else { Value::Int(i64::from(t)) });
                go!()
            }
            Op::held => {
                got!(self.held_loop(*at, i));
                go!()
            }
            Op::clause => {
                got!(self.clause(*at, i));
                go!()
            }
            Op::forprep => {
                let next = self.for_prepare(at.base, i);
                Machine::after(at, next)
            }
            Op::forloop => {
                if let (Value::Int(a), Value::Int(b)) = (self.get(*at, i.a), self.get(*at, i.b)) {
                    let n = a.wrapping_add(1);
                    self.put(*at, i.a, Value::Int(n));
                    return self.branch(at, n <= b, i.d);
                }
                let more = got!(self.for_slow(at.base, i));
                self.branch(at, more, i.d)
            }
            Op::forloops => {
                let step = self.get(*at, i.c);
                if let (Value::Int(a), Value::Int(b), Value::Int(s)) = (self.get(*at, i.a), self.get(*at, i.b), step) {
                    let n = a.wrapping_add(s);
                    self.put(*at, i.a, Value::Int(n));
                    let more = if s > 0 { n <= b } else { s < 0 && n >= b };
                    return self.branch(at, more, i.d);
                }
                let more = got!(self.for_slow(at.base, i));
                self.branch(at, more, i.d)
            }
            Op::cmpv => match self.compare(at.pc, self.get(*at, i.b), self.get(*at, i.c), i.d) {
                Ok(t) => {
                    let v = if self.strict_at(at.pc) { Value::Bool(t) } else { Value::Int(i64::from(t)) };
                    self.set_plain(*at, i.a, v);
                    go!()
                }
                Err(next) => next,
            },
            Op::istag => {
                let t = i64::from(program::tag(self.get(*at, i.b)) == i.d);
                self.set_plain(*at, i.a, Value::Int(t));
                go!()
            }

            // ---- lists and texts
            Op::vnew => {
                let mut l = List::room(i.d.max(0) as usize);
                l.closure = i.b != 0;
                self.set_if(*at, i.a, Value::Vec(l), i.c != 0);
                go!()
            }
            Op::vpush => {
                let (l, v) = (self.get(*at, i.a), self.get(*at, i.b));
                let Value::Vec(mut l) = l else { return self.push_other(l, v) };
                if i.c != 0 {
                    keep(v);
                }
                l.items.push(v);
                go!()
            }
            Op::vget | Op::dget => {
                if let (Value::Vec(l), Value::Int(k)) = (self.get(*at, i.b), self.get(*at, i.c))
                    && !l.map
                {
                    let Some(&v) = l.items.get(item(k)) else { return self.raise(R2) };
                    self.set_if(*at, i.a, v, i.d != 0);
                    return go!();
                }
                let next = self.read(at.pc, at.base, i);
                Machine::after(at, next)
            }
            Op::hget => {
                let next = self.read(at.pc, at.base, i);
                Machine::after(at, next)
            }
            Op::vset => {
                if let (Value::Vec(mut l), Value::Int(k)) = (self.get(*at, i.a), self.get(*at, i.b))
                    && !l.map
                {
                    let v = self.get(*at, i.c);
                    let n = item(k);
                    if l.index.is_some() || n == 0 && l.keyed {
                        map::moved(&mut l, n);
                    }
                    let Some(slot) = l.items.get_mut(n) else { return self.raise(R2) };
                    let old = std::mem::replace(slot, v);
                    if i.d != 0 {
                        keep(v);
                        release(old);
                    }
                    return go!();
                }
                let next = self.write_item(at.pc, at.base, i);
                Machine::after(at, next)
            }
            Op::hset => {
                let next = self.write_item(at.pc, at.base, i);
                Machine::after(at, next)
            }
            Op::vgetw => {
                let v = got!(self.borrow(at.pc, self.get(*at, i.b), self.get(*at, i.c)));
                self.put(*at, i.a, v);
                go!()
            }
            Op::iget => {
                let next = self.read_any(at.pc, at.base, i);
                Machine::after(at, next)
            }
            Op::vsetq | Op::vins | Op::vdel => {
                got!(self.change_list(*at, i));
                go!()
            }
            Op::vlen | Op::slen => {
                let n = match self.get(*at, i.b) {
                    Value::Vec(l) if i.op == Op::vlen => l.items.len(),
                    Value::Str(t) if i.op == Op::slen => t.bytes.len(),
                    _ => return self.raise(BADPARAM),
                };
                self.set_plain(*at, i.a, Value::Int(n as i64));
                go!()
            }
            Op::dlen => {
                let v = self.get(*at, i.b);
                let n = match v {
                    Value::Vec(l) => l.items.len(),
                    Value::Str(t) => t.bytes.len(),
                    _ => return self.len_other(v, i.d),
                };
                self.set_plain(*at, i.a, Value::Int(n as i64));
                go!()
            }
            Op::sgetb | Op::sgets => {
                let (Value::Str(t), Value::Int(k)) = (self.get(*at, i.b), self.get(*at, i.c)) else { return self.raise(BADPARAM) };
                let Some(&b) = t.bytes.get(item(k)) else { return self.raise(R2) };
                if i.op == Op::sgetb {
                    self.set_plain(*at, i.a, Value::Int(i64::from(b)));
                } else {
                    let v = self.letter_of(b, t.outside);
                    self.set(*at, i.a, v);
                }
                go!()
            }
            Op::sfind => {
                let v = got!(self.find_text(self.get(*at, i.b), self.get(*at, i.c)));
                self.set_plain(*at, i.a, v);
                go!()
            }
            Op::substr2d => {
                let v = got!(self.after_text(*at, i));
                self.set(*at, i.a, v);
                go!()
            }
            Op::range => {
                let v = got!(self.range(self.get(*at, i.b), self.get(*at, i.c)));
                self.set(*at, i.a, v);
                go!()
            }
            Op::say => {
                self.say(at.pc, at.base, i);
                go!()
            }

            // ---- objects
            Op::newobj => {
                let class = i.d as usize;
                let o = Obj { slots: vec![NIL; self.classes[class].slots as usize], class: class as u16, record: u16::from_le_bytes([i.b, i.c]), ..Obj::default() };
                self.set(*at, i.a, Value::Obj(P::new(o)));
                go!()
            }
            Op::newn => {
                let class = match self.late_class(i.d) {
                    Ok(c) => c,
                    Err(name) => return self.no_class(name),
                };
                let o = Obj { slots: vec![NIL; self.classes[usize::from(class)].slots as usize], class, ..Obj::default() };
                self.set(*at, i.a, Value::Obj(P::new(o)));
                go!()
            }
            Op::gattr => {
                let Value::Obj(o) = self.get(*at, i.b) else { return self.raise(BADPARAM) };
                let Some(&v) = o.slots.get(i.d as usize) else { return self.no_slot(o, i.d) };
                if matches!(v, Value::Nil(Nothing::Unset)) {
                    return self.unset_attribute(o, i.d);
                }
                self.set(*at, i.a, v);
                go!()
            }
            Op::gattrw => {
                let Value::Obj(o) = self.get(*at, i.b) else { return self.raise(BADPARAM) };
                let Some(&v) = o.slots.get(i.d as usize) else { return self.no_slot(o, i.d) };
                self.put(*at, i.a, v);
                go!()
            }
            Op::sattr => {
                let Value::Obj(mut o) = self.get(*at, i.a) else { return self.raise(BADPARAM) };
                let v = self.get(*at, i.b);
                let Some(slot) = o.slots.get_mut(i.d as usize) else { return self.no_slot(o, i.d) };
                keep(v);
                release(std::mem::replace(slot, v));
                go!()
            }
            Op::gattrn | Op::sattrn => {
                let next = self.named_attribute(at.pc, at.base, i);
                Machine::after(at, next)
            }
            Op::copyv => {
                if matches!(self.get(*at, i.a), Value::Vec(_) | Value::Obj(_)) {
                    got!(self.copy_value(*at, i));
                }
                go!()
            }
            Op::clsname => {
                let v = got!(self.class_name(self.get(*at, i.b), i));
                self.set(*at, i.a, v);
                go!()
            }

            // ---- calls
            Op::call => {
                if self.tick(*at) {
                    return Raise;
                }
                let f = self.frame(i.b, i.c);
                self.enter(at, at.base + u32::from(i.a), i.d.cast_unsigned(), f)
            }
            Op::ret => self.leave(at, i),
            Op::callm | Op::callmq | Op::callmf => {
                if self.tick(*at) {
                    return Raise;
                }
                let Value::Obj(o) = self.get(*at, i.a) else {
                    if i.op != Op::callm {
                        // `callmf` is followed by the call of a function of the same name, for a value that is no object
                        at.pc += if i.op == Op::callmf { 2 } else { 1 };
                        return Go;
                    }
                    let next = self.call_error(at.base + u32::from(i.a), i);
                    return Machine::after(at, next);
                };
                let slot = self.dispatch[(u32::from(o.class) * self.width + i.d.cast_unsigned()) as usize];
                if slot == 0 {
                    if i.op != Op::callm {
                        at.pc += if i.op == Op::callmf { 2 } else { 1 };
                        return Go;
                    }
                    return self.no_method(i.d);
                }
                let m = self.methods[slot as usize - 1];
                let mut argc = i.b;
                if i.c != 0 || m.params != i.b {
                    if i.c != 0 || m.params != UNCHECKED {
                        argc = got!(self.fit_method(*at, i, m));
                    }
                    if m.params == UNCHECKED && self.promises {
                        got!(self.total_enters(*at, m.entry));
                    }
                }
                if m.shift && argc > 0 {
                    self.drop_receiver(at.base + u32::from(i.a), argc);
                }
                let f = self.frame(m.frame, m.mask);
                self.enter(at, at.base + u32::from(i.a), m.entry, f)
            }
            Op::callp => {
                let f = if let Value::Obj(o) = self.get(*at, i.a) { self.classes[usize::from(o.class)].prologue } else { NO_FN };
                if f == NO_FN {
                    return go!();
                }
                self.enter_function(at, i.a, f)
            }
            Op::calli => {
                if self.tick(*at) {
                    return Raise;
                }
                let f = got!(self.function_value(*at, i));
                self.enter_function(at, i.a, f)
            }
            Op::nchk => {
                got!(self.answered_name(i.d));
                go!()
            }
            Op::ncall => {
                if self.tick(*at) {
                    return Raise;
                }
                let mut i = i;
                if !self.late.functions.is_empty() {
                    let (f, name) = self.late_function(i.d);
                    if let Some(f) = f {
                        return self.enter_late(at, i, f);
                    }
                    i.d = name;
                }
                let next = self.call_native(at.pc, at.base, at.depth, i);
                Machine::after(at, next)
            }
            Op::bcall => {
                let next = self.builtin(at.pc, at.base, at.depth, i);
                Machine::after(at, next)
            }

            // ---- names
            Op::gget => {
                let slot = i.d as usize;
                if !self.given[slot] {
                    let next = self.global_unset(at.base, i);
                    return Machine::after(at, next);
                }
                let v = self.globals[slot];
                self.set(*at, i.a, v);
                go!()
            }
            Op::ggetw => {
                let slot = i.d as usize;
                let v = self.globals[slot];
                if matches!(v, Value::Nil(_)) && !self.given[slot] {
                    return self.global_borrow(i);
                }
                self.set_plain(*at, i.a, v);
                go!()
            }
            Op::gset => {
                let slot = i.d as usize;
                let v = self.get(*at, i.a);
                keep(v);
                release(std::mem::replace(&mut self.globals[slot], v));
                self.given[slot] = true;
                go!()
            }
            Op::gorc => {
                if self.given[i.d as usize] {
                    let v = self.globals[i.d as usize];
                    self.set(*at, i.a, v);
                }
                go!()
            }
            Op::ggeta => {
                let v = self.global_or_attribute(at.base, i);
                self.set(*at, i.a, v);
                go!()
            }
            Op::isglob => {
                let t = i64::from(self.given[i.d as usize]);
                self.set_plain(*at, i.a, Value::Int(t));
                go!()
            }
            Op::r24 | Op::dvget => {
                let v = got!(self.loose_name(*at, i));
                self.set(*at, i.a, v);
                go!()
            }
            Op::dvset => {
                let v = self.get(*at, i.a);
                self.set_loose(if i.c == 1 { 0 } else { at.depth }, self.const_text(i.d), v);
                go!()
            }
            Op::dvclr => {
                self.clear_loose(at.depth);
                (0..i.b).for_each(|r| self.put(*at, i.a + r, NIL));
                go!()
            }
            Op::chkl => {
                if matches!(self.get(*at, i.a), Value::Nil(_)) {
                    return self.unset_local(i);
                }
                go!()
            }

            // ---- types and choices
            Op::lchk => {
                let v = self.get(*at, i.a);
                // the letters of the commonest values; everything else is asked of `letter`
                let holds = match (i.b, v) {
                    (b'i', Value::Int(_)) | (b'b', Value::Bool(_)) | (b't', Value::Str(_)) if i.c <= 1 => !v.is_choice(),
                    (b'f', Value::Num(_)) | (b'd', Value::Dec { .. }) => i.c <= 1,
                    (b'v', Value::Vec(l)) => i.c <= 1 && !l.closure && !l.map,
                    (b'o', Value::Obj(o)) => o.record == 0,
                    (b'n', Value::Int(_)) => true,
                    _ => false,
                };
                if !holds {
                    got!(self.letter_check(*at, i));
                }
                go!()
            }
            Op::choice => {
                let param = if i.b == 0 { self.instr(at.pc + 1).d as usize } else { 0 };
                let ring = self.ring_caller(at.depth);
                let v = got!(self.choice(self.get(*at, i.a), i.b, i.d as usize, param, ring));
                self.set(*at, i.a, v);
                go!()
            }

            Op::ofck => {
                let (word, given) = (self.const_text(i.d), self.const_text(self.instr(at.pc + 1).d));
                if let Some(why) = self.of_refuses(self.get(*at, i.a), (i.b, word, i.d), given, i.c == 1) {
                    got!(self.fail::<()>(why));
                }
                go!()
            }
            Op::asks => {
                let asked = self.attribute_asked(self.get(*at, i.a), self.get(*at, i.b), i.d.cast_unsigned());
                #[cfg(feature = "plants")]
                let asked = self.or_count(*at, asked);
                got!(asked);
                go!()
            }

            // ---- errors
            Op::ptry => {
                self.tries.push(Try { catch: i.d.cast_unsigned(), depth: at.depth, base: at.base, reg: i.a, holds: i.b == 1 });
                go!()
            }
            Op::pend => {
                self.tries.pop();
                go!()
            }
            Op::trap => match self.trap(*at, i) {
                Some(to) => {
                    *at = to;
                    Go
                }
                None => Stop,
            },
            Op::raise | Op::opcall => unreachable!("the compiler never writes it"),
        }
    }

    /// the jump out of a block that carries the line of the statement after it
    #[inline(never)]
    fn carry_line(&mut self, at: At, i: Instr) {
        let next = self.instr(at.pc + 1);
        let three = |a, b, c| u32::from_le_bytes([a, b, c, 0]);
        let line = Line { line: three(i.a, i.b, i.c), lo: i.d.cast_unsigned(), hi: next.d.max(0).cast_unsigned(), srow: three(next.a, next.b, next.c) };
        self.lines[at.depth as usize] = line;
    }
}
