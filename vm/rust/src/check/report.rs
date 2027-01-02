//! `haro check <file>`: the program read and compiled as a run would have it, looked at, and what was found written for a reader, for a recorder
//! (`--facts`) or for an assistant (`--hook`).
use crate::order::InOrder;
use super::facts::{self, NotChecked};
use super::rules::{self, Rule};
use super::shapes::{Named, Shapes};
use super::types::Types;
use super::whole::Whole;
use super::{Finding, Found, Lines, Severity, census, hook};
use crate::cli::{Kept, ended, library_of, read, read_with, tell};
use crate::compile::load::{File, Shelf, folder, same_file, why};
use crate::compile::onto::Library;
use crate::compile::promise::Unused;
use crate::compile::{Compiler, Stop, Trapped};
use crate::keep::Keep;
use crate::memory::{Doing, now};
use crate::plan::{Choices, file_byte};
use crate::plant::planted;
use crate::{kept, lift, sugar, words};
use std::borrow::Cow;
use std::fs;

/// what a reader asked for beside the file
#[derive(Default)]
struct Asked<'a> {
    advise: bool,
    closed: bool,
    /// the files of every folder, the library's too
    all: bool,
    facts: bool,
    /// for an assistant, which hears of errors alone
    hook: bool,
    natives: Option<&'a str>,
    named: Named,
    in_place: Vec<(String, String)>,
}

impl<'a> Asked<'a> {
    fn of(flags: &[&'a str]) -> Result<Asked<'a>, i32> {
        let has = |f: &str| flags.contains(&f);
        let mut a = Asked { advise: has("--advise"), closed: has("--closed"), all: has("--all"), facts: has("--facts"), ..Default::default() };
        let names = |l: &str| l.split(',').filter(|w| !w.is_empty()).map(|w| w.as_bytes().to_vec()).collect::<Vec<_>>();
        for f in flags {
            if let Some(path) = f.strip_prefix("--natives=") {
                a.natives = Some(path);
            } else if let Some(l) = f.strip_prefix("--listeners=") {
                a.named.listeners.extend(names(l));
            } else if let Some(l) = f.strip_prefix("--validators=") {
                a.named.validators.extend(names(l));
            } else if let Some(pair) = f.strip_prefix("--subst=") {
                let Some((file, text)) = pair.rsplit_once('=') else {
                    return Err(ended(2, &format!("haro check: --subst wants <file>=<text file>, got {f}\n")));
                };
                a.in_place.push((same_file(file), text.into()));
            }
        }
        Ok(a)
    }

    /// whether the library that the file loads may stand compiled already: not when its own files are looked at
    fn on_library(&self) -> bool {
        !self.all && !self.facts && self.in_place.is_empty()
    }
}

/// `haro check ...`: what follows the word
pub fn check(given: &[&str]) -> i32 {
    now(Doing::Checking);
    let (file, flags) = match *given {
        ["--hook"] => return check_edited(),
        ["--hook", ..] => return ended(1, &format!("{}\n", hook::ALONE)),
        // the file may stand after the word
        ["--facts", file, ref rest @ ..] => (file, [&["--facts"], rest].concat()),
        [file, ref rest @ ..] => (file, rest.to_vec()),
        [] => return 0,
    };
    Asked::of(&flags).map_or_else(|code| code, |a| of_program(file, &a))
}

/// The file that an assistant's tool edited: a program of Haro is checked, and anything else left alone.
fn check_edited() -> i32 {
    let file = match hook::edited() {
        Ok(Some(f)) if lift::is_haro(&f) => f,
        Ok(_) => return 0,
        Err(why) => return ended(1, &format!("{why}\n")),
    };
    match fs::read(&file) {
        Ok(t) if sugar::is_declaration(&t) => 0,
        Ok(_) => of_program(&file, &Asked { hook: true, ..Default::default() }),
        Err(e) => ended(1, &format!("haro check --hook: could not read {file} ({})\n", why(&e))),
    }
}

/// `haro census <file> ...`
pub fn census(root: &str, flags: &[&str]) -> i32 {
    let (held, keep) = (Shelf::default(), Keep::default());
    let unit = read(root, &Library::default(), &held, &keep);
    if unit.files.is_empty() {
        return ended(0, "nothing parsed\n");
    }
    match Compiler::questioned(unit, keep.keeper()) {
        Ok(c) => tell(&census::write(&c, flags)),
        Err(_) => 1,
    }
}

fn of_program(root: &str, asked: &Asked) -> i32 {
    let (held, again, keep) = (Shelf::default(), Shelf::default(), Keep::default());
    let mut choices = Choices::new();
    let on = if asked.on_library() && kept::enabled() { library_of(root, &held, &keep, &mut choices) } else { Err("whole") };
    let (mut way, unit, lib) = match on {
        Ok(Kept { unit, lib, .. }) => ("kept library".to_string(), unit, Some(lib)),
        Err(way) => (way.to_string(), read_with(root, &Library::default(), &held, &keep, &mut choices, &asked.in_place), None),
    };
    if unit.files.is_empty() {
        return ended(0, "nothing parsed\n");
    }
    let mut whole = Whole::of(&unit.files[unit.top..], unit.missing, asked.closed);
    if let Some(l) = &lib {
        whole.stands_on(l.opens);
        if !planted("library-names") {
            whole.add(l.funcs.iter().map(|f| f.name.rsplit(|b| *b == b'.').next().unwrap_or(f.name)));
        }
        whole.bare.extend(l.funcs.iter().filter(|f| f.owner.is_none()).map(|f| f.name.to_ascii_lowercase()));
        whole.bare.extend(l.classes.iter().map(|c| c.name.to_ascii_lowercase()));
        whole.add(l.globals.iter().copied());
        whole.add_classes(l.classes.iter().map(|c| c.name));
    }
    let mut natives = 0;
    if let Some(path) = asked.natives {
        let Ok(t) = fs::read(path) else { return ended(2, &format!("haro check: cannot read the natives list {path}\n")) };
        let names = || t.split(|b| b" \t\r\n".contains(b)).filter(|n| !n.is_empty());
        whole.add(names());
        natives = names().count();
    }
    let (mut top, mut files) = (unit.top, unit.files.clone());
    let mut made = match lib {
        Some(l) => Compiler::questioned_onto(unit, l, keep.keeper()),
        None => Compiler::questioned(unit, keep.keeper()).map_err(|e| (e, &b""[..])),
    };
    if let Err((Stop::PrefixInapplicable, name)) = made {
        let name = if name.is_empty() { "its own reason".into() } else { String::from_utf8_lossy(name) };
        way = format!("whole, the kept library does not apply ({name})");
        choices = Choices::new();
        let unit = read_with(root, &Library::default(), &again, &keep, &mut choices, &[]);
        (top, files) = (unit.top, unit.files.clone());
        made = Compiler::questioned(unit, keep.keeper()).map_err(|e| (e, &b""[..]));
    }
    let made = made.ok();
    if asked.facts && made.is_none() {
        return 1;
    }
    kept::path_taken(&way);
    let scope = Scope::of(root, asked.all, &files, top);
    let standing = made.as_ref().map_or(vec![], Compiler::standing);
    let unused = made.as_ref().map_or(vec![], Compiler::doors_unused);
    let found = look(&files, &scope, &Look { whole: &whole, choices: &choices, named: &asked.named, standing: &standing, unused: &unused });
    if let (true, Some(c)) = (asked.facts, &made) {
        return tell(&facts::write(c, &found, &not_checked(&whole, &asked.named)));
    }
    let count = |s: Severity| found.iter().filter(|f| f.rule.severity == s).count();
    let mut out = findings(&files, &found, asked.advise);
    let [e, w, p, n, a] = [Severity::Error, Severity::Warn, Severity::Perf, Severity::Note, Severity::Advice].map(count);
    let outside = scope.0.iter().filter(|x| !**x).count();
    let mut line = |t: String| out.extend(words!["  ", t, "\n"]);
    line(format!("{e} error, {w} warn, {p} perf, {n} note   in {} file(s)", files.len() - outside));
    if outside > 0 {
        line(format!("{outside} file(s) loaded from outside its folder: read for their names, not reported (--all reports them)"));
    }
    if a > 0 && !asked.advise {
        line(format!("{a} place(s) where a measured idiom is faster -- add --advise to see them"));
    }
    if asked.closed && whole.reach.is_some() {
        let what = "a name only eval, loadlib or an admission could make is reported absent";
        line(format!("checked CLOSED: {what}; {natives} native name(s) given"));
    }
    if whole.reach.is_none() {
        line(format!("undefined-function, unknown-class/-package: NOT checked -- {}", whole.reason));
    }
    if let Some(why) = whole.no_reads() {
        line(format!("uninitialized-variable: NOT checked -- {why}"));
    }
    let silent = made.is_none();
    if silent {
        line("refused-form: NOT checked -- the compiler stopped before the unit's end, so what it refuses is not listed".into());
    }
    if asked.named.listeners.is_empty() {
        line(format!("listener-binds-all: {NO_LISTENER}"));
    }
    let wrong = silent || e > 0 && !planted("exit");
    if asked.hook {
        return if wrong || planted("hook-errors") { tell(&hook::answer(&out)) } else { 0 };
    }
    tell(&out).max(i32::from(wrong))
}

const NO_LISTENER: &str = "no listening native named (--listeners=), so no call was looked at";

/// the rules that did not look, and why
fn not_checked(whole: &Whole, named: &Named) -> Vec<NotChecked> {
    let reach = whole.reach.is_none().then_some(whole.reason);
    let listeners = named.listeners.is_empty().then_some(NO_LISTENER);
    let all: [(&'static [&'static str], _); 3] = [
        (&["haro/undefined-function", "haro/unknown-class", "haro/unknown-package"], reach),
        (&["haro/uninitialized-variable"], whole.no_reads()),
        (&["haro/listener-binds-all"], listeners),
    ];
    all.into_iter().filter_map(|(rules, why)| Some(NotChecked { rules, why: why? })).collect()
}

/// Whether each file of a program is reported: one of the folder of the file that was named, or any when all are asked for.
struct Scope(Vec<bool>);

impl Scope {
    fn of(root: &str, all: bool, files: &[File], top: usize) -> Scope {
        let real = kept::real;
        // the top folder of a disk ends with its separator already
        let ends: &[char] = if planted("top") { &[] } else { &['/', '\\'] };
        let dir = real(root).map(|p| folder(&p).trim_end_matches(ends).to_string());
        let inside = |f: &File| {
            let (Some(dir), Some(path)) = (&dir, real(f.path)) else { return true };
            let (dir, path) = (dir.as_bytes(), path.as_bytes());
            path.len() > dir.len() && path[..dir.len()].eq_ignore_ascii_case(dir) && matches!(path[dir.len()], b'\\' | b'/') || planted("scope")
        };
        Scope(files.iter().enumerate().map(|(i, f)| all || i >= top && inside(f)).collect())
    }
}

struct Look<'a, 't> {
    whole: &'a Whole<'t>,
    choices: &'a Choices,
    named: &'a Named,
    standing: &'a [Trapped<'t>],
    unused: &'a [Unused],
}

/// what is found in each file, the files in their order
fn look<'t>(files: &[File<'t>], scope: &Scope, l: &Look<'_, 't>) -> Vec<Finding> {
    let mut placed = vec![false; l.standing.len()];
    let mut all = vec![];
    for (i, f) in files.iter().enumerate() {
        let mut found = Found { file: i, all: vec![] };
        // a file its parser refused has that one refusal
        let stopped = f.fault.filter(|_| f.haro && f.root.has_error() && !planted("stopped"));
        if scope.0[i] && !f.written.is_empty() && stopped.is_none() {
            Shapes::new(f, l.named, l.choices, &mut found).visit(f.root);
            Types::new(f, l.whole, &mut found).visit();
            as_in_the_file(f, &mut found.all);
        }
        let mut mine: Vec<&Trapped> = vec![];
        for (t, placed) in l.standing.iter().zip(&mut placed).filter(|(t, p)| !**p && std::ptr::eq(t.src, f.root.src())) {
            *placed = true;
            let same = |u: &&Trapped| u.row == t.row && u.kind == t.kind && u.text == t.text;
            if stopped.is_none_or(|s| s.why.as_bytes() == t.kind) && (planted("twice") || !mine.iter().any(same)) {
                mine.push(t);
            }
        }
        if !scope.0[i] {
            continue;
        }
        mine.in_order(|t| t.row);
        let lines = Lines::of(f.root.src());
        for t in mine {
            let why = if stopped.is_some() { rules::NOT_READ_ON } else { rules::REFUSED_FORM.why };
            found.all.push(refused_form(files, i, t, column(f, &lines, t), why));
        }
        for u in l.unused.iter().filter(|u| usize::from(u.file) == i) {
            let (rule, src) = (&rules::DOOR_UNUSED, f.root.src());
            let col = src[lines.start(u.row) as usize..].iter().take_while(|b| matches!(b, b' ' | b'\t')).count() as u32 + 1;
            found.all.push(Finding { file: i, row: u.row, col, rule, words: u.words.clone(), why: Cow::Borrowed(rule.why.as_bytes()) });
        }
        all.append(&mut found.all);
    }
    let lost = l.standing.iter().zip(&placed).filter(|x| !x.1);
    all.extend(lost.map(|(t, _)| refused_form(files, 0, t, 1, rules::REFUSED_FORM.why)));
    all
}

fn refused_form(files: &[File], file: usize, t: &Trapped, col: u32, why: &'static str) -> Finding {
    const RULE: &Rule = &rules::REFUSED_FORM;
    let text = t.file.map(|f| files[usize::from(f)].as_written(t.src, t.text));
    let words = text.map_or(t.kind.to_vec(), |text| words![t.kind, " `", text, "`"]);
    Finding { file, row: t.row, col, rule: RULE, words, why: Cow::Borrowed(why.as_bytes()) }
}

/// where the refused text begins on its line, or the line's first word
fn column(f: &File, lines: &Lines, t: &Trapped) -> u32 {
    let src = f.root.src();
    let start = lines.start(t.row) as usize;
    let line = src[start..].split(|b| *b == b'\n').next().unwrap_or_default();
    let text = if t.text.is_empty() { None } else { line.windows(t.text.len()).position(|w| w == t.text) };
    let at = start + text.unwrap_or_else(|| line.iter().take_while(|b| matches!(b, b' ' | b'\t')).count());
    file_byte(f.inserts, at as u32) - file_byte(f.inserts, start as u32) + 1
}

/// the columns of the file as it is written, where the reading put words into it
fn as_in_the_file(f: &File, all: &mut [Finding]) {
    if f.inserts.is_empty() || planted("inserted") {
        return;
    }
    let lines = Lines::of(f.root.src());
    for x in all {
        let start = lines.start(x.row);
        x.col = file_byte(f.inserts, start + x.col - 1) - file_byte(f.inserts, start) + 1;
    }
}

/// the findings, those of a file under its path
fn findings(files: &[File], found: &[Finding], advise: bool) -> Vec<u8> {
    let (mut out, mut last) = (vec![], None);
    for f in found.iter().filter(|f| advise || f.rule.severity != Severity::Advice) {
        if last != Some(f.file) {
            out.extend(words![if last.is_none() { "" } else { "\n" }, files[f.file].path, "\n"]);
            last = Some(f.file);
        }
        out.extend(format!("  {}:{}  {:<5}  {}\n          ", f.row, f.col, f.rule.severity.word(), f.rule.name).bytes());
        out.extend(words![&f.words[..], "\n"]);
        folded(&f.why, &mut out);
    }
    out.push(b'\n');
    out
}

/// a text in lines of 74 letters, ten in from the edge
fn folded(t: &[u8], out: &mut Vec<u8>) {
    let (mut col, mut begun) = (0, false);
    for w in t.split(|b| b" \n\r\t".contains(b)).filter(|w| !w.is_empty()) {
        if !begun || col + w.len() + 1 > 74 {
            out.extend_from_slice(if begun { b"\n          " } else { b"          " });
            (col, begun) = (0, true);
        } else {
            out.push(b' ');
            col += 1;
        }
        out.extend_from_slice(w);
        col += w.len();
    }
    if begun {
        out.push(b'\n');
    }
}
