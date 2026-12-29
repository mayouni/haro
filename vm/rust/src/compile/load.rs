//! A program's files: its root, and every file a `load` names, each read once, in the order they are first named; and which statements of them
//! run when the program starts, in the order they run: a file's top level runs where its load stands.
use super::spell::is_sep;
use super::{Compiler, slot_of};
use crate::hash::Map;
use crate::keep::Keeper;
use crate::kind::K;
use crate::plan::{Choices, Fault, Insert, Marks, Who, file_byte};
use crate::plant::planted;
use crate::tree::Node;
use crate::{lift, parse, sugar};
use std::path::Path;

/// A file of a program.
#[derive(Clone, Copy)]
pub struct File<'t> {
    pub path: &'t str,
    /// how a report names it: the root as it was given, and any other file whole, with its load as it was written
    pub name: &'t str,
    /// read by Haro's rules
    pub haro: bool,
    pub root: Node<'t>,
    /// the file's own bytes; the tree's text may hold more
    pub written: &'t [u8],
    pub inserts: &'t [Insert],
    pub marks: Option<&'t Marks>,
    pub fault: Option<&'t Fault>,
}

impl<'t> File<'t> {
    /// A piece of the file's text as it was written, without what the reading put into it.
    pub fn as_written(&self, src: &'t [u8], t: &'t [u8]) -> &'t [u8] {
        let from = (t.as_ptr() as usize).wrapping_sub(src.as_ptr() as usize);
        if self.marks.is_none() || slot_of(src) != slot_of(self.root.src()) || from + t.len() > src.len() {
            return t;
        }
        let at = |b: usize| file_byte(self.inserts, b as u32) as usize;
        self.written.get(at(from)..at(from + t.len())).unwrap_or(t)
    }
}

/// Where a load that names no path of its own looks last.
#[derive(Clone, Default)]
pub struct Places {
    /// the folder this haro stands in
    pub exe: String,
    /// the folder of Haro's own libraries and of the forge
    pub home: Option<String>,
}

/// The line where a text or a comment begins that a `.ring` file never closes, and whether it is a text.
pub fn unclosed(src: &[u8]) -> Option<(bool, u32)> {
    let mut i = if src.starts_with(b"\xEF\xBB\xBF") { 3 } else { 0 };
    while i < src.len() {
        let (end, text): (&[u8], bool) = match src[i..] {
            [b'"' | b'\'' | b'`', ..] => (&src[i..=i], true),
            [b'#', ..] | [b'/', b'/', ..] => (b"\n", false),
            [b'/', b'*', ..] => (b"*/", false),
            _ => {
                i += 1;
                continue;
            }
        };
        let from = (i + if src[i] == b'/' { 2 } else { 1 }).min(src.len());
        match src[from..].windows(end.len()).position(|w| w == end) {
            Some(n) => i = from + n + end.len(),
            None if end == b"\n" => return None,
            None => return Some((text, src[..i].iter().filter(|&&b| b == b'\n').count() as u32 + 1)),
        }
    }
    None
}

pub struct Unit<'t> {
    pub files: Vec<File<'t>>,
    pub places: Places,
    /// the loads that found no file
    pub missing: u32,
}

/// What a file read becomes, kept as long as the program.
pub struct Held {
    tree: crate::tree::Tree,
    written: Vec<u8>,
    inserts: Vec<Insert>,
    marks: Option<Marks>,
    fault: Option<Fault>,
}

pub fn join(parts: &[&str]) -> String {
    let mut out = String::new();
    for p in parts.iter().filter(|p| !p.is_empty()) {
        match (out.is_empty() || out.ends_with(is_sep), p.starts_with(is_sep)) {
            (false, false) => {
                out.push(std::path::MAIN_SEPARATOR);
                out.push_str(p);
            }
            (true, true) if !out.is_empty() => out.push_str(&p[1..]),
            _ => out.push_str(p),
        }
    }
    out
}

/// the folder of a path, `.` for a name alone
pub fn folder(path: &str) -> &str {
    let trimmed = path.trim_end_matches(is_sep);
    match trimmed.rfind(is_sep) {
        // the root itself keeps its separator
        Some(0) => &path[..1],
        Some(i) if cfg!(windows) && i == 2 && path.as_bytes()[1] == b':' => &path[..3],
        Some(i) => &path[..i],
        None => ".",
    }
}

/// a path as two spellings of one place share it
pub fn key(path: &str) -> String {
    path.replace('\\', "/").to_ascii_lowercase()
}

/// the one name of a file that is there, whatever the way to it
pub fn same_file(path: &str) -> String {
    let real = std::fs::canonicalize(path).ok().and_then(|p| p.into_os_string().into_string().ok());
    key(real.as_deref().unwrap_or(path))
}

/// how a load writes its path: under this haro's folder, whole, or from the file that loads
enum Way {
    Rooted,
    Whole,
    Beside,
}

fn way(lit: &str) -> Way {
    let sep = |i: usize| lit[i..].starts_with(['/', '\\']);
    if sep(0) && !(lit.len() > 1 && lit.is_char_boundary(1) && sep(1)) {
        Way::Rooted
    } else if Path::new(lit).is_absolute() || (cfg!(windows) && sep(0)) {
        Way::Whole
    } else {
        Way::Beside
    }
}

impl Places {
    /// the paths a load may mean, in the order they are looked at
    fn candidates(&self, lit: &str, dir: &str, is_root: bool) -> Vec<String> {
        match way(lit) {
            Way::Rooted => vec![lit.into(), join(&[&self.exe, &lit[1..]]), join(&[&self.exe, "load", &lit[1..]])],
            Way::Whole => vec![lit.into()],
            Way::Beside => {
                let mut all = vec![join(&[dir, lit])];
                if is_root {
                    all.push(lit.into());
                }
                all.push(join(&[&self.exe, lit]));
                all.push(join(&[&self.exe, "load", lit]));
                all.extend(self.home.iter().map(|h| join(&[h, lit])));
                all
            }
        }
    }

    /// how a report names the file `path` that a load means: the folder it was found from, then what the load says
    pub fn name(&self, lit: &str, dir: &str, is_root: bool, path: &str) -> String {
        let sep = std::path::MAIN_SEPARATOR;
        let exe = &self.exe;
        match way(lit) {
            Way::Rooted if path == lit => lit.into(),
            Way::Rooted if path == join(&[exe, &lit[1..]]) => format!("{exe}{sep}{lit}"),
            Way::Whole => lit.into(),
            Way::Beside if path == join(&[dir, lit]) => {
                let whole = std::path::absolute(dir).unwrap_or_else(|_| dir.into());
                format!("{}{sep}{lit}", whole.to_string_lossy())
            }
            Way::Beside if is_root && path == lit => {
                let here = std::env::current_dir().unwrap_or_default();
                format!("{}{sep}{lit}", here.to_string_lossy())
            }
            Way::Beside if path == join(&[exe, lit]) => format!("{exe}{sep}{lit}"),
            Way::Rooted | Way::Beside => format!("{exe}{sep}load/{lit}"),
        }
    }

    /// The file a load names: the first candidate that is there, or the one that is reported as missing.
    pub fn resolve(&self, lit: &str, dir: &str, is_root: bool) -> String {
        let mut all = self.candidates(lit, dir, is_root);
        match all.iter().position(|c| Path::new(c).exists()) {
            Some(i) => all.swap_remove(i),
            None if matches!(way(lit), Way::Rooted) => all.swap_remove(2),
            None => all.swap_remove(0),
        }
    }
}

/// the path a `load` writes, without its quotes; None for a load that names nothing
pub fn path_of<'t>(load: Node<'t>) -> Option<&'t str> {
    let t = load.named_kid(0)?.text();
    let t = match t {
        [b'"' | b'\'' | b'`', inside @ .., _] => inside,
        _ => t,
    };
    std::str::from_utf8(t).ok().filter(|t| !t.is_empty())
}

fn is_definition(k: K) -> bool {
    matches!(k, K::FunctionDefinition | K::ClassDefinition)
}

/// every load outside the definitions, those inside blocks too, in the order they are written
pub fn loads<'t>(n: Node<'t>, out: &mut Vec<Node<'t>>) {
    for k in n.named_kids() {
        if k.is(K::LoadStatement) {
            out.push(k);
        } else if !is_definition(k.kind()) {
            loads(k, out);
        }
    }
}

fn read(path: &str, written: Vec<u8>, choices: &mut Choices, langs: &mut dyn FnMut(&[u8]) -> Vec<Vec<u8>>) -> Option<Held> {
    if lift::is_haro(path) && !sugar::is_declaration(&written) {
        let s = sugar::read(&written, &langs(&written), &mut |_, _| None);
        let r = parse::read(&s.text, Who::File(path), choices, &s.ofs, parse::Comments::NoOperand);
        return Some(Held { tree: r.tree, written, inserts: s.inserts, marks: Some(r.marks), fault: r.fault });
    }
    let l = lift::read(&written, &mut lift::Counts::default())?;
    Some(Held { tree: l.tree, written, inserts: l.inserts, marks: None, fault: None })
}

/// why a file was not read, in one word
fn why(e: &std::io::Error) -> &'static str {
    use std::io::ErrorKind as E;
    match e.kind() {
        E::NotFound => "FileNotFound",
        E::PermissionDenied if cfg!(windows) && e.raw_os_error() == Some(5) => "IsDir",
        E::PermissionDenied => "AccessDenied",
        E::IsADirectory => "IsDir",
        E::InvalidFilename => "BadPathName",
        E::InvalidInput => "BadPathName",
        E::OutOfMemory => "OutOfMemory",
        _ => "Unexpected",
    }
}

impl<'t> Unit<'t> {
    /// Read a program from its root. `held` keeps what is read, and `keep` the texts made for it.
    pub fn load(root: &str, places: Places, held: &'t Shelf, keep: &mut Keeper<'t>, choices: &mut Choices) -> Unit<'t> {
        let mut u = Unit { files: vec![], places, missing: 0 };
        let mut queue = vec![(root.to_string(), root.to_string())];
        let mut seen: Map<String, ()> = Map::default();
        let mut next = 0;
        while let Some((path, name)) = queue.get(next).cloned() {
            let is_root = next == 0;
            next += 1;
            if seen.insert(same_file(&path), ()).is_some() {
                continue;
            }
            let dir = folder(&path).to_string();
            let mut langs = |src: &[u8]| {
                let declared = |f: &[u8]| {
                    let d = std::fs::read(u.places.resolve(std::str::from_utf8(f).ok()?, &dir, is_root)).ok()?;
                    sugar::declared_language(&d).filter(|_| sugar::is_declaration(&d)).map(<[u8]>::to_vec)
                };
                sugar::loads(src).filter(|f| f.ends_with(b".haro")).filter_map(declared).collect()
            };
            let h = std::fs::read(&path).map(|t| read(&path, t, choices, &mut langs));
            let h = match h {
                Ok(Some(h)) => h,
                failed => {
                    eprintln!("note: could not read {path} ({})", failed.err().map_or("Unexpected", |e| why(&e)));
                    u.missing += 1;
                    continue;
                }
            };
            let h = held.put(h);
            let mut text = |t: String| std::str::from_utf8(keep.text(t)).unwrap_or_default();
            let (path, name) = (text(path), text(name));
            let f = File {
                path,
                name,
                haro: lift::is_haro(path),
                root: h.tree.root(),
                written: &h.written,
                inserts: &h.inserts,
                marks: h.marks.as_ref(),
                fault: h.fault.as_ref(),
            };
            let mut named = vec![];
            loads(f.root, &mut named);
            for lit in named.into_iter().filter_map(path_of) {
                let path = u.places.resolve(lit, &dir, is_root);
                let name = u.places.name(lit, &dir, is_root, &path);
                queue.push((path, name));
            }
            u.files.push(f);
        }
        u
    }
}

/// The files of a program, each read once and kept.
#[derive(Default)]
pub struct Shelf {
    first: std::cell::OnceCell<Box<(Held, Shelf)>>,
}

impl Shelf {
    fn put(&self, h: Held) -> &Held {
        let mut at = self;
        while let Some(x) = at.first.get() {
            at = &x.1;
        }
        &at.first.get_or_init(|| Box::new((h, Shelf::default()))).0
    }
}

impl<'t> Compiler<'t> {
    /// The file a load of file `from` names, among the program's.
    fn load_target(&self, from: usize, load: Node<'t>) -> Option<usize> {
        let lit = path_of(load)?;
        for c in self.places.candidates(lit, folder(self.files[from].path), from == 0) {
            if let Some(&i) = self.file_keys.get(&key(&c)) {
                return Some(i);
            }
        }
        if !matches!(way(lit), Way::Beside) {
            return None;
        }
        // the program named the file by another way round
        let want = key(lit);
        self.files.iter().position(|f| key(f.path).strip_suffix(&want).is_some_and(|before| before.is_empty() || before.ends_with('/')))
    }

    /// The statements file `f` runs, those of the files it loads where their loads stand. A `.ring` file runs what stands before its first
    /// definition.
    fn splice(&self, f: usize, out: &mut Vec<Node<'t>>, visited: &mut [bool]) {
        if std::mem::replace(&mut visited[f], true) {
            return;
        }
        let mut seen_def = false;
        for ch in self.files[f].root.named_kids() {
            match ch.kind() {
                K::FunctionDefinition | K::ClassDefinition => seen_def = !self.files[f].haro,
                K::Comment => {}
                K::LoadStatement => {
                    if let Some(t) = self.load_target(f, ch)
                        && !planted("splice")
                    {
                        self.splice(t, out, visited);
                    }
                }
                _ if !seen_def => out.push(ch),
                _ => {}
            }
        }
    }

    /// the files that are loaded from inside a statement alone
    fn nested_loads(&self, f: usize, n: Node<'t>, visited: &[bool], nested: &mut [bool]) {
        let mut found = vec![];
        loads(n, &mut found);
        for l in found {
            if let Some(t) = self.load_target(f, l)
                && !visited[t]
            {
                nested[t] = true;
            }
        }
    }

    /// What the program runs, in order: the statements of the files from `start` on. What a file loaded inside a statement runs is kept beside,
    /// for the statement to run where its load stands.
    pub fn splice_main(&mut self, start: usize) {
        let Some(main) = self.main_fn else { return };
        let count = self.files.len();
        if count <= start {
            return;
        }
        let mut visited: Vec<bool> = (0..count).map(|i| i < start).collect();
        let mut out = vec![];
        self.splice(start, &mut out, &mut visited);
        let mut nested = vec![false; count];
        for f in start..count {
            let mut seen_def = false;
            for ch in self.files[f].root.named_kids() {
                if is_definition(ch.kind()) {
                    seen_def |= !self.files[f].haro;
                } else if !seen_def && !ch.is(K::LoadStatement) {
                    self.nested_loads(f, ch, &visited, &mut nested);
                }
            }
        }
        self.nested_stmts.clear();
        self.nested_skip.clear();
        for f in 0..count {
            if visited[f] || !nested[f] {
                continue;
            }
            let from = out.len();
            self.splice(f, &mut out, &mut visited);
            self.nested_skip.extend(out[from..].iter().map(|&s| (super::place(s), ())));
            self.nested_stmts.insert(f as u16, out[from..].into());
        }
        for f in 0..count {
            self.splice(f, &mut out, &mut visited);
        }
        self.funcs[main as usize].stmts = out;
    }

    /// the statements of a file loaded inside a statement
    pub fn nested_of(&self, load: Node<'t>) -> Option<std::rc::Rc<[Node<'t>]>> {
        let from = self.file_of(load.src())? as usize;
        self.nested_stmts.get(&(self.load_target(from, load)? as u16)).cloned()
    }

    pub fn index_files(&mut self) {
        for (i, f) in self.files.iter().enumerate() {
            self.file_keys.entry(key(f.path)).or_insert(i);
            self.file_slots.entry(slot_of(f.root.src())).or_insert(i as u16);
        }
    }
}
