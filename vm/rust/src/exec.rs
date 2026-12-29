//! A program run from its files: read, compiled, and given to the machine.
use crate::compile::Compiler;
use crate::compile::load::{Places, Shelf, Unit};
use crate::keep::Keep;
use crate::plan::Choices;
use crate::run::program::{Program, Whole};
use crate::refuse;
use crate::run::{Machine, seed};
use std::io::Write;
use std::path::Path;

/// the program's folder, and where Haro's own libraries are
fn places() -> Places {
    let exe = std::env::current_exe().ok().and_then(|p| p.parent().map(Path::to_path_buf)).unwrap_or_default();
    Places { exe: exe.to_string_lossy().into_owned(), home: std::env::var("HARO_HOME").ok() }
}

const STOPS: &str = "note: a statement in the top level did not compile. It runs to
      that statement and stops there. Nothing past it is certified
      correct.
";
const CALLS: &str = "note: the top level's own body compiled, but it calls functions
      that did not. Running it measures how far it gets, and a
      result it produces is NOT certified correct.
";

fn run(args: Vec<String>) {
    let refused = |said: Vec<u8>, note: &str| -> ! {
        let _ = std::io::stdout().write_all(&said);
        eprint!("{note}");
        std::process::exit(1);
    };
    if let Some(said) = refuse::at_start(&args[1]) {
        refused(said, "");
    }
    let (held, keep) = (Shelf::default(), Keep::default());
    let unit = Unit::load(&args[1], places(), &held, &mut keep.keeper(), &mut Choices::new());
    if unit.missing > 0 {
        eprintln!("note: {} loaded file(s) could not be read", unit.missing);
    }
    if let Some((said, note)) = refuse::once_read(&unit) {
        refused(said, note);
    }
    let Ok((c, p)) = Compiler::program(unit, keep.keeper()) else { std::process::exit(1) };
    let p = Program::of(&c, &p);
    // the way a program was read, for whoever asks; the kept ones are U4's
    if std::env::var("HARO_PATH").is_ok_and(|v| !v.is_empty() && v != "0") {
        eprintln!("path: whole");
    }
    let Some(start) = p.start else { return };
    match p.whole {
        Whole::Yes => {}
        Whole::Stops => eprint!("{STOPS}"),
        Whole::Calls => eprint!("{CALLS}"),
    }
    seed();
    Machine::new(p, args).start(start);
}

/// `haro <file> <argument>...`
pub fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: u3 <file> <argument>...");
        std::process::exit(2);
    }
    // a file may nest as deep as its text is long
    let t = std::thread::Builder::new().stack_size(512 << 20).spawn(move || run(args));
    if t.is_ok_and(|t| t.join().is_err()) {
        std::process::exit(1);
    }
}
