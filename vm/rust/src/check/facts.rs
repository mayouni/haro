//! `haro check --facts`: what a check knows of a program, in JSON for a recorder: its files, each function with its lines, what was found in it,
//! what makes it impure, what it calls, and whether it compiled. `vm/src/facts.zig` describes the format.
use crate::order::InOrder;
use super::types::impure;
use super::{Finding, Lines};
use crate::compile::Compiler;
use crate::compile::load::Profile;
use crate::compile::promise::REFUSED;
use crate::graph::{made, written_in};
use crate::plant::planted;
use crate::promise::{self, ALL, TOTAL, USES};
use crate::{sha256, words};
use std::collections::BTreeSet;

const IMPURITY: &str = "direct only: a function that writes a $global, prints with see, or calls random, clock, date, time, epochtime, \
                        read, write, fopen, fwrite, fread, remove, system, eval, loadlib, loadlibfile or input, in its own lines; calls are not followed";

/// rules that did not look, and why
pub struct NotChecked {
    pub rules: &'static [&'static str],
    pub why: &'static str,
}

/// a text in JSON, its bytes as they are
fn quoted(t: &[u8]) -> Vec<u8> {
    let mut out = vec![b'"'];
    for &b in t {
        match b {
            b'"' => out.extend(b"\\\""),
            b'\\' => out.extend(b"\\\\"),
            b'\n' => out.extend(b"\\n"),
            b'\r' => out.extend(b"\\r"),
            b'\t' => out.extend(b"\\t"),
            0..0x20 | 0x7f => out.extend(format!("\\u{b:04x}").bytes()),
            _ => out.push(b),
        }
    }
    out.push(b'"');
    out
}

fn list(items: impl IntoIterator<Item = Vec<u8>>) -> Vec<u8> {
    let items: Vec<_> = items.into_iter().collect();
    words!["[", &items.join(&b", "[..])[..], "]"]
}

/// lines of a list, each under the other
fn rows(items: Vec<Vec<u8>>) -> Vec<u8> {
    items.into_iter().enumerate().flat_map(|(i, x)| words![if i == 0 { "\n  " } else { ",\n  " }, &x[..]]).collect()
}

fn finding(f: &Finding) -> Vec<u8> {
    let at = words![", \"line\": ", f.row, ", \"col\": ", f.col, ", \"message\": ", &quoted(&f.words)[..], "}"];
    words!["{\"rule\": \"", f.rule.name, "\", \"severity\": \"", f.rule.severity.word(), "\"", &at[..]]
}

/// a function and the bytes it holds
struct Held {
    func: usize,
    file: usize,
    from: u32,
    to: u32,
    rows: (u32, u32),
}

/// the functions that the program's text declares, in the order they stand
fn functions(c: &Compiler, lines: &[Lines]) -> Vec<Held> {
    let declared = c.funcs.iter().enumerate().filter(|(_, f)| !made(f.name) && f.lambda_at.is_none());
    let nodes = declared.clone().map(|(_, f)| f.node).chain(c.classes.iter().map(|k| k.node));
    let mut begin: Vec<(usize, u32)> = nodes.filter_map(|n| Some((c.file_of(n.src())?.into(), n.start()))).collect();
    begin.ordered();
    let mut all = vec![];
    for (func, f) in declared {
        let Some(file) = c.file_of(f.node.src()).map(usize::from) else { continue };
        let (root, from) = (c.files[file].root, f.node.start());
        // a definition of a .ring file holds what follows it
        let next = || begin.get(begin.partition_point(|b| *b <= (file, from))).filter(|b| b.0 == file).map_or(root.end(), |b| b.1);
        let mut to = if f.node.closed_by_end() { f.node.end() } else { next() };
        while to > from && !planted("held") && matches!(root.src()[to as usize - 1], b' ' | b'\t' | b'\n' | b'\r' | 11 | 12) {
            to -= 1;
        }
        let rows = (lines[file].row(from), lines[file].row(to.saturating_sub(1)));
        all.push(Held { func, file, from, to, rows });
    }
    all.in_order(|h| (h.file, h.from));
    all
}

pub fn write(c: &Compiler, found: &[Finding], not_checked: &[NotChecked]) -> Vec<u8> {
    let lines: Vec<Lines> = c.files.iter().map(|f| Lines::of(f.root.src())).collect();
    let all = functions(c, &lines);
    // the function that a line or a byte of a file stands in, the one given being the first that does not end before it
    let holds = |i: usize, file: usize, begins: &dyn Fn(&Held) -> bool| all.get(i).filter(|h| h.file == file && begins(h)).map(|_| i);
    let of_row = |file: usize, row: u32| holds(all.partition_point(|h| (h.file, h.rows.1) < (file, row)), file, &|h| h.rows.0 <= row);
    let of_byte = |file: usize, at: u32| holds(all.partition_point(|h| (h.file, h.to) <= (file, at)), file, &|h| h.from <= at);
    let mut in_function: Vec<Vec<&Finding>> = all.iter().map(|_| vec![]).collect();
    let mut on_top: Vec<Vec<&Finding>> = c.files.iter().map(|_| vec![]).collect();
    for f in found {
        match of_row(f.file, f.row) {
            Some(i) => in_function[i].push(f),
            None => on_top[f.file].push(f),
        }
    }
    let mut why: Vec<Option<Vec<u8>>> = all.iter().map(|_| None).collect();
    for (file, f) in c.files.iter().enumerate() {
        for (said, at) in f.root.walk().filter_map(impure) {
            if let Some(i) = of_byte(file, at.start()) {
                why[i].get_or_insert_with(|| words![", \"impure\": {\"why\": ", &quoted(&said)[..], ", \"line\": ", at.row() + 1, "}"]);
            }
        }
    }
    let [known, by_name, late] = calls(c);
    let files = c.files.iter().zip(on_top).map(|(f, top)| {
        let surface = if f.haro { "haro" } else { "ring" };
        let head = words!["{\"path\": ", &quoted(f.path.as_bytes())[..], ", \"sha256\": \"", &sha256::hex(f.written)[..], "\", \"surface\": \"", surface];
        let needs = |p: Profile| words!["\", \"profile\": \"proof\", \"needs\": ", &list(promise::names(p.doors).map(|n| quoted(n.as_bytes())))[..]];
        let profile = f.profile.filter(|_| !planted("fact-profile")).map_or(b"\"".to_vec(), needs);
        words![&head[..], &profile[..], ", \"top_findings\": ", &list(top.into_iter().map(finding))[..], "}"]
    });
    let not = not_checked.iter().map(|n| {
        let rules = list(n.rules.iter().map(|r| quoted(r.as_bytes())));
        words!["{\"rules\": ", &rules[..], ", \"why\": ", &quoted(n.why.as_bytes())[..], "}"]
    });
    let functions = all.iter().enumerate().map(|(i, h)| {
        let f = &c.funcs[h.func];
        let class = f.owner.and_then(|o| c.classes.get(usize::from(o))).map_or(b"null".to_vec(), |k| quoted(k.name));
        let mut out = words!["{\"file\": ", h.file, ", \"name\": ", &quoted(f.name)[..], ", \"class\": ", &class[..], ", \"line\": ", h.rows.0];
        out.extend(words![", \"end_line\": ", h.rows.1, ", \"findings\": ", &list(in_function[i].iter().map(|f| finding(f)))[..]]);
        out.extend(why[i].take().unwrap_or_default());
        for (how, to) in [("static", &known), ("dynamic", &by_name), ("late", &late)] {
            out.extend(words![", \"calls_", how, "\": ", &list(to[h.func].iter().map(|n| quoted(n)))[..]]);
        }
        let doors = |d: u16| list(promise::names(d).map(|n| quoted(n.as_bytes())));
        let kept = if f.promise & REFUSED == 0 || planted("fact-refused") { f.promise } else { 0 };
        if kept & USES != 0 {
            out.extend(words![", \"uses\": ", &doors(kept & ALL)[..]]);
        }
        if kept & TOTAL != 0 {
            out.extend_from_slice(b", \"total\": true");
        }
        let clauses = f.contracts.iter().map(|k| {
            let at = words![", \"line\": ", k.row, "}"];
            words!["{\"kind\": \"", k.kind.name(), "\", \"text\": ", &quoted(k.text)[..], &at[..]]
        });
        if !f.contracts.is_empty() && !planted("clause-facts") {
            out.extend(words![", \"contracts\": ", &list(clauses)[..]]);
        }
        match c.reaches.get(h.func).map(|r| (r, &r.open)) {
            Some((_, Some((why, line)))) if !planted("fact-open") => {
                out.extend(words![", \"reaches_open\": {\"why\": ", &quoted(why)[..], ", \"line\": ", *line, "}"]);
            }
            Some((r, _)) => out.extend(words![", \"reaches\": ", &doors(r.doors)[..]]),
            None => {}
        }
        out.extend(words![", \"compiled\": ", if f.poisoned_own { "false" } else { "true" }]);
        let here = |r: &&crate::compile::Refusal| c.file_of(r.src) == Some(h.file as u16) && (h.from..h.to).contains(&r.byte);
        if let Some(r) = c.refusals.iter().find(here).filter(|_| f.poisoned_own && !planted("refused-line")) {
            out.extend(words![", \"refused\": {\"why\": ", &quoted(r.kind)[..], ", \"line\": ", lines[h.file].row(r.byte), "}"]);
        }
        let reaches = if f.poisoned && !f.poisoned_own { "true" } else { "false" };
        out.extend(words![", \"reaches_uncompiled\": ", reaches, "}"]);
        out
    });
    let head = words!["{\n\"format\": \"haro-check-facts/1\",\n\"checker\": {\"name\": \"haro\", \"commit\": \"", env!("HARO_COMMIT"), "\"},\n"];
    let body = words!["\"files\": [", &rows(files.collect())[..], "\n],\n\"not_checked\": [", &rows(not.collect())[..], "\n],\n"];
    let last = words!["\"impurity\": ", &quoted(IMPURITY.as_bytes())[..], ",\n\"functions\": [", &rows(functions.collect())[..], "\n]\n}\n"];
    [head, body, last].concat()
}

/// the names each function calls: bound to one function, found by a name when the program runs, or made then
fn calls(c: &Compiler) -> [Vec<BTreeSet<Vec<u8>>>; 3] {
    let mut all = [(); 3].map(|()| vec![BTreeSet::new(); c.funcs.len()]);
    let name = |to: usize| {
        let f = c.funcs.get(to).filter(|f| !made(f.name) && f.lambda_at.is_none())?;
        let class = f.owner.and_then(|o| c.classes.get(usize::from(o)));
        Some(class.map_or(f.name.to_vec(), |k| words![k.name, ".", f.name]))
    };
    for (i, f) in c.funcs.iter().enumerate() {
        let from = written_in(c, i);
        let named = |all: &[u16]| all.iter().filter_map(|n| c.names.get(usize::from(*n))).map(|n| n.to_vec()).collect::<Vec<_>>();
        all[0][from].extend(f.calls_static.iter().filter_map(|&to| name(to as usize)));
        all[1][from].extend(named(&f.calls_named));
        all[2][from].extend(named(&f.calls_late));
    }
    for x in &c.fixups {
        all[0][written_in(c, x.from as usize)].extend(name(x.fidx as usize));
    }
    all
}
