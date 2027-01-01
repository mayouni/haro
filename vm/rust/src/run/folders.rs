//! The built-ins of a path, a folder, the environment and the program's own place.
use super::command::as_text;
use super::words::{R35, vector};
use super::{Got, Machine};
use crate::plant::planted;
use crate::builtin::Builtin as B;
use crate::c;
use crate::value::{Outside, Value};
use crate::words;
use std::fs;
use std::io::Read;
use std::path::{MAIN_SEPARATOR, Path};

/// numbers for names that no other run of Haro draws at the same time: xoshiro256++, begun from one number by splitmix64
pub(super) struct Names([u64; 4]);

impl Names {
    pub fn new() -> Names {
        let seed = c::variable(c"HARO_TEMPNAME_SEED").and_then(|v| std::str::from_utf8(&v).ok()?.parse().ok());
        let mut seed: u64 = seed.unwrap_or_else(|| {
            let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_nanos() as u64);
            now ^ u64::from(crate::kept::process()).wrapping_mul(0x9e37_79b9_7f4a_7c15)
        });
        Names(std::array::from_fn(|_| {
            seed = seed.wrapping_add(0x9e37_79b9_7f4a_7c15);
            let mut z = seed;
            z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
            z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
            z ^ (z >> 31)
        }))
    }

    fn next(&mut self) -> u32 {
        let s = &mut self.0;
        let r = s[0].wrapping_add(s[3]).rotate_left(23).wrapping_add(s[0]);
        let t = s[1] << 17;
        s[2] ^= s[0];
        s[3] ^= s[1];
        s[1] ^= s[2];
        s[0] ^= s[3];
        s[2] ^= t;
        s[3] = s[3].rotate_left(45);
        r as u32
    }
}

fn shown(p: &Path) -> Value {
    Value::text(p.as_os_str().as_encoded_bytes())
}

impl Machine {
    #[inline(never)]
    pub(super) fn folder_builtin(&mut self, b: B, x: Value, y: Value) -> Got<Value> {
        match b {
            B::sysargv => return Ok(vector(self.args.iter().enumerate().map(|(i, a)| Value::came(a.as_bytes(), if i < 2 { Outside::No } else { Outside::Line })).collect())),
            B::filename => return Ok(Value::text(self.args.get(1).map_or("", |a| a))),
            B::currentdir => return Ok(std::env::current_dir().map_or_else(|_| Value::text(""), |p| shown(&p))),
            B::exefilename => return Ok(std::env::current_exe().map_or_else(|_| Value::text(""), |p| shown(&p))),
            B::exefolder => {
                let exe = std::env::current_exe().unwrap_or_default();
                let mut t = exe.parent().map_or_else(Vec::new, |p| p.as_os_str().as_encoded_bytes().to_vec());
                if !t.is_empty() {
                    t.push(MAIN_SEPARATOR as u8);
                }
                return Ok(Value::text(t));
            }
            B::tempname => return self.temporary_name(),
            _ => {}
        }
        let Some(t) = x.bytes() else { return self.bad() };
        if matches!(b, B::sysget | B::sysset | B::sysunset) {
            let name = c::text(t, 1024);
            let value = y.bytes();
            if b == B::sysget {
                return Ok(Value::came(name.and_then(|n| c::variable(&n)).unwrap_or_default(), Outside::Env));
            }
            let set = match (name, value) {
                (_, None) if b == B::sysset => return self.bad(),
                (Some(n), Some(v)) if b == B::sysset => c::text(v, 32768).is_some_and(|v| c::set_variable(&n, Some(&v))),
                (Some(n), _) => c::set_variable(&n, None),
                _ => false,
            };
            return Ok(Value::Int(i64::from(set)));
        }
        // a path that is no text names nothing
        let path = as_text(t);
        let there = path.as_deref().map(Path::new);
        // Windows opens the folder the program stands in for a path that is empty
        let folder = there.map(|p| if cfg!(windows) && p.as_os_str().is_empty() { Path::new(".") } else { p });
        let yes = |h: bool| Ok(Value::Int(i64::from(h)));
        let done = |r: Option<std::io::Result<()>>| Ok(Value::Int(if matches!(r, Some(Ok(()))) { 0 } else { -1 }));
        match b {
            B::fexists => yes(there.is_some_and(|p| fs::File::open(p).is_ok())),
            B::direxists => yes(folder.is_some_and(|p| fs::read_dir(p).is_ok())),
            B::getpathtype => Ok(Value::Int(match there.and_then(|p| fs::metadata(p).ok()) {
                Some(m) if m.is_file() => 1,
                Some(m) if m.is_dir() => 2,
                Some(_) => -1,
                None => 0,
            })),
            B::readf => {
                let Some(mut f) = there.and_then(|p| fs::File::open(p).ok()) else { return self.fail(R35) };
                let mut out = Vec::new();
                let _ = f.read_to_end(&mut out);
                Ok(Value::came(out, Outside::File))
            }
            B::writef => {
                let Some(what) = y.bytes() else { return self.bad() };
                let Some(mut f) = there.and_then(|p| fs::File::create(p).ok()) else { return self.fail(R35) };
                let _ = std::io::Write::write_all(&mut f, what);
                Ok(Value::text(""))
            }
            B::removefile => {
                let _ = there.map(fs::remove_file);
                Ok(Value::text(""))
            }
            B::rename => {
                let Some(to) = y.bytes() else { return self.bad() };
                let to = as_text(to);
                let free = to.as_ref().filter(|t| fs::metadata(t).is_err());
                done(there.zip(free).map(|(from, to)| fs::rename(from, to)))
            }
            B::chdir => {
                self.before_it_moves();
                done(there.map(std::env::set_current_dir))
            }
            B::makedir1 => match there.filter(|p| !p.as_os_str().is_empty()).map(fs::create_dir_all) {
                Some(Ok(())) => Ok(Value::text("")),
                _ => self.fail(words!["Error (FOLDER_NOT_MADE) : the folder `", t, "` could not be made"]),
            },
            _ => {
                let Some(d) = folder.and_then(|p| fs::read_dir(p).ok()) else { return self.fail("Error, Couldn't open the directory") };
                let row = |e: fs::DirEntry| {
                    let folder = e.file_type().is_ok_and(|t| t.is_dir());
                    vector(vec![Value::came(e.file_name().as_encoded_bytes(), Outside::Folder), Value::Int(i64::from(folder))])
                };
                Ok(vector(d.map_while(Result::ok).map(row).collect()))
            }
        }
    }

    /// `TempName`: a name that nothing has yet, in the system's folder for such files
    fn temporary_name(&mut self) -> Got<Value> {
        let of = |v| c::variable(v).filter(|v| !v.is_empty() && v.len() < 4096);
        let own = if cfg!(windows) { "." } else { "/tmp" };
        let dir = of(c"TEMP").or_else(|| of(c"TMP")).or_else(|| of(c"TMPDIR")).unwrap_or_else(|| own.into());
        let names = self.drawn.get_or_insert_with(Names::new);
        for _ in 0..100 {
            let name = words![dir, MAIN_SEPARATOR, "ringtemp", format!("{:08x}", names.next()).as_str()];
            let taken = as_text(&name).map(fs::metadata);
            if matches!(taken, Some(Err(e)) if e.kind() == std::io::ErrorKind::NotFound) || planted("taken") {
                return Ok(Value::text(name));
            }
        }
        self.fail(words!["Error (TEMPNAME_TAKEN) : the 100 names drawn in ", dir, " are all taken"])
    }
}
