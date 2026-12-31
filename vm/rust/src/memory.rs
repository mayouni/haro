//! The program's memory comes from mimalloc, as the Zig program's does: a program makes and drops millions of small values.
//! When the machine gives no more, haro says so and ends with 1: a run that is cut short never reads as one that ended.
use crate::run::say::stream;
use std::alloc::{GlobalAlloc, Layout};
use std::cell::Cell;
use std::io::Write;
use std::sync::atomic::{AtomicBool, AtomicPtr, AtomicU8, Ordering::Relaxed};

/// what haro was doing, for its words when no memory is left
#[derive(Clone, Copy)]
pub enum Doing {
    Compiling,
    Checking,
    Running,
}

static NOW: AtomicU8 = AtomicU8::new(Doing::Compiling as u8);
/// what the program that runs printed, and what is not written yet
static PRINTED: AtomicPtr<Vec<u8>> = AtomicPtr::new(std::ptr::null_mut());

/// a file that joins the program compiles while it runs
static BESIDE: AtomicBool = AtomicBool::new(false);

thread_local! {
    /// whether the program runs on this thread
    static RUNS: Cell<bool> = const { Cell::new(false) };
    /// whether the caller can go on without the memory it asks for
    static ASKED: Cell<bool> = const { Cell::new(false) };
}

pub fn now(doing: Doing) {
    NOW.store(doing as u8, Relaxed);
}

/// Where a run holds what it printed. The place is read when no memory is left, so it stands there until haro ends.
pub fn printed(out: &Vec<u8>) {
    PRINTED.store(std::ptr::from_ref(out).cast_mut(), Relaxed);
    RUNS.set(true);
}

/// The compiler works on its thread while the program runs on its own, or has ended.
pub fn beside(yes: bool) {
    BESIDE.store(yes, Relaxed);
}

/// A list with room for `n`, or None when the machine does not give it: for a size that a program names.
pub fn room<T>(n: usize) -> Option<Vec<T>> {
    let mut v = Vec::new();
    let was = ASKED.replace(true);
    let given = v.try_reserve_exact(n).is_ok();
    ASKED.set(was);
    given.then_some(v)
}

/// a block that was asked for, or the end of this haro
fn given(p: *mut u8, bytes: usize) -> *mut u8 {
    if p.is_null() && !ASKED.get() {
        none_left(bytes);
    }
    p
}

#[cold]
fn none_left(bytes: usize) -> ! {
    // nothing here asks for memory
    ASKED.set(true);
    // SAFETY: the program's own thread asks for memory, or waits for the one that does, so nothing is writing the list now
    if let Some(out) = unsafe { PRINTED.load(Relaxed).as_ref() }
        && (RUNS.get() || !BESIDE.load(Relaxed))
    {
        let _ = stream(false).write_all(out);
    }
    let mut to = std::io::stderr();
    let _ = match NOW.load(Relaxed) {
        x if x == Doing::Compiling as u8 => writeln!(to, "compile failed: OutOfMemory"),
        x if x == Doing::Checking as u8 => {
            writeln!(to, "haro check: OutOfMemory -- the compiler stopped before the unit's end, so what it refuses is not listed")
        }
        _ => writeln!(to, "out of memory: the program needs {bytes} bytes more, and this machine does not give them"),
    };
    std::process::exit(1)
}

unsafe extern "C" {
    fn mi_malloc_aligned(size: usize, alignment: usize) -> *mut u8;
    fn mi_zalloc_aligned(size: usize, alignment: usize) -> *mut u8;
    fn mi_realloc_aligned(p: *mut u8, newsize: usize, alignment: usize) -> *mut u8;
    fn mi_free(p: *mut u8);
    fn mi_collect(force: bool);
}

/// What was freed goes back to the machine: a compile of the whole library frees hundreds of megabytes, and the program that then runs, for
/// a minute or for a week, would hold them.
pub fn give_back() {
    // SAFETY: mimalloc looks through its own free pages, at any time and from any thread
    unsafe { mi_collect(true) }
}

struct Mimalloc;

// SAFETY: mimalloc answers a block of the size and the alignment asked or null, and frees what it gave, from any thread.
unsafe impl GlobalAlloc for Mimalloc {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        given(unsafe { mi_malloc_aligned(l.size(), l.align()) }, l.size())
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        given(unsafe { mi_zalloc_aligned(l.size(), l.align()) }, l.size())
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, new_size: usize) -> *mut u8 {
        given(unsafe { mi_realloc_aligned(p, new_size, l.align()) }, new_size)
    }
    unsafe fn dealloc(&self, p: *mut u8, _: Layout) {
        unsafe { mi_free(p) }
    }
}

#[global_allocator]
static MEMORY: Mimalloc = Mimalloc;
