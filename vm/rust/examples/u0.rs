//! U0 of doc/RUST.md: what spike/rust/u0's comparisons ask of the Rust side.
//!
//!   u0 table                          the instructions, in their order, and the sizes of one and of a value
//!   u0 numbers <file>                 each case of the file answered as numbers.haro answers it
//!   u0 literals <file>                each literal of the file as `print` writes it
//!   u0 run match|calls none|every|back <file>    a program's instructions, run
use haro::decimal::{self, Dec, Fail};
use haro::machine::{self, Machine, Program};
use haro::op::{Instr, Op};
use haro::value::Value;
use haro::{number, numlit};
use std::io::Write;
use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    let out = match args[..] {
        ["table"] => table(),
        ["numbers", f] => numbers(&read(f)),
        ["literals", f] => read(f).lines().map(|t| literal(t).unwrap_or_else(|| "refused".into()) + "\n").collect(),
        ["run", way, limit, f] => return run(way, limit, f),
        _ => {
            eprintln!("u0 table | numbers <file> | literals <file> | run match|calls none|every|back <file>");
            return ExitCode::from(2);
        }
    };
    say(out.as_bytes());
    ExitCode::SUCCESS
}

fn read(f: &str) -> String {
    std::fs::read_to_string(f).unwrap_or_else(|e| panic!("{f}: {e}"))
}

fn say(b: &[u8]) {
    std::io::stdout().write_all(b).expect("the standard output is open");
}

fn table() -> String {
    let sizes = format!("instruction {} value {}\n", size_of::<Instr>(), size_of::<Value>());
    Op::ALL.iter().fold(sizes, |t, o| t + o.name() + "\n")
}

// ---- the program

fn run(way: &str, limit: &str, f: &str) -> ExitCode {
    let mut p = Program::default();
    for line in read(f).lines() {
        let mut w = line.splitn(2, ' ');
        let (kind, rest) = (w.next().unwrap_or(""), w.next().unwrap_or(""));
        match kind {
            "mask" => p.masks.push(rest.parse().expect("a mask is a number")),
            "const" => p.consts.push(constant(rest)),
            _ => {
                let w: Vec<&str> = rest.split(' ').collect();
                let byte = |i: usize| w[i].parse::<u8>().expect("a register is a small number");
                let op = Op::named(w[0]).unwrap_or_else(|| panic!("no instruction is named {}", w[0]));
                p.code.push(Instr { op, a: byte(1), b: byte(2), c: byte(3), d: w[4].parse().expect("a number of 32 bits") });
            }
        }
    }
    // the program's own start is its last call, before the last `halt`
    let entry = u32::try_from(p.code.len() - 2).expect("a small program");
    let limit = match limit {
        "none" => machine::NONE,
        "every" => machine::EVERY,
        _ => machine::BACK,
    };
    let mut m = Machine::new(p, u64::MAX);
    let end = m.run(entry, way == "calls", limit);
    say(&m.out);
    match end {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("{e}");
            ExitCode::from(1)
        }
    }
}

fn constant(t: &str) -> Value {
    let (kind, t) = t.split_once(' ').unwrap_or((t, ""));
    match kind {
        "num" => Value::Num(t.parse().expect("a float")),
        "dec" => decimal::parse(t.as_bytes()).ok().flatten().expect("a decimal").into(),
        _ => machine::constant_text(t.as_bytes()),
    }
}

// ---- the numbers, as numbers.haro asks them: an answer, or `!` and the code of the error

fn numbers(t: &str) -> String {
    let lines: Vec<&str> = t.split('\n').collect();
    let mut out = String::new();
    for c in lines.as_chunks::<4>().0 {
        let places = c[3].parse().expect("a count of places");
        out += &answer(c[0], c[1], c[2], places).unwrap_or_else(|e| format!("!{e}"));
        out.push('\n');
    }
    out
}

fn code(f: Fail) -> &'static str {
    match f {
        Fail::Overflow => "DECIMAL_OVERFLOW",
        Fail::Inexact => "DECIMAL_INEXACT",
        Fail::Zero => "R1",
    }
}

fn float_text(f: f64) -> String {
    let mut b = Vec::new();
    number::float_text(f, &mut b);
    number::ascii(b)
}

/// A float to `places`, half to even from its exact value, as a decimal
fn rounded(f: f64, places: u32) -> Result<Dec, &'static str> {
    let mut b = Vec::new();
    number::places(f, places as usize, 400, &mut b);
    if !f.is_finite() {
        return Err(code(Fail::Overflow));
    }
    decimal::parse(&b).ok().flatten().ok_or(code(Fail::Overflow))
}

/// Haro's `Decimal` of a text
fn decimal_of(t: &str) -> Result<Dec, &'static str> {
    decimal::parse(t.trim_matches([' ', '\t', '\r', '\n']).as_bytes()).map_err(code)?.ok_or("R41")
}

/// Haro's `Float` of a text: `""` is 0, blanks around the number are left out, and an underscore is no part of it
fn float_of(t: &str) -> Result<f64, &'static str> {
    if t.is_empty() {
        return Ok(0.0);
    }
    let t = t.trim_start_matches([' ', '\t', '\n', '\x0b', '\x0c', '\r']).trim_end_matches([' ', '\t', '\n', '\r']);
    if t.contains('_') {
        return Err("R41");
    }
    number::parse_float(t.as_bytes()).ok_or("R41")
}

fn answer(ask: &str, a: &str, b: &str, places: u32) -> Result<String, &'static str> {
    if ask.starts_with('f') && ask != "floor" {
        let f = float_of(a)?;
        return Ok(match ask {
            "ftext" => float_text(f),
            "fplaces" => decimal::text(rounded(f, places)?),
            "fdecimal" => decimal::text(decimal::from_f64(f, places).and_then(|d| decimal::round(d, places)).map_err(code)?),
            _ => float_text(decimal::to_f64(rounded(f, places)?)),
        });
    }
    let x = decimal_of(a)?;
    match ask {
        "text" => return Ok(decimal::text(x)),
        "tofloat" => return Ok(float_text(decimal::to_f64(x))),
        "floor" => return Ok(decimal::floor(x).to_string()),
        "ceil" => return Ok(decimal::ceil(x).to_string()),
        "whole" => return decimal::whole(x).map(|i| i.to_string()).ok_or("NOT_WHOLE"),
        "round" => return decimal::round(x, places).map(decimal::text).map_err(code),
        _ => {}
    }
    let y = decimal_of(b)?;
    let r = match ask {
        "add" => decimal::add(x, y),
        "sub" => decimal::sub(x, y),
        "mul" => decimal::mul(x, y),
        "div" => decimal::div(x, y),
        "rem" => decimal::rem(x, y),
        "divide" => decimal::div_round(x, y, places),
        _ => return Ok((decimal::cmp(x, y) as i32).to_string()),
    };
    r.map(decimal::text).map_err(code)
}

/// What a `.haro` file's literal holds, as `print` writes it; None when the compiler refuses it (vm/src/compile.zig, constNumber)
fn literal(t: &str) -> Option<String> {
    let t = numlit::plain(t);
    if let Some(i) = numlit::zig_int(&t) {
        return Some(i.to_string());
    }
    if let Some(f) = t.strip_suffix(['f', 'F'])
        && !f.is_empty()
    {
        return number::parse_float(f.as_bytes()).map(float_text);
    }
    decimal::parse(t.as_bytes()).ok().flatten().map(decimal::text)
}
