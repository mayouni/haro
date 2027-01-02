//! `haro census`: how much of a program compiles, and what the rest is refused for, the refusals of one kind together.
use crate::compile::{Compiler, Refusal};
use crate::order::InOrder;
use crate::plan::trim;
use crate::plant::planted;
use crate::words;
use std::collections::HashMap;

const BLANKS: &[u8] = b" \t\r\n";

/// `flags`: `--natives`, and `--all` with a kind after it or none
pub fn write(c: &Compiler, flags: &[&str]) -> Vec<u8> {
    let mut out = vec![];
    if flags.contains(&"--natives") {
        for (name, n) in most_first(c.natives.iter().map(|n| c.names[usize::from(*n)])) {
            out.extend(words![format!("native: {n:>6} "), name, "\n"]);
        }
    }
    out.extend(words!["files loaded ", c.files.len(), "\n"]);
    counts(c, &mut out);
    let mut after = flags.iter().skip_while(|f| **f != "--all").filter(|f| **f != "--all");
    if flags.contains(&"--all") {
        every(c, after.next().copied().unwrap_or(""), &mut out);
    }
    out
}

/// Each name and how often it stands, whatever its case; the most often first, and of two alike the one met first.
fn most_first<'t>(names: impl Iterator<Item = &'t [u8]>) -> Vec<(&'t [u8], usize)> {
    let mut at: HashMap<Vec<u8>, usize> = HashMap::new();
    let mut all: Vec<(&[u8], usize)> = vec![];
    for n in names {
        let i = *at.entry(n.to_ascii_lowercase()).or_insert(all.len());
        if i == all.len() {
            all.push((n, 0));
        }
        all[i].1 += 1;
    }
    all.in_order(|x| std::cmp::Reverse(x.1));
    all
}

/// a name that a refusal quotes, when it is one
fn a_name(t: &[u8]) -> Option<&[u8]> {
    Some(trim(t, BLANKS)).filter(|t| (1..=48).contains(&t.len()))
}

fn counts(c: &Compiler, out: &mut Vec<u8>) {
    let mut say = |t: String| out.extend(t.bytes());
    say(format!("classes {}   methods+functions {}\n", c.classes.len(), c.funcs.len()));
    let all = c.stmts_ok + c.stmts_bad;
    if all > 0 {
        let share = u64::from(c.stmts_ok) * 100 / u64::from(all);
        say(format!("statements {all}: {} compiled ({share}%), {} refused\n", c.stmts_ok, c.stmts_bad));
    }
    // a count is printed when it is 0 too: one that is not there cannot be told from one that nobody counts any more
    say(format!("functions whose codegen failed outside a statement: {}\n", c.emit_failed));
    say(format!("functions whose locals share registers: {} ({} registers saved)\n", c.shared.0, c.shared.1));
    let absent = c.absent_classes.len();
    say(format!("`new` of a class the unit does not define: {absent} site(s), compiled to R11 at run time (--all lists them)\n"));
    let natives = most_first(c.natives.iter().map(|n| c.names[usize::from(*n)])).len();
    if c.refusals.is_empty() {
        if c.stmts_native > 0 {
            say(format!("NATIVE calls: {} sites, {natives} distinct names, awaiting a LoadLib\n", c.stmts_native));
        }
        return;
    }
    let of = |kind: &'static [u8]| c.refusals.iter().filter(move |r| r.kind == kind).map(|r| r.text);
    let names = most_first(of(b"identifier").filter_map(a_name));
    if !names.is_empty() {
        let marked = |m: u8| names.iter().filter(|n| n.0[0] == m).map(|n| n.1).sum::<usize>();
        let (global, attribute, local) = (marked(b'$'), marked(b'@'), marked(b'_'));
        let bare = names.iter().map(|n| n.1).sum::<usize>() - global - attribute - local;
        say(format!("\nrefused identifiers ({} distinct names):\n", names.len()));
        say(format!("  {global:>5} $global   {attribute:>5} @attribute   {local:>5} _local_   {bare:>5} bare\n"));
    }
    for (n, times) in names.iter().take(12) {
        out.extend(words![format!("  {times:>5}x "), *n, "\n"]);
    }
    let called = |t| a_name(&t[..memchr(t, b'(')?]);
    let calls = most_first(of(b"call_expression").filter_map(called));
    if !calls.is_empty() {
        out.extend(format!("\nrefused calls, by callee ({} distinct names):\n", calls.len()).bytes());
        let shown = &calls[..calls.len().min(20)];
        for (n, times) in shown {
            out.extend(words![format!("  {times:>5}x "), *n, "\n"]);
        }
        let covered: usize = shown.iter().map(|n| n.1).sum();
        out.extend(format!("  (top {} names cover {covered} of the refused calls)\n", shown.len()).bytes());
    }
    if c.stmts_native > 0 {
        out.extend(format!("  of which {} are NATIVE calls, {natives} distinct names, awaiting a LoadLib\n", c.stmts_native).bytes());
        out.extend_from_slice(b"  (counted apart: emitting a call to an undefined name is not a compiled statement)\n");
    }
    families(&c.refusals, out);
}

fn memchr(t: &[u8], b: u8) -> Option<usize> {
    t.iter().position(|x| *x == b)
}

fn families(all: &[Refusal], out: &mut Vec<u8>) {
    let mut at: HashMap<Vec<u8>, usize> = HashMap::new();
    let mut kinds: Vec<(Vec<u8>, usize, &Refusal)> = vec![];
    for r in all {
        let family = family(r.kind);
        let i = *at.entry(family.clone()).or_insert(kinds.len());
        if i == kinds.len() {
            kinds.push((family, 0, r));
        }
        kinds[i].1 += 1;
    }
    kinds.in_order(|k| std::cmp::Reverse(k.1));
    out.extend_from_slice(b"\nwhat it still needs:\n");
    for (family, times, r) in &kinds {
        let wide = 24usize.saturating_sub(family.len());
        out.extend(words![format!("  {times:>3}x "), &family[..], " ".repeat(wide), " e.g. ", r.func, "() line ", r.row, ": ", r.text, "\n"]);
    }
    let how = if kinds.len() == 1 { "y" } else { "ies" };
    out.extend(words![
        "  (", kinds.len(), " famil", how, "; a name the refusal quotes is written `...`. Each refused statement is counted once, under its first refusal,\n",
        "   and drops only itself: the statements around it compile. Its function is marked unfinished, and the callers that marks\n",
        "   are not counted here -- these are causes, statement by statement, not a cascade.)\n"
    ]);
}

/// A refusal's kind without what names one place of a program: a name in quotes, a line, a file, the name proposed after `t: `.
fn family(kind: &[u8]) -> Vec<u8> {
    let (mut out, mut quoted, mut i) = (vec![], false, 0);
    while let Some(&b) = kind.get(i) {
        let run = |of: fn(u8) -> bool| i + kind[i..].iter().take_while(|b| of(**b)).count();
        if b == b'`' && !planted("family") {
            if !quoted {
                out.extend_from_slice(b"`...`");
            }
            quoted = !quoted;
        } else if quoted {
        } else if b.is_ascii_digit() && out.ends_with(b"line ") {
            out.push(b'N');
            i = run(|b| b.is_ascii_digit());
            continue;
        } else if b.is_ascii_alphabetic() || matches!(b, b'_' | b'$' | b'@') {
            let mut word = &kind[i..run(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'.' | b'$' | b'@'))];
            while let [rest @ .., b'.'] = word {
                word = rest;
            }
            i += word.len();
            let file = word.ends_with(b".haro") || word.ends_with(b".ring");
            let proposed = out.ends_with(b"t: ");
            out.extend_from_slice(if file { b"<file>" } else if proposed { b"..." } else { word });
            continue;
        } else {
            out.push(b);
        }
        i += 1;
    }
    out
}

/// every refusal, or those of one kind, one a line
fn every(c: &Compiler, only: &str, out: &mut Vec<u8>) {
    let place = |r: &Refusal| {
        let file = c.file_of(r.src).map_or("?", |f| c.files[usize::from(f)].path);
        words!["  ", file, ":", r.row, "  ", r.func, "()  "]
    };
    let of = if only.is_empty() { "" } else { " of kind " };
    out.extend(words!["\nevery refusal", of, only, ":\n"]);
    for r in c.refusals.iter().filter(|r| only.is_empty() || r.kind == only.as_bytes()) {
        let line = r.text.split(|b| *b == b'\n').next().unwrap_or_default();
        out.extend(words![&place(r)[..], r.kind, "  ", line, "\n"]);
    }
    if only.is_empty() && !c.absent_classes.is_empty() {
        out.extend_from_slice(b"\nevery `new` of a class the unit does not define (compiled, R11 at run time):\n");
        for r in &c.absent_classes {
            out.extend(words![&place(r)[..], r.text, "\n"]);
        }
    }
}
