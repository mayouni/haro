//! The program's memory comes from mimalloc, as the Zig program's does: a program makes and drops millions of small values.
use std::alloc::{GlobalAlloc, Layout};

unsafe extern "C" {
    fn mi_malloc_aligned(size: usize, alignment: usize) -> *mut u8;
    fn mi_zalloc_aligned(size: usize, alignment: usize) -> *mut u8;
    fn mi_realloc_aligned(p: *mut u8, newsize: usize, alignment: usize) -> *mut u8;
    fn mi_free(p: *mut u8);
}

struct Mimalloc;

// SAFETY: mimalloc answers a block of the size and the alignment asked or null, and frees what it gave, from any thread.
unsafe impl GlobalAlloc for Mimalloc {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        unsafe { mi_malloc_aligned(l.size(), l.align()) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        unsafe { mi_zalloc_aligned(l.size(), l.align()) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, new_size: usize) -> *mut u8 {
        unsafe { mi_realloc_aligned(p, new_size, l.align()) }
    }
    unsafe fn dealloc(&self, p: *mut u8, _: Layout) {
        unsafe { mi_free(p) }
    }
}

#[global_allocator]
static MEMORY: Mimalloc = Mimalloc;
