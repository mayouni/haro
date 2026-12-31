//! A program that judges (doc/TYPES.md, T7). A declaration that a program loads is forged: this same haro, run as a child on `forge.haro` in the
//! forge's folder, writes the language's court, and three lines take the declaration's place in the program -- the library that judges, the
//! court, and a call that says the language is loaded. The court a program holds is, byte for byte, the one that judges standing alone. A literal
//! of the language is given to that court when the program is compiled.
use crate::compile::load::{join, same_file};
use crate::hash::Map;
use crate::json::Json;
use crate::kept;
use crate::page;
use crate::plan::Fault;
use crate::plant::planted;
use crate::sugar::declared_version;
use crate::words;
use std::cell::RefCell;
use std::path::Path;
use std::process::{Command, Stdio};
use std::rc::Rc;
use std::{env, fs};

/// The forge's folder: HARO_HOME, or `spike` three folders above this haro, which is a build in Haro's own repository.
pub fn home(exe: &str) -> Option<String> {
    if let Some(h) = env::var("HARO_HOME").ok().filter(|h| !h.is_empty()) {
        return Some(h);
    }
    let near = join(&[exe, "..", "..", "..", "spike"]);
    Path::new(&join(&[&near, "forge.haro"])).exists().then(|| real(&near))
}

/// where a file is, without the ways round to it and without the mark Windows puts before such a path
pub fn real(path: &str) -> String {
    let Some(p) = kept::real(path) else { return path.into() };
    match (p.strip_prefix(r"\\?\UNC\"), p.strip_prefix(r"\\?\")) {
        (Some(share), _) => format!(r"\\{share}"),
        (None, Some(disk)) => disk.into(),
        _ => p,
    }
}

/// What a declaration became
pub struct Forged {
    /// the text that takes its place
    pub glue: Vec<u8>,
    pub fault: Option<Fault>,
    home: String,
    /// the folder its court was written to, empty when it has none
    out: String,
}

/// a run forges a declaration once, and gives a literal to its court once
#[derive(Default)]
struct Done {
    forged: Map<String, Rc<Forged>>,
    judged: Map<(Vec<u8>, Vec<u8>), Option<String>>,
}

thread_local!(static DONE: RefCell<Done> = RefCell::default());

pub fn forge(exe: &str, path: &str, declaration: &[u8]) -> Rc<Forged> {
    let which = same_file(path);
    if let Some(f) = DONE.with_borrow(|d| d.forged.get(&which).cloned()) {
        return f;
    }
    let f = Rc::new(made(exe, path, declaration).unwrap_or_else(|(why, row)| refused(path, why, row)));
    DONE.with_borrow_mut(|d| d.forged.insert(which, f.clone()));
    f
}

/// A declaration that was not forged: the text in its place names the file at the line the refusal stands at, counted from 1.
fn refused(path: &str, why: String, row: u32) -> Forged {
    let word = Path::new(path).file_name().unwrap_or_default().to_string_lossy();
    let above = row.saturating_sub(1);
    let glue = words!["\n".repeat(above as usize), "# ", word, " was not forged\n"];
    Forged { glue, fault: Some(Fault { why: why.into(), word: word.as_bytes().to_vec(), row: above }), home: String::new(), out: String::new() }
}

const MOST: usize = 1 << 20;

/// What this haro answers when it runs a file as a child, in a folder; None when it did not start or answered too much. In a page the host runs it,
/// and its answer stands in the file `kept` when this program is started again.
fn answer(home: &str, args: &[&str], most: usize, kept: &str) -> Option<Vec<u8>> {
    if page::BROWSER {
        return Some(fs::read(kept).unwrap_or_else(|_| page::start(args, kept)));
    }
    let o = Command::new(env::current_exe().ok()?).args(args).current_dir(home).stdin(Stdio::null()).output().ok()?;
    (o.stdout.len() <= most && o.stderr.len() <= most).then_some(o.stdout)
}

fn made(exe: &str, path: &str, declaration: &[u8]) -> Result<Forged, (String, u32)> {
    let no = |why: &str| (format!("{why}; written"), 1);
    if page::BROWSER && !page::held() {
        return Err(no("a declaration is loaded and this haro starts no forge where no program can be started (a browser)"));
    }
    let home = home(exe).ok_or_else(|| no("a declaration is loaded and this haro finds no forge (HARO_HOME names its folder)"))?;
    let me = if page::BROWSER { Ok("".into()) } else { env::current_exe() }.map_err(|_| no("this haro cannot name itself to run the forge"))?;
    // The folder is named by all the court is made from: the declaration, this haro, and the forge. Another haro at the same place forges in
    // a folder of its own.
    let mut from = declaration.to_vec();
    from.extend(me.to_string_lossy().bytes());
    let state = |p: &Path| fs::metadata(p).ok().map(|m| (m.len(), m.modified().ok()));
    from.extend(format!("{:?}", state(&me).filter(|_| !planted("forged"))).bytes());
    for f in ["forge.haro", "haro_lib.haro", "court_lib.haro"] {
        from.extend(format!("{:?}", state(Path::new(&join(&[&home, f])))).bytes());
    }
    let base = kept::folder().and_then(|d| Some(d.parent()?.to_str()?.to_string())).unwrap_or_else(|| home.clone());
    let out = join(&[&base, "forged", &format!("{:016x}", kept::sum(&from))]);
    let mark = join(&[&out, "LANGUAGE"]);
    let again = env::var_os("HARO_NOCACHE").is_some_and(|v| !v.is_empty());
    let mut lang = if again { String::new() } else { fs::read_to_string(&mark).unwrap_or_default().trim().to_string() };
    if lang.is_empty() {
        fs::create_dir_all(&out).map_err(|_| no("no folder to forge into"))?;
        let forge = if page::BROWSER { join(&[&home, "forge.haro"]) } else { "forge.haro".into() };
        let said = answer(&home, &[&forge, &real(path), &out], MOST, &join(&[&out, "forge.out"])).ok_or_else(|| no("the forge could not be run on this declaration"))?;
        let said = String::from_utf8_lossy(&said);
        let line = said.trim().lines().next().unwrap_or_default().trim();
        let Some(rest) = line.strip_prefix("forged ") else {
            // the meta-court's own line: `haro (line N): what it refuses`
            let place = line.split_once("(line ").and_then(|x| x.1.split_once("): "));
            let (row, said) = place.map_or((1, line), |(n, said)| (n.parse().unwrap_or(1), said));
            let said = if said.is_empty() { "the forge answered nothing" } else { said };
            return Err((format!("the meta-court refuses this declaration -- {said}; written"), row));
        };
        lang = rest.split(':').next().unwrap_or_default().into();
        // a court that is forged and cannot be marked is forged again by the next run
        let _ = fs::write(&mark, &lang);
    }
    let whole = |folder: &str, file: &str| format!("{folder}/{file}").replace('\\', "/");
    let version = String::from_utf8_lossy(declared_version(declaration));
    let glue = words![
        "load \"", whole(&home, "judge_lib.haro"), "\"\nload \"", whole(&out, &format!("{lang}_court.haro")), "\"\nHaroLanguageLoaded(\"", lang,
        "\", \"", version, "\")\n"
    ];
    Ok(Forged { glue, fault: None, home, out })
}

/// What the court of a language refuses in a literal's text, as its code and its words; None for a sentence.
pub fn judge(lang: &[u8], court: &Forged, text: &[u8]) -> Option<String> {
    let which = (lang.to_vec(), text.to_vec());
    if let Some(v) = DONE.with_borrow(|d| d.judged.get(&which).cloned()) {
        return v;
    }
    let v = verdict(&String::from_utf8_lossy(lang), court, text);
    DONE.with_borrow_mut(|d| d.judged.insert(which, v.clone()));
    v
}

fn verdict(lang: &str, court: &Forged, text: &[u8]) -> Option<String> {
    let no = |why: &str| Some(why.to_string());
    if court.out.is_empty() {
        return no("the language's court was not forged");
    }
    if page::BROWSER && !page::held() {
        return no("this haro starts no court where no program can be started (a browser)");
    }
    let file = join(&[&court.out, &format!("literal-{:016x}.{lang}", kept::sum(text))]);
    if fs::write(&file, [text, b"\n"].concat()).is_err() {
        return no("the literal could not be given to its court");
    }
    let program = join(&[&court.out, &format!("{lang}_court.haro")]);
    let Some(said) = answer(&court.home, &[&program, "diagnose", &file], 4 * MOST, &format!("{file}.out")) else {
        return no("the court could not be run on this literal");
    };
    let Some(said) = Json::read(&said) else { return no("the court answered nothing that can be read") };
    let Some(Json::List(all)) = said.get("diagnostics") else { return no("the court answered no verdict") };
    let error = all.iter().find(|d| d.get("severity").and_then(Json::text) == Some("error"))?;
    let of = |name: &str, none: &'static str| error.get(name).map_or(none, |x| x.text().unwrap_or(none)).to_string();
    Some(format!("{}: {}", of("code", "?"), of("message", "")))
}
