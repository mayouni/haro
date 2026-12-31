//! What a run refuses before a program's first statement: a load that names no file, a text or a comment that nothing closes in a `.ring` file,
//! and a file that no line of the program names and that another runtime would read.
use crate::compile::load::{File, Unit, folder, join, loads, path_of, same_file, unclosed};
use crate::kind::K;
use crate::plant::planted;
use crate::tree::Node;
use crate::words;
use std::collections::{HashMap, HashSet};
use std::path::Path;

fn beside(dir: &str, name: &str) -> Option<String> {
    Some(join(&[dir, name])).filter(|p| Path::new(p).exists())
}

/// a file that would change how another runtime reads every file of this one's folder
fn respelling_of(path: &str) -> Option<String> {
    let name = path.rsplit(['/', '\\']).next().unwrap_or(path);
    beside(folder(path), "ringsyntax.ring").filter(|_| !name.eq_ignore_ascii_case("ringsyntax.ring"))
}

/// the first of those beside a file that was read, and that file
pub fn respelling<'t>(u: &Unit<'t>) -> Option<(String, &'t str)> {
    u.files[u.top..].iter().find_map(|f| Some((respelling_of(f.path)?, f.path)))
}

/// how many `.ring` files hold a text or a comment that nothing closes
pub fn never_ending(u: &Unit) -> usize {
    u.files.iter().filter(|f| never_ends(f)).count()
}

fn never_ends(f: &File) -> bool {
    !f.haro && unclosed(f.written).is_some()
}

fn implicit(path: &str, how: &str) -> Vec<u8> {
    let first = words!["\nHaro refused this program (C-28): Ring would read ", path, ", a file the program does not name, ", how];
    words![first, " -- Haro reads none of Ring's implicit files, so the program would run here as a different one\n"]
}

fn respelled(by: &str, path: &str) -> Vec<u8> {
    implicit(by, &format!("before {path}, and it may rename Ring's keywords and operators"))
}

/// what is refused before the program is read
pub fn at_start(root: &str) -> Option<Vec<u8>> {
    if planted("unread") {
        return None;
    }
    if let Some(p) = ["ring.ring", "ring.ringo"].iter().find_map(|n| beside(".", n)) {
        return Some(implicit(&p, &format!("and run it INSTEAD of {root}")));
    }
    let startup = beside(folder(root), "startup.ring").map(|p| implicit(&p, &format!("before {root}")));
    startup.or_else(|| Some(respelled(&respelling_of(root)?, root)))
}

/// what is refused once it is read: the words of the standard output, then those of the standard error
pub fn once_read(u: &Unit) -> Option<(Vec<u8>, &'static str)> {
    if planted("unread") {
        return None;
    }
    if u.missing == 0 && never_ending(u) == 0 {
        return respelling(u).map(|(by, path)| (respelled(&by, path), ""));
    }
    let root = u.files.get(u.top);
    let mut out = vec![];
    if let Some(f) = root.filter(|f| never_ends(f)) {
        never_closed(&mut out, f.written, f.path, false);
        return Some((out, "refused: the file does not scan (an unclosed literal or comment), and Ring runs nothing then either\n"));
    }
    if let Some(f) = root {
        let mut seen = HashSet::from([same_file(f.path)]);
        // asked of the disk once for each file: a library has hundreds, and as many loads
        let mut held = HashMap::new();
        for (i, f) in u.files.iter().enumerate() {
            held.entry(same_file(f.path)).or_insert(i);
        }
        report(u, u.top, f.path, &held, &mut seen, &mut out);
    }
    Some((out, "refused: a load names a file that cannot be opened or does not scan, and Ring runs nothing then either\n"))
}

fn never_closed(out: &mut Vec<u8>, src: &[u8], name: &str, loaded: bool) {
    let Some((text, line)) = unclosed(src) else { return };
    let (code, what) = if text { ("S1", "Literal not closed") } else { ("S2", "Unclosed comment") };
    out.extend(words!["Error (", code, ") In file: ", name, " \nIn Line (", line, ") ", what, " \n"]);
    if loaded {
        out.extend_from_slice(b"Called from other source code file");
    }
}

/// the block a load stands in, as the report names what closes it
fn block(load: Node) -> Option<(&'static str, &'static str)> {
    let mut n = load.parent();
    while let Some(p) = n {
        match p.kind() {
            K::IfStatement => return Some(("C3", "'ok'")),
            K::WhileStatement => return Some(("C4", "'end'")),
            K::ForStatement => return Some(("C5", "next")),
            _ => n = p.parent(),
        }
    }
    None
}

/// the loads of a file that fail, and those of the files it loads; whether there are any
fn report(u: &Unit, file: usize, name: &str, held: &HashMap<String, usize>, seen: &mut HashSet<String>, out: &mut Vec<u8>) -> bool {
    let f = &u.files[file];
    if file != u.top && never_ends(f) {
        never_closed(out, f.written, name, true);
        return true;
    }
    let mut named = vec![];
    loads(f.root, &mut named);
    let mut errors = 0;
    for load in named {
        let Some(lit) = path_of(load) else { continue };
        let line = load.row() + 1;
        let syntax = |out: &mut Vec<u8>| out.extend(words!["\n", name, " Line (", line, ") Error (C27) : Syntax Error!\n"]);
        let (dir, is_root) = (folder(f.path), file == u.top);
        let path = u.places.resolve(lit, dir, is_root);
        if !Path::new(&path).exists() {
            out.extend(words!["\n\nError (E9) : Can't open file ", lit, " \n"]);
            match block(load) {
                Some((code, end)) => {
                    out.extend(words!["\n", name, " Line (", line, ") Error (", code, ") : Unclosed control structure, ", end, " is missing\n"]);
                }
                None => syntax(out),
            }
            errors += 1;
            continue;
        }
        let key = same_file(&path);
        if !seen.insert(key.clone()) {
            continue;
        }
        let Some(&at) = held.get(&key) else { continue };
        if report(u, at, &u.places.name(lit, dir, is_root, &path), held, seen, out) {
            syntax(out);
            errors += 1;
        }
    }
    if errors > 0 {
        out.extend(words!["\n", name, " errors count : ", errors, " \n"]);
    }
    errors > 0
}
