//! U2 of doc/RUST.md: a program compiled, asked by spike/rust/u2/compiled.py.
//!
//!   u2 dis <file>            every function and every instruction, as `haro dis` prints them
//!   u2 state <file>          what `haro prefix` keeps of a library, as bytes; "not kept" for a library a program could not stand on
//!   u2 dis --list <file>     one line a program: its name, a tab, the sha256 of its listing. The list holds a name, a tab and a path a line
//!   u2 state --list <file>   the name, a tab and the length on one line, then the bytes
//!   u2 time <file>...        the time of reading each program and of compiling it
use haro::compile::konst::Konst;
use haro::compile::load::{Places, Shelf, Unit, unclosed};
use haro::compile::{Compiler, slot_of};
use haro::keep::Keep;
use haro::plan::Choices;
use haro::sha256;
use std::io::Write;
use std::path::Path;

fn places() -> Places {
    let exe = std::env::current_exe().ok().and_then(|p| p.parent().map(Path::to_path_buf)).unwrap_or_default();
    Places { exe: exe.to_string_lossy().into_owned(), home: std::env::var("HARO_HOME").ok() }
}

fn dis(root: &str) -> Option<Vec<u8>> {
    let (held, keep) = (Shelf::default(), Keep::default());
    let unit = Unit::load(root, places(), &held, &mut keep.keeper(), &mut Choices::new());
    let (c, _) = Compiler::program(unit, keep.keeper()).ok()?;
    let mut w = vec![];
    for f in &c.funcs {
        w.push(b'\n');
        w.extend_from_slice(f.name);
        write!(w, "  entry={} frame={} id={} mask=0x{:x} ret={}\n", f.entry, f.frame, f.id, f.mask, f.ret.name()).ok()?;
        for l in &f.locals {
            write!(w, "    ; r{} = ", l.reg).ok()?;
            w.extend_from_slice(l.name);
            write!(w, " ({})\n", l.class.name()).ok()?;
        }
    }
    w.extend_from_slice(b"\n---- code ----\n");
    for (i, x) in c.code.iter().enumerate() {
        write!(w, "{:>4}  {:<10} a={:<3} b={:<3} c={:<3} d={}\n", i, x.op.name(), x.a, x.b, x.c, x.d).ok()?;
    }
    Some(w)
}

/// the sections of a kept library, each beginning at a multiple of 16 bytes
#[derive(Default)]
struct Bytes(Vec<u8>);

impl Bytes {
    fn u32(&mut self, v: u32) {
        self.0.extend_from_slice(&v.to_le_bytes());
    }

    fn u64(&mut self, v: usize) {
        self.0.extend_from_slice(&(v as u64).to_le_bytes());
    }

    fn pad(&mut self) {
        self.0.resize(self.0.len().next_multiple_of(16), 0);
    }

    fn list<T>(&mut self, all: &[T], mut each: impl FnMut(&mut Vec<u8>, &T)) {
        self.u64(all.len());
        for x in all {
            each(&mut self.0, x);
        }
        self.pad();
    }

    fn u32s(&mut self, all: &[u32]) {
        self.list(all, |w, x| w.extend_from_slice(&x.to_le_bytes()));
    }

    fn u16s(&mut self, all: &[u16]) {
        self.list(all, |w, x| w.extend_from_slice(&x.to_le_bytes()));
    }

    fn u8s(&mut self, all: &[u8]) {
        self.list(all, |w, x| w.push(*x));
    }

    fn texts(&mut self, all: &[&[u8]]) {
        self.u64(all.len());
        for t in all {
            self.u64(t.len());
        }
        self.u64(all.iter().map(|t| t.len()).sum());
        for t in all {
            self.0.extend_from_slice(t);
        }
        self.pad();
    }
}

const NONE: u32 = u32::MAX;

fn state(root: &str) -> Option<Vec<u8>> {
    let (held, keep) = (Shelf::default(), Keep::default());
    let unit = Unit::load(root, places(), &held, &mut keep.keeper(), &mut Choices::new());
    let bad = |f: &haro::compile::load::File| f.fault.is_some() || f.marks.is_none() && unclosed(f.written).is_some();
    if unit.missing > 0 || unit.files.iter().any(bad) {
        return None;
    }
    let c = Compiler::library(unit, keep.keeper()).ok()?;
    let mut w = Bytes::default();
    for n in [c.main_fn.unwrap_or(0) as usize, c.main_fn.is_some() as usize, c.stmts_ok as usize, c.stmts_bad as usize, c.stmts_native as usize, c.spread_direct, c.spread_dyn] {
        w.u64(n);
    }
    w.list(&c.code, |w, i| {
        w.extend_from_slice(&[i.op as u8, i.a, i.b, i.c]);
        w.extend_from_slice(&i.d.to_le_bytes());
    });
    w.u32s(&c.rows);
    w.u16s(&c.file_ids);
    w.list(&c.fixups, |w, x| [x.site, x.fidx, x.from].iter().for_each(|n| w.extend_from_slice(&n.to_le_bytes())));
    w.texts(&c.names);
    w.texts(&c.globals);
    w.u16s(&c.natives);
    w.u64(c.konst.len());
    for k in &c.konst {
        let (tag, n, payload) = match *k {
            Konst::Int(v) => (1, 0, v as u64),
            Konst::Num(d) => (2, 0, d.to_bits()),
            Konst::Text(t, mark) => (3, t.len() as u32, u64::from(mark)),
            Konst::Bool(b) => (8, 0, u64::from(b)),
            Konst::Dec(d) => (9, d.s, d.c as u64),
        };
        w.u32(tag);
        w.u32(n);
        w.u64(payload as usize);
    }
    w.u64(c.konst.iter().map(|k| k.text().len()).sum());
    for k in &c.konst {
        w.0.extend_from_slice(k.text());
    }
    w.pad();
    let indexed: Vec<u8> =
        c.konst.iter().enumerate().map(|(i, k)| matches!(k, Konst::Text(t, _) if c.konst_map.get(t) == Some(&(i as i32))) as u8).collect();
    w.u8s(&indexed);
    w.list(&c.funcs, |w, f| {
        let flags = [f.poisoned, f.poisoned_own, f.is_main, f.called, f.emitted, f.owner.is_some()];
        let flags = flags.iter().enumerate().fold(0u8, |a, (i, &on)| a | u8::from(on) << i);
        w.extend_from_slice(&f.entry.to_le_bytes());
        w.extend_from_slice(&f.id.to_le_bytes());
        w.extend_from_slice(&f.mask.to_le_bytes());
        for n in [f.tramp, f.body_from, f.params.len() as u32, f.hints.len() as u32, f.replaced_by.unwrap_or(NONE)] {
            w.extend_from_slice(&n.to_le_bytes());
        }
        w.extend_from_slice(&f.owner.unwrap_or(0).to_le_bytes());
        w.extend_from_slice(&f.name_idx.to_le_bytes());
        w.extend_from_slice(&[f.frame, f.ret as u8, f.ret_elem as u8, flags, 0, 0, 0, 0]);
    });
    w.texts(&c.funcs.iter().map(|f| f.name).collect::<Vec<_>>());
    w.texts(&c.funcs.iter().flat_map(|f| f.params.iter().copied()).collect::<Vec<_>>());
    w.u8s(&c.funcs.iter().flat_map(|f| f.hints.iter().map(|&h| h as u8)).collect::<Vec<_>>());
    w.u32s(&c.funcs.iter().map(|f| f.locals.len() as u32).collect::<Vec<_>>());
    let locals: Vec<_> = c.funcs.iter().flat_map(|f| &f.locals).collect();
    w.texts(&locals.iter().map(|l| l.name).collect::<Vec<_>>());
    w.u8s(&locals.iter().map(|l| l.reg).collect::<Vec<_>>());
    w.u8s(&locals.iter().map(|l| l.class.boxed() as u8).collect::<Vec<_>>());
    w.list(&c.classes, |w, x| {
        for n in [x.attrs_fn.unwrap_or(0), x.attrs.len() as u32, x.methods.len() as u32, x.inherited] {
            w.extend_from_slice(&n.to_le_bytes());
        }
        w.extend_from_slice(&x.parent.unwrap_or(0).to_le_bytes());
        w.extend_from_slice(&x.id.to_le_bytes());
        w.extend_from_slice(&[u8::from(x.parent.is_some()) | u8::from(x.attrs_done) << 1 | u8::from(x.attrs_fn.is_some()) << 2, 0, 0, 0]);
    });
    w.texts(&c.classes.iter().map(|x| x.name).collect::<Vec<_>>());
    w.texts(&c.classes.iter().map(|x| x.parent_name).collect::<Vec<_>>());
    w.texts(&c.classes.iter().flat_map(|x| x.attrs.iter().map(|a| a.name)).collect::<Vec<_>>());
    w.u32s(&c.classes.iter().flat_map(|x| x.attrs.iter().map(|a| a.slot)).collect::<Vec<_>>());
    w.u32s(&c.classes.iter().flat_map(|x| x.methods.iter().copied()).collect::<Vec<_>>());
    let held: Vec<_> = c.global_cls.iter().collect();
    w.texts(&held.iter().map(|h| h.0.as_slice()).collect::<Vec<_>>());
    w.list(&held, |w, h| w.extend_from_slice(&h.1.map_or(-1, i32::from).to_le_bytes()));
    Some(w.0)
}

fn time(files: &[String]) {
    for f in files {
        let (held, keep) = (Shelf::default(), Keep::default());
        let t = std::time::Instant::now();
        let unit = Unit::load(f, places(), &held, &mut keep.keeper(), &mut Choices::new());
        let read = t.elapsed();
        let texts: std::collections::HashSet<_> = unit.files.iter().map(|f| slot_of(f.root.src())).collect();
        let c = Compiler::library(unit, keep.keeper()).expect("a program");
        println!("{f}: {} files read in {:.1} ms, compiled in {:.1} ms, {} instructions", texts.len(), read.as_secs_f64() * 1e3, (t.elapsed() - read).as_secs_f64() * 1e3, c.code.len());
    }
}

fn run() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let verb = args[0].as_str();
    let ask: fn(&str) -> Option<Vec<u8>> = match verb {
        "dis" => dis,
        "state" => state,
        "time" => return time(&args[1..]),
        _ => panic!("no such question: {verb}"),
    };
    let mut out = std::io::stdout().lock();
    if args[1] != "--list" {
        match ask(&args[1]) {
            Some(a) => out.write_all(&a).expect("the output"),
            None => eprintln!("{}", if verb == "dis" { "compile failed" } else { "not kept" }),
        }
        return;
    }
    for line in std::fs::read_to_string(&args[2]).expect("the list").lines() {
        let (name, path) = line.split_once('\t').expect("a name and a path");
        match ask(path) {
            Some(a) if verb == "dis" => writeln!(out, "{name}\t{}", sha256::hex(&a)),
            Some(a) => writeln!(out, "{name}\t{}", a.len()).and_then(|_| out.write_all(&a)),
            None => writeln!(out, "{name}\t{}", if verb == "dis" { "compile failed" } else { "not kept" }),
        }
        .and_then(|_| out.flush())
        .expect("the output");
    }
}

pub fn main() {
    // a file may nest as deep as its text is long
    std::thread::Builder::new().stack_size(512 << 20).spawn(run).expect("a thread").join().expect("an answer");
}
