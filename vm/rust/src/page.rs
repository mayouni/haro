//! Haro in a web page (D128). A browser gives a script its turn, and the script gives it back before a person can type or press anything. So where a
//! program waits -- `WebWait` for a form, `give` and `FGets` for a line -- the machine stops at the instruction that waits, this file keeps it, and
//! haro ends its turn, as WASI ends a program. The page shows what is to be shown or takes the line, and calls `haro_resume`: the program goes on at
//! the same instruction, which now finds what it waited for. Every turn after the first ends by returning, so a program may wait any number of times.
//!
//! A page starts no program. A declaration that a program loads is forged by another haro, which the page starts on the same files: this one
//! writes what is to be run and where the answer goes, ends its turn, and is started again when the answer is there.
//!
//! The page says it is there with HARO_PAGE. Under a host that answers nothing a wait ends at once, and a declaration is refused by name.
//! Three files of the page's folder are all that crosses:
//!   .haro/page.html   the page a program shows; the host takes it away
//!   .haro/form.txt    the form a visitor sent, as a browser writes one; haro takes it away
//!   .haro/start.txt   what is to be run: the file its answer goes to, then its arguments, one a line
use crate::c;
use crate::plant::planted;
use crate::run::Machine;
use std::cell::{Cell, RefCell};
use std::fs;
use std::io::{ErrorKind, Read};
use std::path::Path;
use std::sync::OnceLock;

/// whether this haro is one for a browser: it starts no program and no thread, opens no library, reads no `.ring` file, and has no file of its own
pub const BROWSER: bool = cfg!(target_os = "wasi");

const FOLDER: &str = ".haro";
const PAGE: &str = ".haro/page.html";
const FORM: &str = ".haro/form.txt";
const START: &str = ".haro/start.txt";

/// what a program waits for: the host knows them by these numbers
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Wait {
    Page = 1,
    Line = 2,
    Start = 3,
}

thread_local! {
    static WAITING: Cell<u32> = const { Cell::new(0) };
    static MACHINE: RefCell<Option<Box<Machine>>> = const { RefCell::new(None) };
    static INPUT: RefCell<Input> = const { RefCell::new(Input { had: Vec::new(), at: 0, ended: false }) };
}

/// whether the host is a page: it shows what a program shows, gives a line when one is typed, and starts what haro asks for
pub fn held() -> bool {
    static HELD: OnceLock<bool> = OnceLock::new();
    BROWSER && *HELD.get_or_init(|| std::env::var_os("HARO_PAGE").is_some_and(|v| !v.is_empty() && v != "0") || planted("anypage"))
}

// ---- a turn

/// The turn ends here. The host reads what is waited for once this has not returned.
fn end_turn(w: Wait) -> ! {
    WAITING.set(w as u32);
    #[cfg(target_os = "wasi")]
    {
        #[link(wasm_import_module = "wasi_snapshot_preview1")]
        unsafe extern "C" {
            fn proc_exit(code: u32) -> !;
        }
        // SAFETY: the host unwinds this module's calls and reads none of its memory; what must outlive the turn is in the cells above
        unsafe { proc_exit(0) }
    }
    #[cfg(not(target_os = "wasi"))]
    std::process::exit(0)
}

/// a program that has stopped to wait is kept, and the turn ends
pub fn kept(m: Box<Machine>, w: Wait) -> ! {
    // SAFETY: both are open from the program's beginning to its end
    unsafe {
        c::fflush(c::standard(1));
        c::fflush(c::standard(2));
    }
    MACHINE.set(Some(m));
    end_turn(w)
}

/// the program goes on, to its next wait or to its end
#[cfg(target_os = "wasi")]
#[unsafe(no_mangle)]
extern "C" fn haro_resume() {
    let Some(mut m) = MACHINE.take() else { return };
    WAITING.set(0);
    m.go_on();
    let Some(w) = m.waits() else { std::process::exit(0) };
    WAITING.set(w as u32);
    MACHINE.set(Some(m));
}

/// what this haro waits for; 0 when it waits for nothing
#[cfg(target_os = "wasi")]
#[unsafe(no_mangle)]
extern "C" fn haro_waiting() -> u32 {
    WAITING.get()
}

/// The host is asked to run haro with these arguments, to write what it prints in the file `answer`, and to start this program again.
pub fn start(args: &[&str], answer: &str) -> ! {
    let _ = fs::create_dir_all(FOLDER);
    let _ = fs::write(START, [&[answer], args].concat().join("\n"));
    end_turn(Wait::Start)
}

// ---- the page, and the form that comes back

pub fn show(page: &[u8]) {
    let _ = fs::create_dir_all(FOLDER);
    let _ = fs::write(PAGE, page);
}

pub fn form_here() -> bool {
    Path::new(FORM).exists()
}

/// the form a visitor sent, taken away
pub fn form() -> Option<Vec<u8>> {
    let mut body = fs::read(FORM).ok()?;
    if !planted("formleft") {
        let _ = fs::remove_file(FORM);
    }
    body.truncate(body.iter().rposition(|b| !matches!(b, b'\r' | b'\n')).map_or(0, |i| i + 1));
    Some(body)
}

// ---- what is typed

/// What the host gave and nothing has read yet. In a page every read of the standard input draws from here, so a short one leaves the rest of its line.
struct Input {
    had: Vec<u8>,
    at: usize,
    ended: bool,
}

pub enum Came {
    Text(Vec<u8>),
    /// nothing is there, and more may come
    Nothing,
    Ended,
}

impl Input {
    /// more of it, when the host has more now
    fn more(&mut self) -> Result<(), Came> {
        if self.ended {
            return Err(Came::Ended);
        }
        let mut part = [0; 4096];
        let n = match crate::run::console::input().read(&mut part) {
            Err(e) if e.kind() == ErrorKind::WouldBlock => return Err(Came::Nothing),
            n => n.unwrap_or(0),
        };
        if n == 0 {
            self.ended = true;
            return Err(Came::Ended);
        }
        self.had.drain(..std::mem::take(&mut self.at));
        self.had.extend_from_slice(&part[..n]);
        Ok(())
    }

    /// what `whole` says is there of the bytes that no one read; at the end of the input, all of them
    fn next(&mut self, whole: impl Fn(&[u8]) -> Option<usize>) -> Came {
        loop {
            let rest = &self.had[self.at..];
            if let Some(n) = whole(rest) {
                let t = rest[..n].to_vec();
                self.at += if planted("restlost") { rest.len() } else { n };
                return Came::Text(t);
            }
            match self.more() {
                Ok(()) => {}
                Err(Came::Ended) if self.at < self.had.len() => return Came::Text(self.had.split_off(self.at)),
                Err(c) => return c,
            }
        }
    }
}

fn end_of_line(t: &[u8]) -> Option<usize> {
    t.iter().position(|b| *b == b'\n').map(|i| i + 1)
}

/// `give`: a line, without its end
pub fn line() -> Came {
    match INPUT.with_borrow_mut(|i| i.next(end_of_line)) {
        Came::Text(mut t) => {
            t.pop_if(|b| *b == b'\n');
            t.pop_if(|b| *b == b'\r');
            Came::Text(t)
        }
        c => c,
    }
}

/// at most this many bytes, to the end of a line and no further when `one_line`
pub fn some(most: usize, one_line: bool) -> Came {
    let there = |t: &[u8]| end_of_line(&t[..t.len().min(most)]).filter(|_| one_line).or_else(|| (t.len() >= most).then_some(most));
    INPUT.with_borrow_mut(|i| i.next(there))
}

/// whether the input has ended and all of it was read
pub fn at_end() -> bool {
    INPUT.with_borrow(|i| i.ended && i.at == i.had.len() && !planted("goeson"))
}

/// Softanza's engine. A page opens no library, so the modules it may load are part of haro (vm/rust/tools/web_engine.py, the feature `engine`).
#[cfg(all(target_os = "wasi", feature = "engine"))]
pub mod engine {
    use std::ffi::c_void;

    unsafe extern "C" {
        fn haro_web_engine_names(len: *mut usize) -> *const u8;
        fn haro_web_engine_init(host: *const c_void, name: *const u8, len: usize) -> bool;
    }

    /// the modules it holds, one space between two
    pub fn names() -> &'static [u8] {
        let mut n = 0;
        // SAFETY: a text of the module's own, which lives as long as haro
        unsafe {
            let t = haro_web_engine_names(&raw mut n);
            std::slice::from_raw_parts(t, n)
        }
    }

    /// the module of this name gives its functions to the host; false when there is none
    pub fn load(host: *const c_void, name: &str) -> bool {
        // SAFETY: the host is the one of the interface that the modules are built for, and lives as long as haro
        unsafe { haro_web_engine_init(host, name.as_ptr(), name.len()) }
    }
}

#[cfg(not(all(target_os = "wasi", feature = "engine")))]
pub mod engine {
    use std::ffi::c_void;

    pub fn names() -> &'static [u8] {
        b""
    }

    pub fn load(_: *const c_void, _: &str) -> bool {
        false
    }
}

/// Rust asks the C library for a thread by these names, and the one of a page has none of them: no thread is started. `resident` compiles on the program's own.
#[cfg(target_os = "wasi")]
mod threads {
    use std::ffi::{c_int, c_void};
    const NOT_SUPPORTED: c_int = 58;

    #[unsafe(no_mangle)]
    extern "C" fn pthread_attr_init(_: *mut c_void) -> c_int {
        0
    }

    #[unsafe(no_mangle)]
    extern "C" fn pthread_attr_setstacksize(_: *mut c_void, _: usize) -> c_int {
        0
    }

    #[unsafe(no_mangle)]
    extern "C" fn pthread_attr_destroy(_: *mut c_void) -> c_int {
        0
    }

    #[unsafe(no_mangle)]
    extern "C" fn pthread_create(_: *mut c_void, _: *const c_void, _: *const c_void, _: *mut c_void) -> c_int {
        NOT_SUPPORTED
    }

    #[unsafe(no_mangle)]
    extern "C" fn pthread_detach(_: *mut c_void) -> c_int {
        0
    }
}
