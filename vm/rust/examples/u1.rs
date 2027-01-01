//! U1 of doc/RUST.md: reading and layout, asked by spike/rust/u1/reading.py.
//!
//!   u1 tree|fmt|dump <file>               the answer itself
//!   u1 tree|fmt|dump --list <file>        one line a file: its name, a tab, the sha256 of its answer, or the refusal's words
//!   u1 lift --list <file>                 every `not` the reading of a `.ring` file puts in parentheses, and the counts
//!   u1 time --list <file>                 the time of one reading of every file, nothing printed
//!   u1 fields --list <file>               whether the copy of the grammar's tree names each field as the grammar does
use haro::plan::{Choices, Who};
use haro::{dump, fmt, grammar, lift, parse, sha256, sugar, twin};
use std::io::Write;
use std::path::Path;

fn tree(path: &str, src: &[u8]) -> Vec<u8> {
    let dir = Path::new(path).parent().unwrap_or(Path::new("."));
    let home = std::env::var("HARO_HOME").unwrap_or_default();
    let declared = |f: &[u8]| {
        // beside the program, or, for Haro's standard languages, in the forge's folder
        let f = std::str::from_utf8(f).ok()?;
        let d = std::fs::read(dir.join(f)).or_else(|_| std::fs::read(Path::new(&home).join(f))).ok()?;
        sugar::declared_language(&d).filter(|_| sugar::is_declaration(&d)).map(<[u8]>::to_vec)
    };
    let langs: Vec<_> = sugar::loads(src).filter(|f| f.ends_with(b".haro")).filter_map(declared).collect();
    let s = sugar::read(src, &langs, &mut |_, _| None);
    let r = parse::read(&s.text, Who::File(path), &mut Choices::new(), Some(&langs), parse::Comments::All);
    twin::print(&r.tree)
}

fn json(path: &str, src: &[u8]) -> Vec<u8> {
    let tree = if lift::is_haro(path) { grammar::parse(src.to_vec()) } else { lift::parse(src, &mut lift::Counts::default()) };
    dump::json(path, src, &tree.expect("a tree for every text"))
}

/// what `haro twin` times as its own parser's: one reading of each file, its text in memory
fn time(files: &[String]) {
    let texts: Vec<_> = files.iter().map(|f| (f, std::fs::read(f).expect("the file"))).collect();
    let bytes: usize = texts.iter().map(|t| t.1.len()).sum();
    let t = std::time::Instant::now();
    for (f, src) in &texts {
        if lift::is_haro(f) {
            parse::read(src, Who::File(f), &mut Choices::new(), None, parse::Comments::All);
        } else {
            lift::read(src, &mut lift::Counts::default());
        }
    }
    println!("{} files, {:.1} MB: {:.0} ms", files.len(), bytes as f64 / 1e6, t.elapsed().as_secs_f64() * 1e3);
}

fn run() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let verb = args[0].as_str();
    let listed = args.get(1).is_some_and(|a| a == "--list");
    let files: Vec<String> =
        if listed { std::fs::read_to_string(&args[2]).expect("the list").lines().map(String::from).collect() } else { args[1..].to_vec() };
    if verb == "time" {
        return time(&files);
    }
    let mut out = std::io::stdout().lock();
    let mut counts = lift::Counts { trace: Some(vec![]), ..Default::default() };
    let mut fields = 0;
    for f in &files {
        let src = std::fs::read(f).expect("the file");
        let answer = match verb {
            "tree" => tree(f, &src),
            "dump" => json(f, &src),
            "fmt" => match fmt::format(&src, f) {
                Ok(text) => text,
                Err(why) if listed => {
                    writeln!(out, "{f}\trefused: {why}").expect("the output");
                    continue;
                }
                Err(why) => {
                    eprintln!("haro fmt: {f}: {why}");
                    continue;
                }
            },
            "lift" => {
                lift::read(&src, &mut counts);
                for (row, chain) in counts.trace.as_mut().expect("asked for").drain(..) {
                    write!(out, "lift: {f}:{row}: ").and_then(|_| out.write_all(&chain)).and_then(|_| out.write_all(b"\n")).expect("the output");
                }
                continue;
            }
            "fields" => {
                fields += grammar::fields_that_differ(&src);
                continue;
            }
            _ => panic!("no such question: {verb}"),
        };
        if listed { writeln!(out, "{f}\t{}", sha256::hex(&answer)) } else { out.write_all(&answer) }.expect("the output");
    }
    match verb {
        "lift" => println!(
            "count {} `not` site(s) in {} file(s), {} `catch e` bound, {} `within`/`using` block(s)",
            counts.nots, counts.files, counts.catches, counts.blocks
        ),
        "fields" => println!("{fields} fields differ in {} files", files.len()),
        _ => {}
    }
}

pub fn main() {
    // a file may nest as deep as its text is long
    std::thread::Builder::new().stack_size(512 << 20).spawn(run).expect("a thread").join().expect("an answer");
}
