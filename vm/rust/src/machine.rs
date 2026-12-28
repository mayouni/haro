//! The loop that runs a program's instructions -- in U0, the thirty-four that the programs of spike/rust/u0/loop are made of, each with
//! the whole of its meaning for the values those programs hold, so that its time is comparable with Zig's (vm/src/main.zig, `runFrom`).
//!
//! Each instruction is written once, as a step. A step reads the registers of its function's window and says what comes next: `Go`,
//! `Stop` or `Raise`. Two loops use the steps: `run_match`, one `match` inside a `loop`, and `run_calls`, a table of functions of
//! which each calls the next one last. spike/rust/u0/loop.py times both.
use crate::decimal::{self, Dec};
use crate::number;
use crate::op::{Instr, Op};
use crate::value::{List, Nothing, PINNED, Text, Value};
use std::ptr::NonNull;

/// The registers of a run, and the calls that may stand one inside the other
const REGISTERS: usize = 65536;
const CALLS: usize = 1000;
/// a function past the table of masks: its whole window is swept when it returns
const NO_MASK: u8 = 0xFF;

/// What a run is asked to count (RADAR-STEPLIMIT-01): nothing, every instruction, or the places a program can go back -- a jump to an
/// earlier instruction and a call -- which the watchdog looks at already.
pub const NONE: u8 = 0;
pub const EVERY: u8 = 1;
pub const BACK: u8 = 2;

#[derive(Clone, Copy, Default)]
struct Frame {
    /// the counted registers of the function called, one bit each
    mask: u64,
    back: u32,
    base: u32,
    size: u8,
    whole: bool,
}

pub struct Machine {
    code: Box<[Instr]>,
    regs: Box<[Value; REGISTERS]>,
    frames: Box<[Frame; CALLS]>,
    masks: Vec<u64>,
    consts: Vec<Value>,
    /// the file of each instruction, and whether a file is Haro's: a `.ring` file's numbers are Ring's
    files: Box<[u16]>,
    strict: Vec<bool>,
    /// what the instruction that raised says
    said: String,
    /// the clock the watchdog stops the program at, 0 for none
    watchdog: u64,
    ticks: u32,
    /// the steps left before the limit
    left: u64,
    pub out: Vec<u8>,
}

/// Where the run is
#[derive(Clone, Copy)]
struct At {
    pc: u32,
    base: u32,
    depth: u32,
}

#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
enum Next {
    Go,
    Stop,
    Raise,
}
use Next::{Go, Raise, Stop};

/// What a program is made of, as `haro dis` prints it
#[derive(Default)]
pub struct Program {
    pub code: Vec<Instr>,
    pub consts: Vec<Value>,
    pub masks: Vec<u64>,
}

/// an integer is written as an integer while a float holds it exactly; past that a `.haro` file keeps it to 64 bits
#[inline(always)]
fn in_exact(r: i64) -> bool {
    r.wrapping_add(number::EXACT).cast_unsigned() <= 2 * number::EXACT.cast_unsigned()
}

/// Ring's number: a whole float goes back to an integer
#[inline(always)]
fn narrow(f: f64) -> Value {
    if f == f.trunc() && f.abs() < 9.007199254740992e15 { Value::Int(f as i64) } else { Value::Num(f) }
}

impl Machine {
    /// A run of a program of one `.haro` file, its registers empty
    pub fn new(p: Program, limit: u64) -> Machine {
        assert!(!p.code.is_empty(), "a program has at least one instruction");
        let empty = vec![Value::Nil(Nothing::Unset); REGISTERS].into_boxed_slice();
        let files = vec![0u16; p.code.len()].into_boxed_slice();
        Machine {
            code: p.code.into_boxed_slice(),
            regs: empty.try_into().expect("the registers are counted above"),
            frames: Box::new([Frame::default(); CALLS]),
            masks: p.masks,
            consts: p.consts,
            files,
            strict: vec![true],
            said: String::new(),
            watchdog: 0,
            ticks: 0,
            left: limit,
            out: Vec::new(),
        }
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
        // SAFETY: `call` refuses a window that would pass the last register
        unsafe { *self.regs.get_unchecked((at.base + u32::from(r)) as usize) }
    }

    /// a register written without a look at what it held
    #[inline(always)]
    fn put(&mut self, at: At, r: u8, v: Value) {
        // SAFETY: as `get`
        unsafe { *self.regs.get_unchecked_mut((at.base + u32::from(r)) as usize) = v }
    }

    // ---- the counts

    #[inline(always)]
    fn keep(v: Value) {
        // SAFETY: a register holds a counted thing only while its count is above zero
        unsafe {
            match v {
                Value::Str(mut t) => t.as_mut().count += 1,
                Value::Vec(mut l) => l.as_mut().count += 1,
                _ => {}
            }
        }
    }

    #[inline(always)]
    fn drop(v: Value) {
        if v.counted() {
            Machine::drop_counted(v);
        }
    }

    fn drop_counted(v: Value) {
        // SAFETY: as `keep`; at zero nothing holds the thing, and it was made by a `Box`
        unsafe {
            match v {
                Value::Str(mut t) => {
                    t.as_mut().count -= 1;
                    if t.as_ref().count == 0 {
                        drop(Box::from_raw(t.as_ptr()));
                    }
                }
                Value::Vec(mut l) => {
                    l.as_mut().count -= 1;
                    if l.as_ref().count == 0 {
                        Machine::free_list(l);
                    }
                }
                _ => {}
            }
        }
    }

    #[cold]
    #[inline(never)]
    fn free_list(l: NonNull<List>) {
        // SAFETY: as `drop_counted`
        let l = unsafe { Box::from_raw(l.as_ptr()) };
        for v in &l.items {
            Machine::drop(*v);
        }
    }

    #[cold]
    #[inline(never)]
    fn drop_cold(v: Value) {
        Machine::drop_counted(v);
    }

    /// A register written with a value that may be counted: it is kept before the old one is let go, so `x = x` holds
    #[inline(always)]
    fn set(&mut self, at: At, r: u8, v: Value) {
        let old = self.get(at, r);
        Machine::keep(v);
        self.put(at, r, v);
        Machine::drop(old);
    }

    /// A register written with a value that is not counted, or a borrowed one: what it held is let go all the same
    #[inline(always)]
    fn set_plain(&mut self, at: At, r: u8, v: Value) {
        let old = self.get(at, r);
        self.put(at, r, v);
        if old.counted() {
            Machine::drop_cold(old);
        }
    }

    /// The write of an instruction whose twin `_u` writes over a number it has just read
    #[inline(always)]
    fn set_num<const U: bool>(&mut self, at: At, r: u8, v: Value) {
        if U { self.put(at, r, v) } else { self.set_plain(at, r, v) }
    }

    // ---- what is asked on the slow paths

    fn strict_at(&self, pc: u32) -> bool {
        self.files.get(pc as usize).is_some_and(|f| self.strict[usize::from(*f)])
    }

    #[cold]
    #[inline(never)]
    fn raise(&mut self, said: &str) -> Next {
        said.clone_into(&mut self.said);
        Raise
    }

    #[cold]
    #[inline(never)]
    fn overflow(&mut self, op: char) -> Next {
        self.said = format!("Error (INTEGER_OVERFLOW) : integer {op} integer leaves 64 bits");
        Raise
    }

    // ---- where a program can go back

    #[inline(always)]
    fn back<const LIMIT: u8>(&mut self, at: At) -> Next {
        if LIMIT == BACK {
            // one counter serves both: the limit, and the clock the watchdog reads
            self.left = self.left.wrapping_sub(1);
            if self.left == 0 {
                return self.out_of_steps(at.pc);
            }
        } else if self.watchdog != 0 {
            self.ticks = self.ticks.wrapping_add(1);
            if self.ticks & 0xff == 0 {
                self.look_at_the_clock(at.pc);
            }
        }
        Go
    }

    #[cold]
    #[inline(never)]
    fn look_at_the_clock(&mut self, pc: u32) {
        let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_millis());
        if now >= u128::from(self.watchdog) {
            panic!("Haro diagnostic: watchdog -- still running here ({pc})");
        }
    }

    #[cold]
    #[inline(never)]
    fn out_of_steps(&mut self, pc: u32) -> Next {
        self.said = format!("Error (STEP_LIMIT) : the program took more steps than it was given (at {pc})");
        Raise
    }

    #[inline(always)]
    fn jump<const LIMIT: u8>(&mut self, at: &mut At, to: i32) -> Next {
        let from = *at;
        at.pc = to.cast_unsigned();
        if at.pc <= from.pc { self.back::<LIMIT>(from) } else { Go }
    }

    /// to the instruction named when `yes`, else to the next one
    #[inline(always)]
    fn branch<const LIMIT: u8>(&mut self, at: &mut At, yes: bool, to: i32) -> Next {
        if yes {
            return self.jump::<LIMIT>(at, to);
        }
        at.pc += 1;
        Go
    }

    // ---- arithmetic

    /// Two numbers of which one is no integer, or an integer past the exact range: a `.haro` file's are exact or both floats, a `.ring`
    /// file's are floats. The second is the instruction's own number when `own`. A slow path takes the place it is asked from as plain
    /// numbers, and writes its answer itself: no step then holds memory of its own, and the next one can be jumped to.
    #[inline(never)]
    fn arith(&mut self, pc: u32, base: u32, i: Instr, op: u8, own: bool) -> Next {
        let at = At { pc, base, depth: 0 };
        let x = self.get(at, i.b);
        let y = if own { Value::Int(i64::from(i.d)) } else { self.get(at, i.c) };
        match self.compute(pc, op, x, y) {
            Ok(v) => {
                self.set_plain(at, i.a, v);
                Go
            }
            Err(()) => Raise,
        }
    }

    #[inline(always)]
    fn compute(&mut self, pc: u32, op: u8, x: Value, y: Value) -> Result<Value, ()> {
        if !self.strict_at(pc) {
            let (Some(a), Some(b)) = (x.float(), y.float()) else {
                self.raise("Error (R21) : Using operator with values of incorrect type");
                return Err(());
            };
            return Ok(narrow(match op {
                b'+' => a + b,
                b'-' => a - b,
                b'*' => a * b,
                b'/' => a / b,
                _ => a % b,
            }));
        }
        let said = match (x, y) {
            (Value::Num(a), Value::Num(b)) => match op {
                b'+' => return Ok(Value::Num(a + b)),
                b'-' => return Ok(Value::Num(a - b)),
                b'*' => return Ok(Value::Num(a * b)),
                _ if b == 0.0 => "Error (R1) : Can't divide by zero",
                b'/' => return Ok(Value::Num(a / b)),
                _ => return Ok(Value::Num(a % b)),
            },
            (Value::Int(a), Value::Int(b)) if op != b'/' && op != b'%' => {
                let r = match op {
                    b'+' => a.checked_add(b),
                    b'-' => a.checked_sub(b),
                    _ => a.checked_mul(b),
                };
                match r {
                    Some(r) => return Ok(Value::Int(r)),
                    None => {
                        self.overflow(char::from(op));
                        return Err(());
                    }
                }
            }
            _ => match (x.exact(), y.exact()) {
                (Some(a), Some(b)) => {
                    let r = match op {
                        b'+' => decimal::add(a, b),
                        b'-' => decimal::sub(a, b),
                        b'*' => decimal::mul(a, b),
                        b'/' => decimal::div(a, b),
                        _ => decimal::rem(a, b),
                    };
                    match r {
                        Ok(d) => return Ok(d.into()),
                        Err(decimal::Fail::Zero) => "Error (R1) : Can't divide by zero",
                        Err(decimal::Fail::Inexact) => "Error (DECIMAL_INEXACT) : this quotient has no exact decimal",
                        Err(decimal::Fail::Overflow) => "Error (DECIMAL_OVERFLOW) : the decimal leaves 64 bits of digits",
                    }
                }
                _ if x.is_number() && y.is_number() => "Error (NUMBER_MIX) : a float and another number do not mix",
                _ => "Error (NO_COERCION) : no value changes type unasked",
            },
        };
        self.raise(said);
        Err(())
    }

    #[inline(always)]
    fn binary<const U: bool>(&mut self, at: &mut At, i: Instr, op: u8, x: Value, y: Value, own: bool) -> Next {
        if let (Value::Int(a), Value::Int(b)) = (x, y) {
            let r = match op {
                b'+' => Some(a.wrapping_add(b)),
                b'-' => Some(a.wrapping_sub(b)),
                b'*' => a.checked_mul(b),
                b'%' => a.checked_rem(b),
                _ => None,
            };
            if let Some(r) = r
                && in_exact(r)
            {
                self.set_num::<U>(*at, i.a, Value::Int(r));
                at.pc += 1;
                return Go;
            }
        }
        let next = self.arith(at.pc, at.base, i, op, own);
        at.pc += 1;
        next
    }

    #[inline(always)]
    fn op3<const U: bool>(&mut self, at: &mut At, i: Instr, op: u8) -> Next {
        let (x, y) = (self.get(*at, i.b), self.get(*at, i.c));
        self.binary::<U>(at, i, op, x, y, false)
    }

    #[inline(always)]
    fn op_const<const U: bool>(&mut self, at: &mut At, i: Instr, op: u8) -> Next {
        let x = self.get(*at, i.b);
        self.binary::<U>(at, i, op, x, Value::Int(i64::from(i.d)), true)
    }

    // ---- comparison

    /// How two values stand; None when no order holds (a NaN), and the error when they have none
    #[inline(always)]
    fn order(&mut self, at: At, i: Instr) -> Result<Option<std::cmp::Ordering>, ()> {
        match (self.get(at, i.a), self.get(at, i.b)) {
            (Value::Int(a), Value::Int(b)) => Ok(Some(a.cmp(&b))),
            (Value::Num(a), Value::Num(b)) => Ok(a.partial_cmp(&b)),
            _ => self.order_slow(at.pc, at.base, i),
        }
    }

    #[inline(never)]
    fn order_slow(&mut self, pc: u32, base: u32, i: Instr) -> Result<Option<std::cmp::Ordering>, ()> {
        let at = At { pc, base, depth: 0 };
        let (x, y) = (self.get(at, i.a), self.get(at, i.b));
        if let (Some(a), Some(b)) = (x.exact(), y.exact()) {
            return Ok(Some(decimal::cmp(a, b)));
        }
        if let (Value::Str(a), Value::Str(b)) = (x, y) {
            // SAFETY: the registers they were read from hold them
            return Ok(Some(unsafe { a.as_ref().bytes.cmp(&b.as_ref().bytes) }));
        }
        if !self.strict_at(pc)
            && let (Some(a), Some(b)) = (x.float(), y.float())
        {
            return Ok(a.partial_cmp(&b));
        }
        self.raise("Error (TYPE_MISMATCH) : these two values have no order");
        Err(())
    }

    #[inline(always)]
    fn equal(&mut self, at: At, i: Instr) -> Result<bool, ()> {
        match (self.get(at, i.a), self.get(at, i.b)) {
            (Value::Int(a), Value::Int(b)) => Ok(a == b),
            (Value::Bool(a), Value::Bool(b)) => Ok(a == b),
            _ => self.equal_slow(at.pc, at.base, i),
        }
    }

    #[inline(never)]
    fn equal_slow(&mut self, pc: u32, base: u32, i: Instr) -> Result<bool, ()> {
        let at = At { pc, base, depth: 0 };
        if self.strict_at(pc) && matches!((self.get(at, i.a), self.get(at, i.b)), (Value::Num(_), Value::Num(_))) {
            self.raise("Error (FLOAT_EQUALITY) : float = float claims a sameness binary floating point does not keep");
            return Err(());
        }
        self.order_slow(pc, base, i).map(|o| o == Some(std::cmp::Ordering::Equal))
    }

    // ---- the instructions

    #[inline(always)]
    fn step<const LIMIT: u8>(&mut self, op: Op, at: &mut At, i: Instr) -> Next {
        use std::cmp::Ordering::{Greater, Less};
        // what most instructions end with
        macro_rules! go {
            () => {{
                at.pc += 1;
                Go
            }};
        }
        macro_rules! ordered {
            // `inverted`: the jump of a condition that fails, which a NaN takes
            ($hold:pat) => {{
                match self.order(*at, i) {
                    Ok(Some(o)) => self.branch::<LIMIT>(at, matches!(o, $hold), i.d),
                    Ok(None) => self.branch::<LIMIT>(at, i.c != 0, i.d),
                    Err(()) => Raise,
                }
            }};
        }
        match op {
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
                if i.c != 0 { self.set(*at, i.a, v) } else { self.set_plain(*at, i.a, v) }
                go!()
            }
            Op::add => self.op3::<false>(at, i, b'+'),
            Op::add_u => self.op3::<true>(at, i, b'+'),
            Op::sub => self.op3::<false>(at, i, b'-'),
            Op::sub_u => self.op3::<true>(at, i, b'-'),
            Op::mul => self.op3::<false>(at, i, b'*'),
            Op::mul_u => self.op3::<true>(at, i, b'*'),
            Op::div => self.op3::<false>(at, i, b'/'),
            Op::addi => self.op_const::<false>(at, i, b'+'),
            Op::addi_u => self.op_const::<true>(at, i, b'+'),
            Op::muli => self.op_const::<false>(at, i, b'*'),
            Op::muli_u => self.op_const::<true>(at, i, b'*'),
            Op::modi => self.op_const::<false>(at, i, b'%'),
            Op::modi_u => self.op_const::<true>(at, i, b'%'),
            Op::jmp => self.jump::<LIMIT>(at, i.d),
            Op::jlt => ordered!(Less),
            Op::jle => ordered!(Less | std::cmp::Ordering::Equal),
            Op::jgt => ordered!(Greater),
            Op::jge => ordered!(Greater | std::cmp::Ordering::Equal),
            Op::jeq | Op::jne => {
                match self.equal(*at, i) {
                    Ok(same) => self.branch::<LIMIT>(at, same == (op == Op::jeq), i.d),
                    Err(()) => Raise,
                }
            }
            Op::jfalsy | Op::jtruthy => {
                let v = self.get(*at, i.a);
                match self.truth(v, i.c == 1) {
                    Ok(t) => self.branch::<LIMIT>(at, t == (op == Op::jtruthy), i.d),
                    Err(()) => Raise,
                }
            }
            Op::truth => {
                let v = self.get(*at, i.b);
                if i.c == 4 {
                    // the answer of a call that may be Ring's: its 1 and 0 become true and false
                    if let Value::Int(n @ 0..=1) = v {
                        self.set_plain(*at, i.a, Value::Bool(n == 1));
                    }
                    return go!();
                }
                match self.truth(v, i.c == 1) {
                    Ok(t) => {
                        self.set_plain(*at, i.a, if i.c != 0 { Value::Bool(t) } else { Value::Int(i64::from(t)) });
                        go!()
                    }
                    Err(()) => Raise,
                }
            }
            Op::forprep => {
                let next = self.for_prepare(at.base, i);
                at.pc += 1;
                next
            }
            Op::forloop => {
                if let (Value::Int(a), Value::Int(b)) = (self.get(*at, i.a), self.get(*at, i.b)) {
                    let n = a.wrapping_add(1);
                    self.put(*at, i.a, Value::Int(n));
                    return self.branch::<LIMIT>(at, n <= b, i.d);
                }
                match self.for_slow(at.base, i, false) {
                    Ok(more) => self.branch::<LIMIT>(at, more, i.d),
                    Err(()) => Raise,
                }
            }
            Op::forloops => {
                let step = self.get(*at, i.c);
                if let (Value::Int(a), Value::Int(b), Value::Int(s)) = (self.get(*at, i.a), self.get(*at, i.b), step) {
                    let n = a.wrapping_add(s);
                    self.put(*at, i.a, Value::Int(n));
                    let more = if s > 0 { n <= b } else { s < 0 && n >= b };
                    return self.branch::<LIMIT>(at, more, i.d);
                }
                match self.for_slow(at.base, i, true) {
                    Ok(more) => self.branch::<LIMIT>(at, more, i.d),
                    Err(()) => Raise,
                }
            }
            Op::vnew => {
                let v = Value::list(i.d as usize);
                if i.c != 0 { self.set(*at, i.a, v) } else { self.set_plain(*at, i.a, v) }
                go!()
            }
            Op::vpush => {
                let Value::Vec(mut l) = self.get(*at, i.a) else { return self.bad_parameter() };
                let v = self.get(*at, i.b);
                if i.c != 0 {
                    Machine::keep(v);
                }
                // SAFETY: the register holds the list, and nothing else reads it here
                unsafe { l.as_mut() }.items.push(v);
                go!()
            }
            Op::vget => {
                let (Value::Vec(l), Value::Int(k)) = (self.get(*at, i.b), self.get(*at, i.c)) else { return self.bad_parameter() };
                // SAFETY: the register holds the list, and nothing writes it here
                let l = unsafe { l.as_ref() };
                if l.map {
                    return self.bad_parameter();
                }
                // an index counts from 1; 0 and below wrap past any length
                let Some(v) = usize::try_from(k.wrapping_sub(1)).ok().and_then(|k| l.items.get(k)).copied() else { return self.range() };
                if i.d != 0 { self.set(*at, i.a, v) } else { self.set_plain(*at, i.a, v) }
                go!()
            }
            Op::vset => {
                let (Value::Vec(mut l), Value::Int(k)) = (self.get(*at, i.a), self.get(*at, i.b)) else { return self.bad_parameter() };
                let v = self.get(*at, i.c);
                // SAFETY: as `vpush`
                let l = unsafe { l.as_mut() };
                if l.map {
                    return self.bad_parameter();
                }
                let Some(slot) = usize::try_from(k.wrapping_sub(1)).ok().and_then(|k| l.items.get_mut(k)) else { return self.range() };
                if i.d != 0 {
                    Machine::keep(v);
                    let old = std::mem::replace(slot, v);
                    Machine::drop(old);
                } else {
                    *slot = v;
                }
                go!()
            }
            Op::lchk => {
                let v = self.get(*at, i.a);
                // the letters of the values these programs hold; a value given by a `.ring` caller is converted by the slow path
                let holds = match i.b {
                    b'i' => matches!(v, Value::Int(_)),
                    b'b' => matches!(v, Value::Bool(_)),
                    b'n' => v.is_number(),
                    b'd' => matches!(v, Value::Dec { .. }),
                    b'f' => matches!(v, Value::Num(_)),
                    b't' => matches!(v, Value::Str(_)),
                    b'v' => self.is_vector(v, i.c),
                    _ => true,
                };
                if holds || self.letter_slow(v) {
                    return go!();
                }
                self.wrong_letter(i)
            }
            Op::call => {
                if self.back::<LIMIT>(*at) == Raise {
                    return Raise;
                }
                let base = at.base + u32::from(i.a);
                if at.depth as usize >= CALLS || base as usize + 64 > REGISTERS {
                    return self.raise("Error (R4) : Stack Overflow");
                }
                let whole = i.c == NO_MASK;
                self.frames[at.depth as usize] = Frame {
                    mask: if whole { 0 } else { self.masks[usize::from(i.c)] },
                    back: at.pc + 1,
                    base: at.base,
                    size: i.b,
                    whole,
                };
                *at = At { pc: i.d.cast_unsigned(), base, depth: at.depth + 1 };
                Go
            }
            Op::ret => {
                let v = self.get(*at, i.a);
                at.depth -= 1;
                let f = self.frames[at.depth as usize];
                // the answer survives the sweep of the registers it stands among
                Machine::keep(v);
                if f.whole {
                    self.sweep_whole(at.base, f.size);
                } else {
                    let mut m = f.mask;
                    while m != 0 {
                        let r = m.trailing_zeros() as u8;
                        m &= m - 1;
                        Machine::drop(self.get(*at, r));
                        self.put(*at, r, Value::Nil(Nothing::Unset));
                    }
                }
                self.put(*at, 0, v);
                at.pc = f.back;
                at.base = f.base;
                Go
            }
            Op::say => {
                self.say(at.base, i);
                go!()
            }
            Op::bcall => {
                let next = self.builtin(at.pc, at.base, i);
                at.pc += 1;
                next
            }
            Op::copyv => {
                let next = if self.get(*at, i.a).counted() { self.copy_value(at.base, i) } else { Go };
                at.pc += 1;
                next
            }
            _ => self.not_yet(op),
        }
    }

    #[inline(always)]
    fn truth(&mut self, v: Value, asked: bool) -> Result<bool, ()> {
        match v {
            Value::Bool(b) => Ok(b),
            _ if asked => {
                self.raise("Error (BOOLEAN_EXPECTED) : a condition takes a boolean");
                Err(())
            }
            Value::Nil(_) => Ok(false),
            Value::Int(i) => Ok(i != 0),
            Value::Num(f) => Ok(f != 0.0),
            Value::Dec { c, .. } => Ok(c != 0),
            // SAFETY: the register it was read from holds it
            Value::Str(t) => Ok(unsafe { !t.as_ref().bytes.is_empty() }),
            Value::Vec(l) => Ok(unsafe { !l.as_ref().items.is_empty() }),
        }
    }

    #[cold]
    #[inline(never)]
    fn bad_parameter(&mut self) -> Next {
        self.raise("Error (R20) : Bad parameter type!")
    }

    #[cold]
    #[inline(never)]
    fn range(&mut self) -> Next {
        self.raise("Error (R2) : Array Access (Index out of range)")
    }

    #[cold]
    #[inline(never)]
    fn not_yet(&mut self, op: Op) -> Next {
        self.said = format!("the instruction {} is not in Rust yet", op.name());
        Raise
    }

    #[cold]
    #[inline(never)]
    fn wrong_letter(&mut self, i: Instr) -> Next {
        self.said = format!("Error (TYPE_LETTER) : a value is not what its letter `{}` says", char::from(i.b));
        Raise
    }

    #[inline(never)]
    fn is_vector(&self, v: Value, of: u8) -> bool {
        let Value::Vec(l) = v else { return false };
        // SAFETY: the register it was read from holds it
        let l = unsafe { l.as_ref() };
        let item = |v: &Value| match of {
            b'i' => matches!(v, Value::Int(_)),
            b'b' => matches!(v, Value::Bool(_)),
            _ => true,
        };
        !l.closure && !l.map && (of <= 1 || l.items.iter().all(item))
    }

    #[cold]
    #[inline(never)]
    fn letter_slow(&self, v: Value) -> bool {
        match v {
            Value::Nil(_) => true,
            // SAFETY: the register it was read from holds it
            Value::Str(t) => unsafe { t.as_ref().bytes.is_empty() },
            _ => false,
        }
    }

    #[cold]
    #[inline(never)]
    fn sweep_whole(&mut self, base: u32, size: u8) {
        let at = At { pc: 0, base, depth: 0 };
        for r in 0..size {
            Machine::drop(self.get(at, r));
            self.put(at, r, Value::Nil(Nothing::Unset));
        }
    }

    /// The bound an integer when the counter and the step are, and the counter one step before its start
    #[inline(never)]
    fn for_prepare(&mut self, base: u32, i: Instr) -> Next {
        let at = At { pc: 0, base, depth: 0 };
        let step = if i.d != 0 { self.get(at, i.c) } else { Value::Int(1) };
        let (from, to) = (self.get(at, i.a), self.get(at, i.b));
        if !from.is_number() || !to.is_number() || !step.is_number() {
            return self.raise("Error (R29) : The for loop takes numbers");
        }
        let counter = match (from, step) {
            (Value::Int(a), Value::Int(s)) => {
                let bound = match to {
                    Value::Num(f) => Value::Int(if s >= 0 { f.floor() } else { f.ceil() } as i64),
                    v => match v.exact() {
                        Some(d) => Value::Int(if s >= 0 { decimal::floor(d) } else { decimal::ceil(d) }),
                        None => v,
                    },
                };
                self.put(at, i.b, bound);
                Value::Int(a.wrapping_sub(s))
            }
            _ => match (from.exact(), to.exact(), step.exact()) {
                (Some(a), Some(_), Some(s)) => match decimal::sub(a, s) {
                    Ok(d) => d.into(),
                    Err(_) => return self.raise("Error (DECIMAL_OVERFLOW) : the decimal leaves 64 bits of digits"),
                },
                _ => Value::Num(from.float().unwrap_or(0.0) - step.float().unwrap_or(0.0)),
            },
        };
        self.put(at, i.a, counter);
        Go
    }

    /// One step of a loop that does not count in integers: exact with no float in it
    #[cold]
    #[inline(never)]
    fn for_slow(&mut self, base: u32, i: Instr, by: bool) -> Result<bool, ()> {
        let at = At { pc: 0, base, depth: 0 };
        let step = if by { self.get(at, i.c) } else { Value::Int(1) };
        let (a, b) = (self.get(at, i.a), self.get(at, i.b));
        if let (Some(x), Some(to), Some(s)) = (a.exact(), b.exact(), step.exact()) {
            let Ok(n) = decimal::add(x, s) else {
                self.raise("Error (DECIMAL_OVERFLOW) : the decimal leaves 64 bits of digits");
                return Err(());
            };
            let whole = matches!((a, step), (Value::Int(_), Value::Int(_)));
            self.put(at, i.a, if whole { Value::Int(n.c) } else { n.into() });
            let way = decimal::cmp(s, Dec { c: 0, s: 0 });
            return Ok(way.is_gt() && decimal::cmp(n, to).is_le() || way.is_lt() && decimal::cmp(n, to).is_ge());
        }
        let (Some(x), Some(to), Some(s)) = (a.float(), b.float(), step.float()) else {
            self.bad_parameter();
            return Err(());
        };
        let n = x + s;
        self.put(at, i.a, narrow(n));
        Ok(s > 0.0 && n <= to || s < 0.0 && n >= to)
    }

    #[inline(never)]
    fn say(&mut self, base: u32, i: Instr) {
        write_value(self.get(At { pc: 0, base, depth: 0 }, i.a), &mut self.out);
        if i.c == 0 {
            self.out.push(b'\n');
        }
    }

    /// The two built-ins that a program of U0 calls, by their numbers in vm/src/main.zig
    #[inline(never)]
    fn builtin(&mut self, pc: u32, base: u32, i: Instr) -> Next {
        let at = At { pc, base, depth: 0 };
        let a = self.get(at, i.b);
        let v = match i.d {
            68 => match a.float() {
                Some(f) if self.strict_at(at.pc) => Value::Num(f.sqrt()),
                Some(f) => narrow(f.sqrt()),
                None => return self.bad_parameter(),
            },
            23 => match (a.float(), self.get(at, i.b + 1).float(), self.get(at, i.b + 2).float()) {
                (Some(a), Some(b), Some(t)) => Value::Int(i64::from((a - b).abs() <= t)),
                _ => return self.bad_parameter(),
            },
            _ => return self.raise("this built-in is not in Rust yet"),
        };
        self.set_plain(at, i.a, v);
        Go
    }

    /// `x = y` of a vector: two names never share one, so a vector that something else holds is copied, and every vector in it
    #[inline(never)]
    fn copy_value(&mut self, base: u32, i: Instr) -> Next {
        let at = At { pc: 0, base, depth: 0 };
        let v = self.get(at, i.a);
        if let Value::Vec(l) = v
            // SAFETY: the register holds the list
            && unsafe { l.as_ref() }.count > 1
        {
            self.set(at, i.a, copied(v));
        }
        Go
    }

    // ---- the two loops

    /// Runs the program from `entry` to its `halt`; the error it raised, if it did
    pub fn run(&mut self, entry: u32, calls: bool, limit: u8) -> Result<(), String> {
        let at = At { pc: entry, base: 0, depth: 0 };
        let end = match (calls, limit) {
            (false, NONE) => self.run_match::<NONE>(at),
            (false, EVERY) => self.run_match::<EVERY>(at),
            (false, _) => self.run_match::<BACK>(at),
            (true, NONE) => self.run_calls::<NONE>(at),
            (true, EVERY) => self.run_calls::<EVERY>(at),
            (true, _) => self.run_calls::<BACK>(at),
        };
        if end == Raise { Err(std::mem::take(&mut self.said)) } else { Ok(()) }
    }

    /// The first way: one `match` inside a `loop`
    #[inline(never)]
    fn run_match<const LIMIT: u8>(&mut self, start: At) -> Next {
        let mut at = start;
        loop {
            let i = self.instr(at.pc);
            if LIMIT == EVERY {
                self.left = self.left.wrapping_sub(1);
                if self.left == 0 {
                    return self.out_of_steps(at.pc);
                }
            }
            match self.step::<LIMIT>(i.op, &mut at, i) {
                Go => {}
                end => return end,
            }
        }
    }

    /// The second way: a table of functions, each calling the next one last. The build makes that call a jump, or the stack grows with
    /// every instruction: no word of stable Rust promises it, so it is looked for in the machine code (spike/rust/u0/loop.py).
    #[inline(never)]
    fn run_calls<const LIMIT: u8>(&mut self, at: At) -> Next {
        next::<LIMIT>(self, at.pc, at.base, at.depth)
    }
}

type Arm = extern "sysv64" fn(&mut Machine, u32, u32, u32) -> Next;

/// the instruction `OP`, then a jump to the next one's function
extern "sysv64" fn arm<const OP: u8, const LIMIT: u8>(m: &mut Machine, pc: u32, base: u32, depth: u32) -> Next {
    let mut at = At { pc, base, depth };
    let i = m.instr(pc);
    match m.step::<LIMIT>(Op::ALL[OP as usize], &mut at, i) {
        Go => next::<LIMIT>(m, at.pc, at.base, at.depth),
        end => end,
    }
}

#[inline(always)]
fn next<const LIMIT: u8>(m: &mut Machine, pc: u32, base: u32, depth: u32) -> Next {
    if LIMIT == EVERY {
        m.left = m.left.wrapping_sub(1);
        if m.left == 0 {
            return m.out_of_steps(pc);
        }
    }
    let i = m.instr(pc);
    Table::<LIMIT>::ARMS[i.op as usize](m, pc, base, depth)
}

struct Table<const LIMIT: u8>;

macro_rules! arms {
    ($($n:literal)*) => { [$(arm::<$n, LIMIT>),*] };
}

impl<const LIMIT: u8> Table<LIMIT> {
    const ARMS: &'static [Arm; 110] = &arms!(
        0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 43 44 45 46 47
        48 49 50 51 52 53 54 55 56 57 58 59 60 61 62 63 64 65 66 67 68 69 70 71 72 73 74 75 76 77 78 79 80 81 82 83 84 85 86 87 88 89 90 91 92
        93 94 95 96 97 98 99 100 101 102 103 104 105 106 107 108 109
    );
}

const _: () = assert!(Op::ALL.len() == 110);

/// A vector's own copy, and of every vector in it; anything else is itself
fn copied(v: Value) -> Value {
    let Value::Vec(l) = v else { return v };
    // SAFETY: the caller holds the list, and nothing writes it here
    let l = unsafe { l.as_ref() };
    let mut own = Value::list(l.items.len());
    if let Value::Vec(n) = &mut own {
        // SAFETY: made on the line above
        let n = unsafe { n.as_mut() };
        (n.closure, n.map) = (l.closure, l.map);
        n.items.extend(l.items.iter().map(|v| {
            let v = copied(*v);
            Machine::keep(v);
            v
        }));
    }
    own
}

fn write_value(v: Value, out: &mut Vec<u8>) {
    match v {
        Value::Nil(_) => out.extend_from_slice(b"none"),
        Value::Int(i) => number::write_int(i, out),
        Value::Num(f) => number::float_text(f, out),
        Value::Dec { s, c } => decimal::write(Dec { c, s }, out),
        Value::Bool(b) => out.extend_from_slice(if b { b"true" } else { b"false" }),
        // SAFETY: the register it was read from holds it
        Value::Str(t) => out.extend_from_slice(unsafe { &t.as_ref().bytes }),
        Value::Vec(l) => {
            out.push(b'[');
            for (n, v) in unsafe { &l.as_ref().items }.iter().enumerate() {
                if n > 0 {
                    out.extend_from_slice(b", ");
                }
                write_value(*v, out);
            }
            out.push(b']');
        }
    }
}

/// A constant of a program: a text is pinned
pub fn constant_text(bytes: &[u8]) -> Value {
    let v = Value::text(bytes, PINNED);
    debug_assert!(matches!(v, Value::Str(t) if text_count(t) == PINNED));
    v
}

fn text_count(t: NonNull<Text>) -> u32 {
    // SAFETY: made on the line above its one use
    unsafe { t.as_ref().count }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn program(code: &[(Op, u8, u8, u8, i32)]) -> Program {
        let code = code.iter().map(|&(op, a, b, c, d)| Instr { op, a, b, c, d }).collect();
        Program { code, consts: Vec::new(), masks: vec![0] }
    }

    /// A loop that never ends is stopped by the limit, whichever way it is counted
    #[test]
    fn a_limit_stops_a_loop_without_end() {
        for limit in [EVERY, BACK] {
            let endless = program(&[(Op::loadi, 0, 0, 0, 1), (Op::addi, 0, 0, 0, 1), (Op::jmp, 0, 0, 0, 1), (Op::halt, 0, 0, 0, 0)]);
            let mut m = Machine::new(endless, 1000);
            let said = m.run(0, false, limit).expect_err("it has no end");
            assert!(said.starts_with("Error (STEP_LIMIT)"), "{said}");
            // every instruction counted: one for the start, then two a turn; at the jumps back alone: one a turn
            let turns = if limit == EVERY { 499 } else { 1000 };
            assert!(matches!(m.regs[0], Value::Int(i) if i == turns + 1), "{:?}", m.regs[0]);
        }
    }

    /// A program that ends within its limit is left alone
    #[test]
    fn a_limit_not_reached_changes_nothing() {
        for limit in [NONE, EVERY, BACK] {
            let mut m = Machine::new(program(&[(Op::loadi, 0, 0, 0, 7), (Op::say, 0, 0, 0, 0), (Op::halt, 0, 0, 0, 0)]), 4);
            assert_eq!(Ok(()), m.run(0, false, limit));
            assert_eq!(b"7\n", &m.out[..]);
        }
    }

    /// Calls without end are refused at the depth Ring allows
    #[test]
    fn calls_without_end() {
        let mut m = Machine::new(program(&[(Op::call, 1, 1, 0, 0), (Op::halt, 0, 0, 0, 0)]), 0);
        assert_eq!(Err("Error (R4) : Stack Overflow".into()), m.run(0, false, NONE));
    }

    /// A vector given to a second name is copied, and what nothing holds is freed: the counts come back to one
    #[test]
    fn a_second_name_has_its_own_vector() {
        let mut m = Machine::new(
            program(&[
                (Op::vnew, 0, 0, 1, 0),
                (Op::loadi, 1, 0, 0, 5),
                (Op::vpush, 0, 1, 1, 1),
                (Op::r#move, 2, 0, 1, 0),
                (Op::copyv, 2, 0, 0, 0),
                (Op::vpush, 2, 1, 1, 1),
                (Op::say, 0, 0, 0, 0),
                (Op::say, 2, 0, 0, 0),
                (Op::halt, 0, 0, 0, 0),
            ]),
            0,
        );
        assert_eq!(Ok(()), m.run(0, false, NONE));
        assert_eq!("[5]\n[5, 5]\n", String::from_utf8_lossy(&m.out));
        for r in [0, 2] {
            let Value::Vec(l) = m.regs[r] else { panic!("a vector") };
            // SAFETY: the register holds it
            assert_eq!(1, unsafe { l.as_ref() }.count);
        }
    }
}
