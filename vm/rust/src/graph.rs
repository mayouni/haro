//! `haro graph`: what the compiler resolved in a program -- each file with its classes, methods and functions, what it loads, and which function
//! each call goes to -- one record a line, as `vm/src/graph.zig` describes them. A call that is bound to one function is `static`, one that finds
//! its method by a name when the program runs is `dynamic` with how many methods have that name, and one whose name is made then is `late`.
use crate::compile::Compiler;
use crate::compile::load::path_of;
use crate::kind::K;
use crate::order::InOrder;
use crate::plant::planted;
use crate::tree::Node;
use crate::words;
use std::collections::{HashMap, HashSet};

/// what the standard error says of the graph
#[derive(Default)]
pub struct Counts {
    pub files: usize,
    pub classes: usize,
    pub methods: usize,
    pub functions: usize,
    pub known: usize,
    pub by_name: usize,
    pub late: u32,
    pub late_in: usize,
    pub unfinished: usize,
}

/// the lines of one file
#[derive(Default)]
struct Page {
    /// each with where it stands in the file
    declared: Vec<(u32, Vec<u8>)>,
    loaded: Vec<Vec<u8>>,
    unfinished: Vec<Vec<u8>>,
    calls: Vec<Vec<u8>>,
}

/// what the compiler made and named itself: the top of a program, the first values of a class
pub fn made(name: &[u8]) -> bool {
    name.starts_with(b"@@")
}

/// the function itself, or for a lambda the one it is written in
pub fn written_in(c: &Compiler, f: usize) -> usize {
    let out = |f: &usize| c.funcs[*f].lambda_at.and(c.funcs[*f].encl).map(|e| e as usize);
    std::iter::successors(Some(f), out).take(65).last().unwrap_or(f)
}

struct Graph<'c, 't> {
    c: &'c Compiler<'t>,
    pages: Vec<Page>,
    seen: HashSet<Vec<u8>>,
    n: Counts,
}

impl Graph<'_, '_> {
    fn name(&self, f: usize) -> Vec<u8> {
        let f = &self.c.funcs[f];
        match f.owner.and_then(|o| self.c.classes.get(usize::from(o))) {
            _ if made(f.name) => b"<top>".to_vec(),
            Some(class) => words![class.name, ".", f.name],
            None => f.name.to_vec(),
        }
    }

    fn page(&mut self, n: Node) -> &mut Page {
        let file = usize::from(self.c.file_of(n.src()).unwrap_or(0));
        &mut self.pages[file]
    }

    fn call(&mut self, from: usize, key: &[u8], line: Vec<u8>) -> bool {
        let new = self.seen.insert(key.to_vec());
        if new {
            self.page(self.c.funcs[from].node).calls.push(line);
        }
        new
    }

    fn known(&mut self, from: usize, to: usize) {
        let f = &self.c.funcs[to];
        if made(f.name) || f.lambda_at.is_some() {
            return;
        }
        let from = written_in(self.c, from);
        let line = words!["CALL|", self.name(from), "|", self.name(to), "|static"];
        self.n.known += usize::from(self.call(from, &line.clone(), line));
    }
}

/// The graph of a program whose files are compiled and not joined.
pub fn of(c: &Compiler) -> (Vec<u8>, Counts) {
    let n = Counts { files: c.files.len(), classes: c.classes.len(), ..Default::default() };
    let mut g = Graph { c, pages: c.files.iter().map(|_| Page::default()).collect(), seen: HashSet::new(), n };
    for x in &c.classes {
        let line = words!["CLASS|", x.name, "|", x.parent_name, "|", x.node.row() + 1];
        g.page(x.node).declared.push((x.node.start(), line));
    }
    // how many methods have each name
    let mut having: HashMap<Vec<u8>, u32> = HashMap::new();
    for (i, f) in c.funcs.iter().enumerate().filter(|(_, f)| !made(f.name)) {
        if f.owner.is_some() {
            *having.entry(f.name.to_ascii_lowercase()).or_default() += 1;
        }
        if f.lambda_at.is_some() {
            continue;
        }
        // the calls of a function that did not compile are missing here, not absent
        if f.poisoned_own && !planted("unfinished") {
            g.n.unfinished += 1;
            let line = words!["UNFINISHED|", g.name(i)];
            g.page(f.node).unfinished.push(line);
        }
        let line = match f.owner {
            Some(o) => {
                g.n.methods += 1;
                words!["METHOD|", c.classes[usize::from(o)].name, "|", f.name, "|", f.node.row() + 1]
            }
            None => {
                g.n.functions += 1;
                words!["FUNC|", f.name, "|", f.node.row() + 1]
            }
        };
        g.page(f.node).declared.push((f.node.start(), line));
    }
    for (f, page) in c.files.iter().zip(&mut g.pages) {
        let loads = f.root.named_kids().filter(|k| k.is(K::LoadStatement));
        page.loaded = loads.map(|l| words!["IMPORT|", path_of(l).unwrap_or_default()]).collect();
    }
    for (i, f) in c.funcs.iter().enumerate() {
        for &to in &f.calls_static {
            g.known(i, to as usize);
        }
        let from = written_in(c, i);
        if f.late_calls > 0 {
            g.n.late += f.late_calls;
            g.n.late_in += 1;
            let line = words!["CALL|", g.name(from), "|*|late|", f.late_calls];
            g.page(c.funcs[from].node).calls.push(line);
        }
        for &name in &f.calls_named {
            let name = c.names[usize::from(name)];
            let key = words!["CALL|", g.name(from), "|", name, "|dynamic"];
            let count = having.get(&name.to_ascii_lowercase()).copied().unwrap_or(0);
            let line = words![&key[..], "|", count];
            g.n.by_name += usize::from(g.call(from, &key, line));
        }
    }
    for x in &c.fixups {
        g.known(x.from as usize, x.fidx as usize);
    }
    let mut out = vec![];
    for (f, page) in c.files.iter().zip(&mut g.pages) {
        page.declared.ordered();
        page.calls.ordered();
        let declared = page.declared.iter().map(|d| &d.1);
        out.extend(words!["FILE|", f.path, "\n"]);
        for line in declared.chain(&page.loaded).chain(&page.unfinished).chain(&page.calls) {
            out.extend_from_slice(line);
            out.push(b'\n');
        }
    }
    (out, g.n)
}
