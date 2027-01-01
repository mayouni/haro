//! Functions that are not written in Haro: those of a library that `LoadLib` loads, by the interface of version 3 that Softanza's engine is
//! built for, and the few that the machine holds itself.
use super::arith::narrow;
use super::object::Judged;
use super::words::{BADPARAM, BADRANGE, low};
use super::{At, Got, Machine, Next, Raise, Raised};
use crate::op::Instr;
use crate::page::{self, BROWSER};
use crate::plant::planted;
use crate::value::{List, Outside, P, Value, keep, release};
use crate::words;
use std::collections::{HashMap, VecDeque};
use std::ffi::{CStr, c_char, c_int, c_void};
use std::sync::atomic::{AtomicBool, Ordering::Relaxed};
use std::sync::{Mutex, MutexGuard, PoisonError};

/// the newest interface that this machine speaks
const VERSION: u32 = 3;
/// how many arguments a library's function is given at the most
const MOST: usize = 16;

/// A value on its way to a library or back. The numbers of its tags are the interface's.
#[repr(C)]
#[derive(Clone, Copy, Default)]
pub(super) struct Passed {
    bits: u64,
    tag: u32,
    len: u32,
}

const INT: u32 = 1;
const NUM: u32 = 2;
const STR: u32 = 3;
const HANDLE: u32 = 4;
const LIST: u32 = 5;
const OBJ: u32 = 6;

type Native = unsafe extern "C" fn(*const Passed, u32, *mut Passed) -> c_int;
type Lists = *mut c_void;

/// what a library is given when it is loaded
#[repr(C)]
struct Host {
    register: extern "C" fn(*const c_char, Native),
    list_new: extern "C" fn() -> Lists,
    list_push_num: extern "C" fn(Lists, f64),
    list_push_str: extern "C" fn(Lists, *const u8, u32),
    list_push_list: extern "C" fn(Lists, Lists),
    list_len: extern "C" fn(Lists) -> u32,
    list_tag: extern "C" fn(Lists, u32) -> u32,
    list_num: extern "C" fn(Lists, u32) -> f64,
    list_str: extern "C" fn(Lists, u32, *mut u32) -> *const u8,
    list_list: extern "C" fn(Lists, u32) -> Lists,
    handle_store: extern "C" fn(Lists) -> f64,
    handle_resolve: extern "C" fn(f64) -> Lists,
    handle_state: extern "C" fn(f64) -> c_int,
    handle_release: extern "C" fn(f64) -> Lists,
    handle_retire: extern "C" fn(Lists) -> c_int,
}

static HOST: Host = Host {
    register,
    list_new,
    list_push_num,
    list_push_str,
    list_push_list,
    list_len,
    list_tag,
    list_num,
    list_str,
    list_list,
    handle_store,
    handle_resolve,
    handle_state,
    handle_release,
    handle_retire,
};

fn held<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(PoisonError::into_inner)
}

/// the functions the loaded libraries gave, in the order they gave them
static GIVEN: Mutex<Vec<(Vec<u8>, Native)>> = Mutex::new(Vec::new());

extern "C" fn register(name: *const c_char, f: Native) {
    // SAFETY: the interface says it is a text that ends with 0
    let name = unsafe { CStr::from_ptr(name) }.to_bytes().to_vec();
    held(&GIVEN).push((name, f));
}

/// the list a library speaks of: one that `list_new` made, or one of its arguments
fn list(l: Lists) -> Option<P<List>> {
    P::at(l as usize)
}

fn item(l: Lists, i: u32) -> Option<Value> {
    list(l)?.items.get((i as usize).checked_sub(1)?).copied()
}

extern "C" fn list_new() -> Lists {
    let l = List::room(8);
    keep(Value::Vec(l));
    l.address() as Lists
}

extern "C" fn list_push_num(l: Lists, x: f64) {
    if let Some(mut l) = list(l) {
        l.push(narrow(x));
    }
}

extern "C" fn list_push_str(l: Lists, t: *const u8, n: u32) {
    if let Some(mut l) = list(l) {
        // SAFETY: the library says how many bytes there are
        let t = if n == 0 { &[] } else { unsafe { std::slice::from_raw_parts(t, n as usize) } };
        l.push(Value::text(t));
    }
}

extern "C" fn list_push_list(l: Lists, inner: Lists) {
    if let (Some(mut l), Some(inner)) = (list(l), list(inner)) {
        // the count that `list_new` took is now the outer list's
        l.items.push(Value::Vec(inner));
    }
}

extern "C" fn list_len(l: Lists) -> u32 {
    list(l).map_or(0, |l| l.items.len() as u32)
}

extern "C" fn list_tag(l: Lists, i: u32) -> u32 {
    match item(l, i) {
        Some(Value::Int(_) | Value::Bool(_)) => INT,
        Some(Value::Num(_) | Value::Dec { .. }) => NUM,
        Some(Value::Str(_)) => STR,
        Some(Value::Vec(_)) => LIST,
        Some(Value::Obj(_)) => OBJ,
        _ => 0,
    }
}

extern "C" fn list_num(l: Lists, i: u32) -> f64 {
    item(l, i).and_then(Value::float).unwrap_or(0.0)
}

extern "C" fn list_str(l: Lists, i: u32, len: *mut u32) -> *const u8 {
    let t = item(l, i).and_then(|v| v.bytes()).unwrap_or_default();
    // SAFETY: the library gives a place for the number
    unsafe { *len = t.len() as u32 };
    t.as_ptr()
}

extern "C" fn list_list(l: Lists, i: u32) -> Lists {
    match item(l, i) {
        Some(Value::Vec(l)) => l.address() as Lists,
        _ => std::ptr::null_mut(),
    }
}

// ---- handles: a pointer of a library, as a number a program may hold. A number is never given twice, so a copy of one that was released
// ---- names nothing, whatever took its place.

#[derive(Clone, Copy, Default)]
struct Slot {
    address: usize,
    /// how many times the slot was given back
    turn: u32,
    /// where the first text from outside that the library was given for it came from
    outside: Outside,
}

#[derive(Default)]
struct Handles {
    slots: Vec<Slot>,
    /// the slots given back, the first of them taken first
    free: VecDeque<u32>,
    of: HashMap<usize, u32>,
    /// the slots that the library's function running now was given or made
    met: Vec<u32>,
}

/// whether a library asked for a handle since the last call ended
static MET: AtomicBool = AtomicBool::new(false);

/// the bits of a number that say which turn of a slot it is
const TURNS: u32 = 0xF_FFFF;

static HANDLES: Mutex<Option<Handles>> = Mutex::new(None);

fn handles<T>(f: impl FnOnce(&mut Handles) -> T) -> T {
    f(held(&HANDLES).get_or_insert_with(Handles::default))
}

impl Handles {
    fn number(slot: u32, turn: u32) -> f64 {
        (u64::from(turn) << 32 | (u64::from(slot) + 1)) as f64
    }

    /// the slot and the turn that a number names
    fn named(&self, n: f64) -> Option<(u32, u32)> {
        if !(1.0..=9_007_199_254_740_991.0).contains(&n) || n != n.trunc() {
            return None;
        }
        let n = n as u64;
        let slot = (n as u32).checked_sub(1)?;
        ((slot as usize) < self.slots.len()).then_some((slot, (n >> 32) as u32))
    }

    fn live(&self, n: f64) -> Option<(u32, usize)> {
        let (slot, turn) = self.named(n)?;
        let s = self.slots[slot as usize];
        (s.address != 0 && s.turn == turn).then_some((slot, s.address))
    }

    fn store(&mut self, address: usize) -> f64 {
        if address == 0 {
            return 0.0;
        }
        let slot = *self.of.entry(address).or_insert_with(|| {
            let slot = self.free.pop_front().unwrap_or_else(|| {
                self.slots.push(Slot::default());
                self.slots.len() as u32 - 1
            });
            self.slots[slot as usize] = Slot { address, outside: Outside::No, ..self.slots[slot as usize] };
            slot
        });
        self.meet(slot);
        Handles::number(slot, self.slots[slot as usize].turn)
    }

    fn retire(&mut self, slot: u32) {
        let s = &mut self.slots[slot as usize];
        self.of.remove(&s.address);
        *s = Slot { turn: (s.turn + 1) & TURNS, ..Slot::default() };
        self.free.push_back(slot);
    }

    fn meet(&mut self, slot: u32) {
        self.met.push(slot);
        MET.store(true, Relaxed);
    }

    /// A call of a library ends: what it kept of a text from outside stands behind the handles it met, so each of them is marked, and a handle
    /// that was marked before marks what the call answers
    fn call_ends(&mut self, given: Outside) -> Outside {
        let met = std::mem::take(&mut self.met);
        let outside = met.iter().fold(given, |o, s| o.or(self.slots[*s as usize].outside));
        if outside != Outside::No && !planted("handle") {
            for s in &met {
                let s = &mut self.slots[*s as usize].outside;
                *s = s.or(outside);
            }
        }
        self.met = met;
        self.met.clear();
        outside
    }
}

extern "C" fn handle_store(p: Lists) -> f64 {
    handles(|h| h.store(p as usize))
}

extern "C" fn handle_resolve(n: f64) -> Lists {
    let live = handles(|h| {
        let live = h.live(n)?;
        h.meet(live.0);
        Some(live.1)
    });
    live.map_or(std::ptr::null_mut(), |a| a as Lists)
}

/// 0 a number never given, 1 one that holds, 2 one that was given back
extern "C" fn handle_state(n: f64) -> c_int {
    handles(|h| if h.live(n).is_some() { 1 } else { 2 * c_int::from(h.named(n).is_some()) })
}

extern "C" fn handle_release(n: f64) -> Lists {
    let gone = handles(|h| {
        let (slot, address) = h.live(n)?;
        h.retire(slot);
        Some(address)
    });
    gone.map_or(std::ptr::null_mut(), |a| a as Lists)
}

extern "C" fn handle_retire(p: Lists) -> c_int {
    handles(|h| {
        let slot = h.of.get(&(p as usize)).copied();
        c_int::from(slot.map(|s| h.retire(s)).is_some())
    })
}

// ---- a library's file

#[cfg(windows)]
mod file {
    use std::ffi::{CStr, c_char, c_void};

    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn LoadLibraryW(path: *const u16) -> *mut c_void;
        fn GetProcAddress(h: *mut c_void, name: *const c_char) -> *mut c_void;
        fn FreeLibrary(h: *mut c_void) -> i32;
    }

    pub fn open(path: &str) -> *mut c_void {
        let path: Vec<u16> = path.replace('/', "\\").encode_utf16().chain([0]).collect();
        // SAFETY: the path ends with 0; what the library does as it is loaded is its own
        unsafe { LoadLibraryW(path.as_ptr()) }
    }

    pub fn find(h: *mut c_void, name: &CStr) -> *mut c_void {
        // SAFETY: a library that `open` gave
        unsafe { GetProcAddress(h, name.as_ptr()) }
    }

    pub fn close(h: *mut c_void) {
        // SAFETY: as above, and nothing of it was kept
        unsafe { FreeLibrary(h) };
    }
}

/// a page opens no library: the modules of Softanza's engine that it may load are in haro itself
#[cfg(target_os = "wasi")]
mod file {
    use std::ffi::{CStr, c_void};

    pub fn open(_: &str) -> *mut c_void {
        std::ptr::null_mut()
    }

    pub fn find(_: *mut c_void, _: &CStr) -> *mut c_void {
        std::ptr::null_mut()
    }

    pub fn close(_: *mut c_void) {}
}

#[cfg(not(any(windows, target_os = "wasi")))]
mod file {
    use std::ffi::{CStr, CString, c_char, c_int, c_void};

    unsafe extern "C" {
        fn dlopen(path: *const c_char, how: c_int) -> *mut c_void;
        fn dlsym(h: *mut c_void, name: *const c_char) -> *mut c_void;
        fn dlclose(h: *mut c_void) -> c_int;
    }

    // SAFETY of all of these: as their sisters of Windows
    pub fn open(path: &str) -> *mut c_void {
        CString::new(path).map_or(std::ptr::null_mut(), |p| unsafe { dlopen(p.as_ptr(), 1) })
    }

    pub fn find(h: *mut c_void, name: &CStr) -> *mut c_void {
        unsafe { dlsym(h, name.as_ptr()) }
    }

    pub fn close(h: *mut c_void) {
        unsafe { dlclose(h) };
    }
}

const CANNOT: &str = "Error (R38) : Runtime Error in loading the dynamic library";
const NO_INIT: &str = "Error (R46) : The dynamic library doesn't contain the rpp_init() function!";
const TOO_NEW: &str = "Error (R46) : The dynamic library needs a newer host: its rpp_abi_version is above what this runtime speaks";

/// The module that a library's path names in a page: `C:/engine/bin/stz_graph.dll`, `lib/libstz_graph.so` and `stz_graph` are one, so a program
/// written for a desktop's engine loads the same module there.
fn module(path: &str) -> &str {
    let name = if planted("wholepath") { path } else { path.rsplit(['/', '\\']).next().unwrap_or(path) };
    let name = name.rsplit_once('.').map_or(name, |n| n.0);
    name.strip_prefix("lib").filter(|n| n.starts_with("st")).unwrap_or(name)
}

fn load(path: &str) -> Result<(), &'static str> {
    if BROWSER {
        return if page::engine::load((&raw const HOST).cast(), module(path)) { Ok(()) } else { Err(CANNOT) };
    }
    let h = file::open(path);
    if h.is_null() {
        return Err(CANNOT);
    }
    let (init, version) = (file::find(h, c"rpp_init"), file::find(h, c"rpp_abi_version"));
    if init.is_null() {
        file::close(h);
        return Err(NO_INIT);
    }
    // SAFETY: the interface says what each of the two names is
    unsafe {
        if !version.is_null() && std::mem::transmute::<*mut c_void, extern "C" fn() -> u32>(version)() > VERSION {
            file::close(h);
            return Err(TOO_NEW);
        }
        let init = std::mem::transmute::<*mut c_void, extern "C" fn(*const Host) -> c_int>(init);
        if init(&raw const HOST) == 0 { Ok(()) } else { Err(NO_INIT) }
    }
}

// ---- those the machine holds

type Held = fn(&mut Machine, &[Value]) -> Got<Value>;

/// by their names, in the order `CFunctions` tells them
const HELD: [(&str, Held); 11] = [
    ("rpp_http_listen", |m, v| m.http_listen(v)),
    ("rpp_http_next", |m, v| m.http_next(v)),
    ("rpp_http_method", |m, _| Ok(m.http_part(|r| &r.method))),
    ("rpp_http_path", |m, _| Ok(m.http_part(|r| &r.path))),
    ("rpp_http_query", |m, _| Ok(m.http_part(|r| &r.query))),
    ("rpp_http_header", |m, v| m.http_header(v)),
    ("rpp_http_body", |m, _| Ok(m.http_part(|r| &r.body))),
    ("rpp_http_reply", |m, v| m.http_reply(v)),
    ("systemcmd", |m, v| if v.len() == 1 { m.system_cmd(v[0]) } else { m.bad() }),
    ("systemrun", Machine::system_run),
    ("shutdown", Machine::shut_down),
];

/// one of either kind, by its place: those held first
#[derive(Clone, Copy)]
pub(super) enum Found {
    Held(Held),
    Given(Native),
}

/// a page has no sockets: there the server's functions are no names
fn own() -> &'static [(&'static str, Held)] {
    if BROWSER { &HELD[8..] } else { &HELD }
}

pub(super) fn names() -> Vec<Vec<u8>> {
    let held_ones = own().iter().map(|h| h.0.as_bytes().to_vec());
    held_ones.chain(held(&GIVEN).iter().map(|g| g.0.clone())).collect()
}

impl Machine {
    /// a function by its name, whatever its case: the first that has it
    pub(super) fn native(&self, name: &[u8]) -> Option<Found> {
        let own = own().iter().find(|h| name.eq_ignore_ascii_case(h.0.as_bytes())).map(|h| Found::Held(h.1));
        own.or_else(|| held(&GIVEN).iter().find(|g| g.0.eq_ignore_ascii_case(name)).map(|g| Found::Given(g.1)))
    }

    /// the function that a name of the program was found to be, at an earlier call
    pub(super) fn found(&self, place: i32) -> Option<Found> {
        *self.natives.get(usize::try_from(place).ok()?)?
    }

    pub(super) fn keep_found(&mut self, place: i32, f: Found) {
        let Ok(place) = usize::try_from(place) else { return };
        if place >= self.natives.len() {
            self.natives.resize(self.names.len().max(place + 1), None);
        }
        self.natives[place] = Some(f);
    }

    pub(super) fn load_library(&mut self, x: Value) -> Got<Value> {
        let Some(path) = x.bytes() else { return self.bad() };
        let loaded = std::str::from_utf8(path).map_err(|_| CANNOT).and_then(load);
        if let Err(said) = loaded {
            self.print(&words!["\nLibrary File : ", path]);
            return self.fail(said);
        }
        self.libraries += 1;
        Ok(Value::Dll(self.libraries))
    }

    #[inline(never)]
    pub(super) fn call_native(&mut self, pc: u32, base: u32, depth: u32, i: Instr) -> Next {
        let at = At { pc, base, depth };
        self.calls = at;
        let place = i.d as usize;
        let found = match self.found(i.d) {
            Some(f) => f,
            None => {
                let name = &self.names[place];
                let Some(f) = self.native(name) else {
                    let name = low(name);
                    let _: Got<()> = self.r3(&name);
                    self.native_failed = false;
                    return Raise;
                };
                self.keep_found(i.d, f);
                f
            }
        };
        if self.promises && self.promised_native(at, i.d).is_err() {
            self.native_failed = false;
            return Raise;
        }
        let first = (base + u32::from(i.b)) as usize;
        let given = first..first + usize::from(i.c).min(MOST);
        let answer = match found {
            Found::Held(f) => {
                let args = self.regs[given].to_vec();
                // a place or an invocation refuses in its own words; anything else is the function's failure
                let judged = args.first().is_some_and(|v| self.is(*v, Judged::Invocation));
                let r = f(self, &args);
                if r.is_err() {
                    self.native_failed = !judged;
                }
                r
            }
            Found::Given(f) => {
                let r = self.given_call(f, given);
                if r.is_err() && self.said.is_empty() {
                    self.said = words!["Error: native call failed: ", self.names[place]];
                }
                r
            }
        };
        let Ok(v) = answer else { return Raise };
        self.set(at, i.a, v);
        if let (Value::Vec(_), Found::Given(_)) = (v, found) {
            // the library's own count of the list it made
            release(v);
        }
        Next::Go
    }

    fn given_call(&mut self, f: Native, given: std::ops::Range<usize>) -> Got<Value> {
        let mut args = [Passed::default(); MOST];
        let n = given.len();
        let mut from = self.regs[given.clone()].iter().fold(Outside::No, |o, v| o.or(v.outside_within()));
        for (a, v) in args.iter_mut().zip(&self.regs[given]) {
            *a = match *v {
                Value::Int(i) => Passed { bits: i.cast_unsigned(), tag: INT, len: 0 },
                Value::Bool(b) => Passed { bits: u64::from(b), tag: INT, len: 0 },
                Value::Str(t) => Passed { bits: t.bytes.as_ptr() as u64, tag: STR, len: t.bytes.len() as u32 },
                Value::Vec(l) => Passed { bits: l.address() as u64, tag: LIST, len: 0 },
                v => v.float().map_or_else(Passed::default, |f| Passed { bits: f.to_bits(), tag: NUM, len: 0 }),
            };
        }
        let mut out = Passed::default();
        // SAFETY: the library's function, given as many values as it is told of; the texts and lists among them stay in their registers
        let failed = unsafe { f(args.as_ptr(), n as u32, &raw mut out) } != 0;
        if MET.swap(false, Relaxed) {
            from = handles(|h| h.call_ends(from));
        }
        if planted("native") {
            from = Outside::No;
        }
        let text = || {
            if out.tag != STR || out.len == 0 {
                return &[][..];
            }
            // SAFETY: the library says where its text is and how long; it is copied before the library is called again
            unsafe { std::slice::from_raw_parts(out.bits as *const u8, out.len as usize) }
        };
        if failed {
            self.said = text().to_vec();
            self.said_from = from;
            self.native_failed = true;
            return Err(Raised);
        }
        Ok(match out.tag {
            INT | HANDLE => Value::Int(out.bits.cast_signed()),
            NUM => narrow(f64::from_bits(out.bits)),
            LIST => list(out.bits as usize as Lists).map_or_else(
                || Value::text(""),
                |mut l| {
                    if from != Outside::No {
                        l.mark_items(from);
                    }
                    Value::Vec(l)
                },
            ),
            _ => Value::came(text(), from),
        })
    }

    fn system_run(&mut self, v: &[Value]) -> Got<Value> {
        match *v {
            [x] if self.is(x, Judged::Invocation) => self.run_invocation(x),
            [x, input] if self.is(x, Judged::Invocation) => self.run_reading(x, input),
            _ => self.fail("Error (RUN_TAKES_INVOCATION) : a run is asked of an invocation -- hCall.Run()"),
        }
    }

    fn shut_down(&mut self, v: &[Value]) -> Got<Value> {
        let code = match *v {
            [] => 0.0,
            [Value::Str(_) | Value::Vec(_) | Value::Obj(_) | Value::Nil(_) | Value::Ptr(_) | Value::Dll(_)] => return self.fail(BADPARAM),
            [x] => x.float().unwrap_or(0.0),
            _ => return self.fail("Bad parameters count, the function expect one parameter"),
        };
        if !(-2_147_483_648.0..=2_147_483_647.0).contains(&code) {
            return self.fail(BADRANGE);
        }
        self.flush();
        self.ends(code as i32);
    }
}

#[cfg(test)]
mod tests {
    use super::Handles;

    #[test]
    fn a_number_names_one_thing_once() {
        let mut h = Handles::default();
        assert_eq!(0.0, h.store(0));
        let a = h.store(16);
        assert_eq!((1.0, 2.0, 1.0), (a, h.store(32), h.store(16)));
        for bad in [0.0, 0.5, 1.5, -1.0, f64::NAN, f64::INFINITY, 1e300, 9_007_199_254_740_992.0, 3.0] {
            assert!(h.named(bad).is_none(), "{bad}");
        }
        assert_eq!(Some((0, 16)), h.live(a));
        h.retire(0);
        // the number names nothing from now on, and still was given
        assert!(h.live(a).is_none() && h.named(a).is_some());
        let again = h.store(48);
        assert!(again != a && h.live(a).is_none());
        assert_eq!(Some((0, 48)), h.live(again));
        for _ in 0..=super::TURNS {
            let n = h.store(48);
            assert!(n <= 9_007_199_254_740_991.0 && h.live(n).is_some());
            h.retire(0);
        }
    }
}
