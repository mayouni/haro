//! What haro keeps between runs, so that a program begins sooner: a program compiled whole, and a library compiled once for the programs whose
//! first statement loads it. A kept file says which haro wrote it and what each file it was made from was, and it is used when all of that is as
//! it was and every byte of it as it was written. Any doubt is a miss: the program is compiled, as it is without a kept file.
use crate::compile::spell::is_sep;
use crate::decimal::Dec;
use crate::hash::Quick;
use crate::op::{Instr, Op};
use crate::order::InOrder;
use crate::page::BROWSER;
use crate::plant::planted;
use std::fs;
use std::hash::Hasher;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

// ---- settings

/// whether a setting is on: written, and neither empty nor `0`
pub fn on(name: &str) -> bool {
    std::env::var_os(name).is_some_and(|v| !v.is_empty() && v != "0")
}

/// HARO_IMAGE: every use and every miss of a kept file says why
/// the way a program was made, for who asks (HARO_PATH)
pub fn path_taken(way: &str) {
    if on("HARO_PATH") {
        eprintln!("path: {way}");
    }
}

pub fn say(what: impl FnOnce() -> String) {
    static ON: OnceLock<bool> = OnceLock::new();
    if *ON.get_or_init(|| on("HARO_IMAGE")) {
        eprintln!("image: {}", what());
    }
}

/// whether programs are kept: a run that names its parser is read by it, and by no kept file
pub fn enabled() -> bool {
    !on("HARO_NOCACHE") && std::env::var_os("HARO_PARSER").is_none_or(|v| v.is_empty())
}

/// where what is kept stands; None when the machine names no such place
pub fn folder() -> Option<PathBuf> {
    let of = |name: &str| std::env::var_os(name).filter(|v| !v.is_empty()).map(PathBuf::from);
    of("HARO_CACHE").or_else(|| {
        let base = of(if cfg!(windows) { "LOCALAPPDATA" } else { "XDG_CACHE_HOME" }).or_else(|| Some(of("HOME")?.join(".cache")));
        Some(base?.join("haro").join("images"))
    })
}

/// The kept file of a source file: one for each place on the disk, whatever the way to it was.
pub fn path_for(source: &str, ending: &str) -> Option<PathBuf> {
    let real = real(source).unwrap_or_else(|| source.into());
    let real = if cfg!(windows) { real.replace('\\', "/").to_ascii_lowercase() } else { real };
    Some(folder()?.join(format!("{:016x}.{ending}", sum(real.as_bytes()))))
}

// ---- what a kept file was made from

pub fn sum(bytes: &[u8]) -> u64 {
    let mut q = Quick::default();
    q.write(bytes);
    q.finish()
}

/// A source file as it was: its place, its length and the sum of its bytes.
pub struct Stamp {
    pub path: String,
    pub len: u64,
    pub sum: u64,
}

/// the number of this process; a browser gives none
pub fn process() -> u32 {
    if BROWSER { 0 } else { std::process::id() }
}

/// Where a file really stands, through the links on the way to it. A browser follows none: there it stands where its words say, from the folder of now.
pub fn real(path: &str) -> Option<String> {
    if BROWSER {
        return Some(if planted("firstfolder") { format!("/{}", plain(path).join("/")) } else { absolute(path) });
    }
    fs::canonicalize(path).ok()?.into_os_string().into_string().ok()
}

/// the names a path goes through, without `.` and `..`; those that lead above a path that starts nowhere stay
fn plain(path: &str) -> Vec<&str> {
    let mut parts: Vec<&str> = vec![];
    for p in path.split(is_sep) {
        match p {
            "" | "." => {}
            ".." if parts.last().is_some_and(|p| *p != "..") => drop(parts.pop()),
            ".." if path.starts_with(is_sep) => {}
            p => parts.push(p),
        }
    }
    parts
}

/// A path from the root of its disk, without `.` and `..`: a program kept from one folder is found from any other. Nothing is opened for it,
/// since a program may be let into a file's folder and not into the one above.
pub fn absolute(path: &str) -> String {
    let whole = std::path::absolute(path).map_or_else(|_| path.into(), |p| p.to_string_lossy().into_owned());
    if cfg!(windows) {
        return whole;
    }
    format!("/{}", plain(&whole).join("/"))
}

impl Stamp {
    pub fn of(path: &str, bytes: &[u8]) -> Stamp {
        Stamp { path: absolute(path), len: bytes.len() as u64, sum: sum(bytes) }
    }

    /// whether the file is what it was; None when it is not there
    fn holds(&self, room: &mut Vec<u8>) -> Option<bool> {
        let mut f = fs::File::open(&self.path).ok()?;
        if f.metadata().ok()?.len() != self.len {
            return Some(false);
        }
        room.clear();
        f.read_to_end(room).ok()?;
        Some(sum(room) == self.sum || planted("stamp"))
    }
}

/// the length of this haro and when it was written, which no other build of it shares; a browser's haro has no file, and says its commit
fn this_haro() -> Option<(u64, u64)> {
    if BROWSER {
        return Some((0, sum(env!("HARO_COMMIT").as_bytes())));
    }
    let m = fs::metadata(std::env::current_exe().ok()?).ok()?;
    let at = m.modified().ok()?.duration_since(UNIX_EPOCH).ok()?;
    Some((m.len(), at.as_nanos() as u64))
}

// ---- the file: which haro wrote it, its stamps, and what is kept, the last two each after its length and its sum

const MAGIC: &[u8; 8] = b"HAROKEPT";

fn put_part(out: &mut Vec<u8>, part: &[u8]) {
    (part.len() as u64, sum(part)).put(out);
    out.extend_from_slice(part);
}

/// Write what is kept: beside its place first, so a run that reads it reads all of it or none.
pub fn write(path: &Path, stamps: &Vec<Stamp>, what: &[u8]) -> std::io::Result<()> {
    let (exe, mut out, mut first) = (this_haro().ok_or(std::io::ErrorKind::NotFound)?, MAGIC.to_vec(), vec![]);
    stamps.put(&mut first);
    exe.put(&mut out);
    put_part(&mut out, &first);
    put_part(&mut out, what);
    if let Some(dir) = path.parent() {
        fs::create_dir_all(dir)?;
    }
    let mut beside = path.as_os_str().to_owned();
    beside.push(format!(".{}.tmp", process()));
    let written = fs::File::create(&beside).and_then(|mut f| f.write_all(&out)).and_then(|()| fs::rename(&beside, path));
    if written.is_err() {
        let _ = fs::remove_file(&beside);
    }
    written
}

/// How a kept file is spoken of
pub enum Kind {
    Program,
    Library,
}

/// What a kept file holds, and what it was made from; None when it is not to be used.
pub fn read(path: &Path, kind: &Kind) -> Option<(Vec<Stamp>, Vec<u8>)> {
    let library = matches!(kind, Kind::Library);
    let Ok(mut f) = fs::File::open(path) else {
        say(|| format!("no {} at {}", if library { "prefix" } else { "image" }, path.display()));
        return None;
    };
    let mut left = f.metadata().ok()?.len();
    let mut take = |n: u64| {
        left = left.checked_sub(n)?;
        let mut b = Vec::with_capacity(n as usize);
        Read::take(&mut f, n).read_to_end(&mut b).ok()?;
        (b.len() as u64 == n).then_some(b)
    };
    let head = take(24)?;
    if !head.starts_with(MAGIC) {
        return None;
    }
    if <(u64, u64)>::take(&mut In(&head[8..])) != this_haro() && !planted("build") {
        say(|| if library { "prefix was written by another build".into() } else { "written by another build".into() });
        return None;
    }
    let mut part = || {
        let head = take(16)?;
        let (len, is) = <(u64, u64)>::take(&mut In(&head))?;
        take(len).filter(|b| sum(b) == is || planted("sum"))
    };
    let stamps = Vec::<Stamp>::take(&mut In(&part()?))?;
    let mut room = vec![];
    for s in &stamps {
        let holds = s.holds(&mut room);
        if holds != Some(true) {
            say(|| match (library, holds) {
                (false, _) => "a source file changed".into(),
                (true, None) => format!("prefix: {} is gone", s.path),
                (true, _) => format!("prefix: {} changed", s.path),
            });
            return None;
        }
    }
    Some((stamps, part()?))
}

// ---- how much is kept

const MOST_MB: u64 = 4096;

/// What a program's file adds may bring the folder over its size (HARO_CACHE_MB, 0 for none): the programs written first are then removed until
/// three quarters are left. A library is kept, and so is the file just written.
pub fn prune(just: &Path) {
    let most = std::env::var("HARO_CACHE_MB").ok().and_then(|v| v.trim_matches(' ').parse().ok()).unwrap_or(MOST_MB) << 20;
    if most == 0 {
        return;
    }
    let Some(all) = just.parent().and_then(|d| fs::read_dir(d).ok()) else { return };
    let mut programs = vec![];
    for f in all.flatten() {
        let Ok(m) = f.metadata() else { continue };
        let at = m.modified().unwrap_or(UNIX_EPOCH);
        match f.path().extension().and_then(|e| e.to_str()) {
            Some("haroi") => programs.push((at, m.len(), f.path())),
            // what a run that was stopped left behind
            Some("tmp") if SystemTime::now().duration_since(at).is_ok_and(|d| d > Duration::from_secs(3600)) => drop(fs::remove_file(f.path())),
            _ => {}
        }
    }
    let mut size: u64 = programs.iter().map(|p| p.1).sum();
    if size <= most || planted("prune") {
        return;
    }
    programs.ordered();
    for (_, len, path) in programs.iter().filter(|p| p.2 != just) {
        if size <= most / 4 * 3 {
            break;
        }
        if fs::remove_file(path).is_ok() {
            size -= len;
        }
    }
}

// ---- values as bytes

/// What is left to read. A text that is taken is a piece of it.
pub struct In<'t>(pub &'t [u8]);

impl<'t> In<'t> {
    pub fn bytes(&mut self, n: usize) -> Option<&'t [u8]> {
        let (taken, left) = self.0.split_at_checked(n)?;
        self.0 = left;
        Some(taken)
    }

    fn count(&mut self) -> Option<usize> {
        // nothing kept takes less than one byte, so a count past what is left is no count
        u32::take(self).map(|n| n as usize).filter(|&n| n <= self.0.len())
    }
}

/// What a kept file holds, as bytes and back.
pub trait Pack<'t>: Sized {
    fn put(&self, out: &mut Vec<u8>);
    fn take(from: &mut In<'t>) -> Option<Self>;
}

macro_rules! numbers {
    ($($t:ty)*) => {$(
        impl<'t> Pack<'t> for $t {
            #[inline]
            fn put(&self, out: &mut Vec<u8>) {
                out.extend_from_slice(&self.to_le_bytes());
            }

            #[inline]
            fn take(from: &mut In<'t>) -> Option<$t> {
                from.bytes(size_of::<$t>())?.try_into().ok().map(<$t>::from_le_bytes)
            }
        }
    )*};
}
numbers!(u8 u16 u32 u64 i32 i64 f64);

impl<'t> Pack<'t> for usize {
    fn put(&self, out: &mut Vec<u8>) {
        (*self as u64).put(out);
    }

    fn take(from: &mut In<'t>) -> Option<usize> {
        u64::take(from).and_then(|n| n.try_into().ok())
    }
}

impl<'t> Pack<'t> for bool {
    fn put(&self, out: &mut Vec<u8>) {
        out.push(u8::from(*self));
    }

    fn take(from: &mut In<'t>) -> Option<bool> {
        u8::take(from).map(|b| b != 0)
    }
}

impl<'t> Pack<'t> for Op {
    fn put(&self, out: &mut Vec<u8>) {
        out.push(*self as u8);
    }

    fn take(from: &mut In<'t>) -> Option<Op> {
        Op::ALL.get(usize::from(u8::take(from)?)).copied()
    }
}

impl<'t> Pack<'t> for &'t [u8] {
    fn put(&self, out: &mut Vec<u8>) {
        (self.len() as u32).put(out);
        out.extend_from_slice(self);
    }

    fn take(from: &mut In<'t>) -> Option<&'t [u8]> {
        let n = from.count()?;
        from.bytes(n)
    }
}

impl<'t> Pack<'t> for &'t str {
    fn put(&self, out: &mut Vec<u8>) {
        (self.len() as u32).put(out);
        out.extend_from_slice(self.as_bytes());
    }

    fn take(from: &mut In<'t>) -> Option<&'t str> {
        <&[u8] as Pack>::take(from).and_then(|t| std::str::from_utf8(t).ok())
    }
}

impl<'t> Pack<'t> for String {
    fn put(&self, out: &mut Vec<u8>) {
        (self.len() as u32).put(out);
        out.extend_from_slice(self.as_bytes());
    }

    fn take(from: &mut In<'t>) -> Option<String> {
        <&str>::take(from).map(str::to_string)
    }
}

impl<'t, T: Pack<'t>> Pack<'t> for Vec<T> {
    fn put(&self, out: &mut Vec<u8>) {
        (self.len() as u32).put(out);
        self.iter().for_each(|x| x.put(out));
    }

    fn take(from: &mut In<'t>) -> Option<Vec<T>> {
        let n = from.count()?;
        let mut all = Vec::with_capacity(n);
        for _ in 0..n {
            all.push(T::take(from)?);
        }
        Some(all)
    }
}

impl<'t, T: Pack<'t>> Pack<'t> for Option<T> {
    fn put(&self, out: &mut Vec<u8>) {
        self.is_some().put(out);
        self.iter().for_each(|x| x.put(out));
    }

    fn take(from: &mut In<'t>) -> Option<Option<T>> {
        Some(if bool::take(from)? { Some(T::take(from)?) } else { None })
    }
}

impl<'t, A: Pack<'t>, B: Pack<'t>> Pack<'t> for (A, B) {
    fn put(&self, out: &mut Vec<u8>) {
        self.0.put(out);
        self.1.put(out);
    }

    fn take(from: &mut In<'t>) -> Option<(A, B)> {
        Some((A::take(from)?, B::take(from)?))
    }
}

/// a structure kept field by field, in the order they are named here
macro_rules! pack {
    ($t:ty, $make:ident { $($field:ident),* } $(.. $rest:expr)?) => {
        impl<'t> $crate::kept::Pack<'t> for $t {
            fn put(&self, out: &mut Vec<u8>) {
                $($crate::kept::Pack::put(&self.$field, out);)*
            }

            fn take(from: &mut $crate::kept::In<'t>) -> Option<Self> {
                $(let $field = $crate::kept::Pack::take(from)?;)*
                Some($make { $($field,)* $(..$rest)? })
            }
        }
    };
}
pub(crate) use pack;

pack!(Stamp, Stamp { path, len, sum });
pack!(Instr, Instr { op, a, b, c, d });
pack!(Dec, Dec { s, c });

/// A list whose neighbours are most often equal: each value once, with how many times it stands in a row.
pub fn put_runs<'t, T: Pack<'t> + PartialEq + Copy>(all: &[T], out: &mut Vec<u8>) {
    all.chunk_by(|a, b| a == b).map(|r| (r.len() as u32, r[0])).collect::<Vec<_>>().put(out);
}

pub fn take_runs<'t, T: Pack<'t> + PartialEq + Copy>(from: &mut In<'t>) -> Option<Vec<T>> {
    let runs = Vec::<(u32, T)>::take(from)?;
    let mut all = Vec::with_capacity(runs.iter().map(|r| r.0 as usize).sum());
    for (n, x) in runs {
        all.resize(all.len() + n as usize, x);
    }
    Some(all)
}

/// the same, as a list kept with others
#[derive(Default)]
pub struct Runs<T>(pub Vec<T>);

impl<'t, T: Pack<'t> + PartialEq + Copy> Pack<'t> for Runs<T> {
    fn put(&self, out: &mut Vec<u8>) {
        put_runs(&self.0, out);
    }

    fn take(from: &mut In<'t>) -> Option<Runs<T>> {
        take_runs(from).map(Runs)
    }
}
