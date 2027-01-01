//! The built-ins of files that a program opens, and the pointers it holds.
use super::words::{BADPARAM, BADRANGE, NULLPTR};
use super::{Got, Machine};
use crate::builtin::Builtin as B;
use crate::c::{self, File};
use crate::memory;
use crate::number::EXACT;
use crate::page::{self, Came, Wait};
use crate::value::{Outside, Value};

const FILE: &str = "file";
const POSITION: &str = "filepos";

/// a position in a file, as large as any C runtime's
#[repr(C, align(16))]
struct Position([u8; 32]);

/// A file by its name: in Unicode where the system has a call for it, so any folder is reached
fn open(path: &[u8], mode: &[u8]) -> File {
    let null = std::ptr::null_mut();
    if path.is_empty() || mode.is_empty() {
        return null;
    }
    let (Some(p), Some(m)) = (c::text(path, 4096), c::text(mode, 64)) else { return null };
    #[cfg(windows)]
    if let (Ok(p), Ok(m), true) = (p.to_str(), m.to_str(), path.len() < 2048) {
        return c::open_wide(p, m);
    }
    // SAFETY: both texts end with 0
    unsafe { c::fopen(p.as_ptr(), m.as_ptr()) }
}

/// where what is read of a file came from
fn source(f: File) -> Outside {
    if f == c::standard(0) { Outside::Input } else { Outside::File }
}

impl Machine {
    /// a pointer that a program holds: what it points to, and its kind
    pub(super) fn new_pointer(&mut self, address: usize, kind: &'static str) -> Value {
        self.pointers.push((address, kind));
        Value::Ptr(self.pointers.len() as i64 - 1)
    }

    pub(super) fn pointer(&self, p: i64) -> usize {
        usize::try_from(p).ok().and_then(|p| self.pointers.get(p)).map_or(0, |p| p.0)
    }

    pub(super) fn pointer_kind(&self, p: i64) -> &'static str {
        usize::try_from(p).ok().and_then(|p| self.pointers.get(p)).map_or("", |p| p.1)
    }

    /// what a pointer of one kind points to; the program is told when it was closed, or is no such thing
    fn pointed(&mut self, v: Value, kind: &str) -> Got<File> {
        match v {
            Value::Ptr(p) if self.pointer_kind(p) == kind && self.pointer(p) != 0 => Ok(self.pointer(p) as File),
            Value::Ptr(_) => self.fail(NULLPTR),
            _ => self.bad(),
        }
    }

    fn new_file(&mut self, f: File) -> Value {
        self.new_pointer(f as usize, FILE)
    }

    // SAFETY of every call of the C runtime here: `pointed` gave a file that is open, texts end with 0, and a room is as large as is said
    #[inline(never)]
    pub(super) fn file_builtin(&mut self, b: B, [x, y, z]: [Value; 3]) -> Got<Value> {
        let int = |i: i32| Value::Int(i64::from(i));
        match b {
            B::stdinv | B::stdoutv | B::stderrv => {
                let i = [B::stdinv, B::stdoutv].iter().position(|s| *s == b).unwrap_or(2);
                let p = match self.standard[i] {
                    Some(p) => p,
                    None => self.new_file(c::standard(i as u32)),
                };
                self.standard[i] = Some(p);
                return Ok(p);
            }
            B::fopen => {
                let (Some(path), Some(mode)) = (x.bytes(), y.bytes()) else { return self.bad() };
                return Ok(self.new_file(open(path, mode)));
            }
            B::tempfile => return Ok(self.new_file(unsafe { c::tmpfile() })),
            B::freopen => {
                let (Some(path), Some(mode)) = (x.bytes(), y.bytes()) else { return self.bad() };
                let f = self.pointed(z, FILE)?;
                let (Some(p), Some(m)) = (c::text(path, 4096), c::text(mode, 64)) else { return self.bad() };
                return Ok(self.new_file(unsafe { c::freopen(p.as_ptr(), m.as_ptr(), f) }));
            }
            B::perror => {
                let Some(t) = x.bytes() else { return self.bad() };
                if let Some(t) = c::text(t, 4096) {
                    unsafe { c::perror(t.as_ptr()) };
                }
                return Ok(Value::text(""));
            }
            _ => {}
        }
        let f = self.pointed(x, FILE)?;
        let out = c::standard(1);
        Ok(match b {
            B::fclose => {
                let r = unsafe { c::fclose(f) };
                if let Value::Ptr(p) = x {
                    self.pointers[p as usize].0 = 0;
                }
                int(r)
            }
            B::fflush => {
                if f == out {
                    self.flush();
                }
                int(unsafe { c::fflush(f) })
            }
            B::fgetc if page::held() && f == c::standard(0) => match page::some(1, false) {
                Came::Text(t) => Value::came(t, Outside::Input),
                Came::Nothing => return self.wait(Wait::Line),
                Came::Ended => Value::Int(-1),
            },
            B::fgetc => match unsafe { c::fgetc(f) } {
                ch @ 0.. => self.letter_of(ch as u8, source(f)),
                _ => Value::Int(-1),
            },
            B::ftell => Value::Int(c::tell(f)),
            B::rewind => {
                unsafe { c::rewind(f) };
                Value::text("")
            }
            B::feof if f == c::standard(0) && (self.input_ended || page::held() && page::at_end()) => Value::Int(1),
            B::feof => int(unsafe { c::feof(f) }),
            B::ferror => int(unsafe { c::ferror(f) }),
            B::clearerr => {
                unsafe { c::clearerr(f) };
                Value::text("")
            }
            B::fgetpos => {
                // a position is held for as long as the program runs
                let at = Box::into_raw(Box::new(Position([0; 32])));
                match unsafe { c::fgetpos(f, at.cast()) } {
                    0 => self.new_pointer(at as usize, POSITION),
                    r => int(r),
                }
            }
            B::fsetpos => {
                let at = self.pointed(y, POSITION)?;
                int(unsafe { c::fsetpos(f, at) })
            }
            B::fwrite | B::fputc | B::fputs | B::ungetc => {
                let Some(t) = y.bytes() else { return self.bad() };
                if f == out {
                    self.flush();
                }
                let r = match b {
                    B::fwrite => Value::Int(unsafe { c::fwrite(t.as_ptr().cast(), 1, t.len(), f) } as i64),
                    B::fputs => {
                        let t = [t.split(|c| *c == 0).next().unwrap_or_default(), b"\0"].concat();
                        Value::Int(i64::from(unsafe { c::fputs(t.as_ptr().cast(), f) } >= 0))
                    }
                    _ => match t.first().map(|c| i32::from(*c)) {
                        None => Value::Int(0),
                        Some(c) => Value::Int(i64::from(unsafe { if b == B::fputc { c::fputc(c, f) } else { c::ungetc(c, f) } } >= 0)),
                    },
                };
                if f == out {
                    unsafe { c::fflush(f) };
                }
                r
            }
            B::fread | B::fgets => return self.read_part(b, f, y),
            B::fseek => {
                let (Some(by), Some(from), true) = (y.float(), z.float(), y.is_number() && z.is_number()) else { return self.bad() };
                if by.is_nan() || by.abs() > EXACT as f64 || !(0.0..=2.0).contains(&from) {
                    return self.fail(BADRANGE);
                }
                int(c::seek(f, by as i64, from as i32))
            }
            _ => return self.fail(BADPARAM),
        })
    }

    fn read_part(&mut self, b: B, f: File, n: Value) -> Got<Value> {
        let from = source(f);
        let Some(n) = n.float().filter(|_| n.is_number()) else { return self.bad() };
        if !(1.0..=2_147_483_647.0).contains(&n) {
            return self.fail("Buffer size must be >= 1");
        }
        let n = n as usize;
        if page::held() && f == c::standard(0) {
            // `FGets` reads one byte less than it is told, as C does
            let line = b == B::fgets;
            return match page::some(if line { n.max(2) - 1 } else { n }, line) {
                Came::Text(t) => Ok(Value::came(t, from)),
                Came::Nothing => self.wait(Wait::Line),
                Came::Ended => Ok(Value::Int(0)),
            };
        }
        let Some(mut room) = memory::room::<u8>(n + 1) else { return self.fail(BADRANGE) };
        if b == B::fread {
            // SAFETY: the room is larger than what is asked for, and as much of it as was written is read
            unsafe {
                let got = c::fread(room.as_mut_ptr().cast(), 1, n, f);
                room.set_len(got);
            }
        } else {
            room.resize(n + 1, 0);
            // SAFETY: as above
            if unsafe { c::fgets(room.as_mut_ptr().cast(), n as i32, f) }.is_null() {
                return Ok(Value::Int(0));
            }
            let end = room.iter().position(|c| *c == 0).unwrap_or(n);
            room.truncate(end);
        }
        if room.is_empty() && b == B::fread {
            return Ok(Value::Int(0));
        }
        room.shrink_to_fit();
        Ok(Value::came(room, from))
    }
}
