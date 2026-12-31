//! The C runtime of the machine Haro runs on: its files, its clock and dates, its random numbers and its mathematics. A program's answers
//! come from there, and from nowhere else, so two builds of Haro on one machine answer the same.
use std::ffi::{CStr, CString, c_char, c_double, c_int, c_uint, c_void};

/// an open file of the C runtime
pub type File = *mut c_void;

/// what each system's date holds after its nine numbers: the distance from UTC, and the zone's name
type Rest = [usize; if cfg!(target_os = "wasi") { 3 } else { 2 }];

/// a date and a time of day, in the C runtime's own terms
#[repr(C)]
#[derive(Clone, Copy, Debug, Default)]
pub struct Date {
    pub sec: c_int,
    pub min: c_int,
    pub hour: c_int,
    /// from 1
    pub day: c_int,
    /// from 0
    pub month: c_int,
    /// from 1900
    pub year: c_int,
    pub weekday: c_int,
    pub yearday: c_int,
    /// whether summer time holds; below 0 when it is not known
    pub summer: c_int,
    pub rest: Rest,
}

unsafe extern "C" {
    pub fn fopen(path: *const c_char, mode: *const c_char) -> File;
    pub fn fclose(f: File) -> c_int;
    pub fn fflush(f: File) -> c_int;
    pub fn fwrite(p: *const c_void, size: usize, n: usize, f: File) -> usize;
    pub fn fread(p: *mut c_void, size: usize, n: usize, f: File) -> usize;
    pub fn fgetc(f: File) -> c_int;
    pub fn fputc(c: c_int, f: File) -> c_int;
    pub fn fputs(t: *const c_char, f: File) -> c_int;
    pub fn fgets(t: *mut c_char, n: c_int, f: File) -> *mut c_char;
    pub fn rewind(f: File);
    pub fn feof(f: File) -> c_int;
    pub fn ferror(f: File) -> c_int;
    pub fn clearerr(f: File);
    pub fn ungetc(c: c_int, f: File) -> c_int;
    pub fn freopen(path: *const c_char, mode: *const c_char, f: File) -> File;
    pub fn perror(t: *const c_char);
    pub fn fgetpos(f: File, at: *mut c_void) -> c_int;
    pub fn fsetpos(f: File, at: *const c_void) -> c_int;

    pub fn rand() -> c_int;
    pub fn srand(seed: c_uint);
    #[cfg(not(target_os = "wasi"))]
    pub fn system(command: *const c_char) -> c_int;
    #[cfg(not(target_os = "wasi"))]
    pub fn tmpfile() -> File;
    fn getenv(name: *const c_char) -> *const c_char;
    fn strftime(out: *mut c_char, room: usize, form: *const c_char, d: *const Date) -> usize;

    pub fn sin(x: c_double) -> c_double;
    pub fn cos(x: c_double) -> c_double;
    pub fn tan(x: c_double) -> c_double;
    pub fn asin(x: c_double) -> c_double;
    pub fn acos(x: c_double) -> c_double;
    pub fn atan(x: c_double) -> c_double;
    pub fn atan2(y: c_double, x: c_double) -> c_double;
    pub fn sinh(x: c_double) -> c_double;
    pub fn cosh(x: c_double) -> c_double;
    pub fn tanh(x: c_double) -> c_double;
    pub fn log(x: c_double) -> c_double;
    pub fn log10(x: c_double) -> c_double;
    pub fn exp(x: c_double) -> c_double;
    pub fn pow(x: c_double, y: c_double) -> c_double;
}

/// WASI starts no command and has no place for a file without a name
#[cfg(target_os = "wasi")]
mod absent {
    use super::{File, c_char, c_int};

    pub unsafe fn system(_: *const c_char) -> c_int {
        -1
    }

    pub unsafe fn tmpfile() -> File {
        std::ptr::null_mut()
    }
}

#[cfg(target_os = "wasi")]
pub use absent::*;

#[cfg(windows)]
mod own {
    use super::{CStr, CString, Date, File, c_char, c_int};

    unsafe extern "C" {
        fn _fseeki64(f: File, by: i64, from: c_int) -> c_int;
        fn _ftelli64(f: File) -> i64;
        fn _wfopen(path: *const u16, mode: *const u16) -> File;
        fn _popen(command: *const c_char, mode: *const c_char) -> File;
        fn _pclose(f: File) -> c_int;
        fn _putenv_s(name: *const c_char, value: *const c_char) -> c_int;
        fn __acrt_iob_func(i: u32) -> File;
        fn _time64(t: *mut i64) -> i64;
        fn _localtime64(t: *const i64) -> *const Date;
        fn _mktime64(d: *mut Date) -> i64;
        fn clock() -> std::ffi::c_long;
    }

    /// how many steps of its clock a second has
    pub const CLOCKS: i64 = 1000;

    pub fn seek(f: File, by: i64, from: c_int) -> c_int {
        // SAFETY: an open file, as every function here asks
        unsafe { _fseeki64(f, by, from) }
    }

    pub fn tell(f: File) -> i64 {
        // SAFETY: as above
        unsafe { _ftelli64(f) }
    }

    /// a file by its name in Unicode; None for a name that is no text
    pub fn open_wide(path: &str, mode: &str) -> File {
        let wide = |t: &str| t.encode_utf16().chain([0]).collect::<Vec<u16>>();
        // SAFETY: both texts end with 0
        unsafe { _wfopen(wide(path).as_ptr(), wide(mode).as_ptr()) }
    }

    pub fn open_command(command: &CStr) -> File {
        // SAFETY: both texts end with 0
        unsafe { _popen(command.as_ptr(), c"rb".as_ptr()) }
    }

    pub fn close_command(f: File) -> c_int {
        // SAFETY: a file that `open_command` gave
        unsafe { _pclose(f) }
    }

    /// an empty value takes the variable away
    pub fn set_variable(name: &CStr, value: Option<&CString>) -> bool {
        // SAFETY: both texts end with 0, and the program runs on one thread
        unsafe { _putenv_s(name.as_ptr(), value.map_or(c"".as_ptr(), |v| v.as_ptr())) == 0 }
    }

    pub fn standard(i: u32) -> File {
        // SAFETY: 0, 1 and 2 are there from the program's beginning to its end
        unsafe { __acrt_iob_func(i) }
    }

    pub fn now() -> i64 {
        // SAFETY: no place to write it is given
        unsafe { _time64(std::ptr::null_mut()) }
    }

    pub fn local(t: i64) -> Option<Date> {
        // SAFETY: the C runtime answers a date of its own, or null
        unsafe { _localtime64(&raw const t).cast::<[c_int; 9]>().as_ref().map(|d| Date::of(*d)) }
    }

    pub fn seconds(d: &mut Date) -> i64 {
        // SAFETY: a date in the C runtime's terms
        unsafe { _mktime64(d) }
    }

    pub fn ticks() -> i64 {
        // SAFETY: it asks nothing
        i64::from(unsafe { clock() })
    }
}

#[cfg(not(windows))]
mod own {
    use super::{CStr, CString, Date, File, c_char, c_int};

    unsafe extern "C" {
        fn fseeko(f: File, by: i64, from: c_int) -> c_int;
        fn ftello(f: File) -> i64;
        #[cfg(not(target_os = "wasi"))]
        fn popen(command: *const c_char, mode: *const c_char) -> File;
        #[cfg(not(target_os = "wasi"))]
        fn pclose(f: File) -> c_int;
        fn setenv(name: *const c_char, value: *const c_char, over: c_int) -> c_int;
        fn unsetenv(name: *const c_char) -> c_int;
        fn time(t: *mut i64) -> i64;
        fn localtime(t: *const i64) -> *const Date;
        fn mktime(d: *mut Date) -> i64;
        #[cfg(not(target_os = "wasi"))]
        fn clock() -> std::ffi::c_long;
        #[cfg(target_os = "wasi")]
        fn clock() -> i64;
        #[cfg(not(target_os = "macos"))]
        static stdin: File;
        #[cfg(not(target_os = "macos"))]
        static stdout: File;
        #[cfg(not(target_os = "macos"))]
        static stderr: File;
        #[cfg(target_os = "macos")]
        #[link_name = "__stdinp"]
        static stdin: File;
        #[cfg(target_os = "macos")]
        #[link_name = "__stdoutp"]
        static stdout: File;
        #[cfg(target_os = "macos")]
        #[link_name = "__stderrp"]
        static stderr: File;
    }

    pub const CLOCKS: i64 = if cfg!(target_os = "wasi") { 1_000_000_000 } else { 1_000_000 };

    // SAFETY of all of these: as their sisters of Windows
    pub fn seek(f: File, by: i64, from: c_int) -> c_int {
        unsafe { fseeko(f, by, from) }
    }

    pub fn tell(f: File) -> i64 {
        unsafe { ftello(f) }
    }

    #[cfg(not(target_os = "wasi"))]
    pub fn open_command(command: &CStr) -> File {
        unsafe { popen(command.as_ptr(), c"r".as_ptr()) }
    }

    #[cfg(not(target_os = "wasi"))]
    pub fn close_command(f: File) -> c_int {
        unsafe { pclose(f) }
    }

    #[cfg(target_os = "wasi")]
    pub fn open_command(_: &CStr) -> File {
        std::ptr::null_mut()
    }

    #[cfg(target_os = "wasi")]
    pub fn close_command(_: File) -> c_int {
        -1
    }

    /// WASI has no time zone: the page gives the person's distance from UTC, in minutes to the east
    fn east() -> i64 {
        let minutes = if cfg!(target_os = "wasi") { super::variable_number(c"HARO_UTC_OFFSET") } else { None };
        minutes.filter(|m| m.abs() <= 14 * 60).unwrap_or(0) * 60
    }

    pub fn set_variable(name: &CStr, value: Option<&CString>) -> bool {
        unsafe { value.map_or_else(|| unsetenv(name.as_ptr()), |v| setenv(name.as_ptr(), v.as_ptr(), 1)) == 0 }
    }

    pub fn standard(i: u32) -> File {
        unsafe { [stdin, stdout, stderr][i as usize] }
    }

    pub fn now() -> i64 {
        unsafe { time(std::ptr::null_mut()) }
    }

    pub fn local(t: i64) -> Option<Date> {
        let t = t + east();
        unsafe { localtime(&raw const t).as_ref().copied() }
    }

    pub fn seconds(d: &mut Date) -> i64 {
        unsafe { mktime(d) - east() }
    }

    pub fn ticks() -> i64 {
        #[allow(clippy::useless_conversion, reason = "it is an i64 already on some of the systems")]
        i64::from(unsafe { clock() })
    }
}

pub use own::*;

impl Date {
    /// the nine numbers every C runtime begins a date with
    #[cfg(windows)]
    fn of(d: [c_int; 9]) -> Date {
        let [sec, min, hour, day, month, year, weekday, yearday, summer] = d;
        Date { sec, min, hour, day, month, year, weekday, yearday, summer, rest: Rest::default() }
    }

    /// the date written in one of `strftime`'s forms
    pub fn text(&self, form: &CStr) -> Vec<u8> {
        let mut out = vec![0_u8; 128];
        // SAFETY: it writes no more than the room it is told of
        let n = unsafe { strftime(out.as_mut_ptr().cast(), out.len(), form.as_ptr(), self) };
        out.truncate(n);
        out
    }
}

/// a variable of the environment, as the C runtime holds it
pub fn variable(name: &CStr) -> Option<Vec<u8>> {
    // SAFETY: the answer is null or a text that ends with 0; it is copied before anything can change it
    unsafe {
        let p = getenv(name.as_ptr());
        (!p.is_null()).then(|| CStr::from_ptr(p).to_bytes().to_vec())
    }
}

/// a whole number that a variable holds
pub fn variable_number(name: &CStr) -> Option<i64> {
    variable(name).and_then(|v| crate::compile::konst::int(&v))
}

/// a text as C reads one; None for one that is too long, or holds a 0
pub fn text(t: &[u8], room: usize) -> Option<CString> {
    if t.len() < room { CString::new(t).ok() } else { None }
}
