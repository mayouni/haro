//! The C that Haro links, compiled by `zig cc` with the flags vm/build.zig gives it: mimalloc, the tree-sitter runtime and the grammar of
//! `.ring` files. A browser build holds no grammar (doc/PARSER.md, P3), so it compiles mimalloc alone.
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::SystemTime;
use std::{env, fs};

const GRAMMAR: [&str; 6] =
    ["-std=c11", "-w", "-fno-sanitize=undefined", "-D_POSIX_C_SOURCE=200809L", "-D_DEFAULT_SOURCE", "-D_DARWIN_C_SOURCE"];

fn main() {
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("cargo names OUT_DIR"));
    let target = env::var("TARGET").expect("cargo names TARGET");
    let zig = env::var("HARO_ZIG_CC").unwrap_or_else(|_| "zig".into());
    let triple = match target.as_str() {
        "x86_64-pc-windows-gnullvm" => "x86_64-windows-gnu",
        "x86_64-unknown-linux-gnu" => "x86_64-linux-gnu.2.28",
        "aarch64-unknown-linux-musl" => "aarch64-linux-musl",
        "aarch64-apple-darwin" => "aarch64-macos",
        "wasm32-wasip1" => "wasm32-wasi",
        t => panic!("Haro is not built for {t} (doc/RUST.md names its targets)"),
    };
    let vendor = fs::canonicalize("../vendor").expect("vm/vendor stands beside vm/rust");
    let vendor = PathBuf::from(vendor.to_string_lossy().trim_start_matches(r"\\?\"));
    let mi = vendor.join("mimalloc");
    let ts = vendor.join("tree-sitter");
    let ring = vendor.join("tree-sitter-ring").join("src");
    let wasm = triple.starts_with("wasm32");

    let mut objects = vec![compile(&zig, triple, &out, "mimalloc", &mi.join("src/static.c"), &[&mi.join("include")], &["-O2", "-DNDEBUG"])];
    if !wasm {
        let inc = [&*ts.join("include"), &*ts.join("src"), &*ring];
        let small: Vec<&str> = GRAMMAR.iter().copied().chain(["-O2"]).collect();
        let large: Vec<&str> = GRAMMAR.iter().copied().chain(["-O1"]).collect();
        objects.push(compile(&zig, triple, &out, "tree_sitter", &ts.join("src/lib.c"), &inc, &small));
        objects.push(compile(&zig, triple, &out, "ring_scanner", &ring.join("scanner.c"), &inc, &large));
        objects.push(compile(&zig, triple, &out, "ring_parser", &ring.join("parser.c"), &inc, &large));
    }
    let lib = out.join("libharo_c.a");
    let _ = fs::remove_file(&lib);
    run(Command::new(&zig).arg("ar").arg("rcs").arg(&lib).args(&objects));
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=haro_c");
    if wasm && env::var_os("CARGO_FEATURE_ENGINE").is_some() {
        let dir = PathBuf::from(fs::canonicalize("../../runtime/engine-web").expect("tools/web_engine.py wrote it").to_string_lossy().trim_start_matches(r"\\?\"));
        println!("cargo:rustc-link-search=native={}", dir.display());
        println!("cargo:rustc-link-lib=static=haro_web_engine");
        println!("cargo:rerun-if-changed={}", dir.join("libharo_web_engine.a").display());
    }
    if triple.contains("windows") {
        for l in ["advapi32", "bcrypt", "psapi", "shell32", "user32"] {
            println!("cargo:rustc-link-lib={l}");
        }
    }
    println!("cargo:rustc-env=HARO_COMMIT={}", commit());
    println!("cargo:rerun-if-env-changed=HARO_ZIG_CC");
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=src");
}

/// when the newest file of a folder was written, those of its folders with it
fn newest(folder: &Path) -> Option<SystemTime> {
    let of = |e: fs::DirEntry| if e.path().is_dir() { newest(&e.path()) } else { e.metadata().ok()?.modified().ok() };
    fs::read_dir(folder).ok()?.flatten().filter_map(of).max()
}

/// One C file into one object, unless the object is newer than all that stands beside the file, which it may include: the grammar's parser is
/// 21 MB of C and never changes alone.
fn compile(zig: &str, triple: &str, out: &Path, name: &str, src: &Path, inc: &[&Path], flags: &[&str]) -> PathBuf {
    let beside = src.parent().expect("a file stands in a folder");
    println!("cargo:rerun-if-changed={}", beside.display());
    let obj = out.join(format!("{name}.o"));
    let made = fs::metadata(&obj).and_then(|m| m.modified()).ok();
    if made.is_some() && made > newest(beside) {
        return obj;
    }
    let mut c = Command::new(zig);
    c.args(["cc", "-target", triple, "-c"]).args(flags);
    for i in inc {
        c.arg("-I").arg(i);
    }
    run(c.arg(src).arg("-o").arg(&obj));
    obj
}

fn run(c: &mut Command) {
    let said = format!("{c:?}");
    match c.status() {
        Ok(s) if s.success() => {}
        Ok(s) => panic!("{said} ended with {s}"),
        Err(e) => panic!("{said} did not start: {e}"),
    }
}

/// The last commit that touched vm/, with `+uncommitted` when vm/ holds changes, or `unknown` without git: what `haro version` says
/// (vm/build.zig, vmCommit).
fn commit() -> String {
    let git = |a: &[&str]| -> Option<String> {
        let o = Command::new("git").args(["-C", ".."]).args(a).output().ok()?;
        o.status.success().then(|| String::from_utf8_lossy(&o.stdout).trim().to_string())
    };
    // git adds a line here at every commit: a build made after one says its name, not the name of the commit before
    if let Some(p) = git(&["rev-parse", "--path-format=absolute", "--git-path", "logs/HEAD"]) {
        println!("cargo:rerun-if-changed={p}");
    }
    match git(&["log", "-1", "--format=%H", "--", "."]) {
        Some(h) if !h.is_empty() => match git(&["status", "--porcelain", "--untracked-files=no", "--", "."]) {
            Some(s) if s.is_empty() => h,
            _ => h + "+uncommitted",
        },
        _ => "unknown".into(),
    }
}
