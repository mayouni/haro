//! The console: a line the reader types, a key pressed, the window's size.
use super::{Got, Machine};
use super::words::vector;
use crate::builtin::Builtin as B;
use crate::page::{self, Came, Wait};
use crate::value::{Outside, Value};
use std::io::Read;
use std::mem::ManuallyDrop;

/// the standard input as a file: nothing is read before it is asked for, so a program it starts reads what follows
pub(crate) fn input() -> ManuallyDrop<std::fs::File> {
    #[cfg(windows)]
    {
        use std::os::windows::io::{AsRawHandle, FromRawHandle};
        // SAFETY: the process holds this handle until it ends, and `ManuallyDrop` never closes it
        ManuallyDrop::new(unsafe { std::fs::File::from_raw_handle(std::io::stdin().as_raw_handle()) })
    }
    #[cfg(not(windows))]
    {
        use std::os::fd::FromRawFd;
        // SAFETY: as above
        ManuallyDrop::new(unsafe { std::fs::File::from_raw_fd(0) })
    }
}

fn byte() -> Option<u8> {
    let mut one = [0];
    (input().read(&mut one).ok()? == 1).then_some(one[0])
}

#[cfg(windows)]
mod keys {
    use std::ffi::c_void;

    #[repr(C)]
    #[derive(Default)]
    struct Event {
        kind: u16,
        _pad: u16,
        down: i32,
        repeat: u16,
        key: u16,
        scan: u16,
        letter: u16,
        state: u32,
    }

    #[repr(C)]
    #[derive(Default)]
    struct Screen {
        size: [i16; 2],
        cursor: [i16; 2],
        colours: u16,
        /// left, top, right, bottom
        window: [i16; 4],
        most: [i16; 2],
    }

    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetStdHandle(which: u32) -> *mut c_void;
        fn GetConsoleMode(h: *mut c_void, mode: *mut u32) -> i32;
        fn SetConsoleMode(h: *mut c_void, mode: u32) -> i32;
        fn ReadConsoleInputW(h: *mut c_void, to: *mut Event, n: u32, read: *mut u32) -> i32;
        fn GetConsoleScreenBufferInfo(h: *mut c_void, to: *mut Screen) -> i32;
    }

    const IN: u32 = -10_i32 as u32;
    const OUT: u32 = -11_i32 as u32;
    /// lines, and the echo of what is typed
    const LINES: u32 = 2 | 4;
    /// the output's own sequences
    const SEQUENCES: u32 = 4;

    /// keys read one at a time; what the console's modes were, None when there is no console
    pub fn begin() -> Option<(u32, u32)> {
        let (mut i, mut o) = (0, 0);
        // SAFETY of every call here: a handle the system gave, and places of the size it writes
        unsafe {
            let (hi, ho) = (GetStdHandle(IN), GetStdHandle(OUT));
            if GetConsoleMode(ho, &raw mut o) == 0 || GetConsoleMode(hi, &raw mut i) == 0 || SetConsoleMode(ho, o | SEQUENCES) == 0 {
                return None;
            }
            if SetConsoleMode(hi, i & !LINES) == 0 {
                SetConsoleMode(ho, o);
                return None;
            }
        }
        Some((i, o))
    }

    pub fn end((i, o): (u32, u32)) {
        // SAFETY: as above
        unsafe {
            SetConsoleMode(GetStdHandle(OUT), o);
            SetConsoleMode(GetStdHandle(IN), i);
        }
    }

    pub fn size() -> [i64; 2] {
        let mut s = Screen::default();
        // SAFETY: as above
        if unsafe { GetConsoleScreenBufferInfo(GetStdHandle(OUT), &raw mut s) } == 0 {
            return [0, 0];
        }
        let [left, top, right, bottom] = s.window.map(i64::from);
        [right - left + 1, bottom - top + 1]
    }

    fn name(key: u16) -> Option<&'static str> {
        Some(match key {
            0x21 => "<pageup>",
            0x22 => "<pagedown>",
            0x23 => "<end>",
            0x24 => "<home>",
            0x25 => "<left>",
            0x26 => "<up>",
            0x27 => "<right>",
            0x28 => "<down>",
            0x2E => "<delete>",
            0x70..=0x7B => {
                ["<f1>", "<f2>", "<f3>", "<f4>", "<f5>", "<f6>", "<f7>", "<f8>", "<f9>", "<f10>", "<f11>", "<f12>"][usize::from(key - 0x70)]
            }
            _ => return None,
        })
    }

    pub fn next() -> Vec<u8> {
        loop {
            let (mut e, mut n) = (Event::default(), 0);
            // SAFETY: as above
            if unsafe { ReadConsoleInputW(GetStdHandle(IN), &raw mut e, 1, &raw mut n) } == 0 || n == 0 {
                return vec![];
            }
            if e.kind != 1 || e.down == 0 {
                continue;
            }
            match e.letter {
                0 => {
                    if let Some(n) = name(e.key) {
                        return n.into();
                    }
                }
                13 | 10 => return b"<enter>".to_vec(),
                27 => return b"<esc>".to_vec(),
                9 => return b"<tab>".to_vec(),
                8 => return b"<backspace>".to_vec(),
                c @ 1..=26 => return format!("<ctrl-{}>", char::from(b'a' + c as u8 - 1)).into(),
                28..=31 | 127 => {}
                c => {
                    if let Some(c) = char::from_u32(u32::from(c)) {
                        return c.to_string().into();
                    }
                }
            }
        }
    }
}

#[cfg(not(windows))]
mod keys {
    /// the terminal's own settings, kept while a program reads its keys: `struct termios`, larger than any system's
    #[repr(C, align(8))]
    struct Modes([u8; 256]);

    #[cfg(not(target_os = "wasi"))]
    unsafe extern "C" {
        fn tcgetattr(fd: i32, to: *mut Modes) -> i32;
        fn tcsetattr(fd: i32, when: i32, from: *const Modes) -> i32;
    }

    /// a page has no terminal, and says so as C does
    #[cfg(target_os = "wasi")]
    unsafe fn tcgetattr(_: i32, _: *mut Modes) -> i32 {
        -1
    }

    #[cfg(target_os = "wasi")]
    unsafe fn tcsetattr(_: i32, _: i32, _: *const Modes) -> i32 {
        -1
    }

    static KEPT: std::sync::Mutex<Option<Modes>> = std::sync::Mutex::new(None);

    pub fn begin() -> Option<(u32, u32)> {
        let mut m = Modes([0; 256]);
        // SAFETY: the room is larger than what is written
        if unsafe { tcgetattr(0, &raw mut m) } != 0 {
            return None;
        }
        let mut raw = Modes(m.0);
        // the local flags are the fourth word of Linux, and the fourth long of macOS; ECHO is 8 in both, ICANON 2 and 256
        if cfg!(target_os = "macos") {
            let f = u64::from_ne_bytes(raw.0[24..32].try_into().ok()?) & !(8 | 256);
            raw.0[24..32].copy_from_slice(&f.to_ne_bytes());
        } else {
            let f = u32::from_ne_bytes(raw.0[12..16].try_into().ok()?) & !(8 | 2);
            raw.0[12..16].copy_from_slice(&f.to_ne_bytes());
        }
        // SAFETY: as above
        if unsafe { tcsetattr(0, 0, &raw const raw) } != 0 {
            return None;
        }
        *KEPT.lock().ok()? = Some(m);
        Some((0, 0))
    }

    pub fn end(_: (u32, u32)) {
        if let Some(m) = KEPT.lock().ok().and_then(|mut k| k.take()) {
            // SAFETY: as above
            unsafe { tcsetattr(0, 0, &raw const m) };
        }
    }

    pub fn size() -> [i64; 2] {
        [0, 0]
    }

    pub fn next() -> Vec<u8> {
        match super::byte() {
            None => vec![],
            Some(13 | 10) => b"<enter>".to_vec(),
            Some(27) => b"<esc>".to_vec(),
            Some(9) => b"<tab>".to_vec(),
            Some(127 | 8) => b"<backspace>".to_vec(),
            Some(c) => vec![c],
        }
    }
}

impl Machine {
    pub(super) fn console_builtin(&mut self, b: B) -> Value {
        match b {
            B::tui_init => {
                let begun = keys::begin();
                self.console = begun.or(self.console);
                Value::Int(i64::from(begun.is_some()))
            }
            B::tui_size => vector(keys::size().map(Value::Int).to_vec()),
            B::tui_key if self.console.is_some() => Value::came(keys::next(), Outside::Input),
            B::tui_key => Value::came(byte().map_or_else(Vec::new, |b| vec![b]), Outside::Input),
            _ => {
                self.give_console_back();
                Value::Int(0)
            }
        }
    }

    pub(super) fn give_console_back(&mut self) {
        if let Some(modes) = self.console.take() {
            keys::end(modes);
        }
    }

    /// `give`: what was printed is shown, and one line is read, without its end
    pub(super) fn give_line(&mut self) -> Got<Vec<u8>> {
        self.flush();
        if page::held() {
            return match page::line() {
                Came::Text(t) => Ok(t),
                Came::Nothing => self.wait(Wait::Line),
                Came::Ended => {
                    self.input_ended = true;
                    Ok(vec![])
                }
            };
        }
        let mut line = Vec::new();
        loop {
            match byte() {
                None => {
                    self.input_ended = true;
                    break;
                }
                Some(b'\n') => break,
                Some(b) => line.push(b),
            }
        }
        if line.last() == Some(&b'\r') {
            line.pop();
        }
        Ok(line)
    }
}
