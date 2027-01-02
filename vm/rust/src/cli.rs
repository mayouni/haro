//! `haro`: what it does with the words after its name. A program is run from what was kept of it, on its library when that is kept, or compiled
//! whole, and the three ways run it alike.
use crate::compile::link;
use crate::check::report;
use crate::compile::load::{InPlace, Places, Shelf, Unit, first_load, folder, haro_alone, why};
use crate::compile::onto::Library;
use crate::compile::{Compiler, Stop};
use crate::keep::Keep;
use crate::kept::{self, In, Kind, Pack, Stamp};
use crate::compile::spell::basename;
use crate::plan::{Choices, Who, in_profile};
use crate::plant::planted;
use crate::run::program::{Program, Whole};
use crate::run::resident::resident;
use crate::run::{Machine, seed};
use crate::tree::Node;
use crate::value::Value;
use crate::{dump, fmt, grammar, graph, lift, memory, page, parse, refuse, standin, twin, words};
use std::fs;
use std::io::Write;
use std::path::Path;

/// the version, which a rung of Haro raises (Cargo.toml)
const NUMBER: &str = concat!(env!("CARGO_PKG_VERSION_MAJOR"), ".", env!("CARGO_PKG_VERSION_MINOR"));

const USAGE: &str = "\
usage: haro <file.haro>            run it
       haro --standins <file> <file.haro>  run it with the clock and the folders that the file declares
       haro --steps <n> <file.haro>        run it, and stop it after n steps
       haro version                which haro this is
       haro <command> <file.haro>  exec, dis, dump [--json], fmt, graph, census,
                                   check, call, time, poison,
                                   migrate, shadows, attrs
       haro resident <file.haro>...  one program, each file admitted into it
                                     (--replace <file>: it may redefine a function it holds)
       haro prefix <library.haro>    compile a library once and keep it: a program whose first statement loads it
                                     is compiled on top of it (HARO_PATH=1: a run says which path it took)
       haro check <file.haro> [--all]  what the run will refuse, in the file's folder (--all: every file loaded)
       haro check --hook               for an AI assistant's hook, run after a tool edited a file: it reads the hook's input
                                       from the standard input and checks the .haro file named at tool_input.file_path;
                                       a report that counts an error is its answer, in JSON, for the assistant's model
";
/// commands of the Zig program that this one does not hold (doc/RUST.md, U4)
const ELSEWHERE: [&str; 8] = ["time", "poison", "usable", "migrate", "shadows", "attrs", "bench", "run"];

pub fn main() {
    let args: Vec<String> = std::env::args_os().map(|a| a.to_string_lossy().into_owned()).collect();
    if page::BROWSER {
        std::process::exit(asked(args));
    }
    // a file may nest as deep as its text is long
    let t = std::thread::Builder::new().stack_size(512 << 20).spawn(move || asked(args));
    std::process::exit(t.ok().and_then(|t| t.join().ok()).unwrap_or(1));
}

fn asked(mut args: Vec<String>) -> i32 {
    let words: Vec<&str> = args.iter().skip(1).map(String::as_str).collect();
    match words[..] {
        ["version" | "--version"] => tell(format!("haro {}, built from {}\n", NUMBER, env!("HARO_COMMIT")).as_bytes()),
        // the modules of Softanza's engine that a browser's haro holds in itself: any other opens the engine's files
        ["engine"] => {
            page::engine::names().split(|b| *b == b' ').filter(|n| !n.is_empty()).for_each(|n| println!("{}", String::from_utf8_lossy(n)));
            0
        }
        ["exec", _, ..] => {
            args.remove(1);
            exec(args, Given::default())
        }
        ["--steps" | "--standins", ..] => with(args),
        ["fmt", _, ..] => format(&words[1..]),
        ["dump", "--json", file, ..] | ["dump", file, "--json", ..] => json(file),
        ["dump", file, ..] => tree(file),
        ["twin", "--own", ref files @ ..] if !files.is_empty() => files.iter().map(|f| own_tree(f)).max().unwrap_or(0),
        ["dis", file, ..] => dis(file),
        ["resident", _, ..] => {
            args.remove(1);
            let files: Vec<String> = args[1..].to_vec();
            resident(args, &files.iter().map(String::as_str).collect::<Vec<_>>())
        }
        ["graph", file, ..] => graph(file),
        ["prefix", file, ..] => prefix(file),
        ["check", _, ..] => report::check(&words[1..]),
        ["census", file, ref flags @ ..] => report::census(file, flags),
        ["call", _] => ended(0, "usage: haro call <file.haro> <Func> [int args...]\n"),
        ["call", file, name, ref given @ ..] => call(file, name, given, &args),
        [command, _, ..] if ELSEWHERE.contains(&command) => ended(2, &format!("haro {command}: this haro holds no such command yet\n")),
        [file, ..] if a_program(file) => exec(args, Given::default()),
        _ => ended(0, USAGE),
    }
}

/// What the one who starts a program gives the run, before the program's name; the program is not told.
#[derive(Default)]
struct Given {
    /// how many steps it may take, 0 for no limit
    steps: u64,
    /// what stands in for its doors
    standins: standin::StandIns,
}

const STEPS: &str = "haro --steps: a number of steps, 1 or more, then the program: haro --steps 1000000 prog.haro\n";
const STANDINS: &str = "haro --standins: a file of stand-ins, then the program: haro --standins day.standins prog.haro\n";

/// a program with what its run is given, each once and in any order
fn with(mut args: Vec<String>) -> i32 {
    let (mut steps, mut file, mut usage) = (None, None, STEPS);
    while let Some(option) = args.get(1).filter(|a| matches!(a.as_str(), "--steps" | "--standins")).cloned() {
        let value = args.get(2).cloned();
        let taken = if option == "--steps" {
            usage = STEPS;
            let n = value.and_then(|v| v.parse::<u64>().ok()).filter(|n| *n > 0 && steps.is_none());
            steps = n.or(steps);
            n.is_some()
        } else {
            usage = STANDINS;
            let once = (file.is_none() || planted("once")) && value.is_some();
            file = file.or(value);
            once
        };
        if !taken {
            return ended(2, usage);
        }
        args.drain(1..3);
    }
    if !args.get(1).is_some_and(|f| a_program(f)) {
        return ended(2, usage);
    }
    let program = &args[1];
    if file.is_some() && std::fs::read(program).is_ok_and(|t| lift::is_haro(program) && in_profile(&t)) && !planted("proof-standins") {
        let who = basename(program);
        return ended(2, &format!("haro --standins: {who} is in the proof profile, where nothing stands in for a door; nothing ran\n"));
    }
    let standins = match file.map(|f| standin::read(&f)).transpose() {
        Ok(all) => all.unwrap_or_default(),
        Err(why) => return ended(2, &why),
    };
    if !planted("said") {
        eprint!("{}", standins.said());
    }
    exec(args, Given { steps: steps.unwrap_or(0), standins })
}

fn a_program(file: &str) -> bool {
    file.ends_with(".haro") || file.ends_with(".ring")
}

/// the standard output takes it all, or the run ends with 1
pub fn tell(words: &[u8]) -> i32 {
    let mut out = std::io::stdout();
    i32::from(out.write_all(words).and_then(|()| out.flush()).is_err())
}

pub fn ended(code: i32, why: &str) -> i32 {
    eprint!("{why}");
    code
}

// ---- a program run

const STOPS: &str = "note: a statement in the top level did not compile. It runs to
      that statement and stops there. Nothing past it is certified
      correct.
";
const CALLS: &str = "note: the top level's own body compiled, but it calls functions
      that did not. Running it measures how far it gets, and a
      result it produces is NOT certified correct.
";

/// A program ready to run: the way it was made, and what each of its files was.
struct Ready {
    way: String,
    program: Program,
    from: Vec<Stamp>,
}

fn refused((said, note): (Vec<u8>, &str)) -> i32 {
    tell(&said);
    ended(1, note)
}

/// the files of a program, read; a load that finds none is said
pub fn read<'t>(root: &str, on: &Library<'t>, held: &'t Shelf, keep: &'t Keep) -> Unit<'t> {
    read_with(root, on, held, keep, &mut Choices::new(), &[])
}

/// `read`, for who asks for the choices the files declare, or reads some of them from another's text
pub fn read_with<'t>(root: &str, on: &Library<'t>, held: &'t Shelf, keep: &'t Keep, choices: &mut Choices, in_place: &InPlace) -> Unit<'t> {
    let unit = Unit::load_with(root, &on.sources, Places::here(), held, &mut keep.keeper(), choices, in_place);
    if unit.missing > 0 {
        eprintln!("note: {} loaded file(s) could not be read", unit.missing);
    }
    unit
}

fn stamps(unit: &Unit) -> Vec<Stamp> {
    unit.files[unit.top..].iter().map(|f| Stamp::of(f.path, f.written)).collect()
}

fn compiled(root: &str) -> Result<Ready, i32> {
    let way = match if kept::enabled() { on_library(root)? } else { Err("whole".into()) } {
        Ok(ready) => return Ok(ready),
        Err(way) => way,
    };
    let (held, keep) = (Shelf::default(), Keep::default());
    let unit = read(root, &Library::default(), &held, &keep);
    if let Some(why) = refuse::once_read(&unit) {
        return Err(refused(why));
    }
    let from = stamps(&unit);
    let (c, p) = Compiler::program(unit, keep.keeper()).map_err(|_| 1)?;
    Ok(Ready { way, program: Program::of(&c, &p), from })
}

/// The files of a program after those of the library it stands on.
pub struct Kept<'t> {
    from: Vec<Stamp>,
    pub lib: Library<'t>,
    pub unit: Unit<'t>,
}

/// The library that a program's first statement loads, when it is kept, and the program's files read on it; or why it is compiled whole.
pub fn library_of<'t>(root: &str, held: &'t Shelf, keep: &'t Keep, choices: &mut Choices) -> Result<Kept<'t>, &'static str> {
    let (places, dir) = (Places::here(), folder(root));
    let lit = first_load(root).ok_or("whole")?;
    let library = places.resolve(&lit, dir, true);
    let at = kept::path_for(&library, "harop").ok_or("whole")?;
    let was = kept::read(&at, &Kind::Library);
    let Some((from, mut lib)) = was.and_then(|(from, b)| Some((from, Library::take(&mut In(keep.keeper().text(b)))?))) else {
        return Err(if at.exists() { "whole, the kept library is stale" } else { "whole" });
    };
    kept::say(|| format!("prefix used: {} file(s), {} function(s), {} class(es)", from.len(), lib.funcs.len(), lib.classes.len()));
    // the library's own file is named by this program's load of it
    if let Some(first) = lib.sources.first_mut() {
        first.name = std::str::from_utf8(keep.keeper().text(places.name(&lit, dir, true, &library))).unwrap_or_default();
    }
    let unit = read_with(root, &lib, held, keep, choices, &[]);
    if unit.files.len() == unit.top {
        return Err("whole");
    }
    kept::say(|| format!("on top of the prefix: {} file(s)", unit.files.len() - unit.top));
    Ok(Kept { from, lib, unit })
}

/// A program on the library its first statement loads, when that is kept; or why it is compiled whole.
fn on_library(root: &str) -> Result<Result<Ready, String>, i32> {
    let whole = |why: &str| Ok(Err(why.into()));
    let (held, keep) = (Shelf::default(), Keep::default());
    let Kept { mut from, lib, unit } = match library_of(root, &held, &keep, &mut Choices::new()) {
        Ok(kept) => kept,
        Err(why) => return whole(why),
    };
    if let Some(why) = refuse::once_read(&unit) {
        return Err(refused(why));
    }
    from.extend(stamps(&unit));
    match Compiler::onto(unit, lib, keep.keeper()) {
        Ok((c, p)) => Ok(Ok(Ready { way: "kept library".into(), program: Program::of(&c, &p), from })),
        Err((Stop::PrefixInapplicable, name)) => {
            let name = if name.is_empty() { "its own reason".into() } else { String::from_utf8_lossy(name) };
            whole(&format!("whole, the kept library does not apply ({name})"))
        }
        Err(_) => Err(1),
    }
}

/// `args`: this haro, the program's file, and what follows it
fn exec(args: Vec<String>, given: Given) -> i32 {
    let root = &args[1];
    if let Some(said) = refuse::at_start(root) {
        return refused((said, ""));
    }
    let image = kept::path_for(root, "haroi").filter(|_| kept::enabled() && !kept::on("HARO_NOIMAGE"));
    if let Some(p) = image.as_deref().and_then(|at| from_image(at, root)) {
        kept::path_taken("kept image");
        return start(p, args, given);
    }
    let Ready { way, program, from } = match compiled(root) {
        Ok(ready) => ready,
        Err(code) => return code,
    };
    kept::path_taken(&way);
    if let (Some(at), Some(_)) = (image, program.start) {
        let mut b = vec![];
        program.put(&mut b);
        // a folder that cannot be written costs the next run its time, and this one nothing
        if kept::write(&at, &from, &b).is_ok() {
            kept::prune(&at);
        }
    }
    memory::give_back();
    start(program, args, given)
}

/// the program an earlier run of the file kept, when nothing it was made of changed
fn from_image(at: &Path, root: &str) -> Option<Program> {
    let (from, b) = kept::read(at, &Kind::Program)?;
    let mut p = Program::take(&mut In(&b))?;
    kept::say(|| format!("used, {} file(s)", from.len()));
    // a report names the file as this run was given it
    *p.file_names.get_mut(p.root)? = root.as_bytes().to_vec();
    Some(p)
}

fn start(p: Program, args: Vec<String>, given: Given) -> i32 {
    let Some(start) = p.start else { return 0 };
    match p.whole {
        Whole::Yes => {}
        Whole::Stops => eprint!("{STOPS}"),
        Whole::Calls => eprint!("{CALLS}"),
    }
    seed();
    let mut m = Machine::new(p, args);
    m.stand_in(given.standins);
    m.allow(given.steps);
    m.start(start);
    wait_or_go_on(m).says_what_it_reached();
    0
}

/// a program that waits for a visitor of its page is kept until the page has what it waits for: the turn ends here
fn wait_or_go_on(m: Machine) -> Machine {
    match m.waits() {
        Some(w) => page::kept(Box::new(m), w),
        None => m,
    }
}

// ---- a library kept

fn prefix(root: &str) -> i32 {
    let (held, keep) = (Shelf::default(), Keep::default());
    let unit = read(root, &Library::default(), &held, &keep);
    let not = |why: String| ended(1, &format!("prefix: NOT written -- {why}\n"));
    if let Some((ring, file)) = refuse::respelling(&unit) {
        return not(format!("Ring would read {ring} before {file}, and Haro reads none of Ring's implicit files (C-28)"));
    }
    let open = refuse::never_ending(&unit);
    if open > 0 {
        return not(format!("{open} file(s) in this library do not scan (an unclosed literal or comment), and Ring refuses every program that loads one"));
    }
    if std::env::var_os("HARO_PARSER").is_some_and(|v| !v.is_empty()) {
        return not("a library is kept for every run, and this one names its parser (HARO_PARSER)".into());
    }
    // a file refused by name refuses every program that loads it
    if let Some((path, f)) = unit.files.iter().find_map(|f| Some((f.path, f.fault?))).filter(|_| !planted("refused")) {
        return not(format!("{path} line {}: {} `{}`", f.row + 1, f.why, String::from_utf8_lossy(&f.word)));
    }
    if unit.missing > 0 {
        return not(format!("{} load(s) in this library name a file that cannot be opened, and Ring refuses every program that loads it", unit.missing));
    }
    if unit.files.is_empty() {
        return ended(0, "nothing parsed\n");
    }
    let from = stamps(&unit);
    let Ok(c) = Compiler::library(unit, keep.keeper()) else { return 1 };
    let lib = c.into_library();
    let Some(at) = kept::path_for(root, "harop") else { return ended(0, "no cache directory: set HARO_CACHE\n") };
    let mut b = vec![];
    lib.put(&mut b);
    if let Err(e) = kept::write(&at, &from, &b) {
        return ended(0, &format!("could not write the prefix: {e}\n"));
    }
    let size = fs::metadata(&at).map_or(0, |m| m.len());
    kept::say(|| format!("prefix written: {} file(s), {} function(s), {size} bytes", from.len(), lib.funcs.len()));
    let of = format!("{} file(s), {} function(s), {} class(es), {:.1} MB", from.len(), lib.funcs.len(), lib.classes.len(), size as f64 / 1e6);
    tell(format!("prefix: {of}\n   {}\n", at.display()).as_bytes())
}

// ---- what is asked of a program without running it whole

/// a program compiled for a question, whole
fn whole<T>(root: &str, answer: impl FnOnce(&Compiler, &link::Program) -> T) -> Result<T, i32> {
    let (held, keep) = (Shelf::default(), Keep::default());
    let unit = read(root, &Library::default(), &held, &keep);
    if unit.files.is_empty() {
        return Err(ended(0, "nothing parsed\n"));
    }
    let (c, p) = Compiler::program(unit, keep.keeper()).map_err(|_| 1)?;
    Ok(answer(&c, &p))
}

fn dis(root: &str) -> i32 {
    whole(root, |c, _| tell(&listing(c))).unwrap_or_else(|code| code)
}

/// every function and every instruction
pub fn listing(c: &Compiler) -> Vec<u8> {
    let mut out = vec![];
    for f in &c.funcs {
        out.extend(words!["\n", f.name, format!("  entry={} frame={} id={} mask=0x{:x} ret={}\n", f.entry, f.frame, f.id, f.mask, f.ret.name())]);
        for l in &f.locals {
            out.extend(words!["    ; r", l.reg, " = ", l.name, " (", l.class.name(), ")\n"]);
        }
    }
    out.extend_from_slice(b"\n---- code ----\n");
    for (i, x) in c.code.iter().enumerate() {
        out.extend(format!("{:>4}  {:<10} a={:<3} b={:<3} c={:<3} d={}\n", i, x.op.name(), x.a, x.b, x.c, x.d).bytes());
    }
    out
}

fn graph(root: &str) -> i32 {
    let (held, keep) = (Shelf::default(), Keep::default());
    let unit = read(root, &Library::default(), &held, &keep);
    if unit.files.is_empty() {
        return ended(0, "nothing parsed\n");
    }
    let Ok(c) = Compiler::library(unit, keep.keeper()) else { return 1 };
    let (lines, n) = graph::of(&c);
    let code = tell(&lines);
    if n.late > 0 {
        eprintln!("graph: {} call(s) by a name built or a text run (Eval) when the program runs, in {} function(s)", n.late, n.late_in);
    }
    let has = format!("{} file(s), {} class(es), {} method(s), {} function(s)", n.files, n.classes, n.methods, n.functions);
    let calls = format!("{} static and {} dynamic call edge(s)", n.known, n.by_name);
    ended(code, &format!("graph: {has}; {calls}; {} function(s) the compiler could not finish\n", n.unfinished))
}

/// one function of a program, called with integers after the program's top has run
fn call(root: &str, name: &str, given: &[&str], args: &[String]) -> i32 {
    let made = whole(root, |c, p| {
        let of = |n: &[u8]| c.funcs.iter().find(|f| f.name.eq_ignore_ascii_case(n)).map(|f| (f.tramp, f.poisoned));
        (of(name.as_bytes()), of(b"@@main"), Program::of(c, p))
    });
    let (asked, top, program) = match made {
        Ok(x) => x,
        Err(code) => return code,
    };
    let Some((entry, unfinished)) = asked else { return ended(0, &format!("no such function: {name}\n")) };
    if unfinished && !planted("unusable") {
        let why = "part of its body did not compile\n    running it would give a wrong answer, so it is refused\n";
        return ended(0, &format!("{name} is UNUSABLE: {why}"));
    }
    seed();
    let mut m = Machine::new(program, args.to_vec());
    if let Some((top, false)) = top {
        m.start(top);
        m = wait_or_go_on(m);
    }
    let mut numbers = vec![];
    for (i, a) in given.iter().enumerate() {
        let Ok(n) = a.parse::<i64>() else { return ended(0, &format!("argument {i} is not an integer: {a}\n")) };
        numbers.push(Value::Int(n));
    }
    let said = m.call(entry, &numbers);
    let _ = std::io::stderr().write_all(&words!["CHECK ", name, " ", &said[..], "\n"]);
    0
}

// ---- a file's text and its tree

fn unread(path: &str, e: &std::io::Error, who: &str) {
    eprintln!("{who}could not read {path} ({})", why(e));
}

/// `haro fmt [--write | --check] <file>...`
fn format(asked: &[&str]) -> i32 {
    let (flags, files): (Vec<&str>, Vec<&str>) = asked.iter().partition(|a| matches!(**a, "--write" | "--check"));
    let (write, check) = (flags.contains(&"--write"), flags.contains(&"--check"));
    if files.is_empty() || write && check || files.len() > 1 && flags.is_empty() {
        let lines = [
            "usage: haro fmt <file.haro>              print the canonical text\n",
            "       haro fmt --write <file.haro>...   rewrite each file with it (replaced whole, or not at all)\n",
            "       haro fmt --check <file.haro>...   exit 1 if any file is not canonical\n",
        ];
        return ended(2, &lines.concat());
    }
    let mut code = 0;
    for f in files {
        let src = match fs::read(f) {
            Ok(src) => src,
            Err(e) => {
                unread(f, &e, "haro fmt: ");
                code = 1;
                continue;
            }
        };
        let text = match fmt::format(&src, f) {
            Ok(text) => text,
            Err(why) => {
                code = ended(1, &format!("haro fmt: {f}: {why}\n"));
                continue;
            }
        };
        if check {
            if text != src {
                code = ended(1, &format!("haro fmt: {f} is not canonical\n"));
            }
        } else if !write {
            code = code.max(tell(&text));
        } else if text != src
            && let Err(e) = replace(f, &text)
        {
            code = ended(1, &format!("haro fmt: {e}\n"));
        }
    }
    code
}

/// the new text beside the file, on the disk, and then in its place: a power cut leaves the old file or the new one
fn replace(path: &str, text: &[u8]) -> std::io::Result<()> {
    let beside = format!("{path}.fmt-tmp");
    let mut f = fs::File::create(&beside)?;
    f.write_all(text)?;
    f.sync_all()?;
    drop(f);
    fs::rename(&beside, path)
}

fn json(path: &str) -> i32 {
    match fs::read(path) {
        Ok(src) => match as_written(path, &src, parse::Comments::All) {
            Some(t) => tell(&dump::json(path, &src, &t)),
            None => 1,
        },
        Err(e) => {
            unread(path, &e, "note: ");
            1
        }
    }
}

/// the tree the grammar reads in a file, whatever its rules; in a page, the one of Haro's own parser
fn as_written(path: &str, src: &[u8], comments: parse::Comments) -> Option<crate::tree::Tree> {
    if page::BROWSER {
        if matches!(comments, parse::Comments::All) && !lift::is_haro(path) {
            eprintln!("note: could not parse {path}");
            return None;
        }
        haro_alone(path);
        return Some(parse::read(src, Who::File(path), &mut Choices::new(), None, comments).tree);
    }
    if lift::is_haro(path) { grammar::parse(src.to_vec()) } else { lift::parse(src, &mut lift::Counts::default()) }
}

fn tree(path: &str) -> i32 {
    let src = match fs::read(path) {
        Ok(src) => src,
        Err(e) => {
            unread(path, &e, "note: ");
            return ended(0, "nothing parsed\n");
        }
    };
    let Some(t) = as_written(path, &src, parse::Comments::NoOperand) else { return ended(0, "nothing parsed\n") };
    if t.root().has_error() {
        eprintln!("NOTE: tree contains errors");
    }
    let mut out = vec![];
    branch(t.root(), 0, &src, &mut out);
    tell(&out)
}

/// a node and what is in it, a leaf of a few letters with its text
fn branch(n: Node, deep: usize, src: &[u8], out: &mut Vec<u8>) {
    // a keyword of a `.ring` file is shown as it is written there
    let text = if src.len() == n.src().len() { &src[n.start() as usize..n.end() as usize] } else { n.text() };
    out.extend(words!["  ".repeat(deep), n.kind().name()]);
    if n.named_count() == 0 && text.len() <= 40 {
        let flat: Vec<u8> = text.iter().map(|&b| if b == b'\n' { b'\\' } else { b }).collect();
        out.extend(words!["  '", &flat[..], "'"]);
    }
    out.push(b'\n');
    for k in n.kids() {
        branch(k, deep + 1, src, out);
    }
}

/// the tree Haro's own parser reads in a file
fn own_tree(path: &str) -> i32 {
    match fs::read(path) {
        Ok(src) => tell(&twin::print(&Places::here().read_alone(path, &src))),
        Err(_) => {
            tell(format!("unread {path}\n").as_bytes());
            1
        }
    }
}
