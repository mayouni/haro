//! A program that judges (doc/TYPES.md, T7). A declaration that a program loads is forged: this same haro, run as a child on `forge.haro` in the
//! forge's folder, writes the language's court, and three lines take the declaration's place in the program -- the library that judges, the
//! court, and a call that says the language is loaded. The court a program holds is, byte for byte, the one that judges standing alone. A literal
//! of the language is given to that court when the program is compiled.
use crate::compile::load::{join, same_file};
use crate::hash::Map;
use crate::json::Json;
use crate::kept;
use crate::order::InOrder;
use crate::page;
use crate::plan::Fault;
use crate::plant::planted;
use crate::sugar::{declared_needs, declared_version};
use crate::words;
use std::cell::RefCell;
use std::path::Path;
use std::process::{self, Command, Stdio};
use std::rc::Rc;
use std::{env, fs, io};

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

/// The folders whose files are Haro's own: the forge's, and those that courts are forged to. The place decides, never a file's name.
pub struct Own {
    home: Option<String>,
    courts: Option<String>,
}

impl Own {
    pub fn of(exe: &str) -> Own {
        let home = home(exe);
        let courts = home.as_ref().map(|h| real(&join(&[&courts(h), "forged"])));
        Own { home: home.map(|h| real(&h)), courts }
    }

    pub fn holds(&self, file: &str) -> bool {
        let file = real(file);
        let up = |p: &str| p.rfind(['/', '\\']).map(|i| p[..i].to_string());
        let folder = up(&file);
        folder.is_some() && (folder == self.home || self.courts.is_some() && folder.and_then(|f| up(&f)) == self.courts)
    }
}

/// beside which folder the courts are kept: where programs are, or the forge itself
fn courts(home: &str) -> String {
    kept::folder().and_then(|d| Some(d.parent()?.to_str()?.to_string())).unwrap_or_else(|| home.into())
}

/// What a declaration became
pub struct Forged {
    /// the text that takes its place
    pub glue: Vec<u8>,
    pub fault: Option<Fault>,
    /// the doors its language NEEDS, the bits of promise.rs
    pub needs: u16,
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
    let mut f = made(exe, path, declaration).unwrap_or_else(|(why, row)| refused(path, why, row));
    f.needs = declared_needs(declaration);
    let f = Rc::new(f);
    DONE.with_borrow_mut(|d| d.forged.insert(which, f.clone()));
    f
}

/// A declaration that was not forged: the text in its place names the file at the line the refusal stands at, counted from 1.
fn refused(path: &str, why: String, row: u32) -> Forged {
    let word = Path::new(path).file_name().unwrap_or_default().to_string_lossy();
    let above = row.saturating_sub(1);
    let glue = words!["\n".repeat(above as usize), "# ", word, " was not forged\n"];
    Forged { glue, fault: Some(Fault { why: why.into(), word: word.as_bytes().to_vec(), row: above }), needs: 0, home: String::new(), out: String::new() }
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

/// whether what is kept is written beside its place first: another program that starts at the same moment may be reading it. A page runs one program.
fn beside() -> bool {
    !page::BROWSER && !planted("forge-beside")
}

/// A kept file, whole at every moment; one that holds these bytes already is left as it is.
fn put(file: &str, bytes: &[u8]) -> io::Result<()> {
    if !beside() {
        return fs::write(file, bytes);
    }
    let there = || fs::read(file).is_ok_and(|b| b == bytes);
    if there() {
        return Ok(());
    }
    let own = format!("{file}.{}", process::id());
    let done = fs::write(&own, bytes).and_then(|()| fs::rename(&own, file));
    let _ = done.is_err() && fs::remove_file(&own).is_ok();
    done.or_else(|e| if there() { Ok(()) } else { Err(e) })
}

/// The folder a court was forged into takes its place; where another program put it there meanwhile, its files do, the mark last.
fn settle(own: &str, out: &str) -> io::Result<()> {
    if own == out || fs::rename(own, out).is_ok() {
        return Ok(());
    }
    let mut names: Vec<_> = fs::read_dir(own)?.filter_map(|e| e.ok()?.file_name().into_string().ok()).collect();
    names.in_order(|n| n == "LANGUAGE");
    let moved = names.iter().try_for_each(|n| put(&join(&[out, n]), &fs::read(join(&[own, n]))?));
    let _ = fs::remove_dir_all(own);
    moved
}

/// What a court is made by, beside the declaration: the forge, the meta-court and all they load, and the library that every court stands on. When
/// one of them changes, a court kept from before is forged again (HF-239: it was asked of three, and a rule of another was not heard).
const FORGED_BY: [&str; 9] = [
    "forge.haro", "haro_lib.haro", "court_lib.haro", "cond_lib.haro", "block_lib.haro", "pattern_lib.haro", "form_expand.haro", "place_lib.haro",
    "rule_lib.haro",
];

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
    for f in FORGED_BY.iter().filter(|_| !planted("forged-by")) {
        from.extend(format!("{:?}", state(Path::new(&join(&[&home, f])))).bytes());
    }
    let out = join(&[&courts(&home), "forged", &format!("{:016x}", kept::sum(&from))]);
    let mark = join(&[&out, "LANGUAGE"]);
    let again = env::var_os("HARO_NOCACHE").is_some_and(|v| !v.is_empty());
    let mut lang = if again { String::new() } else { fs::read_to_string(&mark).unwrap_or_default().trim().to_string() };
    if lang.is_empty() {
        let own = if beside() { format!("{out}.{}", process::id()) } else { out.clone() };
        fs::create_dir_all(&own).map_err(|_| no("no folder to forge into"))?;
        let forge = if page::BROWSER { join(&[&home, "forge.haro"]) } else { "forge.haro".into() };
        let said = answer(&home, &[&forge, &real(path), &own], MOST, &join(&[&own, "forge.out"])).ok_or_else(|| no("the forge could not be run on this declaration"))?;
        let said = String::from_utf8_lossy(&said);
        let line = said.trim().lines().next().unwrap_or_default().trim();
        let Some(rest) = line.strip_prefix("forged ") else {
            // the meta-court's own line: `haro (line N): what it refuses`
            let place = line.split_once("(line ").and_then(|x| x.1.split_once("): "));
            let (row, said) = place.map_or((1, line), |(n, said)| (n.parse().unwrap_or(1), said));
            let said = if said.is_empty() { "the forge answered nothing" } else { said };
            let _ = own != out && fs::remove_dir_all(&own).is_ok();
            return Err((format!("the meta-court refuses this declaration -- {said}; written"), row));
        };
        lang = rest.split(':').next().unwrap_or_default().into();
        // a court that is forged and cannot be marked is forged again by the next run
        let _ = fs::write(join(&[&own, "LANGUAGE"]), &lang);
        settle(&own, &out).map_err(|_| no("the court could not be kept where it is forged"))?;
    }
    let whole = |folder: &str, file: &str| format!("{folder}/{file}").replace('\\', "/");
    let version = String::from_utf8_lossy(declared_version(declaration));
    let glue = words![
        "load \"", whole(&home, "judge_lib.haro"), "\"\nload \"", whole(&out, &format!("{lang}_court.haro")), "\"\nHaroLanguageLoaded(\"", lang,
        "\", \"", version, "\")\n"
    ];
    Ok(Forged { glue, fault: None, needs: 0, home, out })
}

/// What a function of a library of Haro's answers on a text that stands in a file beside the court of its language: the first line it prints.
pub fn told(court: &Forged, library: &str, function: &str, text: &[u8], extension: &str) -> Result<String, String> {
    if let Some(f) = &court.fault {
        return Err(format!("{} {}", f.why, String::from_utf8_lossy(&f.word)));
    }
    let not = |what: &str| format!("{what} could not be written beside the court");
    let sum = kept::sum(text);
    let file = join(&[&court.out, &format!("given-{sum:016x}.{extension}")]);
    put(&file, &[text, b"\n"].concat()).map_err(|_| not("the text"))?;
    // the file's path is the program's own text: a path that came on its command line would be one that no root judged
    let program = join(&[&court.out, &format!("given-{sum:016x}.haro")]);
    let [library, path] = [format!("{}/{library}", court.home), file.clone()].map(|p| p.replace('\\', "/"));
    let asks = [&court.glue[..], format!("load \"{library}\"\n{function}(\"{path}\")\n").as_bytes()].concat();
    put(&program, &asks).map_err(|_| not("the question"))?;
    let said = answer(&court.home, &[&program], MOST, &format!("{file}.out")).ok_or("the court could not be run")?;
    Ok(String::from_utf8_lossy(&said).into_owned())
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
    if put(&file, &[text, b"\n"].concat()).is_err() {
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
